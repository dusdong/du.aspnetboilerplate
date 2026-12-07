#!/usr/bin/env python3
"""离线复算 2026-12-07 窗口的四份 NuGet 输出及现场 Core 子图。"""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_r5_nuget_snapshots import MaterialReadError, read_json, read_snapshot
from match_r5_nuget_consumer_graphs import ENG, graph_fields, load_mapping, nuget_matches, package_paths
from replay_r5_window_sources import (
    API, INDEX, WINDOW_CUSTODIAN, WINDOW_SUMS, ReplayError, load_window, read_bytes, require,
)

SITE_INDEX = INDEX.with_name("r5-nuget-samples-evidence-2026-12-07.json")
SAMPLES_CUSTODIAN = "12 月 7 日现场 Samples 公告审查材料保管人"
SITE_CUSTODIAN = "12 月 7 日现场 Samples 构建原件保管人"
HISTORY_CUSTODIAN = "12 月 6 日历史消费图 A 批材料保管人"
REPLAY_OPERATOR = "本次复核执行者"
CURRENT = "packages/snapshot/manifest.json"
PREVIOUS = "snapshot/manifest.json"
FIELD9 = "graphs/manifest.json"
FIELD10 = "graphs/net10-manifest.json"
HISTORICAL = "materials/graphs/manifest.json"
# 独立摘要见 docs/maintenance/r5-nuget-consumer-graph-review.md 的 A 批原件摘要表。
HISTORICAL_SHA256 = "eecca266492044734baa06a1866ac5bbce307faae26d1274194b3014097976c7"
ANALYSIS = "packages/analysis.json"
CORE = {"entry": "site-net9.0-Web.Host", "stage": "round-1", "kind": "subgraph",
        "project": "SimpleTaskSystem.Core", "tfm": "net9.0", "rid": None, "target": "net9.0"}
PATHS = {
    "actual": ("Castle.Windsor.MsDependencyInjection/4.1.0", "Castle.Windsor/6.0.0",
               "Microsoft.Extensions.DependencyModel/6.0.0", "System.Text.Json/6.0.0"),
    "upstream": ("Du.Abp.AutoMapper/10.5.4", "Du.AutoMapper/14.0.1"),
}
ADVISORIES = {
    "GHSA-8g4q-xg66-9fp4": ("actual", "[6.0.0, 6.0.9]"),
    "GHSA-6vhm-j9h7-f9gh": ("upstream", "(, 15.1.4)"),
    "GHSA-gpwp-5797-mjff": ("upstream", "(, 15.1.4)"),
    "GHSA-rvv3-g6hj-g44x": ("upstream", "(, 15.1.1)"),
}
PUBLIC_URL = "https://github.com/advisories/"


def failed(error, reference, custodian):
    return {"status": "unverified", "reference": getattr(error, "reference", reference),
            "diagnostic": str(error), "custodian": custodian}


def tool_failure(tool, stage, reference, diagnostic):
    return {**failed(diagnostic, reference, REPLAY_OPERATOR), "stage": stage, "tool": tool}


def indexed_bytes(root, reference, record):
    require(record["path"] == reference, reference, "证据索引登记路径不符")
    return read_bytes(root / reference, reference, record["sha256"], record["bytes"])


def select_core(rows, reference):
    found = [row for row in rows if all(field in row and row[field] == value for field, value in CORE.items())]
    require(len(found) == 1, reference, f"指定子图身份须唯一，找到 {len(found)} 项：{CORE}")
    return found[0]


def inspect_snapshot(root, reference, record, custodian):
    try:
        indexed_bytes(root, reference, record)
        return read_snapshot(root / reference, "NuGet 快照"), None
    except ValueError as error:
        if isinstance(error, MaterialReadError):
            reference = error.path.relative_to(root).as_posix()
        return None, failed(error, reference, custodian)


