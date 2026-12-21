#!/usr/bin/env python3
"""预检本地统一批次的版本与输入，按消费入口复核受控包。只读，不制包。"""

import argparse
from hashlib import sha256 as digest
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from r2_assets import check_internal_edges
from verify import VerificationError, read_json, require, sha256
from verify_next_major_consumer import exact_range


def checked(path, expected):
    data = path.read_bytes()
    require(digest(data).hexdigest() == expected, f"{path} SHA-256 不符")
    return json.loads(data)


def identity(name, version):
    # 本地预发布采用三段核心版本。NuGet 忽略构建元数据及尾随的第四段零。
    core, _, label = version.split("+", 1)[0].partition("-")
    parts = [int(value) for value in core.split(".")]
    require(1 <= len(parts) <= 4 and min(parts) >= 0, f"{name} 版本无效 {version}")
    return name.casefold(), tuple(parts + [0] * (4 - len(parts))), label.casefold()


def metadata(archive):
    specs = [name for name in archive.namelist() if name.lower().endswith(".nuspec")]
    require(len(specs) == 1, f"{archive.filename} 必须只有一份 nuspec")
    node = ET.fromstring(archive.read(specs[0])).find("{*}metadata")
    require(node is not None, f"{archive.filename} 缺 metadata")
    return node


ENGINE = "Du.AutoMapper"
COLLECTION = "Du.AutoMapper.Collection"
ADAPTER = "Du.Abp.AutoMapper"
SIGNED_ENGINE = "1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180"
MIT_COLLECTION = r"11\.0\.2-preview\.local\.([0-9]{8})\.[1-9][0-9]*"
MIT_FRAMEWORK = r"10\.6\.0-preview\.1\.unified\.([0-9]{8})\.[1-9][0-9]*"


FOUNDATION_SHA256 = "81022c5cd4f17ca42d84f0c561698ff12a8a8160ac3642a7b598d7f2970dd218"
MIT_COMPONENT = r"0\.2\.0-preview\.unified\.(20261221)\.[1-9][0-9]*"

# 与经典仓的两张制包表一致。各组可以分别换号。
INTEGRATIONS = {
    "Du.Abp.ZeroCore.OpenIddict": {"Du.Abp.ZeroCore"},
    "Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore": {
        "Du.Abp.Zero.Common", "Du.Abp.ZeroCore.EntityFrameworkCore", "Du.Abp.ZeroCore.OpenIddict"},
    "Du.Abp.AspNetCore.OpenIddict": {"Du.Abp.AspNetCore", "Du.Abp.ZeroCore", "Du.Abp.ZeroCore.OpenIddict"},
    "Du.Abp.MailKit": {"Du.Abp"},
    "Du.Abp.HangFire.AspNetCore": {"Du.Abp"},
    "Du.Abp.RedisCache": {"Du.Abp"},
    "Du.Abp.Zero.Ldap": {"Du.Abp.Zero.Common"},
    "Du.Abp.HtmlSanitizer": {"Du.Abp", "Du.Abp.AspNetCore"},
    "Du.Abp.OpenTelemetry": {"Du.Abp"},
    "Du.Abp.Serilog": {"Du.Abp.AspNetCore"},
}
EXTENSIONS = {
    "Du.Abp.Extension": {ADAPTER, "Du.Abp.Zero.Common"},
    "Du.Abp.Web.Extension": {"Du.Abp.AspNetCore", "Du.Abp.Extension"},
    "Du.Abp.SqlSugar": {"Du.Abp", "Du.Abp.Extension"},
    "Du.Abp.Infrastructure": {
        "Du.Abp.AspNetCore", "Du.Abp.EntityFrameworkCore", "Du.Abp.Extension", "Du.Abp.SqlSugar"},
}
COMPONENTS = INTEGRATIONS | EXTENSIONS


