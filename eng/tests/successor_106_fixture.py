"""构造全新的隔离双账。每次重启仅替换合成身份、外部下载、消费探针与专属固定值。"""

from contextlib import contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_successor as reader
    import test_106_continue as simulation
    import test_106_consume as component
    import test_release_pair as pair
    from existing_106_proof import digest, json_bytes, read
    from verify import sha256
finally:
    del sys.path[:2]

chain, stable, retry = reader.chain, reader.stable, reader.retry


def put(path, data):
    path.write_bytes(stable.encoded(data))
    return sha256(path)


def observation(binding):
    url = retry.verify.endpoint(stable.public.package_url(binding["packageId"], binding["packageVersion"]))
    symbol = binding["kind"] == "snupkg"
    main = dict(observations=[dict(url=url, effectiveUrl=url, httpStatus=200 if symbol else 404)])
    result = dict(status="pending", main=main, packageId=binding["packageId"],
                  version=binding["packageVersion"], manifestSha256=stable.MANIFEST_SHA)
    if symbol:
        main.update(downloadSha256=("b" if binding["sequence"] == 10 else "c") * 64)
        debug = dict(name=binding["packageId"][3:] + ".pdb", guid="abcd" * 8)
        result.update(symbols=dict(debug=debug, observations=[dict(url=p, effectiveUrl=p, httpStatus=404)
                      for p in chain.existing_106.public.pdb_urls(debug)]))
    return result


def pending(work, row, facts, accepted):
    ticket = row["observation"] = uuid4().hex
    row["status"] = "pending"
    folder = work / row["receipt"] / ticket
    folder.mkdir(parents=True)
    public = observation(row["binding"])
    put(folder / "receipt.json", public)
    row["receiptSha256"] = put(folder / "result.json", dict(binding=row["binding"], facts=facts,
        accepted=accepted, status="pending", proofSha256=None, public=public, evidence=ticket))


def failure(root, release, row):
    prior = deepcopy(row)
    b = prior["binding"]
    b.update(workflowCommit="4" * 40, loginRun="9910", runId="9920", intent=uuid4().hex)
    approval = release.historical_approval(b) | dict(acceptance=prior["acceptance"])
    prior.update(createdAt="2026-01-01T22:50:00Z", approvalSha256=digest(stable.encoded(approval)), permitAttempted=False,
                 receipt="evidence-" + b["intent"])
    jobs = [dict(id=i, name=mode, run_id=int(b["runId"]), run_attempt=1, head_sha=b["workflowCommit"],
                 status="completed", conclusion="skipped", steps=[]) for i, mode in
            enumerate([stable.MODE, stable.login.MODE, retry.oidc.JOB], 1)]
    jobs[0].update(conclusion="failure", steps=[dict(name=name, status="completed", conclusion=result)
        for name, result in zip(stable.PUSH_STEPS + [stable.ISSUE_PUSH], ["success"] * 2 + ["failure"] + ["skipped"] * 5)])
    record = dict(total_count=3, jobs=jobs)
    put(root / "jobs.json", record)
    pending(root / "ledger", prior, release.job_facts(record, "failure", prior_failure=True), False)
    return prior


def diagnosis(root, row):
    b = row["binding"]
    fields = {k: b[k] for k in ("assetId", "draftId", "fileName", "tagCommit", "tagObject", "workflowCommit")}
    folder = root / "diagnosis"
    folder.mkdir()
    scope = dict(fields=fields, assetsSha256=b["assetsSha256"])
    observations = dict(symbolArchive=404, target=dict(status="pending", main=[200], symbols=[404] * 3,
                        downloadSha256="b" * 64, signature=dict(owners=[retry.oidc.OWNER])))
    checks = {phase: put(folder / (phase + ".json"), dict(scope=scope, observations=observations, actionsAllowed=False))
              for phase in ("before", "after")}
    login = stable.load(root / "10/issuer.json")["login"]
    identity = dict(diagnosticRun="9940", intent=uuid4().hex, observedAt="2026-01-01T23:59:30Z")
    proof = identity | checks | dict(workflowCommit=b["workflowCommit"], diagnosticJob=9941, status="in_progress",
                                    login=dict(jobId=login["jobId"], issuer=login, success=True))
    return identity | dict(commit=b["workflowCommit"], loginRun=b["loginRun"], until="2026-01-02T00:30:00Z",
                           reportSha256=put(folder / "diagnosis.json", proof))


