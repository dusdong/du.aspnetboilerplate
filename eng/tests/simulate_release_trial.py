"""P4 固定合成样例。只用已有隔离夹具，不接收外部输入或提供托管入口。"""

from io import BytesIO
from pathlib import Path
import sys
from unittest.mock import patch
from uuid import UUID
from zipfile import ZipFile, ZipInfo

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import release_daily as daily
    import release_publish as publish
    import release_selection as selection
    import test_106_acceptance as gate
    import test_release_interruptions as interruptions
    import test_release_progress as fixtures
    import test_release_publish as batch
    from release_contract import Blocked, encode
    from release_local import CLASSIC, CORE, HUB, LOG, TFM
    from release_mapping import digest
    from release_verify import manifest
finally:
    del sys.path[:2]


def plan_for(name):
    """只替换选件前的项目、基线和来源取证，调用原闭包与排序。"""
    linked = name in ("linked", "consumer")
    version = "10.6.2" if linked else "10.6.1"
    requested = {} if name == "unchanged" else {CORE if linked else LOG: version}
    sample = fixtures.sample()[0]
    source = dict(sample["manifest"]["source"])
    for key in ("planSha256", "candidateSha256"):
        del source[key]
    if linked:
        source.update(releaseCommit="c" * 40, executionCommit="c" * 40,
                      productionCommits={CLASSIC: "d" * 40}, gitlinks={CLASSIC: "d" * 40})

    def tables(versions):
        rows = {}
        for package in (CORE, HUB, LOG):
            value = versions.get(package, "10.6.0")
            edge = dict(id=CORE, tfm=TFM, range="[" + versions.get(CORE, "10.6.0") + "]")
            row = dict(packageId=package, version=value, repository=CLASSIC, project=package + ".csproj",
                       assemblyName=package[3:], rootNamespace=package[3:], frameworks=[TFM],
                       inputSha256=digest(package.encode()), dependencies=[] if package == CORE else [edge])
            for kind, suffix in (("main", "nupkg"), ("symbols", "snupkg")):
                path = f"{package}.{value}.{suffix}"
                row[kind] = dict(path=path, sha256=digest(path.encode()), bytes=len(path))
            rows[package] = row
        return rows

    previous = tables({})
    targets = tables(dict.fromkeys(previous, version) if linked else requested)
    scenarios = [] if name == "noScenario" else [
        dict(id="consumer", packages=[LOG, HUB] if linked else [LOG], framework=TFM,
             assertions=sorted(selection.SCENARIOS["consumer"]))]
    docs = dict(source=source, policy=sample["policy"] | dict(packageIds=list(previous)),
                toolchain=sample["manifest"]["toolchain"],
                request=dict(schemaVersion=1, target="isolated", versions=requested, scenarios=["consumer"]),
                scenarios=dict(schemaVersion=1, entries=scenarios),
                baseline=dict(schemaVersion=1, packages=list(previous.values())),
                versions=dict(schemaVersion=1, packages=list(targets.values())))
    pins = fixtures.inputs(docs)[1]
    selected = selection._scenarios(docs["scenarios"], docs["request"], docs["policy"], targets)
    return docs, selection._select(previous, targets, docs["request"], selected, pins)


