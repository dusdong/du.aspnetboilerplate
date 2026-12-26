"""只在本地目录运行的日常演练。无正式路由、外联或真实凭据入口。"""

from contextlib import contextmanager
import os
import secrets
import subprocess
from types import FunctionType
from uuid import uuid4
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

import release_daily as daily
import release_progress as progress
from release_contract import API_VERSION, Blocked, checked_inputs, encode
from release_local import HUB, PLAN, TFM, asset, check_scope, reserve
from release_mapping import _json, check_sources, check_tools, digest, fields, read, require, valid
from release_selection import check_frozen_scope
from release_verify import candidate_files, payload, runtime
from verify import VerificationError

FROZEN = PLAN | {"candidate", "manifest"}
REQUIRED = FROZEN | {"evidence", "approval", "authorization"}
ROOTS = {"source", "baseline", "feed", "candidate", "evidence"}
oidc = daily.oidc


def subset(data, names):
    return {k: data[k] for k in names}


def receipts(root, commands, expected):
    require(isinstance(commands, dict) and commands.keys() == expected, "daily.commands")
    for label, pin in commands.items():
        raw = read(root, "logs/" + label + ".json", "daily.command")
        receipt = _json(raw, "daily.command")
        log = read(root, "logs/" + label + ".log", "daily.log")
        require(digest(raw) == pin and type(receipt["exitCode"]) is int and receipt["exitCode"] == 0
                and digest(log) == receipt["logSha256"], "daily.command." + label)
        if label == "sdk":
            require(log.strip() == oidc.SDK.encode(), "daily.sdk")


def consumed(root, proof, rows, mains, dlls, probe):
    """核先前冷验的命令、图、缓存、实载和行为原件。不会重跑还原或消费者。"""
    receipts(root, proof["commands"], {"sdk", "restore", "build", "run"})
    files = dict(assets="obj/project.assets.json", deps=f"bin/Release/{TFM}/Probe.deps.json",
                 project="Probe.csproj", conflicts="conflicts.txt", runtime="runtime.json", probe="Program.cs")
    for field, path in files.items():
        require(digest(read(root, path, "consumer." + field)) == proof[field + "Sha256"], "consumer." + field)
    require(proof["probeSha256"] == probe, "consumer.probe")
    assets = _json(read(root, files["assets"], "consumer.assets"), "consumer.assets")
    target = assets["targets"][TFM]
    require(target.keys() == proof["graph"].keys(), "consumer.graph")
    output = root / "bin/Release" / TFM
    loaded = {"Probe": digest(read(output, "Probe.dll", "consumer.probe"))}
    for name, row in rows.items():
        key = name + "/" + row["version"]
        filename = f"{name}.{row['version']}.nupkg"
        graph = proof["graph"][key]
        cache = "cache/" + key.lower() + "/" + filename.lower()
        require(graph["source"] == "feed" and graph["inDeps"] is True
                and target[key].get("dependencies", {}) == graph["dependencies"]
                and digest(read(root, cache, "consumer.cache")) == graph["sha256"] == digest(mains[name]),
                name + ".consumer.graph")
        loaded[row["assemblyName"]] = dlls[name]
        require(digest(read(output, row["assemblyName"] + ".dll", "consumer.dll")) == dlls[name],
                name + ".consumer.output")
    read(output, "probe.log", "consumer.log")
    daily.same(runtime(root, output, loaded, HUB in rows), proof["runtime"], "consumer.runtime")


