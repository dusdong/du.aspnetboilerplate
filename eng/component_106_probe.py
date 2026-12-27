"""普通组件的固定消费者。只有 run 启动 SDK，inspect 从原目录重建回执。"""

from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from consume_106_ready import COMMON, TEST_INPUTS
from existing_106_proof import digest, json_bytes, now, read, regular, same, utc, write
from publish_106_stable import encoded, MANIFEST_SHA, INDEX_SHA
from verify import require, sha256
from verify_106_signed_consumption import SDK
from verify_unified_consumer import check_graph, exact_range, metadata

JOB = "Du.Abp.HangFire.AspNetCore"
MAIL = "Du.Abp.MailKit"
CORE = "Du.Abp"
DRIVER = "Hangfire.InMemory"
DRIVER_FILE = "hangfire.inmemory.1.0.0.nupkg"
NUGET = "https://api.nuget.org/v3/index.json"
# 两个独立消费者的精确 ID、版本及全部依赖边。归档按冻结清单和公开签后报告另核。
GRAPH = {
    JOB: "1312764e3c96b653c8f3ce8d6b59c5604de36d4e8154bec6d01328e12d8e8c9d",
    MAIL: "76bee0ec173d0066751808be8215a1d4699fe468aac00c0cbe0cb0fceed89d1c",
}
HERE = Path(__file__).resolve().parent
PROBE = HERE / "ready-106/Component.cs"
PROBE_SHA = "86a04bc91a2ef3ceb51e7a2e29c518cde822278c9df67cf30eb5464952b967ab"
OUT = Path("probe/bin/Release/net10.0")


def check_call(name, value):
    if name == JOB:
        job, elapsed = value["id"], value["elapsedMs"]
        require(isinstance(job, str) and job.strip() and type(elapsed) is int and 0 <= elapsed <= 15000,
                "作业号缺失或执行超时")
        expected = dict(api="Abp.Hangfire.HangfireBackgroundJobManager.EnqueueAsync", id=job, executedId=job,
                        state="Succeeded", argument=42, result=42, elapsedMs=elapsed)
    else:
        expected = dict(api="Abp.MailKit.EmailExtensions.ToMimeMessage", subject="probe",
                        recipient="b@example.invalid", body="body")
    same(value, expected, f"{name} 组件调用、执行身份或结果不符")


def check_archive(path, expected):
    require(sha256(regular(path)) == expected, f"{path.name} 归档摘要不符")


def check_empty(cache):
    require(not any(cache.iterdir()), "本轮还原缓存非空")


def inputs(work, name, public):
    refs = {name: "0.2.0"}
    if name == JOB:
        refs[DRIVER] = "1.0.0"
    project = ET.Element("Project", Sdk="Microsoft.NET.Sdk")
    props = ET.SubElement(project, "PropertyGroup")
    for key, value in dict(TargetFramework="net10.0", OutputType="Exe", ImplicitUsings="enable",
                           UseAppHost="false", DefineConstants="JOB" if name == JOB else "MAIL").items():
        ET.SubElement(props, key).text = value
    group = ET.SubElement(project, "ItemGroup")
    for package, version in refs.items():
        ET.SubElement(group, "PackageReference", Include=package, Version=f"[{version}]")
    config = ET.Element("configuration")
    for key in ("packageSources", "fallbackPackageFolders", "packageSourceMapping"):
        ET.SubElement(ET.SubElement(config, key), "clear")
    ET.SubElement(config.find("packageSources"), "add", key="nuget.org" if public else "isolated",
                  value=NUGET if public else str(work / "feed"))
    return refs, {"Component.cs": read(PROBE, PROBE_SHA), "Probe.csproj": ET.tostring(project),
                  "global.json": encoded(dict(sdk=dict(version=SDK, rollForward="disable"))),
                  "NuGet.Config": ET.tostring(config)}


