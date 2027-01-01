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
from verify_unified_consumer import check_graph, check_reachable, closure, exact_range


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


def _main_graph(cli, expected, signed):
    """冻结图给出完整依赖和外部锁，仅将受控包的签前摘要替换为实测签后摘要。"""
    assets = json.loads((cli.work / "obj/project.assets.json").read_bytes())
    restore = assets["project"]["restore"]
    source, = map(str, cli.sources.values())
    require(set(restore["sources"]) == {source} and restore["configFilePaths"] == [str(cli.config)]
            and not restore.get("fallbackFolders") and not restore["frameworks"]["net10.0"].get("projectReferences")
            and {Path(p) for p in assets["packageFolders"]} == {cli.cache}
            and restore["packagesPath"] == str(cli.cache), "还原源、回退或缓存不符")
    graph = assets["targets"]["net10.0"]
    require(set(assets["targets"]) == {"net10.0"} and graph.keys() == expected.keys()
            and {k for k, v in expected.items() if v["source"] == "feed"} == signed.keys(), "消费闭包不符")
    result = {}
    for key, node in graph.items():
        package, version = key.split("/")
        directory = cli.cache / key.lower()
        filename = f"{package}.{version}.nupkg".lower()
        checksum = sha256(directory / filename)
        metadata = json.loads((directory / ".nupkg.metadata").read_bytes())
        require(node["type"] == "package" and node.get("dependencies", {}) == expected[key]["dependencies"]
                and checksum == signed.get(key, expected[key]["sha256"]) and metadata["source"] == source
                and metadata["contentHash"] == assets["libraries"][key]["sha512"], key + " 还原包或依赖不符")
        result[key] = checksum
    return result


def _probe_inputs(work, proof, targets):
    """预检固定工程与选择范围，受信探针和测试驱动另行绑定。"""
    import release_scenarios as scenarios

    root = Path(__file__).resolve().parents[1]
    require((work / "Program.cs").read_bytes() == scenarios.probe(root, targets), "消费场景与受信探针不符")
    sources = {"external": {}, "drivers": {}, "feed": {}}
    for key, row in proof["graph"].items():
        sources[row["source"]][(key.replace("/", ".") + ".nupkg").lower()] = row["sha256"]
    drivers, refs = scenarios.drivers(root, targets, sources["external"])
    require(drivers == sources["drivers"], "测试驱动来源或摘要不符")
    project = ET.parse(work / "Probe.csproj")
    references = project.findall(".//PackageReference")
    direct = {item.get("Include"): item.get("Version") for item in references}
    require(len(direct) == len(references), "消费工程重复引用")
    controlled = {t["packageId"] for t in targets}
    require({k: v for k, v in direct.items() if k not in controlled} == {k: f"[{v}]" for k, v in refs.items()},
            "测试驱动直接引用不符")


def _resolved_assets(cli, assets, deps, frozen, tfm):
    """核对实际直接引用和依赖路径。共享框架消解的运行资产必须有本次构建冲突记录。"""
    project = ET.parse(cli.work / "Probe.csproj")
    direct = {r.get("Include"): r.get("Version") for r in project.iter("PackageReference")}
    refs = assets["project"]["frameworks"][tfm]["dependencies"]
    nodes = assets["targets"][tfm]
    check_reachable(assets, nodes, refs)
    require(refs.keys() == direct.keys(), "消费还原入口不符")
    conflicts = (cli.work / "conflicts.txt").read_text().splitlines()
    for key, row in frozen.items():
        name, version = key.split("/")
        if name in direct:
            require(direct[name] == f"[{version}]" and refs[name]["target"] == "Package"
                    and refs[name]["version"] == f"[{version}, {version}]", name + " 消费引用版本不符")
        if row["inDeps"]:
            require(deps["libraries"][key]["sha512"] == "sha512-" + assets["libraries"][key]["sha512"],
                    key + " 运行依赖摘要不符")
        else:
            paths = nodes[key].get("runtime", {})
            require(paths and all(str(cli.cache / key.lower() / p) in conflicts for p in paths),
                    key + " 缺少运行资产冲突记录")


