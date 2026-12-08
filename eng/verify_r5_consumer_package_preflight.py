#!/usr/bin/env python3
"""离线核对调用方所选目标中的 R5 维护包与发布资产，并采集留存材料。"""

import argparse
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import re
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory

# -I 不将脚本目录加入导入路径。
ENG = Path(__file__).resolve().parent
sys.path.insert(0, str(ENG))
from compare_r5_nuget_snapshots import require, unique_object
from match_r5_nuget_consumer_graphs import graph_paths, object_value

EVIDENCE = ENG.parent / "docs/maintenance/r5-webhook-public-evidence"
TAG = "v10.5.4"
COMMIT = "777277030de32d2de02d9d71642cc1b8c957fc31"
SOURCE = "https://api.nuget.org/v3/index.json"
BATCH_SHA = "6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6"
MANIFEST_SHA = "e9204ecbb0331376389e84035c1db1a8ea8dee5dcc77d072e23d7db7b5ed04e7"
DOWNLOADS_SHA = "ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911"
EVIDENCE_SHA = "c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68"
VERSIONS = {
    "Du.Abp": "10.5.4",
    "Du.Abp.AspNetCore": "10.5.4",
    "Du.Abp.AspNetCore.SignalR": "10.5.4",
    "Du.Abp.AutoMapper": "10.5.4",
    "Du.Abp.Castle.Log4Net": "10.5.4",
    "Du.Abp.EntityFramework.Common": "10.5.1",
    "Du.Abp.EntityFrameworkCore": "10.5.1",
    "Du.Abp.Web.Common": "10.5.1",
    "Du.Abp.Zero.Common": "10.5.4",
    "Du.Abp.ZeroCore": "10.5.4",
    "Du.Abp.ZeroCore.EntityFrameworkCore": "10.5.4",
    "Du.AutoMapper": "14.0.1",
    "Du.AutoMapper.Collection": "11.0.1",
}
MAINTAINED = {name.lower(): name for name in VERSIONS}
LEGACY = {name.lower().removeprefix("du."): name for name in VERSIONS}
HISTORICAL_ADAPTER = {"Du.Abp": "[10.5.1]", "Du.AutoMapper": "[14.0.1]",
                      "Du.AutoMapper.Collection": "[11.0.1]"}