def commands(work):
    env = dict(HOME=str(work / "home"), DOTNET_CLI_HOME=str(work / "home"), TMPDIR=str(work / "tmp"),
               NUGET_PACKAGES=str(work / "cache"), NUGET_HTTP_CACHE_PATH=str(work / "http"),
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1", DOTNET_NOLOGO="1", DOTNET_PROCESSOR_COUNT="2",
               MSBUILDDISABLENODEREUSE="1", DOTNET_EnableDiagnostics="0", NUGET_CERT_REVOCATION_MODE="offline",
               DOTNET_CLI_UI_LANGUAGE="en-US", LANG="en_US.UTF-8")
    steps = dict(sdk=["--version"],
                 restore=["restore", "Probe.csproj", "--configfile", "NuGet.Config", "--no-http-cache",
                          "--disable-parallel", "--packages", env["NUGET_PACKAGES"], *COMMON],
                 build=["build", "Probe.csproj", "--no-restore", "-c", "Release", *COMMON],
                 run=["bin/Release/net10.0/Probe.dll"])
    return dict(cwd=str(work / "probe"), env=env, steps=steps)


def check_step(stage, data, raw):
    require(type(data["exitCode"]) is int and data["exitCode"] == 0, f"{stage} 退出 {data['exitCode']}，见 {stage}.log")
    require(utc(data["startedUtc"]) <= utc(data["finishedUtc"]) and data["logSha256"] == digest(raw),
            f"{stage} 日志或时间不符")
    if stage == "sdk":
        require(raw.decode().strip() == SDK, "须使用 SDK " + SDK)
    require(not re.search(rb"\bNU\d{4}\b", raw), f"{stage} 日志有 NuGet 异常")


def run(work, name, manifest, archives, evidence, bundle, external):
    public = evidence is not None
    work.mkdir(mode=0o700)
    write(work / "manifest.json", read(bundle / "manifest.json", MANIFEST_SHA))
    if not public:
        feed = work / "feed"
        feed.mkdir()
        for package, checksum in archives.items():
            source = bundle / manifest["packages"][package]["nupkg"]["path"]
            write(feed / source.name, read(source, checksum))
        lock = manifest["inputs"]["external"].copy()
        if name == JOB:
            lock[DRIVER_FILE] = TEST_INPUTS[DRIVER_FILE]
        for filename, checksum in lock.items():
            source = external / filename
            if source.exists():
                shutil.copyfile(regular(source), feed / filename)
                check_archive(feed / filename, checksum)
    for sub in ("home", "tmp", "cache", "http", "probe"):
        (work / sub).mkdir()
    for filename, raw in inputs(work, name, public)[1].items():
        write(work / "probe" / filename, raw)
    dotnet = shutil.which("dotnet")
    require(dotnet and Path(dotnet).is_absolute(), "未找到 dotnet")
    config = commands(work)
    write(work / "commands.json", encoded(config | dict(dotnet=dotnet)))
    for stage, args in config["steps"].items():
        if stage == "restore":
            for folder in ("cache", "http"):
                check_empty(work / folder)
            write(work / "cold.json", encoded(dict(packages=[], http=[])))
        log = work / f"{stage}.log"
        start = now().isoformat()
        with log.open("xb") as stream:
            try:
                result = subprocess.run([dotnet, *args], cwd=config["cwd"], env=config["env"], stdout=stream,
                                        stderr=subprocess.STDOUT, timeout=180 if stage == "restore" else 90)
                code = result.returncode
            except subprocess.TimeoutExpired:
                code = 124
        data = dict(exitCode=code, startedUtc=start, finishedUtc=now().isoformat(), logSha256=sha256(log))
        write(work / f"{stage}.json", encoded(data))
        check_step(stage, data, log.read_bytes())
        if stage in ("restore", "build"):
            graph(work, name, manifest, archives, public, built=stage == "build")
    return write(work / "receipt.json", encoded(inspect(work, name, archives, evidence)))