def check_mit_versions(versions):
    # 原框架与组件分组核版，签后引擎另验。
    from verify_preview_handoff import PACKAGES

    allowed = PACKAGES | {COLLECTION} | COMPONENTS.keys()
    for group in (INTEGRATIONS, EXTENSIONS):
        selected = group.keys() & versions.keys()
        if selected:
            require(selected == group.keys() and len({versions[n] for n in selected}) == 1,
                    f"Mit14 组件组缺件或版本混批 {sorted(selected)}")
    batches = set()
    for name, version in versions.items():
        rule = MIT_COLLECTION if name == COLLECTION else MIT_FRAMEWORK
        if name in COMPONENTS:
            rule = MIT_COMPONENT
        match = re.fullmatch(rule, version)
        require(name in allowed and match, f"Mit14 版本不符 {name}/{version}")
        batches.add(match[1])
    require(len(batches) == 1 and len({v for n, v in versions.items() if n in PACKAGES}) <= 1,
            "Mit14 日期或框架版本混批")


def preflight(plan, source, ledger, feeds):
    versions = plan["versions"]
    require(versions and len({name.casefold() for name in versions}) == len(versions), "缺少包或 ID 重复")
    require(plan.get("mapperLine", "") in ("", "Mit14"), "未知的统一映射路线")
    mit = plan.get("mapperLine") == "Mit14"
    if mit:
        check_mit_versions(versions)
        require(plan["reused"] == {ENGINE: {"version": "14.0.2", "sha256": SIGNED_ENGINE}},
                "必须单列复用的签后引擎")
    else:
        require("reused" not in plan, "历史批次不接受复用声明")
    proposed = {}
    for name, version in versions.items():
        require(re.fullmatch(r"Du\.[A-Za-z0-9_.-]+", name) and (mit or re.fullmatch(
            r"[0-9]+\.[0-9]+\.[0-9]+-(?:preview(?:\.1)?\.)?unified\.[0-9]{8}\.[1-9][0-9]*", version)),
            f"不接受新线以外的版本 {name}/{version}")
        proposed[identity(name, version)] = f"{name}/{version}"

    def reject_used(name, version, where):
        key = identity(name, version)
        if key in proposed:
            raise VerificationError(f"{proposed[key]} 版本已占用，见 {where}")

    for name, versions_used in read_json(ledger).items():
        require(isinstance(versions_used, list), f"{ledger} 中 {name} 应提供版本数组")
        for version in versions_used:
            reject_used(name, version, ledger)
    signed = False
    for feed in feeds:
        require(feed.is_dir(), f"本地源不存在 {feed}")
        for path in feed.rglob("*"):
            if path.suffix.lower() in (".nupkg", ".snupkg"):
                with ZipFile(path) as archive:
                    meta = metadata(archive)
                    name, version = meta.findtext("{*}id"), meta.findtext("{*}version")
                    reject_used(name, version, path)
                    if mit and path.suffix.lower() == ".nupkg" and identity(name, version) == identity(ENGINE, "14.0.2"):
                        require(sha256(path) == SIGNED_ENGINE, f"签后引擎摘要漂移 {path}")
                        signed = True
    require(not mit or signed, "缺少签后 Du.AutoMapper 14.0.2")
    require(plan["inputs"], "未提供生产输入")
    for name, expected in plan["inputs"].items():
        path = source / name
        require(not Path(name).is_absolute() and path.resolve().is_relative_to(source.resolve())
                and path.is_file() and sha256(path) == expected, f"生产输入缺失或漂移 {name}")
    return {"packages": len(proposed), "inputs": len(plan["inputs"])}


# 即使入口未使用映射包，也不允许其他提供方夹带映射程序集。
MAPPING_ASSEMBLIES = {
    "Du.Abp.AutoMapper": "Abp.AutoMapper.dll",
    "Du.AutoMapper": "AutoMapper.dll",
    "Du.AutoMapper.Collection": "AutoMapper.Collection.dll",
}


def controlled(name):
    return name.casefold().split(".")[0] in {"du", "abp", "automapper"}