def freeze(sample, docs, plan):
    """复用日常样例的工具、目录和进程替身，按本次计划生成固定测试字节。"""
    key = digest(encode(plan))
    candidate = dict(schemaVersion=1, batchId="local-" + key, planSha256=key, packages=[])
    checks = {}
    for ref in plan["upload"]:
        name, version, kind = (ref[k] for k in daily.KEY)
        symbol = kind == "symbols"
        sub, ext = ("symbols", "snupkg") if symbol else ("feed", "nupkg")
        member = "lib/net10.0/" + name[3:] + (".pdb" if symbol else ".dll")
        content = encode(daily.key(ref))
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr(ZipInfo(member), content)
        raw = data.getvalue()
        path = f"{sub}/{name}.{version}.{ext}"
        (sample.roots["candidate"] / path).write_bytes(raw)
        row = dict(path=path, bytes=len(raw), sha256=digest(raw))
        if symbol:
            row["pdb"] = dict(sample.frozen["packages"][1]["pdb"], path=member, sha256=digest(content))
        else:
            checks[name] = dict(dllSha256=digest(content))
        checks[name][kind] = digest(raw)
        candidate["packages"].append(row)
    docs.update(candidate=candidate, plan=plan)
    frozen = sample.frozen = manifest(docs, fixtures.inputs(docs)[1], sample.frozen["createdAt"])
    sample.state = sample.root / frozen["batchId"]
    sample.state.mkdir()
    sample.path = sample.state / daily.ledger_name(frozen)
    evidence = dict(schemaVersion=1, manifestSha256=digest(encode(frozen)), checks=dict(packages=checks))
    (sample.roots["evidence"] / "evidence/preflight.json").write_bytes(encode(evidence))
    (sample.roots["evidence"] / (frozen["batchId"] + "-manifest.json")).write_bytes(encode(frozen))
    (sample.roots["candidate"] / "candidate.json").write_bytes(encode(candidate))
    sample.docs.update(docs, manifest=frozen, evidence=evidence)
    approval, authorization = fixtures.registration(
        frozen, fixtures.inputs(sample.docs)[1], sample.docs["approval"]["tools"],
        "2026-01-10T00:00:00Z", "2026-01-10T01:00:00Z", count=len(plan["upload"]))
    sample.docs.update(approval=approval, authorization=authorization)


def disposition():
    fixture = gate.IsolatedCredentialTests()
    try:
        fixture.setUp()
        result = fixture.simulate()
        fixture.assertTrue(all(row["elapsed"] and not row["eligible"] for row in result["roles"].values()))
        return dict(roles=result["roles"], simulatedClosed=result["simulatedClosed"])
    finally:
        fixture.doCleanups()


def exercise(name, gap):
    """在同一组固定输入上复用显式发送、单件续验及补记样例。"""
    calls = dict(starts=0, laterStarts=0, requests=0, exchanges=0, appended=0, perItemPrompts=0,
                 publish=0, wait=0, verify=0, reentryEvents=None)
    case = dict(plan=None, manifest=None, approval=None, authorization=None, view=None, calls=calls,
                wait=None, proofSha256=None, stop=None, actionsAllowed=False)
    try:
        docs, plan = plan_for(name)
    except Blocked as error:
        if name != "noScenario" or ".scenarios" not in str(error):
            raise
        return case | dict(stop="noScenario")
    case["plan"] = plan
    if not plan["upload"]:
        return case

    test = batch.BoundedVerification()
    try:
        # 原等待夹具默认先启动单件。此处改用同一工具的整批许可，显式启动。
        with patch.object(test, "begin"):
            test.setUp()
        s = test.sample
        freeze(s, docs, plan)
        auth = s.docs["authorization"]
        case.update(manifest=s.frozen, approval=s.docs["approval"], authorization=auth,
                    pins=fixtures.inputs(s.docs)[1])
        # 操作权仅限制测试调用。现有执行器仍使用分别登记的 publish 和单件 verify 文档。
        read = auth | dict(action="verify", items=auth["items"][:1])
        rights = dict(authorizationSha256=case["pins"]["authorization"], send=True,
                      verify=dict(seconds=20, rounds=2, permitSha256=digest(encode(read))), append=list(daily.VERIFY))
        for action in ("send", "verify", "append"):
            if name == "no" + action.capitalize():
                del rights[action]
        if name == "budget":
            rights["verify"]["rounds"] = 1
        if name == "timeBudget":
            rights["verify"]["seconds"] = 3
        if name == "partial":
            rights["append"] = rights["append"][:2]
        case["rights"] = rights
        case["pins"]["rights"] = digest(encode(rights))
        if not rights.get("send"):
            return case | dict(stop="noSend")
        if name == "drift":
            s.docs["authorization"] = auth | dict(executionCommit="f" * 40)
        # 同批复现用相同运行号。不同批次的模拟意向和运行号互不复用。
        ids = [UUID(hex=digest(f"{s.frozen['batchId']}-{i}".encode())[:32]) for i in range(2 * len(auth["items"]))]
        test.enterContext(patch.object(publish, "uuid4", side_effect=ids))
        exchange = test.enterContext(patch.object(publish.secrets, "token_hex", wraps=publish.secrets.token_hex))
        if name == "unknown":
            s.requests.side_effect = lambda _: ([dict(phase="package-push", status=None)], 1)
        calls["publish"] += 1
        if name == "interrupted":
            with interruptions.stop_record(False, "intent", True), test.assertRaises(batch.Crash):
                s.run_batch()
        else:
            with patch.object(publish, "indexed", return_value=False):
                first = s.run_batch()
            if name == "drift":
                test.assertTrue(first["blocked"])
                test.assertFalse(any(s.state.iterdir()))
                exchange.assert_not_called()
                return case | dict(stop="drift")
        if name in ("unknown", "interrupted"):
            case["stop"] = name
        elif "verify" not in rights:
            case["stop"] = "noVerify"
        else:
            resume(test, name, case, gap, read)
        before = interruptions.snapshot(s.root)
        with patch.multiple(publish, publish=None, verify=None, wait_for_index=None):
            case["view"] = view = s.view()
            test.assertEqual(s.view(), view)
        test.assertEqual(interruptions.snapshot(s.root), before)
        calls["exchanges"] = exchange.call_count
        calls["laterStarts"] = sum("start" in a["facts"] for a in view["attempts"][1:])
        calls["starts"] = sum("start" in a["facts"] for a in view["attempts"])
        calls["requests"] = sum(len(a["facts"].get("cliReceipt", {}).get("requests", [])) for a in view["attempts"])
        test.assertEqual(calls["starts"], s.requests.call_count)
        return case
    finally:
        test.doCleanups()