def graph(work, name, manifest, archives, public, *, built=False):
    source = NUGET if public else str(work / "feed")
    rows = {k: manifest["packages"][k] for k in (CORE, name)}
    cache = work / "cache"
    project = work / "probe"
    data = json_bytes(regular(project / "obj/project.assets.json").read_bytes())
    restore = data["project"]["restore"]
    require(set(restore["sources"]) == {source} and restore["configFilePaths"] == [str(project / "NuGet.Config")]
            and {Path(p) for p in data["packageFolders"]} == {cache} and restore["packagesPath"] == str(cache)
            and not restore.get("fallbackFolders") and not restore["frameworks"]["net10.0"].get("projectReferences"),
            f"{name} 还原源、回退、项目引用或缓存不符")
    refs = inputs(work, name, public)[0]
    direct = data["project"]["frameworks"]["net10.0"]["dependencies"]
    nodes = data["targets"]["net10.0"]
    require(direct.keys() == refs.keys() and all(exact_range(direct[n]["version"], v) and f"{n}/{v}" in nodes
            and direct[n]["target"] == "Package" for n, v in refs.items()), f"{name} 直引或驱动不符")
    require(all(item["type"] == "package" for item in nodes.values()), f"{name} 混入项目引用")
    check_graph(data, rows, [name])
    output = work / OUT
    provided = {"System.ComponentModel.Annotations/5.0.0"}
    if name == JOB:
        provided.update(f"Microsoft.Extensions.{part}.Abstractions/3.0.0"
                        for part in ("Hosting", "Configuration", "FileProviders"))
    shared = {key.split("/")[0] for key in provided}
    if built:
        deps = json_bytes(regular(output / "Probe.deps.json").read_bytes())
        target = deps["targets"][deps["runtimeTarget"]["name"]]
        require({k for k, v in deps["libraries"].items() if v["type"] == "package"} == set(nodes) - provided
                and provided <= nodes.keys() and target.keys() == deps["libraries"].keys()
                and set(target) - set(nodes) == {"Probe/1.0.0"}, f"{name} 运行图与还原包集合不符")
        versions = dict(key.split("/") for key in nodes)
        same(target["Probe/1.0.0"]["dependencies"], refs, "运行入口依赖不符")
    records = {}
    external = manifest["inputs"]["external"] | {DRIVER_FILE: TEST_INPUTS[DRIVER_FILE]}
    for key, item in nodes.items():
        require(re.fullmatch(r"[\w.-]+/[0-9][\w.-]*", key) and not key.startswith("."), "包键不符")
        package, version = key.split("/")
        directory = cache / key.lower()
        filename = f"{package}.{version}.nupkg".lower()
        archive = directory / filename
        meta = json_bytes(regular(directory / ".nupkg.metadata").read_bytes())
        require(meta["source"] == source and meta["contentHash"] == data["libraries"][key]["sha512"],
                f"{key} 归档来源或内容摘要不符")
        expected = archives.get(package, external.get(filename))
        check_archive(archive, expected)
        if not public:
            original = Path(rows[package]["nupkg"]["path"]).name if package in rows else filename
            check_archive(work / "feed" / original, expected)
        edges = item.get("dependencies", {})
        records[key] = dict(source=source, sha256=expected, dependencies=edges,
                            role="driver" if package == DRIVER else "product")
        if built and key not in provided:
            require(deps["libraries"][key]["sha512"] == "sha512-" + meta["contentHash"], f"{key} 运行摘要不符")
            resolved = target[key].get("dependencies", {})
            same(resolved, {k: versions[k] for k in edges if k not in shared}, f"{key} 运行依赖不符")
        if key in provided:
            records[key]["provider"] = "Microsoft.NETCore.App" if package.startswith("System.") else "Microsoft.AspNetCore.App"
        if package not in rows and package != DRIVER:
            continue
        with ZipFile(archive) as z:
            spec = metadata(z)
            require(spec.findtext("{*}id") == package and spec.findtext("{*}version") == version,
                    f"{key} nuspec 身份不符")
            if package in rows:
                row = rows[package]
                declared = {e.attrib["id"]: e.attrib["version"] for e in spec.findall(".//{*}dependency")}
                require(declared == row["dependencies"] == edges, f"{key} 实际依赖与冻结声明不符")
                dll = row["dll"]["path"]
                require(dll in item["compile"] and digest(z.read(dll)) == row["dll"]["sha256"],
                        f"{key} 编译资产或冻结 DLL 不符")
            else:
                dll, = [p for p in item["runtime"] if p.endswith(".dll")]
            checksum = digest(z.read(dll))
        require(dll in item["runtime"] and sha256(regular(directory / dll)) == checksum, f"{key} 缓存 DLL 不符")
        if built:
            require(dll in target[key]["runtime"] and sha256(regular(output / Path(dll).name)) == checksum,
                    f"{key} 输出或运行 DLL 不符")
        records[key].update(asset=dll, dllSha256=checksum)
    require(digest(encoded({k: v["dependencies"] for k, v in records.items()})) == GRAPH[name],
            f"{name} 解析版本或依赖边漂移，详见 project.assets.json")
    return records