CONFLICT_CODES = {"NU1605", "NU1608", "NU1107"}
DIGEST = re.compile(r"[0-9a-fA-F]{64}")
TARGET = re.compile(r"(net9\.0|net10\.0)(?:/([A-Za-z0-9][A-Za-z0-9_.-]*))?")
VERSION = re.compile(r"([0-9]{1,10})(?:\.([0-9]{1,10}))?(?:\.([0-9]{1,10}))?(?:\.([0-9]{1,10}))?"
                     r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
                     r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?")


def read_material(path, expected_sha):
    result = {"path": str(path), "expectedSha256": expected_sha, "sha256": None, "errors": []}
    try:
        content = path.read_bytes()
        result["sha256"] = sha256(content).hexdigest()
        require(expected_sha is None or result["sha256"] == expected_sha,
                f"SHA-256 不符，预期 {expected_sha}，实际 {result['sha256']}")
        return object_value(json.loads(content, object_pairs_hook=unique_object), "文件根"), result
    except (OSError, ValueError, RecursionError) as error:
        result["errors"].append(str(error))
        return None, result


def validate_table(data, fields, report):
    for name, value in fields.items():
        if data.get(name) != value:
            report["errors"].append(f"{name} 不符，预期 {value!r}，实际 {data.get(name)!r}")
    try:
        rows = object_value(data.get("packages"), "packages")
    except ValueError as error:
        report["errors"].append(str(error))
        return {}
    identities = {name.lower(): name for name in rows}
    if len(identities) != len(rows) or identities.keys() != MAINTAINED.keys():
        report["errors"].append(f"维护包 ID 与固定发行不符，实际 {list(rows)!r}")
        return {}
    qualified = {}
    for identity, canonical in MAINTAINED.items():
        name = identities[identity]
        try:
            row = object_value(rows[name], name)
            require(row.get("version") == VERSIONS[canonical],
                    f"version 预期 {VERSIONS[canonical]!r}，实际 {row.get('version')!r}")
            digest = row.get("downloadSha256")
            require(isinstance(digest, str) and DIGEST.fullmatch(digest), "downloadSha256 格式无效")
            qualified[identity] = row
        except ValueError as error:
            report["errors"].append(f"packages[{name!r}] {error}")
    return qualified if all(data.get(name) == value for name, value in fields.items()) else {}


def release_tables(downloads_path, evidence_path):
    output = {"tag": TAG, "commit": COMMIT, "nugetSource": SOURCE, "batchSha256": BATCH_SHA,
              "releaseManifestSha256": MANIFEST_SHA, "baselinePackageCount": len(VERSIONS), "errors": []}
    downloads, output["verifiedDownloads"] = read_material(downloads_path, DOWNLOADS_SHA)
    evidence, output["packageEvidence"] = read_material(evidence_path, EVIDENCE_SHA)
    download_rows, evidence_rows = {}, {}
    common = {"nugetSource": SOURCE, "batchSha256": BATCH_SHA}
    if downloads is not None:
        download_rows = validate_table(downloads, {**common, "schemaVersion": 2, "manifestSha256": MANIFEST_SHA},
                                       output["verifiedDownloads"])
    if evidence is not None:
        evidence_rows = validate_table(evidence, {**common, "schemaVersion": 1, "tag": TAG, "tagCommit": COMMIT,
                                                 "releaseManifestSha256": MANIFEST_SHA,
                                                 "verifiedDownloadsSha256": DOWNLOADS_SHA}, output["packageEvidence"])
    output["packages"] = []
    for identity, canonical in MAINTAINED.items():
        download, proof = download_rows.get(identity, {}), evidence_rows.get(identity, {})
        from_downloads, from_evidence = download.get("downloadSha256"), proof.get("downloadSha256")
        if from_downloads and from_evidence and from_downloads.lower() != from_evidence.lower():
            output["errors"].append(f"{canonical} {VERSIONS[canonical]} 两表的签后下载摘要不符")
        output["packages"].append({"id": canonical, "version": VERSIONS[canonical],
                                   "verifiedDownloadsSha256": from_downloads, "packageEvidenceSha256": from_evidence})
    output["complete"] = not (output["errors"] or output["verifiedDownloads"]["errors"]
                              or output["packageEvidence"]["errors"])
    return output, evidence_rows


def requested_constraint(text):
    """读取 NuGet 的单版本或非浮动区间，保留开闭边界。"""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if len(text) < 2 or text[0] not in "[(" or text[-1] not in "])":
        lower = version_parts(text)
        return (lower, None, True, False) if lower is not None else None
    lower_text, separator, upper_text = map(str.strip, text[1:-1].partition(","))
    lower = version_parts(lower_text)
    if not separator:
        return (lower, lower, True, True) if lower is not None and text[0] == "[" and text[-1] == "]" else None
    upper = version_parts(upper_text)
    if (lower_text and lower is None) or (upper_text and upper is None):
        return None
    if lower is not None and upper is not None and lower > upper:
        return None
    return lower, upper, lower is not None and text[0] == "[", upper is not None and text[-1] == "]"


def version_parts(value):
    match = VERSION.fullmatch(value)
    if match is None:
        return None
    numeric = tuple(int(part or "0") for part in match.groups()[:4])
    prerelease = match[5]
    labels = []
    for label in prerelease.split(".") if prerelease is not None else ():
        if label.isdigit():
            digits = label.lstrip("0") or "0"
            labels.append((0, len(digits), digits))
        else:
            labels.append((1, 0, label.lower()))
    return (*numeric, prerelease is None, tuple(labels))


def satisfies(constraint, version):
    parts = version_parts(version) if version is not None else None
    if constraint is None or parts is None:
        return None
    lower, upper, include_lower, include_upper = constraint
    above_lower = lower is None or parts > lower or (include_lower and parts == lower)
    below_upper = upper is None or parts < upper or (include_upper and parts == upper)
    return above_lower and below_upper


def constraint_kind(constraint):
    if constraint is None:
        return None
    lower, upper, include_lower, include_upper = constraint
    if lower is not None and lower == upper and include_lower and include_upper:
        return "exact"
    if upper is None and lower is not None:
        return "minimum"
    if lower is None and upper is not None:
        return "maximum"
    return "interval"


def signed_dependencies(row, tfm):
    groups = object_value(row.get("internalDependencies"), "internalDependencies")
    compatible = [group for group in ("net8.0", "net9.0", "net10.0") if group in groups]
    if tfm == "net9.0" and "net10.0" in compatible:
        compatible.remove("net10.0")
    require(set(groups) <= {"net8.0", "net9.0", "net10.0"} and compatible,
            f"无法确定 {tfm} 的签后依赖组，已有 {list(groups)!r}")
    group = compatible[-1]
    declarations = object_value(groups[group], f"internalDependencies[{group!r}]")
    return group, {name: object_value(edge, name).get("declared") for name, edge in declarations.items()}


def input_edges(edges, paths, project):
    for edge in edges:
        parent = edge["from"]
        yield {**edge, "path": [*(paths[parent] if parent else [project]), edge["to"] or edge["id"]]}


def compare_dependencies(package, actual, packages, evidence, tfm):
    name, version = package["id"], package["version"]
    identity = name.lower()
    expected_version = package["expectedVersion"]
    group, expected = None, None
    if identity == "du.abp.automapper" and version == "10.5.2":
        group, expected = "net9.0", HISTORICAL_ADAPTER
    elif version_parts(version) == version_parts(expected_version) and identity in evidence:
        try:
            group, expected = signed_dependencies(evidence[identity], tfm)
        except ValueError as error:
            package["errors"].append(str(error))
    package["dependencyGroup"] = group
    package["dependencyBasis"] = ("historical-adapter-10.5.2" if expected is HISTORICAL_ADAPTER
                                  else ("signed-package-evidence" if expected is not None else None))
    expected_by_id = {edge.lower(): edge for edge in expected or {}}
    actual_ids = {edge["id"].lower() for edge in actual}
    if len(actual_ids) != len(actual):
        package["errors"].append("同一维护依赖有多个大小写声明")
    for missing in sorted(expected_by_id.keys() - actual_ids):
        name = expected_by_id[missing]
        actual.append({"id": name, "requested": None, "to": None, "kind": "dependency",
                       "from": package["path"][-1], "path": [*package["path"], name]})
    comparisons = []
    for edge in actual:
        child_id = edge["id"].lower()
        resolved = packages.get(edge["to"])
        expected_name = expected_by_id.get(child_id)
        declared = expected[expected_name] if expected_name else None
        errors = []
        if expected is not None and (not expected_name or edge["requested"] is None
                                     or requested_constraint(edge["requested"]) != requested_constraint(declared)):
            errors.append("维护依赖声明不符")
        constraint = requested_constraint(declared if expected_name else edge["requested"])
        resolved_version = resolved["version"] if resolved else None
        accepted = satisfies(constraint, resolved_version)
        if accepted is False:
            errors.append("解析版本不满足维护依赖约束")
        elif accepted is None and expected_name:
            errors.append("维护依赖路径或版本待核")
        comparisons.append({**edge, "expectedId": expected_name,
                            "expectedConstraint": declared, "constraintKind": constraint_kind(constraint),
                            "resolvedVersion": resolved_version,
                            "status": "mismatch" if errors else ("verified" if expected_name else "unverified"),
                            "errors": errors})
    return comparisons


def reference_edges(edges, packages):
    for edge in edges:
        identity = edge["id"].lower()
        if edge["from"] is not None and identity not in MAINTAINED and identity not in LEGACY:
            continue
        if identity not in MAINTAINED or edge["kind"] == "ProjectReference":
            yield edge
            continue
        target = packages.get(edge["to"])
        version = target["version"] if target else None
        constraint = requested_constraint(edge["requested"])
        accepted = satisfies(constraint, version)
        if accepted is None:
            status = "unverified"
            errors = ["维护包的引入约束待核" if constraint is None else "维护包的解析版本待核"]
        elif not accepted:
            status = "mismatch"
            errors = ["解析版本不满足维护包的引入约束"]
        else:
            status = "verified"
            errors = []
        yield {**edge, "resolvedVersion": version, "constraintKind": constraint_kind(constraint),
               "constraintSatisfied": accepted, "constraintStatus": status, "errors": errors}


DIAGNOSTIC_FRAMEWORK = re.compile(
    r"net(?:coreapp|standard)?[0-9]+(?:\.[0-9]+)?(?:-[a-z0-9][a-z0-9.-]*)?"
    r"|\.net(?:framework|standard),version=v[0-9]+(?:\.[0-9]+){1,3}(?:,profile=[a-z0-9.-]+)?"
)


def diagnostic_graph(name):
    if not isinstance(name, str):
        return None
    framework, separator, rid = name.partition("/")
    if not framework or (separator and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", rid)):
        return None
    framework = framework.lower()
    # 旧版 NuGet 在没有 targetAlias 时使用框架全名。
    moniker = re.fullmatch(r"\.netcoreapp,version=v([0-9]+\.[0-9]+)(?:\.0){0,2}", framework)
    if moniker:
        framework = "net" + moniker[1]
    return framework, rid


def diagnostic_frameworks(data, tfm):
    selected = {tfm}
    known = set()
    targets = data.get("targets")
    if isinstance(targets, dict):
        known.update(name.partition("/")[0].lower() for name in targets)
    project = data.get("project")
    if not isinstance(project, dict):
        return selected, known
    for container in (project, project.get("restore")):
        frameworks = container.get("frameworks") if isinstance(container, dict) else None
        if not isinstance(frameworks, dict):
            continue
        for name, framework in frameworks.items():
            alias = framework.get("targetAlias") if isinstance(framework, dict) else None
            if isinstance(alias, str) and alias:
                known.add(alias.lower())
                if name == tfm:
                    selected.add(alias.lower())
    return selected, known


def diagnostic_scope(target_graphs, selected_frameworks, known_frameworks, rid):
    if target_graphs is None or target_graphs == []:
        return "global"
    if not isinstance(target_graphs, list):
        return "unverified"
    graphs = [diagnostic_graph(name) for name in target_graphs]
    if any(graph and graph[0] in selected_frameworks and graph[1] == rid for graph in graphs):
        return "selected-target"
    if all(graph and (graph[0] in known_frameworks or DIAGNOSTIC_FRAMEWORK.fullmatch(graph[0]))
           for graph in graphs):
        return "other-target"
    return "unverified"


def restore_diagnostics(data, edges, packages, result):
    logs = data.get("logs", [])
    if not isinstance(logs, list):
        result["errors"].append("logs 须为 JSON 数组")
        return
    path_ids = {row["id"].lower() for row in packages.values()}
    known = MAINTAINED.keys() | LEGACY.keys()
    selected_frameworks, known_frameworks = diagnostic_frameworks(data, result["tfm"])
    for log in logs:
        if not isinstance(log, dict):
            result["errors"].append("logs 的还原诊断须为 JSON 对象")
            continue
        code, level = str(log.get("code", "")).upper(), str(log.get("level", "")).lower()
        library = str(log.get("libraryId", "")).partition("/")[0].lower()
        message = str(log.get("message", ""))
        subjects = {identity for identity in path_ids | known
                    if re.search(r"(?<![\w.-])" + re.escape(identity) + r"(?![\w.-])", message, re.I)}
        if library:
            subjects.add(library)
        applicability = diagnostic_scope(log.get("targetGraphs"), selected_frameworks, known_frameworks,
                                         result["rid"] or "")
        paths = []
        if applicability in ("selected-target", "global"):
            paths = [edge["path"] for edge in edges if edge["id"].lower() in subjects and edge["to"]]
        blocking = level == "error" or (applicability != "other-target" and code in CONFLICT_CODES
                                        and bool(known & subjects))
        path_status = "found" if paths else "unverified"
        if applicability == "other-target":
            path_status = "not-applicable"
        result["diagnostics"].append({"original": log, "blocking": blocking, "targetApplicability": applicability,
                                      "pathStatus": path_status, "paths": paths})


def inspect_graph(data, project, target, tfm, evidence, result):
    packages, paths, edges = {}, {}, []
    try:
        nodes, paths, raw_edges = graph_paths(data, {"project": project, "target": target, "tfm": tfm}, result["errors"])
        edges = list(input_edges(raw_edges, paths, project))
        for key, trail in sorted(paths.items(), key=lambda item: item[0].lower()):
            if nodes[key]["type"] != "package":
                result["projects"].append({"node": key, "path": trail})
                continue
            name, version = key.split("/")
            identity = name.lower()
            canonical = MAINTAINED.get(identity) or LEGACY.get(identity)
            expected = VERSIONS.get(canonical)
            classification = "third-party"
            if identity in LEGACY:
                classification = "legacy"
            elif identity in MAINTAINED:
                classification = "maintenance"
            packages[key] = {"id": name, "version": version, "path": trail, "classification": classification,
                             "expectedId": canonical, "expectedVersion": expected, "errors": []}
    except ValueError as error:
        result["errors"].append(str(error))
    restore_diagnostics(data, edges, packages, result)
    result["packages"] = list(packages.values())
    known = MAINTAINED.keys() | LEGACY.keys()
    result["referenceEdges"] = list(reference_edges(edges, packages))
    reference_statuses = {edge["constraintStatus"] for edge in result["referenceEdges"] if "constraintStatus" in edge}
    maintenance = [row for row in packages.values() if row["classification"] == "maintenance"]
    legacy = [row for row in packages.values() if row["classification"] == "legacy"]
    result["maintenancePackageCount"] = len(maintenance)
    alone = (len(maintenance) == 1 and not legacy and not result["errors"]
             and maintenance[0]["id"].lower() == "du.automapper"
             and maintenance[0]["version"] == "14.0.2" and len(maintenance[0]["path"]) == 2)
    for package in legacy:
        package["errors"].append("使用旧包 ID")
    for package in maintenance:
        if version_parts(package["version"]) != version_parts(package["expectedVersion"]):
            package["errors"].append("解析版本与固定发行不符")
        key = package["path"][-1]
        outgoing = [edge for edge in edges if edge["from"] == key and edge["id"].lower() in known]
        package["maintenanceEdges"] = compare_dependencies(package, outgoing, packages, evidence, tfm)
    if result["errors"] or any(row["blocking"] for row in result["diagnostics"]):
        return "unverified"
    if alone and reference_statuses == {"verified"}:
        return "standalone-automapper-14.0.2"
    if legacy and not maintenance:
        return "legacy-packages"
    if ("mismatch" in reference_statuses or legacy
            or any(row["errors"] or any(edge["errors"] for edge in row["maintenanceEdges"]) for row in maintenance)):
        return "maintenance-mismatch"
    if "unverified" in reference_statuses or any(row["dependencyBasis"] is None for row in maintenance):
        return "unverified"
    return "verified" if maintenance else "no-applicable-packages"


def inspect_inputs(args):
    release, evidence = release_tables(args.verified_downloads, args.package_evidence)
    tfm, _, rid = args.target.partition("/")
    data, assets = read_material(args.assets, args.assets_sha256)
    report = {"schemaVersion": 1, "mode": "graph", "scope": "selected-restore-graph",
              "project": args.project, "target": args.target, "tfm": tfm, "rid": rid or None,
              "assets": assets, "release": release, "errors": [], "diagnostics": [], "packages": [],
              "projects": [], "referenceEdges": [], "maintenancePackageCount": None}
    outcome = inspect_graph(data, args.project, args.target, tfm, evidence, report) if data is not None else "unverified"
    report["graphStatus"] = outcome
    report["complete"] = outcome == "verified" and release["complete"]
    return report, data, evidence


def sha_argument(value):
    if not DIGEST.fullmatch(value):
        raise argparse.ArgumentTypeError("须为 64 位十六进制 SHA-256")
    return value.lower()


def relative_path(value):
    return (isinstance(value, str) and not any(char in '<>:"\\|?*' or ord(char) < 32 for char in value)
            and all(part and not part.endswith((".", " ")) for part in value.split("/")))


def published_file(root, name):
    """仅从给定发布目录解析 SDK 输出路径。"""
    require(relative_path(name), f"发布相对路径无效 {name!r}")
    path = root
    for part in name.split("/"):
        matches = [item for item in path.iterdir() if item.name.casefold() == part.casefold()]
        require(len(matches) <= 1, f"发布路径有大小写重名 {name!r}")
        if not matches or matches[0].name != part:
            raise FileNotFoundError(f"缺少发布文件 {name!r}")
        path = matches[0].resolve(strict=True)
        require(path.is_relative_to(root), f"发布路径越出给定目录 {name!r}")
    require(path.is_file(), f"发布路径不是普通文件 {name!r}")
    return path


def material_error(path, expected, error):
    return {"path": str(path) if path is not None else None, "expectedSha256": expected,
            "sha256": None, "errors": [str(error)]}


def retained_material(path, expected, label):
    if path is None or expected is None:
        return None, material_error(path, expected, f"缺少留存 {label} 或其同轮独立 SHA-256")
    return read_material(path, expected)


def find_named_nodes(nodes, names):
    keys = {}
    for key in nodes:
        name = key.partition("/")[0].lower()
        if name in names:
            keys.setdefault(name, []).append(key)
    return keys


def deps_entry_project(nodes, libraries, names, package_ids, binding):
    """找出所选 deps 目标中唯一的项目根。"""
    # 还原图已经识别的包类型失配在逐包核对层报告。
    projects = {key: node for key, node in nodes.items() if key.partition("/")[0].lower() not in package_ids
                and isinstance(libraries.get(key), dict) and libraries[key].get("type") == "project"}
    named = [key for matches in find_named_nodes(nodes, names).values() for key in matches]
    if len(named) == 1:
        library = object_value(libraries.get(named[0]), f"deps.libraries[{named[0]!r}]")
        require(library.get("type") == "project", f"deps 入口节点 {named[0]!r} 的类型应为 project")

    identities = {key.partition("/")[0].lower() for key in projects}
    by_name = find_named_nodes(projects, identities)
    referenced_by = {key: [] for key in projects}
    edges = {}
    for parent, node in projects.items():
        deps = object_value(object_value(node, parent).get("dependencies", {}), f"deps {parent!r}.dependencies")
        edges[parent] = []
        for name, version in deps.items():
            candidates = by_name.get(name.lower())
            if candidates is None:
                continue
            resolved = version_parts(version) if isinstance(version, str) else None
            require(resolved is not None and len(candidates) == 1
                    and version_parts(candidates[0].partition("/")[2]) == resolved,
                    f"deps 项目引用 {parent!r} → {name!r} {version!r} 无法唯一关联，实际 {candidates!r}")
            child = candidates[0]
            referenced_by[child].append(parent)
            edges[parent].append(child)

    roots = [key for key, parents in referenced_by.items() if not parents]
    binding["projectRoots"] = roots
    require(len(roots) == 1,
            f"deps 入口项目节点无法唯一关联，预期 {sorted(names)!r}，项目根 {roots!r}，项目节点 {list(projects)!r}")
    root = roots[0]
    binding["entryProject"] = root
    nested = {key: referenced_by[key] for key in named if key in referenced_by and key != root}
    require(root.partition("/")[0].lower() in names and not nested,
            f"deps 入口项目节点不符，预期 {sorted(names)!r}，实际项目根 {root!r}，"
            f"匹配名称的引用项目及其引用方 {nested!r}")

    reachable, pending = set(), [root]
    while pending:
        project = pending.pop()
        if project not in reachable:
            reachable.add(project)
            pending.extend(edges[project])
    stray = sorted(projects.keys() - reachable)
    require(not stray, f"deps 项目根 {root!r} 无法到达项目节点 {stray!r}")
    return root


def bind_deps(data, graph, assembly, source):
    binding = source["binding"]
    expected_target = binding["expectedTarget"]
    try:
        runtime_target = object_value(data.get("runtimeTarget"), "deps.runtimeTarget").get("name")
        binding["target"] = runtime_target
        require(runtime_target == expected_target,
                f"deps.runtimeTarget.name 不符，预期 {expected_target!r}，实际 {runtime_target!r}")
        targets = object_value(data.get("targets"), "deps.targets")
        nodes = object_value(targets.get(runtime_target), f"deps.targets[{runtime_target!r}]")
        libraries = object_value(data.get("libraries"), "deps.libraries")
        if any(key.lower().startswith("runtimepack.") or
               (isinstance(row, dict) and row.get("type") == "runtimepack")
               for key, row in libraries.items()):
            source["pending"].append("已发现自包含运行包，发布布局待核")
            return None
        package_ids = {row["id"].lower() for row in graph["packages"]}
        key = deps_entry_project(nodes, libraries, {graph["project"].lower(), assembly.lower()}, package_ids, binding)
        name, separator, version = key.partition("/")
        require(separator and version_parts(version) is not None, f"deps 入口项目节点身份无效 {key!r}")
        referenced = {row["node"].partition("/")[0].lower() for row in graph["projects"]}
        require(name.lower() not in referenced, f"deps 入口节点 {key!r} 对应 assets 的引用项目")
        runtime = object_value(object_value(nodes[key], key).get("runtime"), f"deps {key!r}.runtime")
        entry_dll = binding["expectedEntryDll"]
        require(entry_dll in runtime, f"deps 入口 DLL 不符，预期 {entry_dll!r}，实际 {list(runtime)!r}")
        metadata = object_value(runtime[entry_dll], f"deps {key!r}.runtime[{entry_dll!r}]")
        require(metadata.get("localPath", entry_dll) == entry_dll,
                f"deps 入口 DLL 的 localPath 不符，预期 {entry_dll!r}，实际 {metadata.get('localPath')!r}")
        binding["entryDll"] = entry_dll
        return nodes, libraries
    except ValueError as error:
        source["errors"].append(str(error))
        return None


def runtime_members(node, rid, label, *, deps=False):
    """逐件读取所选托管 DLL，分别保留可定位的声明和输入问题。"""
    selected, other, errors = {}, [], []
    try:
        node = object_value(node, label)
    except ValueError as error:
        return selected, other, [str(error)]
    for section in ("runtime", "runtimeTargets"):
        try:
            members = object_value(node.get(section, {}), f"{label}.{section}")
        except ValueError as error:
            errors.append(str(error))
            continue
        for path, value in members.items():
            if not path.lower().endswith(".dll"):
                continue
            field = f"{label}.{section}[{path!r}]"
            try:
                metadata = object_value(value, field)
                if section == "runtimeTargets":
                    asset_type, asset_rid = metadata.get("assetType"), metadata.get("rid")
                    require(isinstance(asset_type, str) and isinstance(asset_rid, str) and asset_rid,
                            f"{field} 缺少 assetType 或 rid")
                    if asset_type != "runtime":
                        continue
                    if asset_rid != rid:
                        other.append(path)
                        continue
                    require(path.startswith(f"runtimes/{asset_rid}/"), f"{field} RID 与成员路径不符，声明 {asset_rid!r}")
                require(relative_path(path), f"{field} DLL 路径无效")
                output = path if section == "runtimeTargets" else PurePosixPath(path).name
                if deps:
                    output = metadata.get("localPath", output)
                    require(relative_path(output) and output.lower().endswith(".dll"),
                            f"{field}.localPath 不是有效的发布 DLL 路径 {output!r}")
                selected.setdefault(path, []).append({"section": section, "publishPath": output})
            except ValueError as error:
                errors.append(str(error))
    return selected, other, errors


def deps_runtime_inventory(nodes, rid):
    projections, owners = {}, {}
    for key, node in nodes.items():
        projection = runtime_members(node, rid, f"deps {key!r}", deps=True)
        projections[key] = projection
        for member, declarations in projection[0].items():
            for fields in declarations:
                owner = {"node": key, "member": member, **fields}
                owners.setdefault(fields["publishPath"].casefold(), []).append(owner)
    return projections, owners


def project_package_edges(graph, nodes, libraries, selected, target_keys, source):
    """对账 deps 项目依赖中已解析的版本。编译专用包可以没有发布边。"""
    package_ids = {row["id"].lower() for row in graph["packages"]}
    edges, mismatches = [], set()
    source["projectDependencyEdges"] = edges
    for project, node in nodes.items():
        library = libraries.get(project)
        if (project.partition("/")[0].lower() in package_ids or not isinstance(library, dict)
                or library.get("type") != "project"):
            continue
        # 入口绑定已经校验所选项目节点和 dependencies 的 JSON 形态。
        for name, actual in node.get("dependencies", {}).items():
            identity = name.lower()
            if identity not in MAINTAINED and identity not in LEGACY:
                continue
            expected = selected.get(identity, {}).get("version")
            target = target_keys.get(identity, [])
            declared = version_parts(actual) if isinstance(actual, str) else None
            target_version = target[0].partition("/")[2] if len(target) == 1 else None
            verified = (declared is not None and expected is not None and target_version is not None
                        and declared == version_parts(expected) == version_parts(target_version))
            errors = [] if verified else [
                f"deps {project!r}.dependencies[{name!r}] 的解析版本或目标节点不符，"
                f"实际 {actual!r}，assets 预期 {expected!r}，deps 目标节点 {target!r}"]
            edges.append({"project": project, "id": name, "declaredVersion": actual,
                          "expectedVersion": expected, "targetVersion": target_version, "targetNodes": target,
                          "status": "verified" if verified else "mismatch", "errors": errors})
            if errors:
                source["errors"].extend(errors)
                mismatches.add(identity)
    return mismatches


def published_maintenance_edges(selected, nodes, libraries, target_keys, library_keys, asset_projections, source):
    """核对已选维护包在 deps 中声明的维护依赖及应发布的签后边。"""
    reports, conflicts = [], set()
    source["maintenanceDependencyEdges"] = reports
    known = MAINTAINED.keys() | LEGACY.keys()
    for identity, package in selected.items():
        keys = target_keys.get(identity, [])
        if len(keys) != 1:
            continue
        key = keys[0]
        expected = {edge["id"].lower(): edge for edge in package["maintenanceEdges"]}
        try:
            node = object_value(nodes[key], f"deps {key!r}")
            dependencies = object_value(node.get("dependencies", {}), f"deps {key!r}.dependencies")
        except ValueError as error:
            source["errors"].append(str(error))
            conflicts.add(identity)
            continue
        declarations = {}
        for name, value in dependencies.items():
            if name.lower() in known:
                declarations.setdefault(name.lower(), []).append({"id": name, "version": value})

        # SDK 可省略只参与编译的包及其发布依赖边。
        required = {child for child in expected if asset_projections[identity][0]
                    and child in asset_projections and asset_projections[child][0]}
        for child in sorted(declarations.keys() | required):
            entries = declarations.get(child, [])
            target = target_keys.get(child, [])
            version = target[0].partition("/")[2] if len(target) == 1 else None
            matches = library_keys.get(child, [])
            library = (libraries[matches[0]] if len(target) == len(matches) == 1
                       and matches[0].lower() == target[0].lower() else None)
            relationship = expected.get(child, {})
            declared = entries[0]["version"] if len(entries) == 1 else None
            resolved = relationship.get("resolvedVersion")
            parsed = version_parts(declared) if isinstance(declared, str) else None
            errors = []
            if len(entries) != 1:
                errors.append("维护包发布依赖声明缺失或不唯一")
            if package["dependencyBasis"] != "signed-package-evidence" or (
                    relationship.get("status") != "verified" or not relationship.get("expectedId")):
                errors.append("维护包发布依赖与所选 assets 和签后依赖组不符")
            if (parsed is None or resolved is None or version is None
                    or not isinstance(library, dict) or library.get("type") != "package"
                    or parsed != version_parts(resolved) or parsed != version_parts(version)):
                errors.append("维护包发布依赖的已解析版本或目标节点不符")
            reports.append({"package": key, "assetsPackageNode": package["path"][-1],
                            "id": relationship.get("expectedId") or MAINTAINED.get(child)
                            or entries[0]["id"], "declaredVersion": declared, "declarations": entries,
                            "expectedVersion": resolved, "expectedConstraint": relationship.get("expectedConstraint"),
                            "assetsNode": relationship.get("to"), "targetVersion": version, "targetNodes": target,
                            "status": "mismatch" if errors else "verified", "errors": errors})
            if errors:
                conflicts.add(identity)
    return conflicts


def root_runtime_exclusion(assets, tfm, identity):
    flags = {"compile", "runtime", "build", "native", "contentfiles", "analyzers",
             "buildtransitive", "buildmultitargeting"}
    dependencies = assets["project"]["frameworks"][tfm].get("dependencies", {})
    if not isinstance(dependencies, dict):
        return None
    matches = [ref for name, ref in dependencies.items() if name.lower() == identity]
    if len(matches) != 1 or not isinstance(matches[0], dict):
        return None
    reference = matches[0]
    include = reference.get("include")
    if not isinstance(include, str) or reference.get("target", "Package") != "Package":
        return None
    values = {flag.strip().lower() for flag in include.split(",")}
    if values == {"none"} or (values <= flags and "runtime" not in values):
        return {"field": f"project.frameworks[{tfm!r}].dependencies", "include": include}
    return None


def transitive_compile_selection(graph, assets, package, proof):
    """从入口最终 assets 识别传递选中的编译资产和运行占位。"""
    key = package["path"][-1]
    edges = [edge for edge in graph["referenceEdges"] if edge["to"] == key]
    if not edges or any(edge["from"] is None for edge in edges):
        return None
    verified = [edge for edge in edges if edge.get("constraintStatus") == "verified"]
    if not verified:
        return None
    node = assets["targets"][graph["target"]][key]
    runtime, compile_members = node.get("runtime"), node.get("compile")
    if (not isinstance(runtime, dict) or not runtime or not isinstance(compile_members, dict)
            or not all(relative_path(path) and PurePosixPath(path).name == "_._" and isinstance(meta, dict)
                       for path, meta in runtime.items())):
        return None
    # NuGet 可能分别从 ref 和 lib 选择编译成员和占位，按包内框架目录对应。
    groups = {PurePosixPath(path).parent.name for path in runtime}
    library = next((value for name, value in assets["libraries"].items() if name.lower() == key.lower()), {})
    files = library.get("files", [])
    members = proof.get("signedMembers", {}) if package["version"] == proof.get("version") else {}
    compiled = sorted(path for path, meta in compile_members.items()
                      if path in members and isinstance(files, list) and path in files and isinstance(meta, dict)
                      and path.lower().endswith(".dll") and PurePosixPath(path).parent.name in groups)
    if not compiled:
        return None
    paths = sorted({tuple(edge["path"]) for edge in verified})
    result = {"basis": "selected-assets-dependency-path", "paths": [list(path) for path in paths],
              "compileMembers": compiled, "runtimePlaceholders": sorted(runtime)}
    project_nodes = {row["node"] for row in graph["projects"]}
    project_paths = [edge["path"] for edge in verified if edge["from"] in project_nodes]
    if project_paths:
        result.update(basis="selected-assets-project-reference", projectPaths=project_paths)
    return result


def file_sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def publish_digest(relative, root, manifest):
    if root is None:
        if manifest is None:
            return None
        require(relative in manifest, f"留存清单缺少发布路径 {relative!r}")
        return manifest[relative]
    return file_sha256(published_file(root, relative))


def check_digest(row, root, manifest):
    try:
        row["sha256"] = publish_digest(row["publishPath"], root, manifest)
        if row["sha256"] is not None and row["expectedSha256"] is not None:
            require(row["sha256"] == row["expectedSha256"],
                    f"发布 SHA-256 不符，预期 {row['expectedSha256']}，实际 {row['sha256']}")
    except (OSError, ValueError, RuntimeError) as error:
        row["errors"].append(str(error))


def compare_runtime(package, expected, actual, signed, claims, root, manifest, binding_errors):
    rows = []
    for member in sorted(expected.keys() | actual.keys()):
        assets_declarations, deps_declarations = expected.get(member, []), actual.get(member, [])
        from_assets = assets_declarations[0] if len(assets_declarations) == 1 else None
        from_deps = deps_declarations[0] if len(deps_declarations) == 1 else None
        selected = from_deps or from_assets or {}
        row = {"id": package["id"], "version": package["version"], "member": member,
               "assetsSelection": from_assets, "depsSelection": from_deps, "publishPath": selected.get("publishPath"),
               "expectedSha256": signed.get(member) if assets_declarations else None, "sha256": None,
               "status": "unverified", "errors": list(binding_errors)}
        if len(assets_declarations) > 1 or len(deps_declarations) > 1:
            row.update(assetsDeclarations=assets_declarations, depsDeclarations=deps_declarations)
            row["errors"].append("同一运行成员有多个 assets 或 deps 声明")
        elif from_assets is None or from_deps is None:
            row["errors"].append("assets 与 deps 的选中运行成员不符")
        if from_assets and row["expectedSha256"] is None:
            row["errors"].append("该包版本的精确成员路径缺少签后摘要")
        for declaration in deps_declarations:
            path = declaration["publishPath"]
            owners = claims.get(path.casefold(), [])
            if len(owners) != 1:
                row["errors"].append(f"发布路径重名或归属不明 {path!r}，deps 声明 {owners!r}")
                row.setdefault("publishPathConflicts", {})[path] = owners
        if from_assets is not None and from_deps is not None and "publishPathConflicts" not in row:
            check_digest(row, root, manifest)
        if row["errors"]:
            row["status"] = "mismatch"
        elif row["sha256"] is not None:
            row["status"] = "verified"
        rows.append(row)
    return rows


def compare_publish_packages(graph, assets, signed, nodes, libraries, source, root, manifest):
    selected = {row["id"].lower(): row for row in graph["packages"] if row["classification"] == "maintenance"}
    known = MAINTAINED.keys() | LEGACY.keys()
    target_keys = find_named_nodes(nodes, known)
    library_keys = find_named_nodes(libraries, known)
    for identity in sorted(target_keys.keys() - selected.keys()):
        source["errors"].append(f"deps 选中目标含包图外的维护或旧包 {target_keys[identity]!r}")
    projections, claims = deps_runtime_inventory(nodes, graph["rid"])
    conflicts = project_package_edges(graph, nodes, libraries, selected, target_keys, source)
    selected_keys = {key for keys in target_keys.values() for key in keys}
    source["runtimeDeclarationErrors"] = [
        error for key, (_, _, errors) in projections.items() if key not in selected_keys for error in errors]
    asset_nodes = assets["targets"][graph["target"]]
    asset_projections = {identity: runtime_members(asset_nodes[package["path"][-1]], graph["rid"],
                                                     f"assets {package['path'][-1]!r}")
                         for identity, package in selected.items()}
    package_conflicts = published_maintenance_edges(
        selected, nodes, libraries, target_keys, library_keys, asset_projections, source)
    for identity, package in selected.items():
        asset_key = package["path"][-1]
        row = {"id": package["id"], "version": package["version"], "assetsNode": asset_key,
               "depsNode": None, "assetsAlternativeMembers": [], "depsAlternativeMembers": [],
               "members": [], "status": "unverified", "errors": []}
        source["packages"].append(row)
        binding_errors = []
        if identity in conflicts:
            binding_errors.append("deps 项目依赖的解析版本或目标节点不符，见 projectDependencyEdges")
        if identity in package_conflicts:
            binding_errors.append("deps 维护包间的发布依赖不符，见 maintenanceDependencyEdges")
        expected, row["assetsAlternativeMembers"], errors = asset_projections[identity]
        row["errors"].extend(errors)
        proof = signed.get(identity, {})
        root_exclusion = root_runtime_exclusion(assets, graph["tfm"], identity)
        excludes = root_exclusion
        if not expected and not errors and excludes is None:
            excludes = transitive_compile_selection(graph, assets, package, proof)
        if excludes is not None:
            row["runtimeExclusion"] = {"id": package["id"], **excludes}
            if expected:
                binding_errors.append("根引用显式排除 Runtime，与 assets 选中的运行 DLL 矛盾")
        try:
            keys = target_keys.get(identity, [])
            matches = library_keys.get(identity, [])
            if not keys and excludes is not None and not expected and not row["errors"] and not binding_errors:
                if matches:
                    require(len(matches) == 1 and matches[0].lower() == asset_key.lower()
                            and object_value(libraries[matches[0]], f"deps.libraries[{asset_key!r}]").get("type") == "package",
                            f"deps.libraries 的编译专用包身份不符，预期 {asset_key!r}，实际 {matches!r}")
                row["status"] = "runtime-excluded"
                continue
            require(len(keys) == 1, f"deps 维护包节点无法唯一关联，预期 {asset_key!r}，实际 {keys!r}")
            key = keys[0]
            row["depsNode"] = key
            require(version_parts(key.partition("/")[2]) == version_parts(package["version"]),
                    f"assets 与 deps 维护包版本不符，预期 {asset_key!r}，实际 {key!r}")
            require(len(matches) == 1 and matches[0].lower() == key.lower(),
                    f"deps.libraries 的维护包身份不符，预期 {key!r}，实际 {matches!r}")
            library = object_value(libraries[matches[0]], f"deps.libraries[{key!r}]")
            require(library.get("type") == "package", f"deps.libraries[{key!r}] 的类型应为 package")
            actual, row["depsAlternativeMembers"], errors = projections[key]
            row["errors"].extend(errors)
            if excludes is not None and actual:
                reason = "根引用显式排除 Runtime" if root_exclusion is not None else "入口 assets 仅选中沿依赖引入的编译成员"
                binding_errors.append(f"{reason}，与 deps 选中的运行 DLL 矛盾")
            signed_members = proof.get("signedMembers", {}) if package["version"] == proof.get("version") else {}
            row["members"] = compare_runtime(package, expected, actual, signed_members, claims,
                                             root, manifest, binding_errors)
        except ValueError as error:
            row["errors"].append(str(error))
        row["errors"].extend(binding_errors)
        statuses = {member["status"] for member in row["members"]}
        if row["errors"] or "mismatch" in statuses:
            row["status"] = "mismatch"
        elif statuses == {"verified"}:
            row["status"] = "verified"
        elif not statuses:
            row["status"] = "runtime-excluded" if excludes is not None else "no-runtime-dlls"


def validated_manifest(data, source):
    if data is None:
        return None
    manifest, keys = {}, {}
    for name, digest in data.items():
        identity = name.casefold()
        if (not relative_path(name) or not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
            source["errors"].append(f"留存清单的路径或 SHA-256 无效 {name!r}")
        elif identity in keys:
            source["errors"].append(f"留存清单的路径有大小写重名 {keys[identity]!r} 与 {name!r}")
            manifest.pop(keys[identity], None)
        else:
            manifest[name] = digest.lower()
            keys[identity] = name
    return manifest


def publish_source(args, graph, assets, signed, *, directory):
    supplied = args.publish_dir is not None if directory else args.retained
    source = {"status": "not-provided", "scope": ("published-file-readback" if directory
              else  "retained-publish-digest-reconciliation"), "errors": [], "pending": [], "packages": [],
              "verifiedMemberCount": 0}
    if not supplied:
        return source
    source["status"] = "unverified"
    root, manifest = None, None
    deps_name = f"{args.assembly}.deps.json"
    if directory:
        source["directory"] = str(args.publish_dir)
        deps_path = args.publish_dir / deps_name
        try:
            root = args.publish_dir.resolve(strict=True)
            require(root.is_dir(), f"发布目录无效 {args.publish_dir}")
            deps, source["deps"] = read_material(published_file(root, deps_name), None)
            source["deps"]["path"] = str(deps_path)
        except (OSError, ValueError, RuntimeError) as error:
            deps, source["deps"] = None, material_error(deps_path, None, error)
    else:
        source["anchorBasis"] = "caller-supplied-independent-same-round-sha256"
        source["assets"] = graph["assets"]
        deps, source["deps"] = retained_material(args.deps, args.deps_sha256, "deps")
        data, source["manifest"] = retained_material(args.publish_manifest, args.manifest_sha256, "发布清单")
        manifest = validated_manifest(data, source)
        if args.assets_sha256 is None:
            source["errors"].append("缺少同轮独立 assets SHA-256")
        if manifest is not None and deps_name in manifest and manifest[deps_name] != source["deps"]["sha256"]:
            source["errors"].append(f"清单中 {deps_name!r} 与留存 deps 摘要不符，"
                                    f"清单 {manifest[deps_name]}，deps {source['deps']['sha256']}")
    binding = {"assembly": args.assembly, "expectedEntryDll": f"{args.assembly}.dll",
               "expectedTarget": ".NETCoreApp,Version=v" + graph["target"].removeprefix("net")}
    source["binding"] = binding
    projection = bind_deps(deps, graph, args.assembly, source) if deps is not None else None
    if projection is not None:
        entry = {"publishPath": binding["entryDll"], "sha256": None, "expectedSha256": None, "errors": []}
        check_digest(entry, root, manifest)
        source["entry"] = entry
        if assets is not None and graph["packages"]:
            compare_publish_packages(graph, assets, signed, *projection, source, root, manifest)
    source["verifiedMemberCount"] = sum(member["status"] == "verified"
                                        for package in source["packages"] for member in package["members"])
    material_errors = source["deps"]["errors"] or source.get("manifest", {}).get("errors")
    entry_errors = source.get("entry", {}).get("errors")
    if source["errors"] or source.get("runtimeDeclarationErrors") or material_errors or entry_errors or any(
            row["status"] == "mismatch" for row in source["packages"]):
        source["status"] = "mismatch"
    elif (graph["graphComplete"] and source["verifiedMemberCount"] and projection is not None
          and source["entry"]["sha256"]):
        source["status"] = "verified"
    elif not source["verifiedMemberCount"]:
        source["pending"].append("缺少可核对的选中维护运行 DLL")
    return source


def inspect_publish(args, graph, assets, signed):
    graph["graphComplete"] = graph["complete"]
    graph["mode"] = "publish"
    graph["scope"] = "selected-restore-graph-and-publish-assets"
    sources = {"directory": publish_source(args, graph, assets, signed, directory=True),
               "manifest": publish_source(args, graph, assets, signed, directory=False)}
    graph["publishSources"] = sources
    graph["complete"] = graph["graphComplete"] and all(
        source["status"] in ("verified", "not-provided") for source in sources.values())


def copy_checked(source, destination, expected):
    copyfile(source, destination)
    actual = file_sha256(destination)
    require(actual == expected, f"{source} 的副本 {destination.name} SHA-256 不符，预期 {expected}，实际 {actual}")


def write_capture_record(record):
    content = (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    try:
        # 独立缓冲只在此处刷新，写出失败后解释器退出时不会重试写入记录。
        with open(sys.stdout.fileno(), "wb", closefd=False) as stream:
            stream.write(content)
    except OSError as error:
        raise OSError(f"构建记录写出失败，{error}") from error


def write_capture(args, output, publish_root, report):
    source = report["publishSources"]["directory"]
    deps_name = f"{args.assembly}.deps.json"
    manifest_name = "publish-sha256.json"
    entry = source["entry"]
    manifest = {deps_name: source["deps"]["sha256"], entry["publishPath"]: entry["sha256"]}
    manifest.update((member["publishPath"], member["sha256"])
                    for package in source["packages"] for member in package["members"]
                    if member["status"] == "verified")
    record = {"project": args.project, "target": args.target, "assembly": args.assembly,
              "assetsSha256": report["assets"]["sha256"], "depsSha256": source["deps"]["sha256"]}

    with ExitStack() as rollback:
        with TemporaryDirectory(prefix=".r5-capture-", dir=output.parent) as directory:
            staging = Path(directory)
            copy_checked(args.assets, staging / "project.assets.json", record["assetsSha256"])
            copy_checked(published_file(publish_root, deps_name), staging / deps_name, record["depsSha256"])
            manifest_path = staging / manifest_name
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                                     encoding="utf-8")
            record["manifestSha256"] = file_sha256(manifest_path)

            # 独占创建目标目录，确保并发采集也无法覆盖已有目录。
            try:
                output.mkdir()
            except FileExistsError as error:
                raise ValueError(f"交接目标已存在 {args.output}") from error
            rollback.callback(output.rmdir)
            for name in ("project.assets.json", deps_name, manifest_name):
                destination = output / name
                (staging / name).rename(destination)
                rollback.callback(destination.unlink)
        write_capture_record(record)
        rollback.pop_all()


def capture(args):
    try:
        output = args.output.parent.resolve(strict=True) / args.output.name
        require(not output.is_symlink() and not output.exists(), f"交接目标已存在 {args.output}")
        publish_root = args.publish_dir.resolve(strict=True)
        require(not any(parent.samefile(publish_root) for parent in output.parents),
                f"交接目标须位于发布目录之外 {args.output}")
        report, data, evidence = inspect_inputs(args)
        inspect_publish(args, report, data, evidence)
        if not report["complete"]:
            print(json.dumps(report, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1
        write_capture(args, output, publish_root, report)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"采集至 {args.output} 失败，{error}", file=sys.stderr)
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    graph = commands.add_parser("graph", help="核对一个根项目的显式最终还原目标")
    publish = commands.add_parser("publish", help="核对同入口的发布目录或独立锚定的留存清单")
    capture_command = commands.add_parser("capture", help="从核对通过的发布目录采集留存材料")
    for command in (graph, publish, capture_command):
        command.add_argument("--assets", type=Path, required=True)
        command.add_argument("--project", required=True, help="project.restore.projectName")
        command.add_argument("--target", required=True, help="targets 的完整键，例如 net10.0/osx-arm64")
        command.add_argument("--assets-sha256", type=sha_argument, help="已有独立登记的 assets SHA-256")
        command.add_argument("--verified-downloads", type=Path, default=EVIDENCE / "verified-downloads.json")
        command.add_argument("--package-evidence", type=Path, default=EVIDENCE / "package-evidence.json")
    for command in (publish, capture_command):
        command.add_argument("--assembly", help="入口 AssemblyName，无扩展名，默认使用根项目名")
        command.add_argument("--publish-dir", type=Path, required=command is capture_command, help="已完成的实际发布目录")
    capture_command.add_argument("--output", type=Path, required=True, help="发布目录之外尚不存在的交接目录")
    publish.add_argument("--deps", type=Path, help="留存的 .deps.json")
    publish.add_argument("--deps-sha256", type=sha_argument)
    publish.add_argument("--publish-manifest", type=Path, help="留存的 publish-sha256.json")
    publish.add_argument("--manifest-sha256", type=sha_argument)

    args = parser.parse_args()
    command = {"graph": graph, "publish": publish, "capture": capture_command}[args.mode]
    if not args.project.strip():
        command.error("--project 须为非空的根项目名称")
    if not TARGET.fullmatch(args.target):
        command.error("--target 须为 net9.0 或 net10.0，可附加 /RID")
    if args.mode == "publish":
        args.retained = any(value is not None for value in
                            (args.deps, args.deps_sha256, args.publish_manifest, args.manifest_sha256))
        if args.publish_dir is None and not args.retained:
            command.error("请选择 --publish-dir 或留存清单来源")
    if args.mode != "graph":
        if args.assembly is None:
            args.assembly = args.project
        if not relative_path(args.assembly) or "/" in args.assembly:
            command.error("程序集名须为单一文件名")
    if args.mode == "capture":
        args.retained = False
        return capture(args)
    report, data, evidence = inspect_inputs(args)
    if args.mode == "publish":
        inspect_publish(args, report, data, evidence)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
