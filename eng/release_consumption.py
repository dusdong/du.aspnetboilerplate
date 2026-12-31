"""逐包消费核验。调用方提供已核准清单及各受控包的公开签后摘要。"""
import json
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET

import component_106_probe as probe
from consume_106_ready import SQLITE, TEST_INPUTS
from existing_106_proof import now, write
from publish_106_stable import encoded
from verify import require, sha256
from verify_unified_consumer import check_graph, closure, exact_range


SCENARIOS = {
    "Du.Abp.RedisCache": "REDIS",
    "Du.Abp.Web.Common": "AJAX",
    "Du.Abp.Zero.Common": "TENANTS",
    "Du.AutoMapper.Collection": "COLLECTION",
    "Du.Abp.AspNetCore": "REQUEST",
    "Du.Abp.AutoMapper": "PROJECTION",
    "Du.Abp.EntityFrameworkCore": "ROLLBACK",
    "Du.Abp.Zero.Ldap": "LDAP",
    "Du.Abp.ZeroCore": "PERMISSIONS",
    "Du.Abp.Extension": "ROUNDING",
    "Du.Abp.HtmlSanitizer": "HTML",
    "Du.Abp.Serilog": "LOGGING",
    "Du.Abp.ZeroCore.EntityFrameworkCore": "FILTERS",
    "Du.Abp.ZeroCore.OpenIddict": "CLIENT",
    "Du.Abp.AspNetCore.OpenIddict": "PKCE",
    "Du.Abp.SqlSugar": "IDENTITY",
    "Du.Abp.Web.Extension": "DATE",
    "Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore": "PERSISTENCE",
    "Du.Abp.Infrastructure": "PAGING",
}
SOURCE = Path(__file__).with_name("ready-106") / "Single.cs"


def inputs(name, version, source):
    scenario = SCENARIOS[name]
    refs = {name: version}
    if scenario in {"ROLLBACK", "FILTERS", "PKCE", "PERSISTENCE"}:
        # 测试驱动的最低版本不在制包锁中，显式采用整线消费者实测的 SQLite 组合。
        refs.update({SQLITE: "10.0.16", "Microsoft.Data.Sqlite.Core": "11.0.1",
                     "SQLitePCLRaw.bundle_e_sqlite3": "3.0.5", "SQLitePCLRaw.core": "3.0.5"})
    if scenario == "PKCE":
        refs["OpenIddict.EntityFrameworkCore"] = "7.10.1"
    config = ET.Element("configuration")
    for key in ("packageSources", "fallbackPackageFolders", "packageSourceMapping"):
        ET.SubElement(ET.SubElement(config, key), "clear")
    # NU1102 记录源别名。仅官方源与 index_pending 的严格判据共用该名称。
    ET.SubElement(config.find("packageSources"), "add", key="nuget.org" if source == probe.NUGET else "verified",
                  value=source)
    project = ET.Element("Project", Sdk="Microsoft.NET.Sdk")
    properties = ET.SubElement(project, "PropertyGroup")
    for key, value in dict(TargetFramework="net10.0", OutputType="Exe", ImplicitUsings="enable",
                           UseAppHost="false", DefineConstants=scenario).items():
        ET.SubElement(properties, key).text = value
    group = ET.SubElement(project, "ItemGroup")
    for package, pin in refs.items():
        ET.SubElement(group, "PackageReference", Include=package, Version=f"[{pin}]")
    code = SOURCE.read_text()
    if scenario == "PKCE":
        shared = SOURCE.with_name("Scenarios.cs").read_text()
        helpers = shared[shared.index("    private static void Check"):shared.index("    public static async Task<object> Run")]
        helpers += shared[shared.index("    private sealed class TokenDb"):shared.rindex("}")]
        code = code.replace("    // TOKEN_METHODS", helpers.rstrip())
    return refs, {"NuGet.Config": ET.tostring(config), "Probe.csproj": ET.tostring(project),
                  "global.json": encoded(dict(sdk=dict(version=probe.SDK, rollForward="disable"))),
                  "Component.cs": code.encode()}


