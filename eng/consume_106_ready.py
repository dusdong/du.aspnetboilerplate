#!/usr/bin/env python3
"""10.6 整线纯包消费。run 和 replay 只用本地候选，public 使用已验结果和 nuget.org。"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256 as digest
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import verify_106_signed_consumption as signed
from prepare_106_stable_packages import FINAL_MANIFEST_SHA, TELEMETRY
from release_contract import Blocked
from verify import VerificationError, read_json, require, sha256
from verify_unified_consumer import ENGINE, check_graph, check_pruned_options, checked, controlled, metadata

REVISION = "1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae"
LOCK = "845ebfe710d5ad9c9d30924470aca6e9c5048ae0516b4c4c9356a8e4ac566299"
HERE = Path(__file__).resolve().parent
NUGET = "https://api.nuget.org/v3/index.json"
# 与制包锁分开。仅探针使用这三份归档。
TEST_INPUTS = {
    "hangfire.inmemory.1.0.0.nupkg": "9f0302b4d9764c426252b1b4ec42044194bc79f6fbff488d80c6bcdebb8f493a",
    "microsoft.entityframeworkcore.sqlite.10.0.16.nupkg": "9fb679b6c70d3f5f98156b622fd757ec7313be0461b05d1692fd73eb5d7324c3",
    "microsoft.entityframeworkcore.sqlite.core.10.0.16.nupkg": "b265174fe14b5e35cb3cd3522147f80c48813cfe689b111774b1b68d533515bd",
}
SQLITE = "Microsoft.EntityFrameworkCore.Sqlite"
COMMON = ["-nr:false", "-m:1", "-p:UseSharedCompilation=false", "-p:ImportDirectoryBuildProps=false",
          "-p:ImportDirectoryBuildTargets=false", "-p:ImportDirectoryPackagesProps=false",
          "-p:DisableImplicitNuGetFallbackFolder=true", "-p:NuGetAudit=false"]


def probe_source():
    source = (signed.TOOLS / "Probe.cs").read_text()
    require(source.count("var natural =") == source.count("jobSpans, loaded") == 1, "原探针结构变化")
    return source.replace("var natural =", "var scenarios = await Scenarios.Run(mapper);\nvar natural =").replace(
        "jobSpans, loaded", "jobSpans, scenarios, pid = Environment.ProcessId, loaded")


def prepare(args, work):
    base = signed.receive(args.final, FINAL_MANIFEST_SHA)["packages"]
    revision = signed.receive(args.revision, REVISION)
    rows = revision["packages"]
    require([n for n in rows if base[n] != rows[n]] == [TELEMETRY], "观测以外的输入漂移")
    feed, mirror = work / "feed", work / "external"
    feed.mkdir()
    mirror.mkdir()
    for name, row in rows.items():
        root = args.revision if name == TELEMETRY else args.final
        source = root / row["nupkg"]["path"]
        copy = feed / source.name
        shutil.copyfile(source, copy)
        require(sha256(copy) == row["nupkg"]["sha256"], f"{name} 入选归档不符")
    lock = revision["inputs"]["external"]
    for filename, expected in (lock | TEST_INPUTS).items():
        source = (args.drivers if filename in TEST_INPUTS else args.external) / filename
        copy = mirror / filename
        shutil.copyfile(source, copy)
        require(sha256(copy) == expected, f"{filename} 测试依赖或镜像不符")
    prepare_project(work, rows)
    return rows, lock


def prepare_project(work, rows, scope_sha=None):
    project = work / "probe"
    signed.portable(project, rows)
    tree = ET.parse(project / "Probe.csproj.in")
    ET.SubElement(tree.find("ItemGroup"), "PackageReference", Include=SQLITE, Version="[10.0.16]")
    tree.write(project / "Probe.csproj", encoding="utf-8")
    # 沿用签后工具的原探针和断言。扩展场景要在补载前执行并一起写入回执。
    (project / "Probe.cs").write_text(probe_source())
    shutil.copyfile(HERE / "ready-106/Scenarios.cs", project / "Scenarios.cs")
    config = project / "NuGet.Config"
    inputs = dict(baseline=FINAL_MANIFEST_SHA, revision=REVISION, lock=LOCK, drivers=TEST_INPUTS)
    if scope_sha is None:
        signed.config(config, work / "feed", work / "external", rows)
        config.write_text(config.read_text().replace('key="signed"', 'key="local"'))
    else:
        inputs["scopeSha256"] = scope_sha
        config.write_text('<configuration><packageSources><clear/>'
                          f'<add key="nuget.org" value="{NUGET}"/></packageSources>'
                          '<fallbackPackageFolders><clear/></fallbackPackageFolders></configuration>')
    inputs["project"] = {f.name: sha256(f) for f in sorted(project.iterdir())}
    signed.write_json(work / "sources.json", inputs)


def execute(work, rows, lock, downloads=None):
    for leaf in ("home", "tmp", "cache"):
        (work / leaf).mkdir()
    project = work / "probe"
    dotnet = shutil.which("dotnet")
    require(dotnet, "未找到 dotnet")
    env = dict(HOME=str(work / "home"), DOTNET_CLI_HOME=str(work / "home"), TMPDIR=str(work / "tmp"),
               NUGET_PACKAGES=str(work / "cache"), PATH=str(Path(dotnet).parent) + os.pathsep + os.defpath,
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_NOLOGO="1", DOTNET_PROCESSOR_COUNT="2",
               MSBUILDDISABLENODEREUSE="1", DOTNET_EnableDiagnostics="0", NUGET_CERT_REVOCATION_MODE="offline",
               DOTNET_CLI_UI_LANGUAGE="en-US", LANG="en_US.UTF-8")
    common = COMMON
    if downloads is not None:
        common = [arg for arg in COMMON if arg != "-p:NuGetAudit=false"]
        env.pop("NUGET_CERT_REVOCATION_MODE")
        env["NUGET_HTTP_CACHE_PATH"] = str(work / "http")
    steps = {
        "sdk": ["--version"],
        "restore": ["restore", "Probe.csproj", "--configfile", "NuGet.Config", "--no-http-cache", "--packages",
                    str(work / "cache"), *common],
        "build": ["build", "Probe.csproj", "-c", "Release", "--no-restore", *common],
        "run": ["bin/Release/net10.0/Probe.dll", str(work / "receipt.json")],
    }
    signed.write_json(work / "commands.json", dict(cwd=str(project), env=env, dotnet=dotnet, commands=steps))
    for name, args in steps.items():
        log = work / f"{name}.log"
        stamp = datetime.now(timezone.utc).isoformat()
        start = time.monotonic()
        with log.open("xb") as stream:
            result = subprocess.run([dotnet, *args], cwd=project, env=env, stdout=stream,
                                    stderr=subprocess.STDOUT, timeout=150)
        signed.write_json(work / f"{name}.json", dict(startedUtc=stamp, exitCode=result.returncode,
                          seconds=round(time.monotonic() - start, 3), logSha256=sha256(log)))
        require(result.returncode == 0, f"{name} 退出码 {result.returncode}，详见 {log.name}")
        if name == "sdk":
            require(log.read_text().strip() == signed.SDK, "SDK 不符")
        require(not re.search(r"\bNU\d{4}\b|OTLP traces 导出失败", log.read_text()), f"{name} 日志含异常")
        if name == "restore":
            restored = inspect_restore(work, rows, lock, downloads)
    return inspect_run(work, rows, lock, downloads, restored)


def run(args):
    work = args.work.resolve()
    work.mkdir(mode=0o700)
    rows, lock = prepare(args, work)
    report = execute(work, rows, lock)
    validate(report, rows)
    path = work / "report.json"
    signed.write_json(path, report)
    print(sha256(path))


def public_downloads(audit, report):
    from release_delivery import scope, summarize
    verified, missing = summarize(scope.candidate(audit), report)
    scope.require(not missing, f"公开实物尚缺 {len(missing)} 项，不启动整线还原")
    return {v["packageId"]: v["signedMainSha256"] for v in verified if v["kind"] == "main"}


def public(args):
    from release_readiness import audit_materials
    audit = audit_materials(args.final, args.revision, args.versions)
    downloads = public_downloads(audit, checked(args.report, args.sha256))
    revision = signed.receive(args.revision, REVISION)
    rows = revision["packages"]
    work = args.work.resolve()
    work.mkdir(mode=0o700)
    prepare_project(work, rows, args.sha256)
    report = execute(work, rows, revision["inputs"]["external"], downloads)
    validate(report, rows, downloads, args.sha256)
    path = work / "report.json"
    signed.write_json(path, report)
    print(sha256(path))


# 固定 187 个实际解析结果（ID、版本、来源角色、归档 SHA-256 与全部依赖），不替换制包锁。
GRAPH_SHA256 = "2fc7933af9efa4cbe73ac06e72ed42252531d7496e056e40ef8ad0bc65f9989b"
PROBES_SHA256 = "206594412fe34f97c38f4dcb1b4aaa4488a15083affb2081930034c836581a11"
PROBES = signed.UPDATED | signed.DRIVERS | {
    "OpenTelemetry.Instrumentation.Hangfire": "1.22.0-beta.1", "Hangfire.Core": "1.8.25",
    "Microsoft.EntityFrameworkCore.Sqlite.Core": "10.0.16",
}
LIMITS = [
    "未签定稿与观测修订，加已签复用引擎。未验签、未验证公开源或生产宿主。",
    "Redis 仅替代 IDatabase，未连真实服务。邮件只作内存转换，LDAP 只核设置，SqlSugar 只核映射属性。",
    "SQLite 内存库验证事务及 Zero 租户、用户与权限记录过滤，未验权限管理器或 SQL Server 实库。",
    "OpenIddict 仅回环合成主体、ABP 声明处理及独立 EF 存储，未验外部登录或正式密钥。",
    "SignalR 断开后主动重新连接，未验自动重试、跨进程或生产网络。",
]
PUBLIC_LIMITS = ["已验签后主包的公开还原及组合调用。未验生产宿主、迁移或回退。", *LIMITS[1:]]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check_behavior(value):
    expected = {
        "completed": 1, "tenants": [1, 2], "adapted": 7, "cache": "n:Local,c:probe-key",
        "output": ["INFO probe", "INFO HttpRequestCompleted"], "rounded": 1.24, "job": 42,
        "extensions": {"ldap": 7, "pageSize": "20", "mime": "probe", "year": 2026, "identity": False},
        "web": {"state": "active", "tokens": [302, 200, 200], "connections": 2},
    }
    require(canonical(value.get("scenarios")) == canonical(expected), "扩展调用缺失或断言不符")
    require(value.get("job") is True and value.get("Id") == 2 and value.get("mapped") == 3
            and value.get("cleaned") == ["<b>ok</b>child", "<b>ok</b>"]
            and type(value.get("jobSpans")) is int and value["jobSpans"] == 1,
            "查询、映射、清洗或作业插桩结果不符")
    require(all(s in value.get("sql", "") for s in ("ORDER BY [r].[Name], [r].[Id] DESC", "OFFSET ", "FETCH NEXT ")),
            "查询投影缺少翻译结果")


def check_graph_record(graph, rows, downloads=None):
    edges = 0
    baseline = graph
    if downloads is not None:
        # 只在比对原依赖图时还原其来源角色和签前值。报告始终记录实际来源与签后摘要。
        baseline = {}
        for key, item in graph.items():
            name = key.split("/")[0]
            require(item["source"] == NUGET and (name not in rows or item["sha256"] == downloads[name]),
                    f"{key} 公开来源或归档摘要不符")
            baseline[key] = (item | dict(source="feed", sha256=rows[name]["nupkg"]["sha256"])
                             if name in rows else item | dict(source="external"))
    for name, row in rows.items():
        key = f"{name}/{row['version']}"
        require(key in graph, f"缺少实包 {key}")
        item = baseline[key]
        require(item["source"] == "feed" and item["sha256"] == row["nupkg"]["sha256"],
                f"{key} 来源或归档摘要不符")
        declared = row["dependencies"].copy()
        # 原声明保留。唯一裁剪边由 check_pruned_options 另核平台声明与实际提供者。
        if name == ENGINE:
            declared.pop("Microsoft.Extensions.Options")
        require(item["dependencies"] == declared, f"{key} 实际依赖与声明不符")
        for target, version in declared.items():
            if controlled(target):
                require(target in rows and version == f"[{rows[target]['version']}]", f"{key} -> {target} {version}")
                edges += 1
    require(len(rows) == 27 and edges == 40, "受控包或内部依赖数不符")
    require(digest(canonical(baseline).encode()).hexdigest() == GRAPH_SHA256, "实际解析图、来源或摘要漂移")
    return edges


def inspect_restore(work, rows, lock, downloads):
    project = work / "probe"
    cache = work / "cache"
    data = read_json(project / "obj/project.assets.json")
    restore = data["project"]["restore"]
    sources = {NUGET} if downloads is not None else {str(work / p) for p in ("feed", "external")}
    require(set(restore["sources"]) == sources
            and {Path(p) for p in data["packageFolders"]} == {cache}
            and restore["packagesPath"] == str(cache) and not restore.get("fallbackFolders")
            and restore["configFilePaths"] == [str(project / "NuGet.Config")], "还原源、缓存或配置不符")
    graph = data["targets"]["net10.0"]
    require(not restore["frameworks"]["net10.0"].get("projectReferences")
            and all(v["type"] == "package" for v in graph.values()), "禁止工程替代")
    check_graph(data, rows, rows)
    require(all(f"{n}/{v}" in graph for n, v in PROBES.items()), "探针依赖错版")
    records = {}
    external = lock | TEST_INPUTS
    for key, item in graph.items():
        name, version = key.split("/")
        directory = cache / key.lower()
        filename = f"{name}.{version}.nupkg".lower()
        archive = directory / filename
        source = "feed" if name in rows else "external"
        original = Path(rows[name]["nupkg"]["path"]).name if name in rows else filename
        checksum = sha256(archive)
        meta = read_json(directory / ".nupkg.metadata")
        if downloads is None:
            require(checksum == sha256(work / source / original), f"{key} 本地归档不符")
            origin = str(work / source)
        else:
            origin = source = NUGET
        require(meta["source"] == origin and meta["contentHash"] == data["libraries"][key]["sha512"],
                f"{key} 缓存或来源不符")
        if name not in rows:
            require(checksum == external.get(filename), f"{key} 未登记第三方输入")
        records[key] = {"sha256": checksum, "source": source, "dependencies": item.get("dependencies", {})}
    return data, records, check_graph_record(records, rows, downloads)


def inspect_run(work, rows, lock, downloads=None, restored=None):
    project = work / "probe"
    cache = work / "cache"
    output = project / "bin/Release/net10.0"
    assets = project / "obj/project.assets.json"
    data, records, edges = restored or inspect_restore(work, rows, lock, downloads)
    deps = read_json(output / "Probe.deps.json")
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    graph = data["targets"]["net10.0"]
    require({k for k, v in deps["libraries"].items() if v["type"] == "package"} == set(graph), "deps 包集合不符")
    check_pruned_options(data, rows, assets, cache, output)
    expected, packages, probes = {}, {}, {}
    for key, item in graph.items():
        require(deps["libraries"][key]["sha512"] == "sha512-" + data["libraries"][key]["sha512"],
                f"{key} deps 摘要不符")
        name, version = key.split("/")
        if name not in rows and name not in PROBES:
            continue
        directory = cache / key.lower()
        archive = directory / f"{name}.{version}.nupkg".lower()
        with ZipFile(archive) as package:
            spec = metadata(package)
            require(spec.findtext("{*}id") == name and spec.findtext("{*}version") == version,
                    f"{key} 归档身份不符")
            if name in rows:
                row = rows[name]
                declared = {e.attrib["id"]: e.attrib["version"] for e in spec.findall(".//{*}dependency")}
                require(declared == row["dependencies"], f"{key} nuspec 依赖不符")
                dll = row["dll"]["path"]
                require(dll in item["compile"], f"{key} 编译资产缺失")
            else:
                dll, = [p for p in item["runtime"] if p.endswith(".dll")]
            require(dll in item["runtime"] and dll in target[key]["runtime"], f"{key} 运行资产不符")
            h = digest(package.read(dll)).hexdigest()
        basename = Path(dll).name
        require(sha256(directory / dll) == h == sha256(output / basename), f"{key} DLL 缓存或输出漂移")
        require(basename not in expected, f"{key} 重复提供 {basename}")
        expected[basename] = h
        if name in PROBES:
            probes[name] = h
    runtime = read_json(work / "receipt.json")
    signed.check_runtime(runtime, expected, output)
    natural = {a["name"]: a for a in runtime["loaded"] if a["natural"] is True}
    require(all(Path(k).stem in natural for k in expected), "目标程序集仅经补载")
    require(natural["Probe"]["sha256"] == sha256(output / "Probe.dll")
            and natural["Probe"]["path"] == str(output / "Probe.dll"), "入口实载不符")
    for name, row in rows.items():
        asset = row["dll"]["path"]
        assembly = natural[Path(asset).stem]
        packages[name] = dict(version=row["version"], sha256=records[f"{name}/{row['version']}"]["sha256"], asset=asset,
                              dllSha256=assembly["sha256"], context=assembly["context"], natural=assembly["natural"],
                              identity=assembly["identity"], output="bin/Release/net10.0/" + Path(asset).name)
    sources = read_json(work / "sources.json")
    require(sources["project"] == {n: sha256(project / n) for n in PROJECT_FILES}, "还原后探针输入变化")
    steps = {}
    for stage in ("sdk", "restore", "build", "run"):
        steps[stage] = read_json(work / f"{stage}.json")
        log = work / f"{stage}.log"
        require(steps[stage]["logSha256"] == sha256(log) and steps[stage]["exitCode"] == 0
                and not re.search(r"\bNU\d{4}\b|OTLP traces 导出失败", log.read_text()), f"{stage} 回执或日志异常")
    require((work / "sdk.log").read_text().strip() == signed.SDK, "SDK 不符")
    mode = "local" if downloads is None else "public"
    return dict(schema=f"{mode}-consumption-106/v1", scope=mode, inputs=sources, sdk=signed.SDK,
                platform={k: runtime[k] for k in ("os", "arch", "runtime", "pid")}, steps=steps, graph=records,
                controlledEdges=edges, packages=packages, probes=probes,
                behavior={k: runtime[k] for k in ("Id", "sql", "cleaned", "mapped", "job", "jobSpans", "scenarios")},
                artifacts={str(p.relative_to(work)): sha256(p) for p in (
                    assets, output / "Probe.deps.json", output / "Probe.dll", work / "receipt.json",
                    work / "commands.json")}, limits=LIMITS if downloads is None else PUBLIC_LIMITS)


PROJECT_FILES = {"Probe.cs", "Probe.csproj.in", "Probe.csproj", "Scenarios.cs", "NuGet.Config",
                 "global.json", "assemblies.txt"}
ARTIFACTS = {"probe/obj/project.assets.json", "probe/bin/Release/net10.0/Probe.deps.json",
             "probe/bin/Release/net10.0/Probe.dll", "receipt.json", "commands.json"}


def check_digests(records, keys, label):
    require(records.keys() == keys and all(re.fullmatch("[a-f0-9]{64}", h) for h in records.values()),
            f"{label} 摘要不完整")


def validate(report, rows, downloads=None, scope_sha=None):
    mode = "local" if downloads is None else "public"
    require(report["schema"] == f"{mode}-consumption-106/v1" and report["scope"] == mode
            and report["limits"] == (LIMITS if downloads is None else PUBLIC_LIMITS)
            and report["sdk"] == signed.SDK, "范围、SDK 或限制不符")
    inputs = report["inputs"]
    if downloads is not None:
        require(scope_sha and inputs.get("scopeSha256") == scope_sha, "公开结果摘要不符")
    require(inputs["baseline"] == FINAL_MANIFEST_SHA and inputs["revision"] == REVISION
            and inputs["lock"] == LOCK and inputs["drivers"] == TEST_INPUTS, "消费输入漂移")
    project = inputs["project"]
    check_digests(project, PROJECT_FILES, "探针")
    require(project["Scenarios.cs"] == sha256(HERE / "ready-106/Scenarios.cs")
            and project["Probe.cs"] == digest(probe_source().encode()).hexdigest(), "探针程序变化")
    check_digests(report["artifacts"], ARTIFACTS, "原件")
    check_digests(report["probes"], PROBES.keys(), "实载第三方")
    require(digest(canonical(report["probes"]).encode()).hexdigest() == PROBES_SHA256, "实载第三方 DLL 漂移")
    platform = report["platform"]
    require(type(platform["pid"]) is int and platform["pid"] > 0 and platform["runtime"].startswith(".NET 10.")
            and platform["arch"] and platform["os"], "运行环境不完整")
    require(report["steps"].keys() == {"sdk", "restore", "build", "run"}, "缺少消费步骤")
    for step, row in report["steps"].items():
        require(type(row["exitCode"]) is int and row["exitCode"] == 0 and row["seconds"] >= 0
                and datetime.fromisoformat(row["startedUtc"]).tzinfo
                and re.fullmatch("[a-f0-9]{64}", row["logSha256"]), f"{step} 缺失成功证据")
    require(check_graph_record(report["graph"], rows, downloads) == report["controlledEdges"], "受控边不符")
    require(report["packages"].keys() == rows.keys(), "缺少受控包实载")
    for name, row in rows.items():
        actual = report["packages"][name]
        dll = Path(row["dll"]["path"])
        expected = row["nupkg"]["sha256"] if downloads is None else downloads[name]
        require(actual["version"] == row["version"] and actual["sha256"] == expected
                and actual["asset"] == row["dll"]["path"] and actual["dllSha256"] == row["dll"]["sha256"]
                and actual["natural"] is True and actual["context"] == "Default"
                and actual["identity"].startswith(dll.stem + ", Version=")
                and actual["output"] == "bin/Release/net10.0/" + dll.name, f"{name} 实载与归档不符")
    check_behavior(report["behavior"])
    require(set(report) == {"schema", "scope", "inputs", "sdk", "platform", "steps", "graph", "controlledEdges",
                            "packages", "probes", "behavior", "artifacts", "limits"}, "消费报告含额外字段")


def verify_report(path: Path, expected_sha256: str, rows: dict) -> dict:
    """只读核对独立固定的报告。rows 须来自调用方已核定稿和独立修订，原件另以 replay 复算。"""
    require(path.is_file() and not path.is_symlink(), "消费报告必须为普通文件")
    raw = path.read_bytes()
    require(digest(raw).hexdigest() == expected_sha256, "消费报告独立摘要不符")
    try:
        report = json.loads(raw)
        validate(report, rows)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise VerificationError(f"消费报告字段缺失或格式不符 ({type(error).__name__})") from error
    return report


def replay(args):
    work = args.work.resolve()
    data = signed.receive(args.revision, REVISION)
    rows = data["packages"]
    report = verify_report(work / "report.json", args.sha256, rows)
    require(report == inspect_run(work, rows, data["inputs"]["external"]), "消费报告与本地原件不符")
    print("本地候选消费原件一致，未验证公开源。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for handler in (run, replay, public):
        cmd = commands.add_parser(handler.__name__)
        cmd.set_defaults(handler=handler)
        for name in ("work", "revision"):
            cmd.add_argument("--" + name, type=Path, required=True)
        if handler == run:
            for name in ("final", "external", "drivers"):
                cmd.add_argument("--" + name, type=Path, required=True)
        else:
            cmd.add_argument("--sha256", required=True)
            if handler == public:
                for name in ("final", "versions", "report"):
                    cmd.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        args.handler(args)
    except (Blocked, VerificationError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