def local_proof(inputs, pins, docs, roots):
    """原计划与制备工具按冻结登记重算，执行工具由独立批准另核。"""
    base = subset(roots, ROOTS - {"evidence"})
    check_frozen_scope(subset(inputs, FROZEN), subset(pins, FROZEN), roots=base)
    selected = check_scope(docs, docs["plan"])
    pairs, _ = candidate_files(base, inputs, docs, subset(pins, PLAN | {"candidate"}))
    evidence, root = docs["evidence"], roots["evidence"]
    fields(evidence, "schemaVersion bindings checks consumption manifestSha256 observedAt", "preflight")
    require(evidence["bindings"] == subset(pins, PLAN | {"candidate"})
            and evidence["manifestSha256"] == pins["manifest"]
            and evidence["observedAt"] == docs["manifest"]["createdAt"], "preflight.binding")
    checks = evidence["checks"]
    fields(checks, "packages commands signature publicSignature accountPolicy remoteSource authorized", "checks")
    require(checks["packages"].keys() == selected and checks["signature"] == "unsigned-local"
            and checks["publicSignature"] == checks["remoteSource"] == "unchecked"
            and checks["authorized"] is False and checks["accountPolicy"] == "unknown", "preflight.scope")
    inspection = root / "inspection"
    receipts(inspection, checks["commands"], {"sdk", "debug", "inspect"} |
             {name + suffix for name in selected for suffix in ("-debug", "-source")})
    rows, old = ({r["packageId"]: r for r in docs[k]["packages"] if r["packageId"] in selected}
                 for k in ("versions", "baseline"))
    built = {i["packageId"]: i for i in docs["manifest"]["packages"] if i["kind"] == "symbols"}
    dlls, originals, prior = {}, {}, {}
    for name, row in rows.items():
        check, pair = checks["packages"][name], pairs[name]
        production = built[name]["sourceCommit"] if name in built else old[name]["sourceCommit"]
        url = docs["policy"]["repositories"][row["repository"]]
        require(check["sourceCommit"] == production and check["sourceLink"] == "git-and-embedded"
                and check["version"] == row["version"], name + ".source")
        for kind, ext in (("main", "dll"), ("symbols", "pdb")):
            data = payload(pair[kind], row, kind, production, url)
            pin = check["dllSha256"] if kind == "main" else check["pdb"]["sha256"]
            require(digest(pair[kind]) == check[kind] and digest(data) == pin
                    and read(inspection, row["assemblyName"] + "." + ext, name) == data, name + ".inspection")
        if name in built:
            daily.same(check["pdb"], built[name]["pdb"], name + ".pdb")
        dlls[name] = check["dllSha256"]
        originals[name] = read(roots["baseline"], old[name]["main"]["path"], name)
        prior[name] = daily.member(originals[name], asset(old[name], "dll"), "rollback")
    consumption = evidence["consumption"]
    fields(consumption, "scope candidate rollback", "consumption")
    require(consumption["scope"] == "local", "consumption.scope")
    probe = digest(read(roots["source"], "eng/release-probe/Program.cs", "probe"))
    consumed(root / "candidate", consumption["candidate"], rows, {n: p["main"] for n, p in pairs.items()}, dlls, probe)
    consumed(root / "rollback", consumption["rollback"], old, originals, prior, probe)


def validate(inputs, pins, roots, state, action):
    docs = checked_inputs(inputs, pins, required=REQUIRED,
                          optional={"continuation"} if action == "publish" else set())
    extra = {"continuation"} if "continuation" in docs else set()
    valid(isinstance(roots, dict) and roots.keys() == ROOTS | extra, "daily.roots")
    daily.directories(roots | {"ledger": state})
    manifest = progress.frozen(docs, pins)
    require(state.name == manifest["batchId"] and docs["toolchain"]["dotnet"] == oidc.SDK, "daily.target")
    for role in {"approval", "authorization"} | extra:
        require(encode(docs[role]) == inputs[role], "daily." + role)
    return docs