def graph_input_failure(root, reference, custodian, diagnostic):
    """从已有图清单定位缺件。图内容与匹配仍由原匹配器核验。"""
    try:
        path = root / reference
        manifest, _ = read_json(path)
        refs = {item["path"] for item in manifest["graphs"]}
        refs.update(item["source"]["path"] for item in manifest["mappings"])
        missing = sorted((path.parent / ref).relative_to(root).as_posix()
                         for ref in refs if not (path.parent / ref).is_file())
    except (ValueError, OSError, KeyError, TypeError):
        missing = []
    if missing:
        return {"status": "unverified", "stage": "input", "reference": missing[0],
                "missingInputs": missing, "custodian": custodian, "diagnostic": diagnostic}
    return {"status": "unverified", "stage": "replay", "reference": reference,
            "custodian": custodian, "diagnostic": diagnostic}


def run_output(name, command, window, index, output, input_identity, input_error=None):
    reference = f"packages/nuget-{name}.json"
    path = output / Path(reference).name
    row = {"output": path.name, "command": command, "commandExit": None, "cmpExit": None}
    if input_error:
        return {**row, **input_error, "stage": "input"}
    input_root, input_ref, input_custodian = input_identity
    try:
        with path.open("xb") as result:
            completed = subprocess.run(command, stdout=result, stderr=subprocess.PIPE, text=True)
    except OSError as error:
        return {**row, **failed(error, path.name, REPLAY_OPERATOR), "stage": "replay"}
    row["commandExit"] = completed.returncode
    if completed.returncode != 0:
        diagnostic = completed.stderr.strip() or "复算命令失败，请检查该组输入及 SDK"
        if name == "diff":
            return {**row, "status": "unverified", "stage": "replay", "reference": input_ref,
                    "custodian": input_custodian, "diagnostic": diagnostic}
        # 匹配器先核验材料。只有它单独报告缺工具且本进程也找不到时，才归责给执行者。
        if ("\n" not in diagnostic and diagnostic.endswith("（PATH 中找不到 dotnet，需要 .NET SDK 10.0.404）")
                and shutil.which("dotnet") is None):
            return {**row, **tool_failure(
                "dotnet", "replay", input_ref,
                f"{diagnostic}；匹配待完成。请将 dotnet 加入本次复核的 PATH，并用 dotnet --list-sdks 核对 SDK")}
        return {**row, **graph_input_failure(input_root, input_ref, input_custodian, diagnostic)}

    try:
        archived = window / reference
        comparison = ["cmp", "-s", str(path), str(archived)]
        row["cmpCommand"] = comparison
        try:
            row["cmpExit"] = subprocess.run(comparison, capture_output=True).returncode
        except FileNotFoundError as error:
            if error.filename != "cmp" or shutil.which("cmp") is not None:
                raise
        actual = path.read_bytes()
        row.update(bytes=len(actual), sha256=sha256(actual).hexdigest())
        registered = index["replayEvidence"][reference]
        indexed_bytes(window, reference, registered)
        if row["cmpExit"] is None:
            return {**row, **tool_failure(
                "cmp", "comparison", reference,
                "本次复核的 PATH 中找不到 cmp，复算输出与留存输出的字节对照待核实。请提供 cmp 后重跑")}
        require(row["cmpExit"] == 0, reference, "新复算与留存输出的 cmp 字节对照不符")
        require((row["bytes"], row["sha256"]) == (registered["bytes"], registered["sha256"]),
                reference, "复算输出字节数或 SHA-256 与索引不符")
        row["status"] = "verified"
    except (ValueError, OSError) as error:
        row.update(failed(error, reference, WINDOW_CUSTODIAN), stage="comparison")
    return row