def resume(test, name, case, gap, read):
    s, calls = test.sample, case["calls"]
    rights, auth = case["rights"], case["authorization"]
    budget = rights["verify"]
    test.roots = s.roots | dict(ledger=s.state)
    test.before = s.path.read_bytes()
    test.assertEqual(budget["permitSha256"], digest(encode(read)))
    test.per_item = s.docs | dict(authorization=read)
    test.options = dict(ledger_sha256=digest(test.before), started_ns=publish.monotonic_ns(),
                        started_at=daily.now(), roots=test.roots, scope="isolated", wait_seconds=budget["seconds"])
    with publish.exclusive(s.root), publish.exclusive(s.state):
        test.assertEqual(test.before, s.path.read_bytes())
        test.assertEqual(s.view()["firstBlock"]["reason"], "PENDING_PUBLIC_INDEX")
    calls["wait"] += 1
    # 第二轮最早为第 5 秒。单轮预算在该时点之前截止，仍沿用原等待器。
    with patch.object(publish, "indexed", side_effect=[False, True]):
        waited = test.wait(wait_seconds=min(budget["seconds"], 5 if budget["rounds"] == 1 else 15))
    case["wait"] = waited["wait"]
    test.assertLessEqual(case["wait"]["rounds"], budget["rounds"])
    if waited["blocked"]:
        case["stop"] = waited["wait"]["reason"]
        return
    calls["verify"] += 1
    proof = test.locked(waited)["continuation"]
    test.assertEqual(test.before, s.path.read_bytes())
    case["proofSha256"] = digest((test.dest / "continuation.json").read_bytes())
    test.assertEqual(case["proofSha256"], digest(encode(proof)))
    if name == "revoked":
        case["revokedSha256"] = case["pins"]["rights"]
    if not rights.get("append") or case.get("revokedSha256") == digest(encode(rights)):
        case["stop"] = name
        return
    case["appendLedgerSha256"] = digest(s.path.read_bytes())
    test.assertEqual(case["appendLedgerSha256"], case["wait"]["ledgerSha256"])
    s.docs["continuation"] = proof
    s.roots["continuation"] = test.dest
    if name == "expired":
        daily.now.return_value = auth["validUntil"]
    if name == "wrongBinding":
        s.docs["continuation"] = proof | dict(intentId="e" * 32)
    original = publish.Ledger.record

    def check(ledger, item, intent, stage, fact):
        if item["sequence"] == 1 and stage in daily.VERIFY:
            if stage not in rights["append"]:
                raise Blocked("append")
            if stage == "consumer" and name == "consumer":
                raise Blocked("consumer")
            if stage == "closure" and name == "policy" and not gap["simulatedClosed"]:
                raise Blocked("policy")
        result = original(ledger, item, intent, stage, fact)
        if stage == "closure" and name == "window":
            daily.now.return_value = auth["validUntil"]
        return result

    calls["publish"] += 1
    with patch.object(publish.Ledger, "record", check):
        resumed = s.run_batch()
    calls["appended"] = sum(e["sequence"] == 1 and e["stage"] in daily.VERIFY for e in resumed["events"])
    if resumed["blocked"]:
        case.update(stop=name, blockers=resumed["blockers"])
        return
    calls["publish"] += 1
    before = s.path.read_bytes()
    calls["reentryEvents"] = len(s.run_batch()["events"])
    test.assertEqual(before, s.path.read_bytes())