def check_providers(graph, rows):
    providers = {dll.casefold(): name for name, dll in MAPPING_ASSEMBLIES.items()}
    for name, row in rows.items():
        # 组合索引可以含有当前入口未引用的纯数据包。
        if "dll" not in row:
            continue
        dll = Path(row["dll"]["path"]).name.casefold()
        if name in MAPPING_ASSEMBLIES:
            require(dll == MAPPING_ASSEMBLIES[name].casefold(), f"{name} 的程序集身份不符 {dll}")
        owner = providers.setdefault(dll, name)
        require(owner == name, f"{dll} 应由 {owner} 提供，索引中出现 {name}")

    for key, item in graph.items():
        name = key.split("/")[0]
        if name in rows:
            path = rows[name].get("dll", {}).get("path")
            require(path and path.lower().endswith(".dll"), f"{key} 缺少受控 DLL 声明")
            require(path in item.get("runtime", {}), f"{key} 缺少运行资产 {path}")
        for group in ("compile", "runtime", "runtimeTargets"):
            for path in item.get(group, {}):
                dll = Path(path.replace("\\", "/")).name.casefold()
                owner = providers.get(dll)
                if owner:
                    require(owner in rows and name == owner and path == rows[owner]["dll"]["path"],
                            f"{key} 的 {group}/{path} 不是 {owner} 的核准资产")


def check_reachable(data, graph, direct):
    libraries = data["libraries"]
    extra = set(libraries) - set(graph)
    require(not extra, f"还原图以外的库登记 {sorted(extra)}")
    nodes = {}
    pending = list(direct)
    for key, item in graph.items():
        name = key.split("/")[0].casefold()
        require(name not in nodes, f"重复的还原身份 {key}")
        nodes[name] = item
        library = libraries.get(key, {})
        require(library.get("type") == item["type"], f"{key} 缺少对应的库登记")
        if item["type"] == "project":
            restore = data["project"]["restore"]
            project = Path(restore["projectPath"]).parent / library["msbuildProject"]
            refs = restore["frameworks"]["net10.0"]["projectReferences"]
            if str(project.resolve()) in refs:
                pending.append(name)
        else:
            require(item["type"] == "package" and library.get("path") == key.lower(), f"{key} 缓存路径不符")

    reached = set()
    while pending:
        name = pending.pop().casefold()
        if name in reached:
            continue
        require(name in nodes, f"还原图缺少 {name}")
        reached.add(name)
        pending.extend(nodes[name].get("dependencies", {}))
    extra = [key for key in graph if key.split("/")[0].casefold() not in reached]
    require(not extra, f"入口无法到达 {extra}")


def closure(rows, roots):
    require(roots, "入口缺少受控依赖")
    found = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        require(name in rows, f"未核准的包 {name}")
        if name in found:
            continue
        found.add(name)
        for dep, value in rows[name]["dependencies"].items():
            if controlled(dep):
                require(dep in rows and value == f"[{rows[dep]['version']}]", f"{name} -> {dep} {value} 未精确锁定")
                pending.append(dep)
    return found


def check_graph(data, rows, roots):
    require(set(data["targets"]) == {"net10.0"}, "仅接受单目标 net10.0 还原图")
    graph = data["targets"]["net10.0"]
    direct = data["project"]["frameworks"]["net10.0"].get("dependencies", {})
    check_providers(graph, rows)
    actual = set()

    def check_edge(parent, dep, value):
        require(dep in rows and exact_range(value, rows[dep]["version"]),
                f"{parent} -> {dep} {value} 非核准的精确依赖")

    for name, item in direct.items():
        if controlled(name):
            check_edge("入口", name, item["version"])
            actual.add(name)
    seen = set()
    for key, item in graph.items():
        name, version = key.split("/")
        deps = {k: v for k, v in item.get("dependencies", {}).items() if controlled(k)}
        if controlled(name):
            require(name.startswith("Du.") and name in rows and version == rows[name]["version"]
                    and item["type"] == "package",
                    f"出现旧包、工程或版本不符 {key}")
            allowed = rows[name]["dependencies"]
            extra = set(item.get("dependencies", {})) - set(allowed)
            require(not extra, f"{key} 引入未核准依赖 {sorted(extra)}")
            expected = {k for k in allowed if controlled(k)}
            check_internal_edges(set(deps), expected, key)
            require(name not in seen, f"{key} 重复")
            seen.add(name)
        elif item["type"] == "project":
            actual.update(deps)
        else:
            require(not deps, f"{key} 引入意外框架依赖 {deps}")
        for dep, value in deps.items():
            check_edge(key, dep, value)
    check_internal_edges(actual, set(roots), "入口及其引用工程")
    check_internal_edges(seen, closure(rows, roots), "受控包集合")
    check_reachable(data, graph, direct)
    return sorted(seen)


