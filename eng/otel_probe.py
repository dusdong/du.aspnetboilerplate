"""独立修订主包的冷还原、运行与只读复核。"""

from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile

from existing_106_proof import digest, exact, json_bytes, now, read, ref, regular, same, utc, write
from observe_106_inspect import SDK, environment, execute
from publish_106_stable import encoded
from signalr_delivery import INPUTS as COMMON, OUT, SOURCE, STEPS
from verify import require

PROGRAM = Path(__file__).with_name("otel-probe") / "Program.cs"
PROGRAM_SHA = "c6f1c75305be84de9393964024143f0ba98eb200ffe53849e9a80414393660da"
INPUTS = {
    "global.json": COMMON["global.json"],
    "NuGet.Config": COMMON["NuGet.Config"],
    "Probe.csproj": b"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
  </PropertyGroup>
  <ItemGroup>
    <FrameworkReference Include="Microsoft.AspNetCore.App"/>
    <PackageReference Include="Du.Abp.OpenTelemetry" Version="[0.2.0]"/>
    <PackageReference Include="Hangfire.InMemory" Version="[1.0.0]"/>
  </ItemGroup>
</Project>""",
}
# SDK 10.0.405 的完整 52 包图、锁及 50 包运行清单。排序后核验，排除工作目录差异。
GRAPH = "9943addf17c1bb500b30f2b1ef1f35799ad077242bbb2ee8a1548f2cd6a5e41b"
LOCK = "659e3e983b4a544553680cac12efbff0ff4d0cadf39220d5e8fd3967ce4b3231"
DEPS = "694d8da381ab8062d30bc30535aa79ed8f27ee2f644ebf677bda065d42ebf6a3"
OTEL = "Du.Abp.OpenTelemetry"
MAIN = OTEL + ".0.2.0"
INSTRUMENTATION = "OpenTelemetry.Instrumentation.Hangfire"
PACKAGES = {
    OTEL: ("0.2.0", "1b04a66fc26cfe6222615dcc52631f230a5949936fce2a6c47d4dc70e0a19902"),
    "Du.Abp": ("10.6.0", "c3bc37010cd45379d2000c2d64b5cf04b63748a5fc65d3859c4f327d17d3ed19"),
    "Hangfire.Core": ("1.8.25", "1402da11bed2a6d14f76233b33d228a9560eb38e4d1a6e75e9fcf4a3eb7fd4f6"),
    "Hangfire.InMemory": ("1.0.0", "9f0302b4d9764c426252b1b4ec42044194bc79f6fbff488d80c6bcdebb8f493a"),
    INSTRUMENTATION: ("1.22.0-beta.1", "f60628ba2f1f4fb86abc603f510301a78fafe17f9004feae9a7738faeb106a62"),
}


def archive(name, version):
    return f"cache/{name.lower()}/{version}/{name.lower()}.{version}.nupkg"


def run(work):
    work.mkdir(mode=0o700)
    env = environment(work)
    env.pop("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT")
    env.update(NUGET_PACKAGES=str(work / "cache"), DOTNET_CLI_UI_LANGUAGE="en-US",
               NUGET_CERT_REVOCATION_MODE="offline", LANG="en_US.UTF-8")
    for name, data in INPUTS.items():
        write(work / name, data)
    write(work / "Program.cs", read(PROGRAM, PROGRAM_SHA))
    files = [*INPUTS, "Program.cs", "obj/project.assets.json", "packages.lock.json", OUT + "Probe.deps.json",
             OUT + "Probe.dll", "runtime.json", "job.json", "traces.pb", "restore-root.json"]
    for step, args in STEPS.items():
        if step == "restore":
            for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH"):
                cache = Path(env[key])
                require(not cache.exists() or not any(cache.iterdir()), "须从空缓存还原")
            write(work / "restore-root.json", encoded(dict(cwd=str(work), packages=[], http=[])))
        log = work / (step + ".log")
        receipt = execute(work, env, log, args)
        write(work / (step + ".json"), encoded(receipt))
        require(receipt["exitCode"] == 0, "消费执行失败，请查 " + log.name)
        files.extend((step + ".log", step + ".json"))
        if step == "restore":
            # 在构建及执行之前拒绝解析结果漂移。
            verify_graph(lambda name: regular(work / name).read_bytes(), work, log.read_text())
    for name, (version, _) in PACKAGES.items():
        files.extend((archive(name, version), OUT + name.removeprefix("Du.") + ".dll"))
    return [ref("probe/" + n, regular(work / n).read_bytes()) for n in files]


def verify_graph(get, cwd, log):
    assets = json_bytes(get("obj/project.assets.json"))
    restore = assets["project"]["restore"]
    require(set(restore["sources"]) == {SOURCE} and restore["configFilePaths"] == [str(cwd / "NuGet.Config")]
            and restore["packagesPath"] == str(cwd / "cache") and not restore.get("fallbackFolders")
            and not restore["frameworks"]["net10.0"]["projectReferences"], "消费须仅以官方源冷还原")
    lock = json_bytes(get("packages.lock.json"))
    require(digest(encoded(lock)) == LOCK and digest(encoded(assets["targets"])) == GRAPH, "解析图或锁漂移")
    graph = assets["targets"]["net10.0"]
    require(set(graph) == set(assets["libraries"]), "混入其他资产")
    for key, row in graph.items():
        name, version = key.split("/")
        url = "https://api.nuget.org/v3-flatcontainer/" + archive(name, version).removeprefix("cache/")
        locked = lock["dependencies"]["net10.0"][name]
        require(row["type"] == "package" and locked["resolved"] == version
                and locked["contentHash"] == assets["libraries"][key]["sha512"]
                and "GET " + url in log and "OK " + url in log, "非公开冷还原 " + key)
    for name, (version, sha) in PACKAGES.items():
        require(digest(get(archive(name, version))) == sha, "缓存实包与固定输入不符 " + name)
    return graph


def fields(raw):
    """读取本探针的 protobuf 单值字段，保留 wire type。重复作用域或跨度均不接受。"""
    i, result = 0, {}

    def integer():
        nonlocal i
        value = 0
        for shift in range(0, 70, 7):
            require(i < len(raw), "OTLP 字段截断")
            byte = raw[i]
            i += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError("OTLP 数值过长")

    while i < len(raw):
        tag = integer()
        wire = tag & 7
        require(tag >= 8 and tag not in result and wire in (0, 1, 2, 5), "OTLP 字段错误或重复")
        if wire == 0:
            value = integer()
        else:
            size = integer() if wire == 2 else {1: 8, 5: 4}[wire]
            value = raw[i:i + size]
            require(len(value) == size, "OTLP 数据截断")
            i += size
        result[tag] = value
    return result


def verify_job(runtime, job, raw, receipt):
    exact(job, "id marker traceId spanId source utcTicks")
    address = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/health/otlp", runtime["endpoint"])
    require(address and int(address[1]) <= 65535 and runtime["state"] == "Succeeded"
            and runtime["id"] == job["id"] and re.fullmatch("[1-9][0-9]*", job["id"])
            and runtime["marker"] == job["marker"] and re.fullmatch("PrivateJobMarker-[0-9a-f]{32}", job["marker"])
            and b"PrivateJobMarker" not in raw, "作业未成功、回环地址错误或参数泄漏")
    # ExportTraceServiceRequest.resource_spans → scope_spans → scope 与 span。
    resources = fields(fields(raw)[10])
    scopes = fields(resources[18])
    scope, span = fields(scopes[10]), fields(scopes[18])
    require(scope[10].decode() == job["source"] == INSTRUMENTATION and scope[18] == b"1.22.0-beta.1"
            and span[42] == b"Hangfire" and len(span[10]) == 16 and len(span[18]) == 8
            and any(span[10]) and any(span[18]) and span[10].hex() == job["traceId"]
            and span[18].hex() == job["spanId"], "未收到本次作业的插桩跨度")
    start, end = (int.from_bytes(span[tag], "little") for tag in (57, 65))
    require(type(job["utcTicks"]) is int and start <= (job["utcTicks"] - 621355968000000000) * 100 <= end
            and utc(receipt["startedAt"]).timestamp() <= start / 1e9 < end / 1e9
            <= utc(receipt["finishedAt"]).timestamp(), "跨度未完成或未覆盖核心时钟调用")
    return dict(jobId=job["id"], source=job["source"], traceId=job["traceId"], spanId=job["spanId"],
                startedNs=start, finishedNs=end, otlpSha256=digest(raw), parameterExported=False)


def verify(store, files, verified):
    data = {}
    for item in files:
        name = item["reference"]
        require(name.startswith("probe/"), "消费原件路径不符")
        data[name[6:]] = store.get(item, allow_empty=name == "probe/run.log")
    for name, original in INPUTS.items():
        require(data.pop(name) == original, "工程、SDK 或源配置不符")
    require(digest(data.pop("Program.cs")) == PROGRAM_SHA, "探针源码不符")
    root = json_bytes(data.pop("restore-root.json"))
    cwd = Path(root["cwd"])
    require(cwd.is_absolute() and root == dict(cwd=str(cwd), packages=[], http=[]), "还原前缓存非空")
    logs, previous = {}, None
    for step, args in STEPS.items():
        raw = data.pop(step + ".log")
        receipt = json_bytes(data.pop(step + ".json"))
        start, end = utc(receipt["startedAt"]), utc(receipt["finishedAt"])
        require(receipt["command"] == ["dotnet", *args] and receipt["logSha256"] == digest(raw)
                and type(receipt["exitCode"]) is int and receipt["exitCode"] == 0
                and (previous is None or previous <= start) and start <= end <= now(), "消费回执不符 " + step)
        logs[step], previous = raw.decode(), end
    require(logs["sdk"].strip() == SDK and "Build succeeded." in logs["build"]
            and not re.search(r"\bNU\d{4}\b", logs["restore"] + logs["build"])
            and not logs["run"].strip(), "消费 SDK、构建或运行输出异常")
    archives = {name: data[archive(name, version)] for name, (version, _) in PACKAGES.items()}
    graph = verify_graph(data.pop, cwd, logs["restore"])
    deps = json_bytes(data.pop(OUT + "Probe.deps.json"))
    require(digest(encoded(deps)) == DEPS, "运行依赖漂移")
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    expected = {"Probe": digest(data.pop(OUT + "Probe.dll"))}
    for name, (version, sha) in PACKAGES.items():
        key = name + "/" + version
        if name.startswith("Du."):
            require(verified[name + "." + version]["downloadSha256"] == sha, "本次公开件与消费包不同")
        dll = name.removeprefix("Du.")
        path, = graph[key]["runtime"]
        require(path in graph[key]["compile"] and path in target[key]["runtime"], "编译或运行资产不符")
        with ZipFile(BytesIO(archives[name])) as package:
            expected[dll] = digest(package.read(path))
        require(digest(data.pop(OUT + dll + ".dll")) == expected[dll], "输出与归档不符 " + dll)
    runtime = json_bytes(data.pop("runtime.json"))
    verify_loaded(runtime["loaded"], expected, cwd)
    job = verify_job(runtime, json_bytes(data.pop("job.json")), data.pop("traces.pb"), receipt)
    require(not data, "混入额外消费原件")
    return dict(sdk=SDK, packages=len(graph), runtimePackages=len(target) - 1, loaded=expected, job=job,
                lockSha256=LOCK, graphSha256=GRAPH, depsSha256=DEPS)


def verify_loaded(loaded, expected, cwd):
    require(len(loaded) == len(expected) and {item["name"] for item in loaded} == expected.keys(), "实载集合不符")
    for item in loaded:
        name = item["name"]
        same(item, dict(name=name, standard=True, path=str(cwd / OUT / (name + ".dll")), sha256=expected[name]),
             "实载错位 " + name)