def finish(case, n):
    # 原普通夹具的三次作业共用同一时间。此处按天分开，验证相邻两件的关闭和登记次序。
    seed = case.sample.seed
    upload, login, event = case.sample.upload_files, case.sample.login_run, simulation.event
    at = f"2026-01-0{n - 8}T00:00:00Z"
    expiry = at[:10] + "T01:00:00.0000000Z"

    def dated(run, stamp):
        run.update(createdAt=stamp, updatedAt=stamp)
        for job in run["jobs"]:
            for step in job["steps"]:
                step.update(startedAt=stamp, completedAt=stamp)
        return run

    def seed_at_head(*args, **kwargs):
        seed(*args, head="5" * 40, **kwargs)

    def files():
        upload()
        dated(case.sample.run_data, at)
        case.sample.start = case.sample.start.replace("2026-01-01T00:00:00Z", at)

    chain.issuer.clock.return_value = reader.utc(at[:10] + "T01:00:00Z")
    with patch.object(case.sample, "seed", seed_at_head), patch.object(case.sample, "upload_files", files), \
            patch.object(case.sample, "login_run",
            lambda: dated(login(), f"2026-01-0{n - 9}T23:59:21Z")), patch.object(simulation, "event",
            lambda *args: event(*args) | dict(expires=expiry)):
        case.finish(n)


def prepare(root, through):
    case = simulation.ContinuationTests()
    try:
        with patch.object(pair.fixture, "TemporaryDirectory", return_value=nullcontext(root)):
            case.setUp()
        case.options()
        (root / "prior.json").write_bytes(case.path.read_bytes())
        rows = {"9": dict(consumption=stable.load(case.history.paths["summary"])["consumption"])}
        for n in range(10, through + 1):
            finish(case, n)
            book = case.case.ledger()
            rows[str(n)] = chain.successor(book, n, case.history.case.entries, root, rows, live=True)
        prior = failure(root, case.case.release, book.records[9])
        original = book.release.identity | dict(records=book.records[:9] + [prior])
        stable.write_durable_json(root / "failure.json", original)
        pins = dict(approval=chain.APPROVAL, prefix=pair.pair.PREFIX_SHA, jobs=sha256(root / "jobs.json"),
                    original=sha256(root / "failure.json"), prior=digest(stable.encoded(prior)))
        pin = put(root / "fixture.json", pins)
        return book, case.history.case.entries, rows, prior, pin
    finally:
        case.doCleanups()


def stages(root, *, unknown=None, through=12):
    """空目录专用。逐次落盘并暂停供外部进程复核。unknown=11 或 12 使用独立分支。"""
    if not root.is_absolute() or any(root.iterdir()) or unknown not in (None, 11, 12):
        raise ValueError("仅限独占空目录及指定分支")
    book, entries, rows, prior, fixture_pin = prepare(root, through)
    reserve = root / "prepared"
    reserve.mkdir()
    suffix = book.records[9:]
    book.records = book.records[:9]
    for n, row in enumerate(suffix, 10):
        (book.work / row["receipt"]).rename(reserve / row["receipt"])
        (root / str(n)).rename(reserve / str(n))
    if through >= 11:
        (root / "retry-11").rename(reserve / "retry-11")
    index = dict(schemaVersion=3, inventorySha256=stable.INDEX_SHA, work="ledger", failure="failure.json",
                 jobs="jobs.json", priorIndex="prior.json", diagnosis=None, attempts={}, items={}, closures={},
                 pairLedgerSha256=book.pair.ledger_sha)

    def save(name, row):
        stable.write_durable_json(book.path, book.release.identity | dict(records=book.records + [row]))
        index["ledgerSha256"] = sha256(book.path)
        index["filesSha256"] = digest(stable.encoded(chain.history._history(book)[0]))
        return name, put(root / "successor.json", index), fixture_pin

    yield save("failure10", prior)
    for n, row in enumerate(suffix, 10):
        pos = str(n)
        folder = root / pos
        folder.mkdir()
        row["createdAt"] = f"2026-01-0{n - 9}T23:59:40Z"
        if n == 10:
            index["diagnosis"] = "diagnosis"
            (reserve / pos / "issuer.json").rename(folder / "issuer.json")
            row.pop("acceptance")
            row["recovery"] = dict(source=stable.RETRY_SOURCE, prior=prior, priorPermit="", diagnosis=diagnosis(root, row))
            extra = dict(recovery=row["recovery"])
        else:
            row["acceptance"] = chain.binding(index, reader.reader_sha()) | dict(
                historySha256=prior["acceptance"]["historySha256"])
            extra = dict(acceptance=row["acceptance"])
        approval = book.release.historical_approval(row["binding"]) | extra
        row["approvalSha256"] = put(folder / "approval.json", approval)
        index["attempts"][pos] = pos
        if n > 10:
            intent = {k: v for k, v in row.items() if k not in ("observation", "receiptSha256")}
            intent.update(status="intent", binding=row["binding"].copy(), permitAttempted=False)
            intent["binding"].pop("runId")
            yield save("intent" + pos, intent)
            if unknown == n:
                intent.update(binding=row["binding"], permitAttempted=True)
                yield save("unknown" + pos, intent)
                return
            for name in ("run.json", "cli.txt"):
                (reserve / pos / name).rename(folder / name)
            result = stable.load(reserve / row["receipt"] / row["observation"] / "result.json")
            accepted = row.copy()
            pending(book.work, accepted, result["facts"], True)
            yield save("accepted" + pos, accepted)
        work = book.work / row["receipt"]
        work.mkdir(exist_ok=True)
        (reserve / row["receipt"] / row["observation"]).rename(work / row["observation"])
        for path in (reserve / pos).iterdir():
            if path.name not in ("approval.json", "close.json", "scope.txt", "issuer.json", "snapshot.json", "report.json"):
                path.rename(folder / path.name)
        save("snapshot", row)
        (folder / "snapshot.json").write_bytes(book.path.read_bytes())
        report = stable.load(reserve / pos / "report.json")
        report["sha256"]["ledger"] = index["ledgerSha256"]
        entry = entries[pos]
        entry["reportSha256"] = put(folder / "report.json", report)
        if n == 11:
            (reserve / "retry-11").rename(root / "retry-11")
            receipt = root / "retry-11/receipt.json"
            data = stable.load(receipt)
            data["main"]["reportSha256"] = entry["reportSha256"]
            entry["consumptionSha256"] = put(receipt, data)
        index["items"][pos] = entry | dict(closeSha256=None)
        yield save("verified" + pos, row)
        for name in ("scope.txt", "issuer.json"):
            if (reserve / pos / name).exists():
                (reserve / pos / name).rename(folder / name)
        close = stable.load(reserve / pos / "close.json")
        consumption = entries[str(n if n % 2 else n - 1)]["consumptionSha256"]
        close.update(approvalSha256=row["approvalSha256"], reportSha256=entry["reportSha256"],
                     consumptionSha256=consumption)
        entry["closeSha256"] = put(folder / "close.json", close)
        index["items"][pos] = entry
        fact = rows[pos]
        fact["consumption"]["receiptSha256"] = consumption
        fact["report"]["sha256"] = entry["reportSha256"]
        fact["close"]["sha256"] = entry["closeSha256"]
        pair_index = {pos: entry}
        if n % 2 == 0:
            fact["reusedConsumption"] = consumption
            pair_index[str(n - 1)] = {k: entries[str(n - 1)][k] for k in ("report", "reportSha256")}
        check = dict(fact=fact, entries=pair_index, ledgerSha256=index["ledgerSha256"], verifiedPrefix=n,
                     pairLedgerSha256=book.pair.ledger_sha, actionsAllowed=False)
        name = "check-" + pos + ".json"
        index["closures"][pos] = dict(reference=name, sha256=put(root / name, check))
        yield save("closed" + pos, row)
        book.records.append(row)