def inspect(work, name, archives, evidence):
    public = evidence is not None
    manifest = json_bytes(read(work / "manifest.json", MANIFEST_SHA))
    refs, project = inputs(work, name, public)
    files = {Path("manifest.json"), Path("cold.json"), Path("commands.json"), Path("execution.json"),
             Path("probe/obj/project.assets.json"), OUT / "Probe.deps.json", OUT / "Probe.dll",
             OUT / "Probe.runtimeconfig.json"}
    for key, raw in project.items():
        file = Path("probe") / key
        require(regular(work / file).read_bytes() == raw, f"{key} 探针或配置变化")
        files.add(file)
    same(json_bytes(regular(work / "cold.json").read_bytes()), dict(packages=[], http=[]), "冷缓存记录不符")
    config = json_bytes(regular(work / "commands.json").read_bytes())
    dotnet = Path(config["dotnet"])
    require(dotnet.is_absolute() and dotnet.name == "dotnet", "SDK 路径不符")
    same(config, commands(work) | dict(dotnet=str(dotnet)), "消费命令或环境不符")
    steps = {}
    for stage in commands(work)["steps"]:
        log, result = Path(stage + ".log"), Path(stage + ".json")
        data = json_bytes(regular(work / result).read_bytes())
        check_step(stage, data, regular(work / log).read_bytes())
        if steps:
            require(utc(data["startedUtc"]) >= utc(previous), "命令执行次序不符")
        previous = data["finishedUtc"]
        steps[stage] = data
        files.update((log, result))
    records = graph(work, name, manifest, archives, public, built=True)
    runtime = json_bytes(regular(work / "execution.json").read_bytes())
    check_call(name, runtime["call"])
    require(type(runtime["pid"]) is int and runtime["pid"] > 0 and runtime["runtime"].startswith(".NET 10.")
            and runtime["os"] and runtime["arch"], "缺少进程或平台记录")
    expected = {"Probe.dll": sha256(work / OUT / "Probe.dll")}
    for key, row in records.items():
        folder = Path("cache") / key.lower()
        files.update((folder / ".nupkg.metadata", folder / (key.replace("/", ".").lower() + ".nupkg")))
        if "asset" in row:
            dll = Path(row["asset"]).name
            files.update((folder / row["asset"], OUT / dll))
            expected[dll] = row["dllSha256"]
    providers = {k.split("/")[0]: v["provider"] for k, v in records.items() if "provider" in v}
    require(len(runtime["shared"]) == len(providers), "共享框架提供者数量不符")
    for raw in runtime["shared"]:
        provider = Path(raw)
        require(provider.is_absolute() and provider.parent.parent.name == providers.pop(provider.stem, None)
                and provider.parent.parent.parent.name == "shared" and provider.parent.name.startswith("10.")
                and provider.suffix == ".dll", f"{provider.name} 共享框架路径不符")
    loaded = {}
    for dll, checksum in expected.items():
        stem = Path(dll).stem
        matches = [a for a in runtime["loaded"] if a["name"].casefold() == stem.casefold()]
        require(len(matches) == 1 and matches[0]["path"] == str(work / OUT / dll)
                and matches[0]["identity"].startswith(stem + ", Version=") and matches[0]["context"] == "Default"
                and matches[0]["sha256"] == checksum, f"{dll} 缺实载或实载来源、摘要不符")
        loaded[dll] = matches[0]
    return dict(schema="component-106/v1", scope="public" if public else "isolated", packageId=name,
                inventory=INDEX_SHA, sdk=SDK, main=evidence, direct=refs, steps=steps, graph=records,
                platform={k: runtime[k] for k in ("os", "arch", "runtime", "pid", "shared")}, loaded=loaded,
                call=runtime["call"], files={str(f): sha256(regular(work / f)) for f in sorted(files)},
                tools={k: sha256(HERE / k) for k in ("component_106_probe.py", "stable_106_consume.py",
                                                     "ready-106/Component.cs")})
