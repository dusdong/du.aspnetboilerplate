"""10.6 SignalR 当前公开交付。匿名验收与历史受理、单件授权分开。"""

from datetime import timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import existing_106_public as public
from existing_106_proof import (KNOWN, Originals, cli_events, digest, exact, json_bytes, now, ref,
                                regular, same, text, utc, write)
from publish_106_stable import INDEX, INDEX_SHA, MANIFEST_SHA, encoded, load
from verify import require

HUB = "Du.Abp.AspNetCore.SignalR"
LOG = "Du.Abp.Castle.Log4Net"
CORE = "Du.Abp"
MAIN = HUB + ".10.6.0"
SOURCE = "https://api.nuget.org/v3/index.json"
OUT = "bin/Release/net10.0/"
PROGRAM_SHA = "4cb3f68f03158a70e8e7ef54b37b1d75eb7d57abbf470d82f9bab2a2f4f1ce45"
PROGRAM = Path(__file__).with_name("release-probe") / "Program.cs"
INPUTS = {
    "global.json": encoded({"sdk": {"version": public.tools.SDK, "rollForward": "disable"}}),
    "NuGet.Config": f"""<configuration><packageSources><clear/><add key="nuget.org" value="{SOURCE}"/>
</packageSources><fallbackPackageFolders><clear/></fallbackPackageFolders></configuration>""".encode(),
    "Probe.csproj": f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <DefineConstants>SIGNALR</DefineConstants>
    <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
  </PropertyGroup>
  <ItemGroup>
    <FrameworkReference Include="Microsoft.AspNetCore.App"/>
    <PackageReference Include="{HUB}" Version="[10.6.0]"/>
    <PackageReference Include="{LOG}" Version="[10.6.0]"/>
  </ItemGroup>
</Project>""".encode(),
}
FLAGS = ["--disable-build-servers", "-m:1", "-nr:false", "-p:UseSharedCompilation=false",
         "-p:ImportDirectoryBuildProps=false", "-p:ImportDirectoryBuildTargets=false",
         "-p:ImportDirectoryPackagesProps=false", "-p:DisableImplicitNuGetFallbackFolder=true",
         "-p:RestoreFallbackFolders=", "-p:NuGetAudit=false"]
STEPS = {
    "sdk": ["--version"],
    "restore": ["restore", "Probe.csproj", "--configfile", "NuGet.Config", "--no-http-cache",
                "--disable-parallel", "--verbosity", "normal", *FLAGS],
    "build": ["build", "Probe.csproj", "-c", "Release", "--no-restore", *FLAGS],
    "run": [OUT + "Probe.dll"],
}


def run_probe(work):
    work.mkdir(mode=0o700)
    env = public.tools.environment(work)
    env.pop("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", None)
    env.update(NUGET_PACKAGES=str(work / "cache"), DOTNET_CLI_UI_LANGUAGE="en-US",
               NUGET_CERT_REVOCATION_MODE="offline", LANG="en_US.UTF-8")
    for name, data in INPUTS.items():
        write(work / name, data)
    source = PROGRAM.read_bytes()
    require(digest(source) == PROGRAM_SHA, "消费探针来源不符")
    write(work / "Program.cs", source)
    steps = {}
    for step, args in STEPS.items():
        if step == "restore":
            for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH"):
                cache = Path(env[key])
                require(not cache.exists() or not any(cache.iterdir()), "须从空缓存还原")
        log = work / (step + ".log")
        receipt = public.tools.execute(work, env, log, args)
        write(work / (step + ".json"), encoded(receipt))
        require(receipt["exitCode"] == 0, "消费执行未通过，请查 " + log.name)
        steps[step] = receipt
    write(work / "commands.json", encoded(dict(cwd=str(work), steps=steps)))
    names = [*INPUTS, "Program.cs", "commands.json", "obj/project.assets.json", "packages.lock.json",
             OUT + "Probe.deps.json", OUT + "Probe.dll", OUT + "probe.log", "runtime.json"]
    names += [s + ".log" for s in STEPS]
    for name in (CORE, HUB, LOG):
        leaf = name.lower()
        names.extend([f"cache/{leaf}/10.6.0/{leaf}.10.6.0.nupkg", OUT + name.removeprefix("Du.") + ".dll"])
    return [ref("probe/" + n, regular(work / n).read_bytes()) for n in names]


def verify_probe(store, files, main_sha):
    """只读复核归档、资产、输出与进程，不执行证据目录内的代码。"""
    data = {}
    for item in files:
        name = item["reference"]
        require(name.startswith("probe/"), "消费原件路径不符")
        data[name[6:]] = store.get(item, allow_empty=name == "probe/run.log")
    for name, original in INPUTS.items():
        require(data.pop(name) == original, "消费工程、SDK 或源配置不符")
    require(digest(data.pop("Program.cs")) == PROGRAM_SHA, "消费探针不符")
    commands = json_bytes(data.pop("commands.json"))
    cwd = Path(commands["cwd"])
    logs = {}
    for step, args in STEPS.items():
        receipt = commands["steps"][step]
        raw = data.pop(step + ".log")
        require(receipt["command"] == ["dotnet", *args] and receipt["logSha256"] == digest(raw)
                and type(receipt["exitCode"]) is int and receipt["exitCode"] == 0
                and utc(receipt["startedAt"]) <= utc(receipt["finishedAt"]), "消费回执不符 " + step)
        logs[step] = raw.decode()
    require(logs["sdk"].strip() == public.tools.SDK, "消费 SDK 不符")
    assets = json_bytes(data.pop("obj/project.assets.json"))
    restore = assets["project"]["restore"]
    graph = assets["targets"]["net10.0"]
    lock = json_bytes(data.pop("packages.lock.json"))["dependencies"]["net10.0"]
    deps = json_bytes(data.pop(OUT + "Probe.deps.json"))
    target = deps["targets"][deps["runtimeTarget"]["name"]]
    require(set(restore["sources"]) == {SOURCE} and restore["configFilePaths"] == [str(cwd / "NuGet.Config")]
            and restore["packagesPath"] == str(cwd / "cache") and not restore.get("fallbackFolders")
            and not restore["frameworks"]["net10.0"]["projectReferences"], "消费须仅以公开包还原")
    require(set(graph) == set(assets["libraries"]) == {k + "/" + v["resolved"] for k, v in lock.items()}
            and {k for k, v in lock.items() if v["type"] == "Direct"} == {HUB, LOG}, "还原图或锁文件不符")
    for key, row in graph.items():
        name, version = key.split("/")
        url = f"https://api.nuget.org/v3-flatcontainer/{key.lower()}/{name.lower()}.{version}.nupkg"
        require(row["type"] == "package" and "OK " + url in logs["restore"]
                and assets["libraries"][key]["sha512"] == lock[name]["contentHash"], "非公开冷还原 " + key)
    expected = {"Probe": digest(data.pop(OUT + "Probe.dll"))}
    packages = load(INDEX, INDEX_SHA)["packages"]
    for name in (CORE, HUB, LOG):
        key = name + "/10.6.0"
        dll = packages[name]["dll"]
        path = dll["path"]
        raw = data.pop(f"cache/{key.lower()}/{name.lower()}.10.6.0.nupkg")
        if name == HUB:
            require(digest(raw) == main_sha, "消费未使用本次公开主包")
        if name != CORE:
            require(lock[name]["requested"] == "[10.6.0, 10.6.0]" and graph[key]["dependencies"][CORE] == "[10.6.0]",
                    "直引或核心依赖不符")
        with ZipFile(BytesIO(raw)) as archive:
            require(path in graph[key]["compile"] and path in graph[key]["runtime"] and path in target[key]["runtime"]
                    and digest(archive.read(path)) == dll["sha256"] == digest(data.pop(OUT + Path(path).name)),
                    "编译或运行 DLL 不符 " + name)
        expected[Path(path).stem] = dll["sha256"]
    runtime = json_bytes(data.pop("runtime.json"))
    connections = runtime["connections"]
    same(runtime["completed"], 1, "工作单元未完成")
    require(runtime["lines"] == ["INFO probe"] == data.pop(OUT + "probe.log").decode().splitlines()
            and len(connections) == len(set(connections)) == 2 and all(text(v) for v in connections),
            "工作单元、日志或 Echo 重连未通过")
    loaded = runtime["loaded"]
    require(len(loaded) == len(expected) and {item["name"] for item in loaded} == expected.keys(), "实载集合不符")
    for item in loaded:
        name = item["name"]
        require(item["standard"] is True and item["path"] == str(cwd / OUT / (name + ".dll"))
                and item["sha256"] == expected[name], "实载不符 " + name)
    require(not data, "消费原件混入额外文件")
    return dict(packages=len(graph), loaded=expected, connections=connections, lines=runtime["lines"])


def local_attempts(store, subject, records):
    n = subject["sequence"]
    require(n in (3, 4) and subject["packageId"] == HUB and type(records) is list and len(records) == len(KNOWN[n]),
            "仅核第 3 件主包或第 4 件两次符号记录，不得漏掉首败")
    results = []
    for row, (status, code) in zip(records, KNOWN[n]):
        exact(row, "stdout stderr exit")
        require(not store.get(row["stderr"], allow_empty=True) and
                store.get(row["exit"]).decode().strip() in (str(code), "exit_code=" + str(code)), "CLI 错误输出或退出码不符")
        events, result = cli_events(subject, store.get(row["stdout"]).decode(), code)
        require(events == [status] and result == ("success" if code == 0 else "failed"), "本件 CLI 目标或历史响应不符")
        results.append(dict(httpStatus=status, exitCode=code, stdoutSha256=row["stdout"]["sha256"]))
    return results


def import_cli(root, prefixes, subject):
    cli = root / "cli"
    cli.mkdir()
    records = []
    for i, prefix in enumerate(prefixes):
        row = {}
        for field, suffix in (("stdout", ".stdout.txt"), ("stderr", ".stderr.txt"), ("exit", ".exit")):
            raw = regular(Path(str(prefix) + suffix)).read_bytes()
            name = f"cli/{i}{suffix}"
            row[field] = ref(name, raw)
            write(root / name, raw)
        records.append(row)
    local_attempts(Originals(root), subject, records)
    return records


def verify_inputs(store, subject, inputs, verified):
    exact(inputs, "attempts probe")
    attempts = local_attempts(store, subject, inputs["attempts"])
    main_sha = verified[MAIN]["downloadSha256"]
    consumption = verify_probe(store, inputs["probe"], main_sha)
    return dict(localCli=attempts, officialAttribution="unknown", officialProcessing="unknown",
                publicMainSha256=main_sha, consumption=consumption)


def add_command(commands):
    cmd = commands.add_parser("verify-signalr", allow_abbrev=False,
                              help="匿名验收或离线复读 SignalR，不登记、不核准、不发送")
    cmd.add_argument("--sequence", type=int, choices=(3, 4), required=True, help="3 主包，4 符号")
    mode = cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="匿名取件与纯包消费的新目录")
    mode.add_argument("--replay", type=Path, help="只读重放原验收目录")
    cmd.add_argument("--bundle", type=Path, help="原定稿目录")
    cmd.add_argument("--cli", nargs="+", type=Path, help="本件进程原件前缀，符号按首次、重试顺序传两项")
    cmd.add_argument("--reuse", type=Path, help="第 4 件可复验第 3 件目录中同一主包的消费原件")


def target(release, n):
    main, symbol = list(release.items.values())[2:4]
    item = main if n == 3 else symbol
    require(n in (3, 4) and item["id"] == HUB, "仅限原批 SignalR")
    subject = dict(sequence=n, packageId=HUB, fileName=item["fileName"], kind=item["kind"], manifestSha256=MANIFEST_SHA)
    return dict(subject=subject, prerequisites=main["dependencies"])


def replay(root, binding):
    document = load(regular(root / "delivery.json"))
    exact(document, "binding inputs observation")
    same(document["binding"], binding, "匿名验收错件")
    folder = root / "public"
    require(document["observation"]["reference"] == "observation.json", "匿名观察索引错位")
    raw = Originals(folder).get(document["observation"])
    data = json_bytes(raw)
    same(data["binding"], binding, "公开原件错件")
    require(data["draft"] is None and utc(data["startedAt"]) <= utc(data["finishedAt"]) <= now(), "非匿名取件或时间不符")
    store = Originals(folder)
    for item in data["files"]:
        store.get(item)
    verified = public.verify_downloads(folder, binding, data)
    inputs = document["inputs"]
    report = verify_inputs(Originals(root), binding["subject"], inputs, verified)
    return inputs, report | dict(sequence=binding["subject"]["sequence"], verified=verified, actionsAllowed=False)


def execute(release, args):
    binding = target(release, args.sequence)
    if args.replay:
        require(not (args.cli or args.bundle or args.reuse), "离线复读无需定稿、CLI 或消费输入")
        root = args.replay.absolute()
    else:
        require(args.bundle and args.cli and (not args.reuse or args.sequence == 4), "匿名验收须有定稿及本件 CLI")
        root = args.output.absolute()
        require(root.parent == root.parent.resolve(strict=True) and not root.is_relative_to(args.bundle.resolve()),
                "验收目录须独立于定稿且不经链接")
        root.mkdir(mode=0o700)
        attempts = import_cli(root, args.cli, binding["subject"])
        raw = public.capture(None, args, binding, root / "public")
        if args.reuse:
            prior, _ = replay(args.reuse.absolute(), target(release, 3))
            probe = prior["probe"]
            store = Originals(args.reuse.absolute(), root)
            for item in probe:
                store.get(item, allow_empty=item["reference"] == "probe/run.log")
        else:
            probe = run_probe(root / "probe")
        write(root / "delivery.json", encoded(dict(binding=binding, inputs=dict(attempts=attempts, probe=probe),
                                                    observation=ref("observation.json", raw))))
    print(encoded(replay(root, binding)[1]).decode(), end="")
    return 0


def proof_for(book, binding, delivery, first, raw):
    """仅复制本件 CLI 与消费原件。公开核验用本轮带草稿的正式复取。"""
    n = binding["subject"]["sequence"]
    inputs, report = replay(delivery, target(book.release, n))
    data = json_bytes(raw)
    verified = public.verify_downloads(first, binding, data)
    same(verified[MAIN], report["verified"][MAIN], "正式首轮与匿名验收实物不一致")
    verify_inputs(Originals(delivery, first.parent), binding["subject"], inputs, verified)
    proof = dict(schemaVersion=2, action="register", subject=binding["subject"], first=ref("first/observation.json", raw),
                 operator=book.release.identity["publisher"], inputs=inputs, window=window(data))
    return write(first.parent / "proof.json", encoded(proof))


def window(first):
    return dict(startedAt=first["startedAt"], observedAt=first["finishedAt"],
                expiresAt=(utc(first["finishedAt"]) + timedelta(hours=1)).isoformat())


def verify_proof(book, proof, store, binding, first, verified, at):
    exact(proof, "schemaVersion action subject operator window first inputs")
    same(proof["schemaVersion"], 2, "当前交付证明版本不符")
    same(proof["subject"], binding["subject"], "交付证明错件")
    require(binding["action"] == proof["action"] == "register" and binding["subject"]["sequence"] in (3, 4)
            and proof["operator"] == book.release.identity["publisher"], "仅限原批 SignalR 逐件登记")
    if book.release.identity["scope"] == "stable-106-publishing":
        require(book.pair is not None, "须核原批独立账和已用标记")
    if binding["subject"]["sequence"] == 4:
        # 第 3 件已按原凭据重读，不能接受两次登记之间同版本主包发生替换。
        prior = book.records[2]
        require(prior.get("recordType") == "existingEvidence", "缺第 3 件既存登记")
        plan = load(book.work.parent / prior["evidenceRef"] / "plan.json", prior["planSha256"])
        require(plan["verified"][MAIN]["downloadSha256"] == verified[MAIN]["downloadSha256"],
                "主包与第 3 件登记原件不同")
    same(proof["window"], window(first), "首轮时间窗口错绑")
    require(utc(first["finishedAt"]) <= at < utc(proof["window"]["expiresAt"]), "首轮交付证明超时")
    return verify_inputs(store, proof["subject"], proof["inputs"], verified)


def confirm(raw, plan_sha, before, proof, at):
    check = json_bytes(raw)
    exact(check, "schemaVersion planSha256 operator exclusiveFrom checkedThrough reviewed pending conflicts suspicious")
    same(check["schemaVersion"], 2, "当前核查版本不符")
    require(check["operator"] == proof["operator"] and check["planSha256"] == plan_sha,
            "当前核查未绑定本件底稿及维护者")
    require(utc(check["exclusiveFrom"]) <= utc(proof["window"]["startedAt"])
            <= utc(proof["window"]["observedAt"]) <= utc(check["checkedThrough"])
            <= before <= at < utc(proof["window"]["expiresAt"]), "当前核查未覆盖首轮、晚于复取或超时")
    require(text(check["reviewed"]) and check["pending"] == check["conflicts"] == check["suspicious"] == [],
            "须明确本件核查依据，已知在途、冲突或可疑发布须先查清")