@contextmanager
def isolated(root, fixture_pin, *, ordinary=False):
    case = unittest.TestCase()
    try:
        pins = json_bytes(read(root / "fixture.json", fixture_pin))
        for obj, key, value in ((retry, "PRIOR", pins["prior"]), (retry, "ORIGINAL", pins["original"]),
                                (retry, "JOBS", pins["jobs"]), (pair.pair, "PREFIX_SHA", pins["prefix"]),
                                (chain, "APPROVAL", pins["approval"]), (chain, "LOCATION", digest(b"approval.json")),
                                (chain.history, "SCOPE", "offline-106-simulation")):
            case.enterContext(patch.object(obj, key, value))
        draft = chain.existing_106.public.draft
        pair.fixture.isolated(case)
        if ordinary:
            case.enterContext(patch.object(chain.existing_106.public, "draft", draft))
        sample = component.HandoffTests()
        sample.release = stable.Release()
        sample.release.identity["scope"] = "offline-106-simulation"
        original = stable.Release.__init__

        def simulated(release):
            original(release)
            release.identity["scope"] = "offline-106-simulation"

        case.enterContext(patch.object(stable.Release, "__init__", simulated))
        case.enterContext(patch.object(pair.pair.release_history, "_payload"))
        probe = chain.consume.probe

        def downloads(folder, binding, observation):
            name = binding["subject"]["packageId"]
            if name not in (probe.JOB, probe.MAIL):
                return pair.fixture.sample_downloads(folder, binding, observation)
            sample.archives = {probe.CORE: "a" * 64, name: ("b" if name == probe.JOB else "c") * 64}
            return sample.downloads(folder, binding, observation)

        case.enterContext(patch.object(retry.report.public, "verify_downloads", downloads))
        case.enterContext(patch.object(chain.consume, "read", side_effect=lambda path, expected:
            stable.encoded(dict(packages=sample.release.packages)) if path.name == "manifest.json" else read(path, expected)))
        case.enterContext(patch.object(probe, "inspect", side_effect=sample.inspect))
        for obj, method in ((socket.socket, "connect"), (subprocess, "Popen"), (stable, "github_write"),
                            (stable.oidc, "github"), (chain.issuer, "fetch"), (chain.issuer, "clock"),
                            (stable.Ledger, "save"), (stable.Ledger, "submit"), (stable.Ledger, "plan")):
            if not ordinary or obj in (socket.socket, subprocess):
                case.enterContext(patch.object(obj, method, side_effect=AssertionError("禁止外部动作及账本写入")))
        yield
    finally:
        case.doCleanups()


if __name__ == "__main__":
    with isolated(Path(sys.argv[1]), sys.argv[2]):
        sys.exit(reader.main(["--root", sys.argv[1], "--index", str(Path(sys.argv[1]) / "successor.json"),
                              "--index-sha256", sys.argv[3]]))