def _evaluated_run(cli, output, proof, targets, graph, signed, explicit, *, saved=None):
    """签后与回退共用冻结资产身份，兼容映射资产与消费工程使用不同 TFM。"""
    import release_scenarios as scenarios
    from release_local import TFM, asset
    from release_verify import outputs

    work = cli.work
    assets = json.loads((work / "obj/project.assets.json").read_bytes())
    deps = json.loads((output / "Probe.deps.json").read_bytes())
    require({k for k, v in deps["libraries"].items() if v["type"] == "package"}
            == {k for k, v in proof["graph"].items() if v["inDeps"]}, "运行依赖图不符")
    _resolved_assets(cli, assets, deps, proof["graph"], TFM)
    versions = dict(key.split("/") for key in signed)
    require(len(versions) == len(signed) == len(targets), "消费包版本重复或缺失")
    rows, archives = {}, {}
    for target in targets:
        name = target["packageId"]
        row = rows[name] = dict(assemblyName=target["assembly"], version=versions[name], frameworks=[target["tfm"]])
        key = name + "/" + row["version"]
        require(asset(row, "dll") in assets["targets"][TFM][key]["compile"], key + " 编译资产不符")
        path = cli.cache / key.lower() / (key.replace("/", ".") + ".nupkg").lower()
        archives[name] = path.read_bytes()
    expected, symbols = outputs(cli, output, deps["targets"][deps["runtimeTarget"]["name"]], rows,
                                archives, main=True, copy_symbols=explicit)
    pins = {r["name"]: r["sha256"] for r in proof["runtime"]["loaded"] if r["name"] != "Probe"}
    require(expected == pins | {"Probe": expected["Probe"]} and symbols == proof["symbols"],
            "签后实载资产或符号复制与预检不符")
    if saved is None:
        cli.run("run", output / "Probe.dll")
    actual = scenarios.runtime(work, output, expected)
    details = dict(pid=actual["pid"], loaded=expected, symbols=symbols, graph=graph,
                   commands=cli.commands if saved is None else saved["commands"], runtimeSha256=sha256(work / "runtime.json"))
    return cli, output, expected, details


def _debug_receipts(work, sessions, expected, points, explicit):
    """离线复读两次 DAP 消息，按模块、文档、行及同次进程核命中。"""
    import release_main_debug as debug
    import release_scenarios as scenarios

    app = work / "app"
    warm = scenarios.runtime(work, app, expected)
    loaded = json.loads((work / "runtime.json").read_bytes())["loaded"]
    require([r["session"] for r in sessions] == ["cold", "warm"], "断点会话不完整")
    for session in sessions:
        label = session["session"]
        trace = work / (label + ".jsonl")
        receipt = work / ("cold.json" if label == "cold" else "runtime.json")
        require(sha256(trace) == session["traceSha256"] and sha256(receipt) == session["runtimeSha256"],
                "调试回执摘要不符")
        messages = [json.loads(line) for line in trace.read_bytes().splitlines()]
        actual = json.loads(receipt.read_bytes())
        pid = session["pid"]
        require([e["body"]["systemProcessId"] for e in messages if e.get("event") == "process"] == [pid]
                and [e["body"]["exitCode"] for e in messages if e.get("event") == "exited"] == [0]
                and actual["pid"] == pid and (label == "cold" or warm["pid"] == pid), "调试进程不符")
        require(actual["loaded"] == loaded, "两次调试实载不符")
        stops = [e["body"]["reason"] for e in messages if e.get("event") == "stopped"]
        stacks = [e["body"]["stackFrames"] for e in messages
                  if e.get("type") == "response" and e.get("command") == "stackTrace"]
        require(all(stacks), "调试栈缺失")
        frames = [s[0] for s in stacks]
        hits = session["hits"]
        modules = debug._modules(app, messages, points, hits, explicit)
        require(modules == session["modules"] and len(frames) == len(hits)
                and stops == ["breakpoint"] * len(hits), "调试命中不符")
        for name, frame in zip(hits, frames):
            require(frame["moduleId"] == modules[name]["moduleId"] and frame["line"] == points[name]["line"]
                    and frame["source"]["path"] == points[name]["document"], name + " 断点来源不符")


def replay_main(folder, proof, checks, consumer, debugger):
    """复用签后消费的实际检查，仅从验收原件读取，不访问源或执行工具。"""
    from types import SimpleNamespace
    from release_local import TFM
    from release_publish import receipts

    targets = proof["checks"]["coverage"]
    points = {name: point for row in checks for name, point in row["breakpoints"].items()}
    require(debugger and points.keys() == {t["assembly"] for t in targets if t["point"]}, "调试工具或范围缺失")
    signed = {r["packageId"] + "/" + r["version"]: r["downloadSha256"] for r in checks}
    for mode in ("candidate", "explicit", "rollback"):
        work = folder / mode
        frozen = proof["consumption"][mode]
        saved = consumer[mode]
        receipts(work, saved["commands"], {"sdk", "restore", "build", "run"})
        require(sha256(work / "Probe.csproj") == frozen["projectSha256"]
                and sha256(work / "Program.cs") == frozen["probeSha256"], "消费工程或探针变化")
        _probe_inputs(work, frozen, targets)
        config = work / "NuGet.Config"
        source, = (e.get("value") for e in ET.parse(config).findall("packageSources/add"))
        if mode == "rollback":
            require(source == str(folder / "baseline"), "回退源不符")
            signed = {key: row["sha256"] for key, row in frozen["graph"].items() if row["source"] == "feed"}
        else:
            require(source == probe.NUGET if consumer["source"] == probe.NUGET else Path(source).is_absolute(),
                    "公开或隔离还原源不符")
        cli = SimpleNamespace(work=work, cache=work / "cache", config=config, sources={"only": source})
        graph = _main_graph(cli, frozen["graph"], signed)
        _, _, expected, details = _evaluated_run(cli, work / "bin/Release" / TFM, frozen, targets, graph,
                                                  signed, mode == "explicit", saved=saved)
        if mode != "rollback":
            details["breakpoints"] = saved["breakpoints"]
            _debug_receipts(work / "debug", saved["breakpoints"], expected, points, mode == "explicit")
        require(details == saved, "消费回执与验收实物不符")