def replay_outputs(args, window_index, site_index, current_error):
    snapshot = args.window_materials / CURRENT
    prefix = [sys.executable, "-I", "-B", str(ENG / "match_r5_nuget_consumer_graphs.py"),
              "--snapshot", str(snapshot), "--graphs"]
    commands = (
        ("diff", [sys.executable, "-I", "-B", str(ENG / "compare_r5_nuget_snapshots.py"),
                  "--before", str(args.samples_materials / PREVIOUS), "--after", str(snapshot)],
         (args.samples_materials, PREVIOUS, SAMPLES_CUSTODIAN)),
        ("old", prefix + [str(args.history_materials / HISTORICAL)],
         (args.history_materials, HISTORICAL, HISTORY_CUSTODIAN)),
        ("field9", prefix + [str(args.samples_materials / FIELD9)],
         (args.samples_materials, FIELD9, SAMPLES_CUSTODIAN)),
        ("field10", prefix + [str(args.samples_materials / FIELD10)],
         (args.samples_materials, FIELD10, SAMPLES_CUSTODIAN)),
    )
    outputs = []
    for name, cmd, identity in commands:
        root, ref, custodian = identity
        error = current_error
        if error is None:
            try:
                if name == "diff":
                    _, error = inspect_snapshot(root, ref, site_index["replayFiles"][ref], custodian)
                elif name == "old":
                    read_bytes(root / ref, ref, HISTORICAL_SHA256)
                else:
                    indexed_bytes(root, ref, site_index["replayFiles"][ref])
            except ValueError as failure:
                error = failed(failure, ref, custodian)
        outputs.append(run_output(name, cmd, args.window_materials, window_index, args.output, identity, error))
    return outputs


def inspect_graph(site_root, row):
    graph_fields(row)
    reference = row["originalPath"]
    data, digest = read_json(site_root / reference, row["sha256"], row["bytes"])
    nodes = data.get("targets", {}).get(CORE["target"], {})
    roots = data.get("project", {}).get("frameworks", {}).get(CORE["tfm"], {}).get("dependencies", {})
    root_name = CORE["project"]
    keys = {key.rsplit("/", 1)[0].lower(): key for key in nodes}

    def edge(parent, child):
        package, version = child.split("/")
        dependencies = roots if parent == root_name else nodes.get(parent, {}).get("dependencies", {})
        requirement = dependencies.get(package)
        if parent == root_name and isinstance(requirement, dict):
            require(requirement.get("target") == "Package", reference, f"根项目的 {package} 要求须指向包")
            requirement = requirement.get("version")
        require(isinstance(requirement, str) and requirement and keys.get(package.lower()) == child
                and nodes[child].get("type") == "package",
                reference, f"依赖边 {parent} → {child} 缺失或解析版本不符")
        return {"from": parent, "to": child, "requirement": requirement, "resolved": version}

    trails = {role: [edge(parent, child) for parent, child in zip((root_name, *path), path)]
              for role, path in PATHS.items()}
    packages = package_paths(data, row)
    package_keys = [f"{item['id']}/{item['version']}" for item in packages]
    require(len(packages) == row["packageCount"] == 48 and package_keys == row["packageKeys"],
            reference, f"解析包集合与现场索引不符，实算 {len(packages)} 项，预期 48 项")
    edges = [edge(root_name, keys[name.lower()]) for name in roots]
    edges.extend(edge(parent, keys[name.lower()]) for parent, node in nodes.items()
                 for name in node.get("dependencies", {}))
    return {**CORE, "source": reference, "bytes": row["bytes"], "sha256": digest,
            "packageCount": len(packages), "packageKeys": package_keys,
            "dependencyEdgeCount": len(edges), "paths": trails}, edges


def inspect_mapping(samples_root, site_index, registered_graph):
    try:
        manifest, _ = read_json(samples_root / FIELD9, site_index["replayFiles"][FIELD9]["sha256"])
    except MaterialReadError as error:
        raise ReplayError("input", FIELD9, str(error)) from error
    candidate = select_core(manifest["graphs"], FIELD9)
    for key in ("path", "originalPath", "sha256", "bytes", "packageCount"):
        require(candidate[key] == registered_graph[key], FIELD9, f"指定 Core 图的 {key} 与现场索引不符")
    entries = [row for row in manifest["mappings"] if row["id"].lower() == "du.automapper"
               and row["version"] == "14.0.1"]
    mapping = load_mapping(entries, samples_root / "graphs", {})
    registered = [row for row in site_index["upstreamMappings"]
                  if row["id"] == "Du.AutoMapper" and row["version"] == "14.0.1"]
    require(registered == [mapping], "graphs/evidence/upstream-mappings.json", "引擎五字段或映射出处与现场索引不符")
    return mapping


