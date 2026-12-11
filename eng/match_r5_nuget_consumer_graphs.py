#!/usr/bin/env python3
"""离线匹配一轮完整 NuGet 公告与指定的消费图。"""

import argparse
from collections import defaultdict, deque
from contextlib import contextmanager
import json
import os
from pathlib import Path, PureWindowsPath
import posixpath
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

# -I 不将脚本目录加入导入路径。
ENG = Path(__file__).resolve().parent
sys.path.insert(0, str(ENG))
from compare_r5_nuget_snapshots import field_text, read_json, read_snapshot, require

VERSIONING = ENG / "r5-nuget-versioning"
MAPPING_FIELDS = ("id", "version", "upstreamId", "upstreamVersion", "commit")
GRAPH_FIELDS = ("entry", "stage", "kind", "project", "tfm", "rid", "target", "path", "bytes", "sha256")


def object_value(value, name):
    require(isinstance(value, dict), f"{name} 须为 JSON 对象")
    return value


def array_value(value, name):
    require(isinstance(value, list), f"{name} 须为 JSON 数组")
    return value


def local_identity(entry):
    path = field_text(entry, "path")
    require(not PureWindowsPath(path).anchor and "\\" not in path and "\0" not in path,
            f"材料路径须为相对路径，实际 {path!r}")
    digest = field_text(entry, "sha256")
    require(re.fullmatch(r"[a-fA-F0-9]{64}", digest), "sha256 须为 64 位十六进制摘要")
    return path, digest.lower()


def graph_fields(row):
    for key in ("entry", "kind", "project", "tfm", "target"):
        field_text(row, key)
    for key in ("stage", "rid"):
        require(key in row, f"缺少 {key}，无值时须为 null")
        if row[key] is not None:
            field_text(row, key)
    require(row["kind"] in ("final", "subgraph"), f"kind 无效 {row['kind']!r}")
    require(type(row.get("bytes")) is int and row["bytes"] > 0, "bytes 须为正整数")
    target_tfm, _, target_rid = row["target"].partition("/")
    require(target_tfm == row["tfm"] and (target_rid or None) == row["rid"] and
            row["target"] == (row["tfm"] if row["rid"] is None else f"{row['tfm']}/{row['rid']}") and
            "/" not in target_rid,
            f"目标 {row['target']!r} 与 TFM {row['tfm']!r}、RID {row['rid']!r} 不符")
    local_identity(row)


def normalized_project_path(path, project_directory=""):
    path = path.replace("\\", "/")
    if not PureWindowsPath(path).anchor:
        path = posixpath.join(project_directory, path)
    return posixpath.normpath(path)


def package_paths(data, row):
    nodes, paths, _ = graph_paths(data, row)
    packages = []
    for key, trail in sorted(paths.items(), key=lambda item: item[0].lower()):
        if nodes[key]["type"] == "package":
            package, version = key.split("/")
            packages.append({"id": package, "version": version, "path": trail})
    return packages


