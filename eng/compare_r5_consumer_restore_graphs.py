#!/usr/bin/env python3
"""离线比较同一根项目从 net9.0 到 net10.0 的实际还原包。"""

import argparse
import json
from pathlib import Path
import re
import sys

# -I 不将脚本目录加入导入路径。
ENG = Path(__file__).resolve().parent
sys.path.insert(0, str(ENG))
from verify_r5_consumer_package_preflight import EVIDENCE, TARGET, inspect_inputs, sha_argument, version_parts


# NuGet 按 .NET Char.IsWhiteSpace 处理版本外围及核心数字段相邻的空白。
NUGET_WHITESPACE = (" \t\n\v\f\r\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005"
                    "\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000")
MAX_CORE_COMPONENT = "2147483647"


def resolved_version_parts(value):
    """按 NuGetVersion 校验最终解析版本，再沿用单入口预检的等价规则。"""
    value = value.strip(NUGET_WHITESPACE)
    core = re.split(r"[-+]", value, maxsplit=1)[0]
    parts = core.split(".", 4)
    if len(parts) > 4:
        return None
    normalized = []
    for part in parts:
        part = part.strip(NUGET_WHITESPACE)
        if not part.isascii() or not part.isdecimal():
            return None
        digits = part.lstrip("0") or "0"
        if (len(digits), digits) > (len(MAX_CORE_COMPONENT), MAX_CORE_COMPONENT):
            return None
        normalized.append(digits)

    suffix = value[len(core):]
    if suffix.startswith("-"):
        labels = suffix[1:].partition("+")[0].split(".")
        if any(len(label) > 1 and label.startswith("0") and label.isdecimal() for label in labels):
            return None
    return version_parts(".".join(normalized) + suffix)


def inspect_side(project, assets, target, assets_sha256, expected_tfm):
    graph, _, _ = inspect_inputs(argparse.Namespace(
        project=project, assets=assets, target=target, assets_sha256=assets_sha256,
        verified_downloads=EVIDENCE / "verified-downloads.json",
        package_evidence=EVIDENCE / "package-evidence.json"))
    side = {key: graph[key] for key in ("project", "target", "tfm", "rid", "assets", "graphStatus", "diagnostics")}
    side["errors"] = graph["errors"]
    side["preflightComplete"] = graph["complete"]
    side["release"] = {key: graph["release"][key] for key in
                       ("tag", "complete", "verifiedDownloads", "packageEvidence", "errors")}
    side["referenceErrors"] = [edge for edge in graph["referenceEdges"] if edge.get("errors")]
    side["packageErrors"] = [package for package in graph["packages"] if package["errors"]
                             or any(edge["errors"] for edge in package.get("maintenanceEdges", []))]

    if side["tfm"] != expected_tfm:
        side["errors"].append(f"迁移方向要求 {expected_tfm}，实际目标 {target!r}")
    packages = {}
    for package in graph["packages"]:
        version = resolved_version_parts(package["version"])
        if version is None:
            side["errors"].append(f"无法比较包 {package['id']!r} 的解析版本 {package['version']!r}，"
                                  f"路径 {package['path']!r}")
            continue
        packages[package["id"].lower()] = ({key: package[key] for key in ("id", "version", "path")}, version)
    side["complete"] = graph["complete"] and not side["errors"]
    return side, packages


def compare_packages(source, destination):
    counts = dict.fromkeys(("added", "removed", "versionChanged", "versionUnchanged"), 0)
    rows = []
    for identity in sorted(source.keys() | destination.keys()):
        before, source_version = source.get(identity, (None, None))
        after, destination_version = destination.get(identity, (None, None))
        if before is None:
            status = "added"
        elif after is None:
            status = "removed"
        else:
            status = "versionUnchanged" if source_version == destination_version else "versionChanged"
        rows.append({"status": status, "from": before, "to": after})
        counts[status] += 1
    return rows, {"from": len(source), "to": len(destination), **counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="两侧共同的 project.restore.projectName")
    for side in ("from", "to"):
        parser.add_argument(f"--{side}-assets", type=Path, required=True, help="最终 project.assets.json")
        parser.add_argument(f"--{side}-target", required=True, help="targets 的完整键，例如 net10.0/osx-arm64")
        parser.add_argument(f"--{side}-assets-sha256", type=sha_argument, required=True, help="独立登记的 assets SHA-256")
    args = parser.parse_args()
    if not args.project.strip():
        parser.error("--project 须为非空的根项目名称")
    for side, target in (("from", args.from_target), ("to", args.to_target)):
        if not TARGET.fullmatch(target):
            parser.error(f"--{side}-target 须为 net9.0 或 net10.0，可附加 /RID")

    source, before = inspect_side(args.project, args.from_assets, args.from_target, args.from_assets_sha256, "net9.0")
    destination, after = inspect_side(args.project, args.to_assets, args.to_target, args.to_assets_sha256, "net10.0")
    errors = []
    if source["rid"] != destination["rid"]:
        errors.append(f"两侧 RID 须相同，实际目标为 {source['target']!r} 与 {destination['target']!r}")
    complete = source["complete"] and destination["complete"] and not errors
    report = {"schemaVersion": 1, "scope": "selected-restore-graph", "project": args.project,
              "from": source, "to": destination, "errors": errors, "complete": complete}
    if complete:
        report["rows"], report["counts"] = compare_packages(before, after)
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    try:
        # 独立缓冲在本次写出时刷新，解释器退出时无需重试。
        with open(1, "wb", closefd=False) as stdout:
            stdout.write(output.encode("utf-8", errors="backslashreplace"))
    except OSError as error:
        print(f"比较报告写出失败，{error}", file=sys.stderr)
        return 1
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