def github_to_nuget(text, reference):
    parts = re.fullmatch(r"(?:(>=|>) ([^ ,]+), )?(<=|<) ([^ ,]+)", text)
    require(parts is not None, reference, f"GitHub 原区间格式无效 {text!r}")
    lower_op, lower, upper_op, upper = parts.groups()
    return f"{'[' if lower_op == '>=' else '('}{lower or ''}, {upper}{']' if upper_op == '<=' else ')'}"


def inspect_advisory(window, ghsa, name):
    route = f"advisories/{ghsa}"
    bodies, receipt = window.endpoint("packages", f"global-advisory-{ghsa}", route, {})
    reference = receipt["pages"][0]["body"]
    require(len(bodies) == 1 and isinstance(bodies[0], dict), reference, "原公告须为单页对象")
    body = bodies[0]
    require((body.get("ghsa_id"), body.get("url"), body.get("html_url")) ==
            (ghsa, API + route, PUBLIC_URL + ghsa), reference, "原公告 GHSA 或 URL 归属不符")
    require("withdrawn_at" in body and body["withdrawn_at"] is None, reference, "公告已撤回或缺少撤回状态")
    ranges = [(item["vulnerable_version_range"], github_to_nuget(item["vulnerable_version_range"], reference))
              for item in body["vulnerabilities"] if item["package"]["ecosystem"] == "nuget"
              and item["package"]["name"].lower() == name.lower()]
    require(ranges, reference, f"原公告缺少 NuGet 包 {name}")
    return receipt, ranges


def source_rows(window, snapshot, graph, edges, mapping, mapping_error, *, versioning_error=None):
    rows = []
    requests = defaultdict(set)
    for edge in edges:
        requests[edge["resolved"]].add(edge["requirement"])
    for ghsa, (role, expected) in ADVISORIES.items():
        actual_id, actual_version = PATHS[role][-1].split("/")
        row = {"ghsa": ghsa, "identity": role, "actualId": actual_id, "actualVersion": actual_version,
               "url": PUBLIC_URL + ghsa, "path": [CORE["project"], *PATHS[role]], "range": expected}
        rows.append(row)
        if role == "upstream":
            if mapping_error:
                row.update(mapping_error)
                continue
            row.update(packageId=mapping["upstreamId"], version=mapping["upstreamVersion"], upstream=mapping)
        else:
            row.update(packageId=actual_id, version=actual_version)
        try:
            receipt, ranges = inspect_advisory(window, ghsa, row["packageId"])
            row["github"] = receipt
            row["githubRanges"] = ranges
            nuget = snapshot.advisories.get((row["packageId"].lower(), row["url"]), set())
            require(any(interval == expected for interval, _ in nuget), CURRENT,
                    f"NuGet 完整快照缺少 {row['packageId']} 的期望区间 {expected}")
            row["nugetRanges"] = sorted(nuget)
            requests[row["version"]].update(interval for _, interval in ranges)
            requests[row["version"]].update(interval for interval, _ in nuget)
        except (ValueError, KeyError, TypeError) as error:
            row.update(failed(error, ghsa, WINDOW_CUSTODIAN))

    if versioning_error:
        for row in rows:
            if row.get("status") != "unverified":
                row.update(versioning_error, reference=row["github"]["pages"][0]["body"])
        return rows

    bad_ranges, bad_versions, matches = nuget_matches(set().union(*requests.values()), requests)
    for edge in edges:
        version, interval = edge["resolved"], edge["requirement"]
        require((version, interval) in matches, graph["source"],
                f"依赖边 {edge['from']} → {edge['to']} 的解析版本 {version} 不在要求 {interval} 内")
    for row in rows:
        if row.get("status") == "unverified":
            continue
        version, expected = row["version"], row["range"]
        github_ranges = row.pop("githubRanges")
        nuget_ranges = row.pop("nugetRanges")
        gh_ranges = [(raw, interval) for raw, interval in github_ranges if (version, interval) in matches]
        nu_ranges = [(interval, severity) for interval, severity in nuget_ranges if (version, interval) in matches]
        if (version in bad_versions or bad_ranges.intersection(interval for _, interval in github_ranges)
                or bad_ranges.intersection(interval for interval, _ in nuget_ranges)
                or len(gh_ranges) != 1 or len(nu_ranges) != 1
                or gh_ranges[0][1] != expected or nu_ranges[0][0] != expected):
            reference = row["github"]["pages"][0]["body"]
            row.update(failed(ReplayError("semantic", reference,
                              f"GitHub 与 NuGet 适用区间不符，预期 {expected}，实算 GitHub {gh_ranges}、NuGet {nu_ranges}"),
                              reference, WINDOW_CUSTODIAN))
        else:
            row.update(status="verified", githubRange=gh_ranges[0][0], severity=nu_ranges[0][1], withdrawnAt=None)
    return rows