def graph_paths(data, row, problems=None):
    """读取所选目标。调用方传入 problems 时可保留失配分支之外的路径。"""
    object_value(data, "assets")
    require(type(data.get("version")) is int and data["version"] in (3, 4),
            f"不支持的 assets 格式版本 {data.get('version')!r}")
    targets = object_value(data.get("targets"), "targets")
    tfm, target = row["tfm"], row["target"]
    require(target in targets, f"缺少指定目标 {target!r}，已有 {list(targets)!r}")
    nodes = object_value(targets[target], f"targets[{target!r}]")
    libraries = object_value(data.get("libraries"), "libraries")

    project = object_value(data.get("project"), "project")
    restore = object_value(project.get("restore"), "project.restore")
    project_name = field_text(restore, "projectName")
    require(project_name == row["project"],
            f"根项目与清单不符，声明 {row['project']!r}，实际 {project_name!r}")
    project_path = field_text(restore, "projectPath")
    require(restore.get("projectStyle") == "PackageReference", "根项目须使用 PackageReference")
    project_path = normalized_project_path(project_path)
    directory = posixpath.dirname(project_path)
    unique_name = field_text(restore, "projectUniqueName")
    require(normalized_project_path(unique_name) == project_path,
            f"根项目 projectPath {project_path!r} 与 projectUniqueName {unique_name!r} 不符")

    if problems is None:
        for log in array_value(data.get("logs", []), "logs"):
            object_value(log, "还原日志")
            require(log.get("level") != "Error", f"存在还原错误 {log.get('code')!r}：{log.get('message')}")

    def selected_framework(container, name):
        frameworks = object_value(container.get("frameworks"), f"{name}.frameworks")
        require(tfm in frameworks, f"{name}.frameworks 缺少所选 TFM {tfm!r}")
        return object_value(frameworks[tfm], f"{name}.frameworks[{tfm!r}]")

    framework = selected_framework(project, "project")
    restore_framework = selected_framework(restore, "project.restore")
    direct = object_value(framework.get("dependencies", {}), "根项目包引用")
    references = object_value(restore_framework.get("projectReferences", {}), "根项目的项目引用")

    @contextmanager
    def trace_branch():
        try:
            yield
        except ValueError as error:
            if problems is None:
                raise
            problems.append(str(error))

    by_id, by_project_path = {}, {}
    library_keys = defaultdict(list)
    target_keys = defaultdict(list)
    if problems is not None:
        for key in libraries:
            library_keys[key.lower()].append(key)
        for key in nodes:
            target_keys[key.partition("/")[0].lower()].append(key)
    for key, node in nodes.items():
        with trace_branch():
            package, separator, version = key.partition("/")
            identity = package.lower()
            require(separator and package.strip() and version.strip() and "/" not in version,
                    f"目标节点身份无效 {key!r}")
            kind = field_text(object_value(node, f"目标节点 {key!r}"), "type")
            require(kind in ("package", "project"), f"目标节点 {key!r} 类型无效 {kind!r}")
            if problems is None:
                library = libraries.get(key)
            else:
                require(len(target_keys[identity]) == 1, f"目标中同一名称有多个解析身份 {package!r}")
                keys = library_keys[key.lower()]
                require(len(keys) <= 1, f"libraries 中有重复的解析身份 {key!r}")
                library = libraries[keys[0]] if keys else None
            library = object_value(library, f"libraries[{key!r}]")
            require(library.get("type") == kind, f"目标和 libraries 中的 {key!r} 类型不符")
            require(identity not in by_id, f"目标中同一名称有多个解析身份 {package!r}")
            if kind == "project":
                msbuild_path = normalized_project_path(field_text(library, "msbuildProject"), directory)
                require(msbuild_path not in by_project_path, f"目标中有重复的项目路径 {msbuild_path!r}")
                by_project_path[msbuild_path] = key
            by_id[identity] = key

    def dependency_key(name, parent):
        key = by_id.get(name.lower())
        require(key is not None, f"{parent} 的依赖 {name!r} 在所选目标 {target!r} 中不存在")
        return key

    roots, edges = [], []
    for name, reference in direct.items():
        with trace_branch():
            requested = field_text(object_value(reference, f"根项目包引用 {name!r}"), "version")
            if name.lower() not in by_id:
                edges.append({"from": None, "to": None, "id": name, "requested": requested,
                              "kind": "PackageReference"})
            key = dependency_key(name, "根项目")
            require(nodes[key]["type"] == "package", f"根项目包引用 {name!r} 指向了项目节点 {key!r}")
            roots.append(key)
            edges.append({"from": None, "to": key, "id": name, "requested": requested,
                          "kind": "PackageReference"})
    for path, reference in references.items():
        with trace_branch():
            referenced_path = field_text(object_value(reference, f"根项目的项目引用 {path!r}"), "projectPath")
            normalized = normalized_project_path(path, directory)
            require(normalized == normalized_project_path(referenced_path, directory),
                    f"项目引用中的路径不符 {path!r} 与 {referenced_path!r}")
            key = by_project_path.get(normalized)
            require(key is not None, f"根项目引用的项目 {path!r} 在所选目标 {target!r} 中不存在")
            roots.append(key)
            edges.append({"from": None, "to": key, "id": key.split("/")[0], "requested": None,
                          "kind": "ProjectReference"})

    queue = deque((key, [project_name, key]) for key in roots)
    visited = {}
    while queue:
        key, trail = queue.popleft()
        if key in visited:
            continue
        visited[key] = trail
        with trace_branch():
            dependencies = object_value(nodes[key].get("dependencies", {}), f"{key!r} 的依赖")
            for name in dependencies:
                with trace_branch():
                    requested = field_text(dependencies, name)
                    edges.append({"from": key, "to": by_id.get(name.lower()), "id": name, "requested": requested,
                                  "kind": "dependency"})
                    child = dependency_key(name, key)
                    queue.append((child, [*trail, child]))

    unreachable = sorted(nodes.keys() - visited.keys())
    with trace_branch():
        require(not unreachable, f"所选目标 {target!r} 中有根项目不可达的节点 {unreachable!r}")
    return nodes, visited, edges


def mapping_identity(row):
    values = {key: field_text(row, key) for key in MAPPING_FIELDS}
    require(re.fullmatch(r"[0-9a-fA-F]{40}", values["commit"]), "commit 须为完整的 40 位 Git SHA")
    return values


def mapping_key(row):
    return field_text(row, "id").lower(), field_text(row, "version").lower()