def check_combination(rows, foundation):
    check_internal_edges(rows.keys(), foundation.keys() | COMPONENTS.keys(), "Mit14 组合索引")
    for name, original in foundation.items():
        row = rows[name]
        for key in ("version", "source", "manifestSha256", "target", "dependencies", "dll", "pdb"):
            require(row[key] == original[key], f"{name} 冻结字段漂移 {key}")
        for key in ("nupkg", "snupkg"):
            require(row[key]["sha256"] == original[key]["sha256"], f"{name} 冻结归档漂移 {key}")
    for name, expected in COMPONENTS.items():
        row = rows[name]
        check_internal_edges({n for n in row["dependencies"] if controlled(n)}, expected, name)
        require(row["target"] == "net10.0" and row["pdb"]["path"] == f"lib/net10.0/{name[3:]}.pdb",
                f"{name} 目标或符号路径不符")
        require(row["source"] and re.fullmatch("[0-9a-f]{64}", row["manifestSha256"]), f"{name} 来源不符")
        for key in ("dll", "pdb", "nupkg", "snupkg"):
            require(re.fullmatch("[0-9a-f]{64}", row[key]["sha256"]), f"{name} 缺少有效摘要 {key}")


def check_overlay(rows, overlay, index_sha, role, roots):
    require(overlay["indexSha256"] == index_sha, "附加清单绑定的组合摘要不符")
    expected = overlay["roles"][role]
    require(isinstance(expected, list) and expected and sorted(expected) == sorted(roots)
            and len(set(roots)) == len(roots), f"角色 {role} 入口不符")
    extra = overlay["packages"]
    ids = {name.casefold() for name in rows}
    batches = set()
    for name, row in extra.items():
        require(re.fullmatch(r"Du\.[A-Za-z0-9_][A-Za-z0-9_.-]*", name) and name.casefold() not in ids,
                f"附加包身份不符或重复 {name}")
        ids.add(name.casefold())
        for key in ("nupkg", "dll"):
            require(re.fullmatch("[0-9a-f]{64}", row[key]["sha256"]), f"{name} 缺少有效摘要 {key}")
        require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", row["assembly"]), f"{name} 程序集简名不符")
        match = re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-preview\.unified\.20261221\.([1-9][0-9]*)", row["version"])
        require(match, f"附加版本不符 {name}")
        batches.add(match[1])
    require(len(batches) == 1, "附加包缺失或混批")
    return extra


OPTIONS = "Microsoft.Extensions.Options"
OPTIONS_KEY = f"{OPTIONS}/11.0.1"
OPTIONS_DLL = f"lib/net10.0/{OPTIONS}.dll"
# 组合批核准的归档摘要和 NuGet 内容哈希，二者覆盖的内容不同。
OPTIONS_ARCHIVE = "6dccdd4a64797cb4a5c15b88c0005f5fdd982199b7c59aec054c47355b6e5ba4"
OPTIONS_CONTENT = "MQAQINdGDKuq+vblUVlk+og3IvZJcrMW7ZsFwEIJpjH3sDnexYcDSN5Uwan1buKbqe/YENtZOqqVQDZhrNk+4Q=="