def inspect_graph(work, name, refs, rows, signed, source, external):
    cache = work / "cache"
    project = work / "probe"
    data = json.loads((project / "obj/project.assets.json").read_bytes())
    restore = data["project"]["restore"]
    require(set(restore["sources"]) == {source} and restore["configFilePaths"] == [str(project / "NuGet.Config")]
            and {Path(p) for p in data["packageFolders"]} == {cache} and restore["packagesPath"] == str(cache)
            and not restore.get("fallbackFolders") and not restore["frameworks"]["net10.0"].get("projectReferences"),
            f"{name} 还原源、回退、项目引用或缓存不符")
    direct = data["project"]["frameworks"]["net10.0"]["dependencies"]
    require(direct.keys() == refs.keys() and all(exact_range(direct[k]["version"], v) for k, v in refs.items()),
            f"{name} 入口或驱动错版")
    check_graph(data, rows, [name])
    graph = {}
    for key, node in data["targets"]["net10.0"].items():
        package, version = key.split("/")
        directory = cache / key.lower()
        filename = f"{package}.{version}.nupkg".lower()
        digest = sha256(directory / filename)
        expected = signed[package] if package in rows else external.get(filename)
        metadata = json.loads((directory / ".nupkg.metadata").read_bytes())
        require(digest == expected and metadata["source"] == source
                and metadata["contentHash"] == data["libraries"][key]["sha512"], f"{key} 归档或来源不符")
        if package in rows:
            dll = rows[package]["dll"]
            require(dll["path"] in node["compile"] and sha256(directory / dll["path"]) == dll["sha256"],
                    f"{key} 编译或缓存资产不符")
        graph[key] = dict(sha256=digest, dependencies=node.get("dependencies", {}))
    return write(work / "graph.json", encoded(graph))


def inspect_run(work, name, rows, required):
    runtime = json.loads((work / "execution.json").read_bytes())
    scenario = SCENARIOS[name]
    require(runtime["scenario"] == scenario and runtime["call"], f"{name} 缺少对应场景的调用结果")
    output = work / probe.OUT
    loaded = {}
    for dep in required:
        asset = rows[dep]["dll"]
        path = output / Path(asset["path"]).name
        require(sha256(path) == asset["sha256"], f"{dep} 输出 DLL 不符")
        instances = [entry for entry in runtime["loaded"] if entry["name"] == path.stem]
        if instances or dep == name:
            require(len(instances) == 1 and instances[0]["context"] == "Default"
                    and instances[0]["path"] == str(path) and instances[0]["sha256"] == asset["sha256"],
                    f"{dep} 缺实际加载或程序集不符")
            loaded[dep] = asset["sha256"]
    return dict(scenario=scenario, loaded=loaded, call=runtime["call"], sdk=probe.SDK,
                runtime=runtime["runtime"], os=runtime["os"], arch=runtime["arch"])


class IndexPending(RuntimeError):
    """公开源尚未列出已查到的目标版本。"""


def index_pending(raw, name, version):
    errors = [line for line in raw.decode(errors="replace").splitlines() if "error" in line.lower()]
    return (len(errors) == 2
            and errors[0].endswith(f" : error NU1102: Unable to find package {name} with version (= {version})")
            and re.search(r" : error NU1102:\s+- Found \d+ version\(s\) in nuget\.org \[ Nearest version: \S+ \]$",
                          errors[1]) is not None)


def consume(item, items, work, signed, *, external, isolated_feed=None, check=None):
    """只接受主件。隔离时用平面源和本地候选摘要，结果不能用于关闭公开消费。"""
    name, version = item["packageId"], item["version"]
    require(item["kind"] == "main" and name in SCENARIOS and item in items, "未核准的消费入口")
    rows = {i["packageId"]: dict(version=i["version"], dll=i["asset"],
                                dependencies={k: v["version"] for k, v in i["nuspec"]["dependencies"].items()})
            for i in items if i["kind"] == "main"}
    required = closure(rows, [name])
    require(required <= signed.keys(), f"{name} 缺归档核验 {sorted(required - signed.keys())}")
    source = probe.NUGET if isolated_feed is None else str(isolated_feed.resolve(strict=True))
    work = work.resolve()
    work.mkdir(mode=0o700)
    for sub in ("home", "tmp", "cache", "http", "probe"):
        (work / sub).mkdir()
    refs, files = inputs(name, version, source)
    for filename, raw in files.items():
        write(work / "probe" / filename, raw)
    dotnet = shutil.which("dotnet")
    require(dotnet and Path(dotnet).is_absolute(), "未找到 dotnet")
    config = probe.commands(work)
    for stage, args in config["steps"].items():
        if check:
            check()
        if stage == "restore":
            for folder in ("cache", "http"):
                probe.check_empty(work / folder)
        start = now().isoformat()
        log = work / f"{stage}.log"
        with log.open("xb") as stream:
            result = subprocess.run([dotnet, *args], cwd=config["cwd"], env=config["env"],
                                    stdout=stream, stderr=subprocess.STDOUT, timeout=180)
        data = dict(exitCode=result.returncode, startedUtc=start, finishedUtc=now().isoformat(), logSha256=sha256(log))
        raw = log.read_bytes()
        if stage == "restore" and result.returncode and isolated_feed is None and index_pending(raw, name, version):
            raise IndexPending(f"{name} {version} 公开还原索引尚未同步")
        probe.check_step(stage, data, raw)
        if stage == "restore":
            graph_sha = inspect_graph(work, name, refs, rows, signed, source, external | TEST_INPUTS)
    receipt = dict(status="verified" if isolated_feed is None else "isolated", packageId=name, version=version,
                   graphSha256=graph_sha, **inspect_run(work, name, rows, required))
    write(work / "receipt.json", encoded(receipt))
    return receipt