def check_current(docs, pins, roots, item, action):
    daily.permission(docs["manifest"], pins, docs["approval"], docs["authorization"], item, daily.now(), action)
    root = roots["source"]
    for name, expected in docs["approval"]["tools"].items():
        require(digest(read(root, name, "daily.tool")) == expected, "daily.tool")
    check_tools(root, docs["toolchain"])
    check_sources(root, docs["source"], docs["policy"]["repositories"])
    for folder, path, role in (("candidate", "candidate.json", "candidate"),
                               ("evidence", "evidence/preflight.json", "evidence"),
                               ("evidence", docs["manifest"]["batchId"] + "-manifest.json", "manifest"),
                               ("continuation", "continuation.json", "continuation")):
        if role in docs:
            require(digest(read(roots[folder], path, "daily." + role)) == pins[role], "daily." + role)
    archive = docs["candidate"]["packages"][item["sequence"] - 1]
    raw = read(roots["candidate"], archive["path"], "daily.archive")
    require(digest(raw) == item["sha256"] and len(raw) == item["bytes"], "daily.archive")
    return raw


def durable(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync(path.parent)


def sync(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def exclusive(state):
    try:
        import fcntl
    except ImportError:
        raise Blocked("当前平台没有已验证的排他锁") from None
    fd = os.open(state, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Blocked("隔离批次无法取得排他锁") from None
        yield
    finally:
        os.close(fd)


class Ledger:
    def __init__(self, docs, pins, state):
        self.docs, self.pins, self.state = docs, pins, state
        self.manifest = docs["manifest"]
        self.name = daily.ledger_name(self.manifest)
        if any(state.iterdir()):
            raw = read(state, self.name, "ledger")
            self.data = _json(raw, "ledger")
            require(self.data["events"] and raw == encode(self.data), "ledger.original")
        else:
            self.data = progress.empty(self.manifest, pins)
        self.start = len(self.data["events"])
        self.reload()

    def reload(self):
        require(self.state.resolve() == self.state and self.state.is_dir(), "ledger.root")
        if self.data["events"]:
            require(read(self.state, self.name, "ledger") == encode(self.data), "ledger.changed")
        else:
            require(not any(self.state.iterdir()), "ledger.orphan")
        self.attempts = progress.replay(self.manifest, self.pins, self.data, self.state)
        for attempt in self.attempts:
            daily.same(attempt["facts"]["preflight"]["approval"], self.docs["approval"], "ledger.approval")

    def record(self, item, intent, stage, fact):
        at = daily.now()
        # 派发前及续记时都需留下当前许可。CLI 已启动后的结果和撤销仍按事实保存。
        if stage in ("preflight", "intent", "dispatch", "credential", "permit", "start", *daily.VERIFY):
            daily.permission(self.manifest, self.pins, self.docs["approval"], self.docs["authorization"],
                             item, at, "publish")
        if stage in daily.VERIFY:
            fact = dict(authorization=self.docs["authorization"], result=fact)
        if stage == "preflight":
            folder = daily.location(self.manifest, item, at)
            (self.state / folder).mkdir(mode=0o700)
            sync(self.state)
        else:
            folder = self.folder
        self.folder = folder
        entry, raw = progress.event(item, intent, stage, at, fact, folder)
        durable(self.state / entry["evidence"]["path"], raw)
        updated = self.data | dict(events=self.data["events"] + [entry])
        tmp = self.state / (self.name + ".pending")
        durable(tmp, encode(updated))
        if self.data["events"]:
            require(read(self.state, self.name, "ledger") == encode(self.data), "ledger.changed")
        else:
            require(not os.path.lexists(self.state / self.name), "ledger.changed")
        os.replace(tmp, self.state / self.name)
        sync(self.state)
        self.data = updated
        return entry

    def result(self):
        self.reload()
        return progress.report(self.manifest, self.pins, self.attempts) | dict(
            events=self.data["events"][self.start:], writeOperations=True,
            ledgerSha256=digest(encode(self.data)) if self.data["events"] else None)


def responses(kind):
    """隔离服务每件只接一次进程调用，SDK 内请求逐条交给共享判定。"""
    phase = "package-push" if kind == "main" else "symbol-push"
    return [dict(phase="service-index", status=200), dict(phase=phase, status=201)], 0


class OfflineProcess:
    """仅 SDK 版本查询可启动本机进程。上传参数只送到本地字节存储。"""

    PIPE, DEVNULL = subprocess.PIPE, subprocess.DEVNULL
    SubprocessError, TimeoutExpired = subprocess.SubprocessError, subprocess.TimeoutExpired

    def __init__(self, path, item, target, bound, credential, admit):
        self.path, self.item, self.target = path, item, target
        self.bound, self.credential, self.admit = bound, credential, admit
        self.calls = 0

    def run(self, args, *, env, **options):
        if args == ["dotnet", "--version"]:
            clean = dict(PATH=os.environ["PATH"], HOME=str(self.path.parent),
                         TMPDIR=str(self.path.parent), DOTNET_CLI_TELEMETRY_OPTOUT="1",
                         DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true",
                         DOTNET_NOLOGO="1")
            return subprocess.run(["dotnet", "--version"], env=clean, stdin=subprocess.DEVNULL, timeout=30, **options)
        main = self.item["kind"] == "main"
        require(args == ["dotnet", "nuget", "push", str(self.path), "--source", oidc.NUGET_SOURCE,
                         "--configfile", str(self.path.parent / "NuGet.Config"), "--force-english-output"]
                + (["--no-symbols"] if main else []) and self.calls == 0, "isolated.command")
        require(self.credential and env["NUGET_API_KEY"] == self.credential
                and env.get("NUGET_SYMBOL_API_KEY") == (None if main else self.credential), "isolated.credential")
        require(not os.path.lexists(self.target) and not os.path.lexists(self.target.parent / "registration.json"),
                "isolated.occupied")
        self.admit()
        self.calls += 1
        raw = read(self.path.parent, self.path.name, "isolated.cli")
        require(digest(raw) == self.item["sha256"], "isolated.cli")
        requests, code = responses(self.item["kind"])
        output = daily.transcript(requests)
        if oidc.cli_result(output, not main, code)[1] == "success":
            durable(self.target, raw)
            durable(self.target.parent / "registration.json",
                    encode(dict(schemaVersion=1, target="isolated", owner=daily.PUBLISHER,
                                binding=self.bound, listed=True)))
        return subprocess.CompletedProcess(args, code, output)


def simulate_cli(path, item, bound, process):
    # 只替换此函数的进程边界和回执出口，不改写全局 subprocess 或原上传器。
    output = []
    adapter = FunctionType(oidc.push_archive.__code__, oidc.push_archive.__globals__ |
                           dict(subprocess=process, print=lambda line, **_: output.append(line)))
    adapter(path, item["sha256"], once=True, binding=bound, api_key=process.credential)
    require(process.calls == len(output) == 1 and output[0].startswith("NUGET_CLI "), "isolated.cli")
    return _json(output[0].removeprefix("NUGET_CLI ").encode(), "isolated.cli")


def dispatch(ledger, roots, work, item, raw):
    intent = uuid4().hex
    docs = ledger.docs
    bound = daily.cli_binding(ledger.manifest, item, intent, str(uuid4().int))
    run = dict(runId=bound["runId"], runAttempt=1, kind=item["kind"])
    def record(stage, fact):
        return ledger.record(item, intent, stage, fact)

    record("preflight", subset(docs, {"approval", "authorization"}))
    record("intent", dict(receipt=ledger.folder + "/cliReceipt.json"))
    ledger.reload()
    record("dispatch", bound)
    folder = work / ledger.folder
    folder.mkdir()
    path = folder / item["fileName"]
    durable(path, raw)

    def admit():
        ledger.reload()
        check_current(docs, ledger.pins, roots, item, "publish")
        record("start", run)

    target = ledger.state / ledger.folder / item["fileName"]
    process = OfflineProcess(path, item, target, bound, secrets.token_hex(32), admit)
    try:
        record("credential", run)
        check_current(docs, ledger.pins, roots, item, "publish")
        record("permit", run)
        receipt = simulate_cli(path, item, bound, process)
        event = record("cliReceipt", receipt)
    finally:
        process.credential = None
        # 落盘状态不明时禁止追加。进程内的一次性替身已失效。
        ledger.reload()
        if "credential" in ledger.attempts[-1]["facts"]:
            record("revoked", run)
    if daily.cli_outcome(receipt, bound) != "success":
        return False
    daily.archive(ledger.state, ledger.folder, item)
    registration = daily.registered(ledger.state, ledger.folder, bound)
    record("acceptance", dict(runId=bound["runId"], cliSha256=event["evidence"]["sha256"],
                              registrationSha256=registration,
                              archiveSha256=item["sha256"]))
    ledger.reload()
    return True


def indexed(folder, item):
    """隔离目标的索引可见性。测试可单独延迟此处，不改变受理或原件。"""
    return (folder / "registration.json").is_file() and (folder / item["fileName"]).is_file()


def observe(ledger, item):
    attempt = ledger.attempts[-1]
    raw = daily.archive(ledger.state, attempt["directory"], item)
    main = raw
    if item["kind"] == "symbols":
        prior = ledger.attempts[-2]
        main = daily.archive(ledger.state, prior["directory"], ledger.manifest["packages"][item["sequence"] - 2])
    dll = "lib/net10.0/" + item["packageId"].removeprefix("Du.") + ".dll"
    observed = daily.observation(item, raw, main, dll)
    checked = ledger.docs["evidence"]["checks"]["packages"][item["packageId"]]
    require(checked["dllSha256"] == observed["dllSha256"] and checked["main"] == observed["mainSha256"]
            and checked[item["kind"]] == observed["downloadSha256"], "daily.readback")
    return observed


def accepted_event(attempt):
    return next(e for e in attempt["events"] if e["stage"] == "acceptance")


def verify(inputs, pins, *, roots, work, scope):
    """只读已受理的隔离意向，续验另存。正式公开验证仍由原契约阻断。"""
    if scope != "isolated":
        raise Blocked("隔离执行器不提供正式公开验证")
    valid(isinstance(roots, dict) and "ledger" in roots, "verify.ledger")
    state = roots["ledger"]
    roots = {k: v for k, v in roots.items() if k != "ledger"}
    try:
        docs = validate(inputs, pins, roots, state, "verify")
        ledger = Ledger(docs, pins, state)
        require(ledger.attempts, "verify.intent")
        attempt = ledger.attempts[-1]
        require("acceptance" in attempt["facts"] and "observation" not in attempt["facts"], "verify.acceptance")
        accepted = accepted_event(attempt)
        item = ledger.manifest["packages"][attempt["sequence"] - 1]
        local_proof(inputs, pins, docs, roots)
        check_current(docs, pins, roots, item, "verify")
        require(indexed(state / attempt["directory"], item), "verify.index")
        observed = observe(ledger, item)
        proof = dict(schemaVersion=1, target="isolated", manifestSha256=pins["manifest"], item=daily.scope(item),
                     intentId=attempt["intentId"], acceptanceSha256=accepted["evidence"]["sha256"],
                     observed=observed, observedAt=daily.now(), authorization=docs["authorization"],
                     **daily.conclusions(observed, pins["evidence"]))
        progress.check_continuation(ledger.manifest, pins, docs["approval"], item, accepted, observed, proof, daily.now())
        ledger.reload()
        reserve(work, roots | {"ledger": state})
        durable(work / "continuation.json", encode(proof))
        return dict(schemaVersion=API_VERSION, bindings=dict(pins), target="isolated", blocked=False, blockers=[],
                    writeOperations=True, externalReads=False, externalWrites=False, verifiedPrefix=None,
                    continuation=proof, continuationSha256=digest(encode(proof)), ledgerSha256=digest(encode(ledger.data)))
    except (OSError, KeyError, TypeError, IndexError, AttributeError, BadZipFile, ET.ParseError, VerificationError) as error:
        raise Blocked("隔离续验失败，请查原件") from error


def finish(ledger, roots, item, *, resumed):
    docs, pins = ledger.docs, ledger.pins
    attempt = ledger.attempts[-1]
    ledger.folder = attempt["directory"]
    facts = attempt["facts"]
    intent = attempt["intentId"]
    if not indexed(ledger.state / ledger.folder, item):
        if "pending" not in facts and "observation" not in facts:
            ledger.record(item, intent, "pending", dict(index="unavailable"))
        return False
    observed = observe(ledger, item)
    continuation = docs.get("continuation") if resumed else None
    if resumed and "observation" not in facts:
        if continuation is None:
            return False
        progress.check_continuation(ledger.manifest, pins, docs["approval"], item, accepted_event(attempt),
                                    observed, continuation, daily.now())
        age = daily.timestamp(daily.now()) - daily.timestamp(continuation["observedAt"])
        require(0 <= age.total_seconds() <= docs["policy"]["maxEvidenceAgeSeconds"], "continuation.age")
    elif "observation" in facts and continuation is not None:
        daily.same(continuation, facts["observation"]["continuation"], "continuation.identity")
    results = dict(observation=dict(observed=observed, continuation=continuation),
                   **daily.conclusions(observed, pins["evidence"]))
    for stage, fact in results.items():
        if stage not in facts:
            ledger.reload()
            ledger.record(item, intent, stage, fact)
    ledger.reload()
    return True


def execute(ledger, roots, work):
    docs, pins = ledger.docs, ledger.pins
    proof = docs.get("continuation")
    if proof is not None:
        require(digest(read(roots["continuation"], "continuation.json", "continuation")) == pins["continuation"],
                "continuation")
        matches = [a for a in ledger.attempts if a["intentId"] == proof["intentId"]]
        require(len(matches) == 1 and "acceptance" in matches[0]["facts"], "continuation.intent")
        if "observation" in matches[0]["facts"]:
            daily.same(proof, matches[0]["facts"]["observation"]["continuation"], "continuation.identity")
    for item in ledger.manifest["packages"]:
        ledger.reload()
        index = item["sequence"] - 1
        resumed = index < len(ledger.attempts)
        if resumed:
            facts = ledger.attempts[index]["facts"]
            if "closure" in facts:
                continue
            if "acceptance" not in facts:
                break
        raw = check_current(docs, pins, roots, item, "publish")
        if not resumed and not dispatch(ledger, roots, work, item, raw):
            break
        if not finish(ledger, roots, item, resumed=resumed):
            break
    return ledger.result()


def publish(inputs, pins, *, roots, work, state):
    """每次使用独占新 work。state 固定为按批登记的隔离目录，不得替换或清空。"""
    try:
        docs = validate(inputs, pins, roots, state, "publish")
        with exclusive(state):
            ledger = Ledger(docs, pins, state)
            local_proof(inputs, pins, docs, roots)
            reserve(work, roots | {"ledger": state})
            try:
                result = execute(ledger, roots, work)
                durable(work / "result.json", encode(result))
                return result
            except (Blocked, VerificationError, OSError) as error:
                result = ledger.result()
                reason = str(error) if isinstance(error, Blocked) else "隔离执行或写入失败，请查原件"
                result.update(blocked=True, blockers=[reason])
                if result["firstBlock"] is not None:
                    result["firstBlock"]["detail"] = reason
                durable(work / "failure.json", encode(result))
                return result
    except (OSError, KeyError, TypeError, IndexError, AttributeError, BadZipFile, ET.ParseError, VerificationError) as error:
        raise Blocked("隔离执行材料不完整或落盘状态不明，请查原意向") from error