def check_pruned_options(data, rows, assets, cache, output):
    # 仅接受冻结组合的这一条低版本传递边。依赖清单和 nuspec 仍按原值逐项核对。
    project = data["project"]
    framework = project["frameworks"]["net10.0"]
    require(framework.get("frameworkReferences", {}).get("Microsoft.AspNetCore.App") == {"privateAssets": "none"}
            and framework.get("packagesToPrune", {}).get(OPTIONS) == "(,10.0.32767]",
            f"{ENGINE} 缺少 {OPTIONS} 的 Web 平台裁剪声明")
    require(assets and cache and output, f"{OPTIONS} 裁剪缺少还原与输出证据")
    restore = project["restore"]
    path = restore["projectPath"]
    spec = read_json(assets.with_name(Path(path).name + ".nuget.dgspec.json"))
    require(spec["projects"].get(path) == project, f"{OPTIONS} 还原规格与实际入口不符")

    graph = data["targets"]["net10.0"]
    parent = rows["Du.Abp"]
    parent_key = f"Du.Abp/{parent['version']}"
    require(parent["dependencies"].get(OPTIONS) == "11.0.1"
            and graph.get(parent_key, {}).get("dependencies", {}).get(OPTIONS) == "11.0.1",
            f"{OPTIONS} 缺少同批 {parent_key} 的保留边")
    item = graph.get(OPTIONS_KEY, {})
    library = data["libraries"].get(OPTIONS_KEY, {})
    require(item.get("type") == "package" and set(item.get("compile", {})) == {OPTIONS_DLL}
            and set(item.get("runtime", {})) == {OPTIONS_DLL} and not item.get("runtimeTargets")
            and OPTIONS_DLL in library.get("files", []) and library.get("sha512") == OPTIONS_CONTENT,
            f"{OPTIONS_KEY} 还原资产不符")
    for key, target in graph.items():
        if key != OPTIONS_KEY:
            for group in ("compile", "runtime", "runtimeTargets"):
                for asset in target.get(group, {}):
                    require(Path(asset.replace("\\", "/")).name.casefold() != f"{OPTIONS}.dll".casefold(),
                            f"{key} 重复提供 {OPTIONS} 资产")
    folder = cache / OPTIONS_KEY.lower()
    meta = read_json(folder / ".nupkg.metadata")
    require(meta["source"] in restore["sources"] and meta["contentHash"] == OPTIONS_CONTENT,
            f"{OPTIONS_KEY} 缓存来源或内容哈希不符")
    package = folder / f"{OPTIONS.lower()}.11.0.1.nupkg"
    require(sha256(package) == OPTIONS_ARCHIVE, f"{OPTIONS_KEY} 缓存归档摘要不符")
    with ZipFile(package) as archive:
        expected = digest(archive.read(OPTIONS_DLL)).hexdigest()
    require(sha256(folder / OPTIONS_DLL) == expected and sha256(output / Path(OPTIONS_DLL).name) == expected,
            f"{OPTIONS_KEY} 解压或输出 DLL 不符")


def check_mit_index(rows, data, foundation=None, extra=None, *, assets=None, cache=None, output=None):
    if foundation is not None or COMPONENTS.keys() & rows.keys() or extra:
        require(foundation is not None, "组合消费须提供冻结十三件索引")
        check_combination(rows, foundation)
    require({ENGINE, COLLECTION, "Du.Abp", ADAPTER} <= rows.keys(), "Mit14 索引缺少适配器闭包")
    require(rows[ENGINE]["version"] == "14.0.2" and rows[ENGINE]["nupkg"]["sha256"] == SIGNED_ENGINE,
            "必须复用签后 Du.AutoMapper 14.0.2")
    check_mit_versions({name: row["version"] for name, row in rows.items() if name != ENGINE})
    require(rows[COLLECTION]["dependencies"] == {ENGINE: "[14.0.2]"} and
            rows[ADAPTER]["dependencies"] == {k: f"[{rows[k]['version']}]" for k in ("Du.Abp", ENGINE, COLLECTION)},
            "Mit14 适配器或集合的精确边不符")
    extra = extra or {}
    rows = rows | extra
    if foundation is not None:
        closure(rows, rows)
    for name, row in rows.items():
        tfm = "net8.0" if name in (ENGINE, COLLECTION) else "net10.0"
        assembly = row["assembly"] if name in extra else name[3:]
        require(row["dll"]["path"] == f"lib/{tfm}/{assembly}.dll", f"{name} 资产目标不符")
    for key, item in data["targets"]["net10.0"].items():
        require(item["type"] == "package", f"独立消费禁止工程回流 {key}")
        name = key.split("/")[0]
        if name in rows:
            if foundation is not None:
                # 内部边还原后可能是 [v, v]，精确性由 check_graph 核对。
                actual = item.get("dependencies", {})
                for dep, value in rows[name]["dependencies"].items():
                    if name == ENGINE and dep == OPTIONS and value == "8.0.0" and dep not in actual:
                        check_pruned_options(data, rows, assets, cache, output)
                    elif not controlled(dep):
                        require(actual.get(dep) == value, f"{key} 外部依赖漂移 {dep}")
            asset = rows[name]["dll"]["path"]
            require(set(item["compile"]) == set(item["runtime"]) == {asset}, f"{key} 资产不符 {asset}")