def diagnoses(leaf, linked):
    """只比较独立诊断应覆盖的要素，不派发登录。"""
    identity = dict(repository="sample", publisher=daily.PUBLISHER, environment="isolated",
                    subject="sample:isolated", permissions="isolated", policy=leaf["pins"]["policy"],
                    workflow="sample.yml", file=digest(b"sample"), actions=digest(b"fixed"),
                    tools=leaf["approval"]["tools"])
    current = identity | dict(tools=linked["approval"]["tools"], policy=linked["pins"]["policy"])
    rows = {}
    for name, prior, candidate in (
        ("equivalent", identity, current), ("first", None, current),
        ("boundCommit", identity | dict(commit=leaf["approval"]["executionCommit"]),
         current | dict(commit=linked["approval"]["executionCommit"])),
        ("missing", identity, current | dict(subject=None)), ("exception", identity, current),
        ("expired", identity, current),
        *((key, identity, current | {key: "changed"}) for key in current),
    ):
        changes = sorted(key for key in candidate if not prior or not candidate[key] or candidate[key] != prior[key])
        valid_until = linked["authorization"]["validFrom" if name == "expired" else "validUntil"]
        invalid = daily.timestamp(valid_until) <= daily.timestamp(linked["authorization"]["validFrom"])
        rows[name] = dict(requiresDiagnosis=bool(changes) or invalid or name == "exception",
                          changed=changes, validUntil=valid_until, uploads=0)
    return rows


def timeline(serial):
    """假设每件交换后 120 秒结束工作，3600 秒到期。仅计算，不调用隔离执行器。"""
    window = 3600
    issued, finished, expires = [], [], []
    for _ in ("main", "symbols"):
        ready = (expires[-1] if serial else finished[-1]) if issued else 0
        issued.append(ready + 60)
        finished.append(issued[-1] + 120)
        expires.append(issued[-1] + 3600)
    peak = max(sum(start <= now < end for start, end in zip(issued, expires)) for now in issued)
    waiting = sum(end - done for end, done in zip(expires, finished)) if serial else expires[-1] - finished[-1]
    return dict(issued=issued, finished=finished, expires=expires, waiting=waiting, window=window,
                hypotheticalClose=expires[-1], crossings=expires[-1] // window, peak=peak,
                lateConflictAffected=sum(start < expires[0] for start in issued),
                interruptedBeforeFirstExpiry=sum(start < expires[0] for start in issued),
                missingEvidenceClose=None, actionsAllowed=False)


def examples():
    gap = disposition()
    cases = {name: exercise(name, gap) for name in (
        "leaf", "linked", "unchanged", "noScenario", "noSend", "noVerify", "noAppend",
        "revoked", "expired", "budget", "unknown", "interrupted", "consumer", "policy",
        "drift", "wrongBinding", "window", "partial", "timeBudget")}
    counts = {key: c["calls"]["starts"] for key, c in cases.items() if key in ("leaf", "linked")}
    return dict(scope="synthetic", actionsAllowed=False, cases=cases, disposition=gap,
                loginComparison={key: dict(withRoutineLogin=n, equivalent=0, uploadExchanges=n)
                                 for key, n in counts.items()},
                diagnostics=diagnoses(cases["leaf"], cases["linked"]),
                timelines=dict(serial=timeline(True), batch=timeline(False)))


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(examples()))