def historical_check(window, rows, field9):
    eligible = [row for row in rows if row["status"] == "verified"]
    if not eligible:
        return {"status": "unverified", "historicalMatches": [], "recomputedField9Matches": None,
                "diagnostic": "四条公告均待核实，尚无可用于逐项对账的核验结果。请按各公告诊断补件"}
    analysis = window.indexed_json(window.index["replayEvidence"][ANALYSIS], ANALYSIS)
    archived = select_core(analysis["coverage"], ANALYSIS)
    ref = "nuget-field9.json"
    recomputed = select_core(read_json(field9)[0]["graphs"], ref) if field9 else None
    checked = []
    for row in eligible:
        ghsa = row["ghsa"]
        nuget = {key: row[key] for key in ("identity", "packageId", "version", "actualId", "actualVersion",
                                           "path", "url", "range", "severity")}
        github = {"ghsa": ghsa, "matchedAs": row["identity"], "id": row["packageId"].lower(),
                  "version": row["version"], "actualId": row["actualId"], "actualVersion": row["actualVersion"],
                  "path": row["path"], "html_url": row["url"], "nugetRange": row["range"],
                  "interval": row["githubRange"], "withdrawn_at": row["withdrawnAt"]}
        if "upstream" in row:
            nuget["upstream"] = github["upstream"] = row["upstream"]
        require(nuget in archived["matches"] and any(
            all(item.get(key) == value for key, value in github.items()) for item in archived["githubMatches"]),
            ANALYSIS, f"{ghsa} 的历史 GitHub／NuGet 匹配不符")
        if recomputed is not None:
            require(nuget in recomputed["matches"], ref, f"{ghsa} 的本次现场匹配不符")
        checked.append(ghsa)
    if len(checked) == len(ADVISORIES):
        require(len(archived["matches"]) == len(archived["githubMatches"]) == len(checked),
                ANALYSIS, "指定 Core 子图的历史命中数不符")
        if recomputed is not None:
            require(len(recomputed["matches"]) == len(checked), ref, "指定 Core 子图的本次现场命中数不符")
    return {"status": "verified", "source": window.index["replayEvidence"][ANALYSIS],
            "historicalMatches": checked, "recomputedField9Matches": checked if recomputed is not None else None}