def _main_probe(root, proof, work, source, signed, *, explicit=False, check=None, targets=None):
    from release_local import Dotnet, ISOLATED, TFM
    from release_verify import runtime

    work.mkdir()
    for name, key in (("Probe.csproj", "projectSha256"), ("Program.cs", "probeSha256")):
        raw = (root / name).read_bytes()
        require(write(work / name, raw) == proof[key], "原消费探针不符")
    if targets:
        _probe_inputs(work, proof, targets)
    cli = Dotnet(work, probe.SDK, {"nuget.org" if source == probe.NUGET else "isolated": source})
    if source == probe.NUGET:
        cli.env["NUGET_CERT_REVOCATION_MODE"] = "online"
    require(not any(cli.cache.iterdir()), "还原缓存非空")
    project = work / "Probe.csproj"
    if source == probe.NUGET:
        require(callable(check), "缺少公开还原检查许可")
        check()
    cli.restore("restore", project, ISOLATED)
    graph = _main_graph(cli, proof["graph"], signed)
    flags = ["-p:CopyDebugSymbolFilesFromPackages=true"] if explicit else []
    cli.run("build", "build", project, "-c", "Release", "--no-restore", *ISOLATED, *flags)
    output = work / "bin/Release" / TFM
    if targets:
        return _evaluated_run(cli, output, proof, targets, graph, signed, explicit)
    deps = json.loads((output / "Probe.deps.json").read_bytes())["libraries"]
    require({k for k, v in deps.items() if v["type"] == "package"}
            == {k for k, v in proof["graph"].items() if v["inDeps"]}, "运行依赖图不符")
    expected = {r["name"]: r["sha256"] for r in proof["runtime"]["loaded"]}
    expected["Probe"] = sha256(output / "Probe.dll")
    for name, pin in expected.items():
        require(sha256(output / (name + ".dll")) == pin, name + " 输出程序集不符")
    symbols = {}
    for key in signed:
        name = key.split("/")[0].removeprefix("Du.")
        folder = cli.cache / key.lower() / "lib" / TFM
        require(sha256(folder / (name + ".dll")) == expected[name], name + " 编译资产不符")
        if key.split("/")[0] in proof["symbols"]:
            pin = proof["symbols"][key.split("/")[0]]["sha256"]
            path = output / (name + ".pdb")
            require(sha256(folder / path.name) == pin and (not explicit or path.is_file())
                    and (not path.exists() or sha256(path) == pin), name + " 包内符号不符")
            symbols[name] = dict(sha256=pin, copied=path.is_file())
    cli.run("run", output / "Probe.dll")
    actual = runtime(work, output, expected, "Abp.AspNetCore.SignalR" in expected,
                     logging="Abp.Castle.Log4Net" in expected)
    return cli, output, expected, dict(pid=actual["pid"], loaded=expected, symbols=symbols, graph=graph)


def consume_main(evidence, preflight, work, signed, points, debugger, *, isolated=None, check=None):
    """按原探针执行默认、显式复制和原验收基线回退。每次使用空缓存。"""
    import release_main_debug as debug

    targets = preflight.get("checks", {}).get("coverage")
    result = {"source": "isolated" if isolated is not None else probe.NUGET}
    for mode in ("candidate", "explicit", "rollback"):
        proof = preflight["consumption"][mode]
        original = evidence / mode
        source = isolated if isolated is not None else probe.NUGET
        expected = signed
        if mode == "rollback":
            # 只退到原冷验闭包。隔离基线不保证曾公开，不把此项报成公开源。
            source = work / "baseline"
            source.mkdir()
            expected = {}
            for key, entry in proof["graph"].items():
                filename = (key.replace("/", ".") + ".nupkg").lower()
                data = (original / "cache" / key.lower() / filename).read_bytes()
                require(write(source / filename, data) == entry["sha256"], "回退包不符")
                if entry["source"] == "feed":
                    expected[key] = entry["sha256"]
        cli, output, loaded, details = _main_probe(original, proof, work / mode, source, expected,
                                                  explicit=mode == "explicit", check=check, targets=targets)
        if mode != "rollback" and debugger:
            options = {}
            if targets:
                import release_scenarios as scenarios
                require(points.keys() == {r["assembly"] for r in targets if r["point"]}, "断点范围不符")
                options["runtime"] = scenarios.runtime
            details["breakpoints"] = debug.check(cli, output, loaded, points, debugger,
                                                  explicit=mode == "explicit", **options)
        result[mode] = details
    result["rollbackSource"] = "frozen-baseline"
    result["status"] = "verified" if debugger and points else "missing-debugger"
    return result