SUGAR = "Du.Abp.SqlSugar"
SUGAR_DLL = "lib/netstandard2.1/SqlSugar.dll"
NO_DRIVE = "SqlSugarCoreNoDrive/5.1.4.222"
COMMON = "SystemCommon/8.5.0"
SUGAR_ARCHIVES = {
    NO_DRIVE: "f36c3b1c6d96becb964d6378554db384a7c6b0b404ff219e8cac8cc516fa1512",
    COMMON: "d45acf8bfc8b10e179f2b4f1e84581471717bf0f42070a795015811b8abfce20",
}
SQL_EDGES = {
    "SqlSugarCoreNoDrive": "5.1.4.222", "Microsoft.Data.SqlClient": "8.0.0",
    "Microsoft.Data.Sqlite": "11.0.1", "Npgsql": "11.0.0", "SQLitePCLRaw.bundle_e_sqlite3": "3.0.5",
}
SQL_PROVIDERS = {
    "SqlSugar.dll": NO_DRIVE, "Microsoft.Data.SqlClient.dll": "Microsoft.Data.SqlClient/8.0.0",
    "Npgsql.dll": "Npgsql/11.0.0", "Microsoft.Data.Sqlite.dll": "Microsoft.Data.Sqlite.Core/11.0.1",
}
# 已知冲突按包、边和文件分别拦截。完整外部归档仍由批次清单独立核对。
OTHER_DRIVER = re.compile(
    r"oscar|sqlsugarcore(?!nodrive(?:$|\.))|duckdb|mysql|oracle|dmprovider|kdbndp|clickhouse|firebird|"
    r"system\.data\.(sqlclient|sqlite|odbc|oledb)|ibm\.data\.db2|^sqlsugar\.(?!dll$|xml$|pdb$)", re.I)