def replay_core(args, window, site_index, field9, snapshot, snapshot_error):
    report = {"graph": None, "mapping": None, "advisories": [], "history": None}
    where, custodian = SITE_INDEX.name, SITE_CUSTODIAN
    try:
        registered = select_core(site_index["sourceNet9"]["graphs"], SITE_INDEX.name)
        where = registered["originalPath"]
        report["graph"], edges = inspect_graph(args.site_materials, registered)
        try:
            mapping = inspect_mapping(args.samples_materials, site_index, registered)
            report["mapping"] = {"status": "verified", **mapping}
            mapping_error = None
        except (ValueError, KeyError, TypeError) as error:
            mapping = None
            mapping_error = failed(error, "graphs/evidence/upstream-mappings.json", SAMPLES_CUSTODIAN)
            report["mapping"] = mapping_error
        where, custodian = CURRENT, WINDOW_CUSTODIAN
        if snapshot_error:
            return {**report, **snapshot_error}
        report["snapshot"] = snapshot.identity
        versioning_error = None
        if shutil.which("dotnet") is None:
            versioning_error = tool_failure(
                "dotnet", "versioning", report["graph"]["source"],
                "本次复核的 PATH 中找不到 dotnet，Core 依赖要求与 GitHub／NuGet 公告的版本区间待核实。"
                "请将 dotnet 加入 PATH，并用 dotnet --list-sdks 核对 .NET SDK 10.0.404")
        report["advisories"] = source_rows(window, snapshot, report["graph"], edges, mapping, mapping_error,
                                           versioning_error=versioning_error)
        if versioning_error:
            report["graph"]["status"] = "unverified"
            report["history"] = {"status": "unverified", "historicalMatches": [], "recomputedField9Matches": None,
                                 "diagnostic": "缺少 dotnet，公告版本区间待核实。请核实后再与历史分析和本次 Field9 对账"}
            return {**report, **versioning_error}
        report["graph"]["status"] = "verified"
        report["verifiedMatches"] = {
            role: sum(row["status"] == "verified" and row["identity"] == role for row in report["advisories"])
            for role in PATHS
        }
        where, custodian = ANALYSIS, WINDOW_CUSTODIAN
        report["history"] = historical_check(window, report["advisories"], field9)
        report["status"] = "verified" if all(row["status"] == "verified" for row in report["advisories"]) else "unverified"
        return report
    except (ValueError, KeyError, TypeError, OSError) as error:
        if report["graph"] is not None and getattr(error, "reference", None) == report["graph"]["source"]:
            custodian = SITE_CUSTODIAN
            report["graph"]["status"] = "unverified"
        return {**report, **failed(error, where, custodian)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--window-materials", required=True, type=Path, help="12 月 7 日窗口原件目录")
    parser.add_argument("--samples-materials", required=True, type=Path, help="现场 Samples 公告审查 implementation-B 目录")
    parser.add_argument("--history-materials", required=True, type=Path, help="历史消费图 A 批目录")
    parser.add_argument("--site-materials", required=True, type=Path, help="包含 p1 的现场构建原件目录")
    parser.add_argument("--output", required=True, type=Path, help="独立空输出目录")
    args = parser.parse_args()
    if not args.output.is_dir() or any(args.output.iterdir()):
        parser.error("--output 须为已建立的独立空目录")
    window_index, window_digest = read_json(INDEX)
    site_index, site_digest = read_json(SITE_INDEX)
    snapshot, snapshot_error = inspect_snapshot(args.window_materials, CURRENT,
                                                window_index["replayEvidence"][CURRENT], WINDOW_CUSTODIAN)
    outputs = replay_outputs(args, window_index, site_index, snapshot_error)
    field9 = args.output / "nuget-field9.json" if outputs[2]["status"] == "verified" else None
    try:
        window, _ = load_window(args.window_materials, INDEX, WINDOW_SUMS)
    except ReplayError as error:
        core = failed(error, "SHA256SUMS", WINDOW_CUSTODIAN)
    else:
        core = replay_core(args, window, site_index, field9, snapshot, snapshot_error)
    complete = core["status"] == "verified" and all(row["status"] == "verified" for row in outputs)
    print(json.dumps({"complete": complete, "windowIndexSha256": window_digest, "siteIndexSha256": site_digest,
                      "outputs": outputs, "core": core}, ensure_ascii=False, indent=2))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