def load_mapping(rows, root, sources):
    require(rows, "缺少所需的上游映射")
    require(len(rows) == 1, "上游映射重复")
    row = rows[0]
    identity = mapping_identity(row)
    source = object_value(row.get("source"), "source")
    path, digest = local_identity(source)
    key = path, digest
    try:
        if key not in sources:
            data, _ = read_json(root / path, digest)
            sources[key] = array_value(object_value(data, "映射出处").get("mappings"), "映射出处的 mappings")
        matched = [record for record in sources[key]
                   if mapping_key(object_value(record, "映射出处条目")) == mapping_key(row)]
        require(len(matched) == 1 and mapping_identity(matched[0]) == identity,
                "出处须有唯一一项且五个映射字段一致")
    except ValueError as error:
        raise ValueError(f"映射出处 {path!r}（{error}）") from error
    return {**identity, "source": {"path": path, "sha256": digest}}


def dotnet_command(args, work, env, request=None):
    try:
        result = subprocess.run(args, cwd=work, env=env, input=request, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"执行 {' '.join(args)} 失败（{error}）") from error
    require(result.returncode == 0,
            f"执行 {' '.join(args)} 退出 {result.returncode}：\n{result.stdout}{result.stderr}".strip())
    return result.stdout


def nuget_matches(ranges, requests, *, dotnet=None, sdk_config=None):
    dotnet = dotnet or shutil.which("dotnet")
    require(dotnet is not None, "PATH 中找不到 dotnet，需要 .NET SDK 10.0.404")
    dotnet = str(dotnet)
    with TemporaryDirectory(prefix="r5-nuget-versioning-") as temp:
        work = Path(temp)
        for name in ("global.json", "NuGet.Config", "Versioning.csproj", "Program.cs"):
            shutil.copyfile(VERSIONING / name, work / name)
        if sdk_config is not None:
            (work / "global.json").write_text(json.dumps(sdk_config) + "\n", encoding="utf-8")
        env = dict(os.environ, DOTNET_CLI_HOME=str(work / ".dotnet-home"),
                   NUGET_PACKAGES=str(work / ".packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1",
                   DOTNET_NOLOGO="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true")
        dotnet_command([dotnet, "build", "Versioning.csproj", "--configfile", "NuGet.Config",
                        "--disable-build-servers", "-o", "out", "-p:ImportDirectoryBuildProps=false",
                        "-p:ImportDirectoryBuildTargets=false"], work, env)
        request = json.dumps({"ranges": sorted(ranges),
                              "versions": {version: sorted(checks) for version, checks in requests.items()}})
        result = json.loads(dotnet_command([dotnet, "out/Versioning.dll"], work, env, request))
    return (set(result["invalidRanges"]), set(result["invalidVersions"]),
            {(item["version"], item["range"]) for item in result["matched"]})


def graph_label(graph, position):
    return ("图清单第 " + str(position) + " 项 "
            + " ".join(f"{key}={graph[key]!r}" for key in GRAPH_FIELDS[:8] if key in graph))


def load_graphs(path, report):
    manifest, digest = read_json(path)
    report["graphManifest"] = {"path": path.name, "sha256": digest}
    object_value(manifest, "图清单")
    rows = array_value(manifest.get("graphs"), "graphs")
    require(rows, "graphs 须登记至少一个图引用")

    mappings = defaultdict(list)
    try:
        for mapping in array_value(manifest.get("mappings"), "mappings"):
            mappings[mapping_key(object_value(mapping, "上游映射条目"))].append(mapping)
    except ValueError as error:
        report["errors"].append(f"图清单 {path} 的上游映射（{error}）")

    positions, sources, resolved_mappings = set(), {}, {}
    for index, row in enumerate(rows, start=1):
        graph = dict(row) if isinstance(row, dict) else {}
        graph.update({"complete": False, "graphVerified": False, "actualMatchCount": None,
                      "upstreamMatchCount": None, "packages": [], "matches": [], "errors": []})
        report["graphs"].append(graph)
        label = graph_label(graph, index)
        try:
            object_value(row, "图引用")
            graph_fields(row)
            position = tuple(row[key] for key in GRAPH_FIELDS[:7])
            require(position not in positions, "图引用重复")
            positions.add(position)
            artifact, digest = local_identity(row)
            data, _ = read_json(path.parent / artifact, digest, row["bytes"])
            packages = package_paths(data, row)
            if "packageCount" in row:
                declared_count = row["packageCount"]
                resolved_count = len(packages)
                counts = f"登记 {declared_count!r}，实算 {resolved_count}"
                require(type(declared_count) is int and declared_count >= 0, f"packageCount 须为非负整数，{counts}")
                require(declared_count == resolved_count, f"packageCount 不符，{counts}")
            graph["packages"] = packages
            graph["graphVerified"] = True
        except ValueError as error:
            graph["errors"].append(f"{label}（{error}）")
            continue

        for package in graph["packages"]:
            key = mapping_key(package)
            package["upstreamStatus"] = "not-required"
            if key not in mappings and not key[0].startswith("du."):
                continue
            if key not in resolved_mappings:
                try:
                    resolved_mappings[key] = load_mapping(mappings[key], path.parent, sources)
                except ValueError as error:
                    resolved_mappings[key] = str(error)
            mapping = resolved_mappings[key]
            if isinstance(mapping, str):
                package["upstreamStatus"] = "unknown"
                graph["errors"].append(f"{label}，包 {package['id']} {package['version']}（{mapping}）")
            else:
                package["upstreamStatus"] = "verified"
                package["upstream"] = mapping


def resolve_advisories(snapshot, report):
    by_package = defaultdict(list)
    for (package, url), records in sorted(snapshot.advisories.items()):
        by_package[package].extend((url, interval, severity) for interval, severity in sorted(records))

    requests = defaultdict(set)
    for graph in report["graphs"]:
        for package in graph["packages"]:
            requests[package["version"]].update(interval for _, interval, _ in by_package[package["id"].lower()])
            if "upstream" in package:
                upstream = package["upstream"]
                requests[upstream["upstreamVersion"]].update(
                    interval for _, interval, _ in by_package[upstream["upstreamId"].lower()])

    ranges = {interval for records in by_package.values() for _, interval, _ in records}
    bad_ranges, bad_versions, matched = nuget_matches(ranges, requests)
    report["snapshotComplete"] = not bad_ranges
    for package, records in by_package.items():
        for url, interval, severity in records:
            if interval in bad_ranges:
                report["errors"].append(f"快照 {snapshot.identity['round']!r}，包 {package}，"
                                        f"公告 {url}（无效 NuGet 版本区间 {interval!r}，严重度 {severity}）")

    def match(graph, package, identity, version, role, label):
        if version in bad_versions:
            graph["errors"].append(f"{label}，{role} 包 {identity}（无效 NuGet 版本 {version!r}）")
            return False
        verified = True
        for url, interval, severity in by_package[identity.lower()]:
            if interval in bad_ranges:
                verified = False
            elif (version, interval) in matched:
                hit = {"identity": role, "packageId": identity, "version": version,
                       "actualId": package["id"], "actualVersion": package["version"], "path": package["path"],
                       "url": url, "range": interval, "severity": severity}
                if role == "upstream":
                    hit["upstream"] = package["upstream"]
                graph["matches"].append(hit)
        return verified

    for index, graph in enumerate(report["graphs"], start=1):
        if not graph["graphVerified"]:
            continue
        label = graph_label(graph, index)
        actual_ok = upstream_ok = True
        for package in graph["packages"]:
            actual_ok = match(graph, package, package["id"], package["version"], "actual", label) and actual_ok
            if "upstream" in package:
                upstream = package["upstream"]
                upstream_ok = (match(graph, package, upstream["upstreamId"], upstream["upstreamVersion"],
                                     "upstream", label) and upstream_ok)
            elif package["upstreamStatus"] == "unknown":
                upstream_ok = False
        if actual_ok:
            graph["actualMatchCount"] = sum(hit["identity"] == "actual" for hit in graph["matches"])
        if upstream_ok:
            graph["upstreamMatchCount"] = sum(hit["identity"] == "upstream" for hit in graph["matches"])
        graph["complete"] = actual_ok and upstream_ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path, help="单轮完整快照清单")
    parser.add_argument("--graphs", required=True, type=Path, help="消费图及上游映射清单")
    args = parser.parse_args()
    report = {"complete": False, "snapshotComplete": False, "snapshot": None,
              "graphManifest": None, "graphs": [], "errors": []}
    snapshot = None
    try:
        snapshot = read_snapshot(args.snapshot, "快照")
        report["snapshot"] = snapshot.identity
    except ValueError as error:
        report["errors"].append(str(error))
    try:
        load_graphs(args.graphs, report)
    except ValueError as error:
        report["errors"].append(f"图清单 {args.graphs}（{error}）")
    if snapshot is not None:
        try:
            resolve_advisories(snapshot, report)
        except (ValueError, OSError) as error:
            report["errors"].append(f"快照 {snapshot.identity['round']!r} 的 NuGet 区间判断失败（{error}）")
    report["complete"] = report["snapshotComplete"] and not report["errors"] and all(
        graph["complete"] for graph in report["graphs"])
    print(json.dumps(report, ensure_ascii=True, indent=2))
    for error in report["errors"] + [error for graph in report["graphs"] for error in graph["errors"]]:
        print(error, file=sys.stderr)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