def check_sql_role(row, data, cache, output):
    def reject_driver(value):
        require(not OTHER_DRIVER.search(value), f"三库之外的驱动或旧依赖 {value}")

    require(int(row["version"].split(".")[-1]) > 2 and SQL_EDGES.items() <= row["dependencies"].items(),
            "Mit14 三库须换号并显式锁定 NoDrive 和驱动")
    files = list(output.glob("*.deps.json"))
    require(len(files) == 1, "三库入口须有唯一 deps.json")
    deps = read_json(files[0])
    target = ".NETCoreApp,Version=v10.0"
    require(deps["runtimeTarget"]["name"] == target and set(deps["targets"]) == {target}, "三库运行目标不符")
    graph = data["targets"]["net10.0"]
    runtime = deps["targets"][target]
    parent = f"{SUGAR}/{row['version']}"
    versions = SQL_EDGES | {"SystemCommon": "8.5.0", "Microsoft.Data.Sqlite.Core": "11.0.1", SUGAR: row["version"]}
    identities = {name.casefold(): f"{name}/{version}" for name, version in versions.items()}
    providers = {dll.casefold(): (dll, key) for dll, key in SQL_PROVIDERS.items()}
    for nodes, libraries in ((graph, data["libraries"]), (runtime, deps["libraries"])):
        require(SQL_EDGES.items() <= nodes[parent]["dependencies"].items()
                and nodes[NO_DRIVE]["dependencies"]["SystemCommon"] == "8.5.0", "三库依赖边不符")
        for name, version in versions.items():
            key = f"{name}/{version}"
            require(key in nodes and libraries.get(key, {}).get("type") == "package", f"三库缺少 {key}")
        for key in libraries.keys() | nodes.keys():
            name = key.split("/")[0]
            reject_driver(name)
            require(identities.get(name.casefold(), key) == key, f"三库身份漂移 {key}")
            item = nodes.get(key, {})
            for dep in item.get("dependencies", {}):
                reject_driver(dep)
            for asset in libraries.get(key, {}).get("files", []):
                reject_driver(Path(asset).name)
            for group in ("compile", "runtime", "runtimeTargets", "native"):
                for asset in item.get(group, {}):
                    dll = Path(asset.replace("\\", "/")).name
                    reject_driver(dll)
                    if dll.casefold() in providers:
                        expected, owner = providers[dll.casefold()]
                        # SystemCommon 只可作为还原候选，不能成为有效提供方。
                        candidate = nodes is graph and key == COMMON and group in ("compile", "runtime")
                        if expected == "SqlSugar.dll":
                            require(asset == SUGAR_DLL and group in ("compile", "runtime"), f"SqlSugar.dll 路径不符 {asset}")
                        require(dll == expected and (key == owner or candidate),
                                f"{key} 非核准提供方 {asset}")
    require(graph[NO_DRIVE]["dependencies"] == {"Newtonsoft.Json": "13.0.2", "SystemCommon": "8.5.0"}
            and graph[COMMON]["dependencies"] == {
                "Microsoft.Data.SqlClient": "5.2.2", "System.IdentityModel.Tokens.Jwt": "7.6.3"},
            "NoDrive 或 SystemCommon 传递边不符")
    for key, expected in SUGAR_ARCHIVES.items():
        name, version = key.lower().split("/")
        folder = cache / key.lower()
        archive = folder / f"{name}.{version}.nupkg"
        require(sha256(archive) == expected, f"{key} 归档摘要不符")
        with ZipFile(archive) as package:
            dll_hash = digest(package.read(SUGAR_DLL)).hexdigest()
        require(SUGAR_DLL in data["libraries"][key]["files"] and sha256(folder / SUGAR_DLL) == dll_hash,
                f"{key} 候选 DLL 不符")
        for group in ("compile", "runtime"):
            assets = set(graph[key][group])
            require(assets == {SUGAR_DLL} or key == COMMON and assets == {"lib/netstandard2.1/_._"},
                    f"{key} 候选资产不符")
        if key == NO_DRIVE:
            require(sha256(output / "SqlSugar.dll") == dll_hash, "SqlSugar.dll 输出摘要不符")
    require(set(runtime[NO_DRIVE]["runtime"]) == {SUGAR_DLL}
            and ("compile" not in runtime[NO_DRIVE] or set(runtime[NO_DRIVE]["compile"]) == {SUGAR_DLL})
            and runtime[NO_DRIVE]["runtime"][SUGAR_DLL]["assemblyVersion"] == "5.1.4.222"
            and not runtime[COMMON].get("runtime") and not runtime[COMMON].get("compile")
            and not any(nodes[key].get("runtimeTargets") for nodes in (graph, runtime) for key in SUGAR_ARCHIVES),
            "SqlSugar.dll 生效资产不符")
    for path in output.rglob("*"):
        reject_driver(path.name)
        if path.name.casefold() == "sqlsugar.dll":
            require(path == output / "SqlSugar.dll", f"重复 SqlSugar.dll {path}")
    for dll, owner in SQL_PROVIDERS.items():
        groups = graph[owner]["compile"], graph[owner]["runtime"], runtime[owner]["runtime"]
        require((output / dll).is_file() and all(any(Path(p).name == dll for p in group) for group in groups),
                f"缺少运行驱动 {dll}")


def verify_role(index, assets, roots, feed, cache, output, engine_feed=None, *, foundation=None, extra=None):
    rows = index["packages"]
    data = read_json(assets)
    require(index.get("mapperLine", "") in ("", "Mit14"), "未知的统一映射路线")
    if index.get("mapperLine") == "Mit14":
        check_mit_index(rows, data, foundation, extra, assets=assets, cache=cache, output=output)
        rows = rows | (extra or {})
    else:
        require(foundation is None and extra is None, "组合消费须显式选择 Mit14")
        require(rows.get(ENGINE, {}).get("version") != "14.0.2" and
                not any("-preview.local." in row["version"] for row in rows.values()), "本地集合须显式选择 Mit14")
    names = check_graph(data, rows, roots)
    require([Path(p) for p in data["packageFolders"]] == [cache], f"{assets} 缓存目录不符")
    if index.get("mapperLine") == "Mit14" and SUGAR in names:
        check_sql_role(rows[SUGAR], data, cache, output)
    result = {}
    for name in names:
        row = rows[name]
        version = row["version"]
        key = f"{name}/{version}"
        folder = cache / key.lower()
        meta = read_json(folder / ".nupkg.metadata")
        source = engine_feed if engine_feed and name in ("Du.AutoMapper", "Du.AutoMapper.Collection") else feed
        require(meta["source"] == str(source), f"{key} 实际源 {meta['source']}，预期 {source}")
        archive_path = folder / f"{name}.{version}.nupkg".lower()
        require(sha256(archive_path) == row["nupkg"]["sha256"], f"{key} 缓存归档摘要不符")
        with ZipFile(archive_path) as archive:
            spec = metadata(archive)
            require(spec.findtext("{*}id") == name and spec.findtext("{*}version") == version, f"{key} 身份不符")
            deps = spec.findall("{*}dependencies/{*}group/{*}dependency")
            require(len(deps) == len(row["dependencies"]) and
                    {d.get("id"): d.get("version") for d in deps} == row["dependencies"], f"{key} nuspec 依赖漂移")
            dll = row["dll"]["path"]
            expected = row["dll"]["sha256"]
            require(digest(archive.read(dll)).hexdigest() == expected and sha256(folder / dll) == expected
                    and sha256(output / Path(dll).name) == expected, f"{key} 归档、解压或输出 DLL 不符")
        result[key] = expected
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("preflight", help="在制包前核对版本、已占用记录与源码清单")
    for option in ("plan", "source", "ledger"):
        prepare.add_argument("--" + option, type=Path, required=True)
    prepare.add_argument("--feed", type=Path, action="append", required=True)
    verify = commands.add_parser("role", help="复核独立入口的 project.assets.json 和输出")
    for option in ("index", "assets", "feed", "cache", "output"):
        verify.add_argument("--" + option, type=Path, required=True)
    verify.add_argument("--engine-feed", type=Path, help="仅在映射引擎及集合使用独立源时指定")
    verify.add_argument("--root", action="append", required=True, help="入口及其应用工程直接引用的受控包，可重复")
    verify.add_argument("--foundation", type=Path, help="组合消费所用的冻结十三件索引")
    verify.add_argument("--overlay", type=Path, help="消费方另行核准的附加包与角色清单")
    verify.add_argument("--overlay-sha256", help="附加清单的独立摘要")
    verify.add_argument("--role", help="附加清单中的消费角色")
    for command in (prepare, verify):
        command.add_argument("--sha256", required=True, help="另行取得的计划或组合索引摘要")
    args = parser.parse_args()
    if args.action == "preflight":
        result = preflight(checked(args.plan, args.sha256), args.source, args.ledger, args.feed)
    else:
        index = checked(args.index, args.sha256)
        foundation = checked(args.foundation, FOUNDATION_SHA256)["packages"] if args.foundation else None
        extra = None
        if any(value is not None for value in (args.overlay, args.overlay_sha256, args.role)):
            require(args.overlay and args.overlay_sha256 and args.role and foundation, "附加清单参数不完整")
            extra = check_overlay(index["packages"], checked(args.overlay, args.overlay_sha256),
                                  args.sha256, args.role, args.root)
        result = verify_role(index, args.assets, args.root,
                             args.feed.resolve(), args.cache.resolve(), args.output,
                             args.engine_feed.resolve() if args.engine_feed else None, foundation=foundation, extra=extra)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (VerificationError, OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError) as exc:
        print(f"统一批次核验失败，{exc}", file=sys.stderr)
        sys.exit(1)
