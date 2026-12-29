"""合成两账和原始步骤，断网复验旧链及拒绝场景。无生产锚点。"""

from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
from shutil import copytree
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    from existing_106_proof import digest, ref, utc
    import publish_106_stable as stable
    import stable_106_unsent as unsent
    import test_106_continue as fixture
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


LOGIN = "2026-01-02T00:00:00Z"
DISPATCH = "2026-01-02T00:10:00Z"


def workflow(release, b, login):
    mode = stable.login.MODE if login else stable.MODE
    at = LOGIN if login else DISPATCH
    result = "success" if login else "failure"
    run = dict(id=int(b["loginRun" if login else "runId"]), run_attempt=1, head_sha=b["workflowCommit"],
               actor=b["publisher"], triggering=b["publisher"], event="workflow_dispatch", head_branch="main",
               repo=b["repository"], head_repo=b["repository"], path=b["workflow"], workflow_id=800,
               display_title=stable.oidc.run_title(mode, "" if login else b["intent"], release.batch),
               created_at=at, run_started_at=at, updated_at=at, status="completed", conclusion=result)
    names, skipped = fixture.steps(mode)
    if not login:
        skipped = names[3:] + ["Post 准备 NuGet CLI"]
        names = names + ["Post 准备 NuGet CLI"]
    steps = ["Set up job", *names, "Post " + stable.CHECKOUT, "Complete job"]
    rows = []
    others = [stable.MODE, stable.oidc.JOB] if login else [stable.oidc.JOB, stable.login.MODE]
    for i, name in enumerate([mode, *others]):
        rows.append(dict(id=(10000 if login else 11000) + i, name=name, run_id=run["id"], run_attempt=1,
                         head_sha=b["workflowCommit"], started_at=at, completed_at=at, status="completed",
                         conclusion="skipped" if i else result, steps=[]))
    numbers = [*range(1, 8), 14, 15] if login else [*range(1, 10), 17, 18, 19]
    for number, name in zip(numbers, steps, strict=True):
        conclusion = "skipped" if name in skipped else "failure" if name == stable.oidc.PREPARE_STEP else "success"
        rows[0]["steps"].append(dict(name=name, number=number, started_at=at, completed_at=at,
                                     status="completed", conclusion=conclusion))
    jobs = dict(total_count=3, jobs=rows)
    return run, jobs, release.job_facts(jobs, result, login_only=login)


def pending(folder, b, package, at):
    folder.mkdir(parents=True)
    dll = folder / Path(package["dll"]["path"]).name
    dll.write_bytes(b"sample-dll")
    debug = dict(name="Abp.HangFire.AspNetCore.pdb", guid="AB" * 16, stamp=1, age=1,
                 checksum="SHA256:" + digest(bytes(20)).upper())
    (folder / "codeview.log").write_text(json.dumps(debug) + "\n\n退出码 0\n")
    log = folder / "signature.log"
    log.write_text("Signature type: Repository\nService index: https://api.nuget.org/v3/index.json\n"
                   f"Owners: {b['publisher']}\n" +
                   ("  SHA256 hash: " + "A" * 64 + "\ntrace: SHA256 hash: " + "A" * 64 + "\n") +
                   "Timestamp: 01/01/2026 00:00:00\n  SHA256 hash: " + "B" * 64 +
                   "\ntrace: SHA256 hash: " + "B" * 64 + "\n退出码 0\n")
    certs = dict(index=dict(allRepositorySigned=True,
                        signingCertificates=[dict(fingerprints={unsent.public.check.SHA256_OID: "A" * 64})]))
    for key, name in (("serviceIndex", "service.json"), ("readback", "certificates.json")):
        url = unsent.public.fetch.endpoint(unsent.public.fetch.RESOURCES[name])
        certs[key] = dict(url=url, effectiveUrl=url, httpStatus=200)
    (folder / "repository-signatures.json").write_bytes(stable.encoded(certs))
    signature = unsent.public.signature_report(log.read_text(), ["A" * 64]) | dict(logSha256=sha256(log))
    url = unsent.public.fetch.endpoint(stable.public.package_url(b["packageId"], b["packageVersion"]))
    main = dict(signature=signature, observations=[dict(url=url, effectiveUrl=url, httpStatus=200)], downloadSha256="b"*64)
    symbols = dict(debug=debug, dllSha256=sha256(dll), observations=[dict(url=u, effectiveUrl=u, httpStatus=404,
                   retryAfter=None) for u in unsent.public.pdb_urls(debug)])
    result = dict(packageId=b["packageId"], version=b["packageVersion"], manifestSha256=stable.MANIFEST_SHA,
                  main=main, symbols=symbols, status="pending", recordedAt=at)
    (folder / "receipt.json").write_bytes(stable.encoded(result))
    return result


class LegacyReaderTests(unittest.TestCase):
    def test_fixed_blobs_batched_per_review(self):
        paths = ["eng/" + name for name in unsent.BASE + unsent.EXTRA] + [stable.login.WORKFLOW]
        data = {path: path.encode() + b"\n\x00" for path in paths}
        raw = b"".join(b"a" * 40 + b" blob %d\n" % len(body) + body + b"\n" for body in data.values())
        with patch.object(unsent.subprocess, "check_output", return_value=raw) as command:
            self.assertEqual(unsent._blobs(paths), data)
            first = unsent.legacy_reader()
            self.assertEqual(command.call_count, 2)
            self.assertEqual(command.call_args.kwargs["input"].decode().splitlines(),
                             [unsent.COMMIT + ":" + path for path in paths])
            command.return_value = raw.replace(b"eng/", b"xxx/", 1)
            self.assertNotEqual(unsent.legacy_reader(), first)
            for damaged in (raw[:-1], raw + b"x", raw.replace(b" blob ", b" tree ", 1), b"missing\n"):
                command.return_value = damaged
                with self.assertRaises(VerificationError):
                    unsent.legacy_reader()


class UnsentTests(unittest.TestCase):
    """其他模块可复用 setUp 中的 work、anchor 与原材料，测试结束须调用 doCleanups。"""

    def setUp(self):
        # 模拟冻结源，仍从独立索引校验签前主符、版本表和 DLL 原字节。
        source = Path(self.enterContext(TemporaryDirectory())).resolve() / "inventory.json"
        frozen = stable.load(stable.INDEX)
        name = frozen["archives"][8]["id"]
        pkg = frozen["packages"][name]
        pkg["dll"]["sha256"] = digest(b"sample-dll")
        expected = dict(Guid="ab"*16, Path=Path(pkg["pdb"]["path"]).name, Stamp=1)
        manifest = dict(inputs=dict(binaries={name: dict(pdb=expected)}))
        versions = {name: "0.2.0"}
        frozen.update(manifestSha256=digest(stable.encoded(manifest)), versionsSha256=digest(stable.encoded(versions)))
        raw_pdb = bytes.fromhex("ab"*16) + (1).to_bytes(4, "little")
        pkg["pdb"]["sha256"] = digest(raw_pdb)
        symbols = BytesIO()
        with ZipFile(symbols, "w") as archive:
            archive.writestr(pkg["pdb"]["path"], raw_pdb)
        for item, raw in zip(frozen["archives"][8:10], (b"main", symbols.getvalue()), strict=True):
            item.update(sha256=digest(raw), bytes=len(raw))
        source.write_bytes(stable.encoded(frozen))
        self.enterContext(patch.multiple(stable, INDEX=source, INDEX_SHA=sha256(source),
                                         MANIFEST_SHA=frozen["manifestSha256"]))
        base = self.base = fixture.ContinuationTests()
        self.addCleanup(base.doCleanups)
        base.setUp()
        self.case = base.case
        self.root, self.work = base.root, self.case.work
        self.enterContext(patch.object(unsent, "_blobs", side_effect=lambda paths: {p: p.encode() for p in paths}))
        self.enterContext(patch.object(stable, "ISSUER_TAG", ("offline-106-simulation", "v10.6.0", "3"*40, "2"*40)))
        self.enterContext(patch.object(unsent, "now", return_value=utc("2026-01-03T00:00:00Z")))
        book = self.case.ledger()
        release = book.release
        index = stable.load(base.options().acceptance)
        acceptance = unsent.continuation.binding(index, unsent.legacy_reader())
        draft = release.historical_approval(dict(loginRun="910", workflowCommit=unsent.COMMIT, draftId="200",
            assetId="310", fileName=self.case.names[9], tagCommit="2"*40, tagObject="3"*40))
        approval = draft | dict(acceptance=acceptance)
        b = self.binding = draft | dict(runId="911", intent="a"*32, assetsSha256=book.records[0]["binding"]["assetsSha256"])
        row = self.row = dict(binding=b, createdAt=DISPATCH, approvalSha256=digest(stable.encoded(approval)),
                              acceptance=acceptance, status="intent", receipt="evidence-" + b["intent"], permitAttempted=False)
        prefix = self.case.path.read_bytes()
        book.records.append(row)
        book.save()
        dispatched = self.case.path.read_bytes()
        login_run, login_jobs, login = workflow(release, b, True)
        run, jobs, facts = workflow(release, b, False)
        event = unsent.issuer.identity(b, "login") | dict(startedAt=LOGIN, completedAt=LOGIN,
                                                         expires="2026-01-02T01:00:00.0000000Z")
        login["issuer"] = unsent.issuer.check(event, b, "login", login["jobId"], LOGIN, LOGIN)
        asset = dict(id=310, label="", size=b["bytes"], name=b["fileName"], state="uploaded",
                     digest="sha256:" + b["uploadSha256"], updated_at=LOGIN)
        runs = [{k: v[k] for k in ("id", "head_sha", "created_at", "status", "conclusion", "event", "run_attempt")}
                for v in (run, login_run)]
        runs[0].update(status="queued", conclusion=None)
        url = unsent.public.fetch.urls(b["packageId"], b["packageVersion"])[b["fileName"]]
        archive = dict(url=url, requestedUrl=url, httpStatus=404, recordedAt=LOGIN,
                       effectiveUrl="https://globalcdn.nuget.org/symbol-packages/" + b["fileName"].lower())
        self.gate = self.root / ("gate-" + b["intent"])
        package = release.packages[b["packageId"]]
        pending(self.gate / "target", b, package, LOGIN)
        (self.gate / "symbol-archive.json").write_bytes(stable.encoded(archive))
        self.folder = self.work / row["receipt"] / ("f"*32)
        result = dict(binding=b, facts=facts, proofSha256=None, accepted=False, status="pending",
                      public=pending(self.folder, b, package, DISPATCH), evidence=self.folder.name)
        (self.folder / "result.json").write_bytes(stable.encoded(result))
        row.update(status="pending", observation=self.folder.name, receiptSha256=sha256(self.folder / "result.json"))
        book.save()
        self.inputs = dict(prefix=prefix, dispatched=dispatched, snapshot=self.case.path.read_bytes(),
                           binding=b, approval=approval, index=index, login=login, loginRun=login_run,
                           loginJobs=login_jobs, dispatches=dict(total_count=2, runs=runs), run=run, attempt=deepcopy(run),
                           jobs=jobs, facts=facts, assetBefore=asset, assetAfter=deepcopy(asset),
                           archive=archive | dict(recordedAt=DISPATCH, bodyReturned=False),
                           manifest=manifest, versions=versions, main=b"main", symbols=symbols.getvalue())
        self.materials = self.root / "sample"
        self.materials.mkdir()
        self.registration = self.materials / "registration.json"
        self.pins = {}
        for key in self.inputs:
            self.save(key)
        self.anchor = self.pin()

    def save(self, key):
        path = self.materials / key
        if key in ("main", "symbols"):
            path = self.materials / stable.load(stable.INDEX)["archives"][8 if key == "main" else 9]["path"]
            path.parent.mkdir(exist_ok=True)
        value = self.inputs[key]
        path.write_bytes(value if type(value) is bytes else stable.encoded(value))
        self.pins[key] = ref(path.relative_to(self.root).as_posix(), path.read_bytes())

    def pin(self, **changes):
        files = {p.relative_to(self.root).as_posix(): dict(bytes=p.stat().st_size, sha256=sha256(p))
                 for d in (self.work, self.case.folder, self.gate) for p in d.rglob("*") if p.is_file()}
        record = dict(schemaVersion=1, registration="sample/registration.json", ledger="ledger",
                      bindingSha256=digest(stable.encoded(self.binding)),
                      files=files, sources=self.pins, recordedAt=DISPATCH, expiresAt="2026-01-04T00:00:00Z")
        self.registration.write_bytes(stable.encoded(record | changes))
        return unsent.Anchor(self.root, self.registration, sha256(self.registration))

    def review(self, **kwargs):
        return unsent.review(self.work, anchor=self.anchor, **kwargs)

    def test_replay(self):
        report = self.review()
        self.assertEqual(report["exception"]["status"], "closed-by-exception")
        self.assertFalse(report["actionsAllowed"])
        self.assertEqual(report["original"], self.row)
        self.assertEqual(report["disposition"], "unknown")
        self.assertEqual(len(report["facts"]["steps"]), 7)

    def test_no_self_approval_copy_link_or_rehash(self):
        with self.assertRaises(VerificationError):
            unsent.review(self.work)
        copy = self.root / "copied.json"
        copy.write_bytes(self.registration.read_bytes())
        with self.assertRaises(VerificationError):
            unsent.review(self.work, anchor=unsent.Anchor(self.root, copy, sha256(copy)))
        original = self.materials / "binding"
        raw = original.read_bytes()
        other = self.root / "other"
        original.rename(other)
        original.symlink_to(other)
        with self.assertRaises(VerificationError):
            self.review()
        original.unlink()
        os.link(other, original)
        with self.assertRaises(VerificationError):
            self.review()
        original.unlink()
        original.write_bytes(raw)
        self.inputs["binding"] = self.binding | dict(intent="c"*32)
        self.save("binding")
        self.pin()
        with self.assertRaises(VerificationError):
            self.review()
        self.anchor = self.pin()
        with self.assertRaisesRegex(VerificationError, "原绑定与原账"):
            self.review()

    def test_revoked_expired_or_conflicting(self):
        revoked = self.materials / "revoked"
        revoked.touch()
        with self.assertRaises(VerificationError):
            self.review()
        self.assertTrue(self.review(history_only=True)["historyOnly"])
        revoked.unlink()
        with patch.object(unsent, "now", return_value=utc("2026-01-04T00:00:00Z")):
            with self.assertRaises(VerificationError):
                self.review()
            self.assertFalse(self.review(history_only=True)["actionsAllowed"])
        (self.materials / "conflict").touch()
        with self.assertRaises(VerificationError):
            self.review(history_only=True)

    def test_run_identity_login_and_permit(self):
        data = self.inputs
        for key, change in (("assetAfter", dict(label="x")), ("assetBefore", dict(label="x")),
                            ("attempt", dict(id=20)), ("run", dict(run_attempt=2)), ("run", dict(run_attempt=True)),
                            ("run", dict(status="in_progress")), ("run", dict(head_repo="other")),
                            ("attempt", dict(actor="other")), ("loginRun", dict(event="push")),
                            ("loginRun", dict(head_sha="a"*40)), ("login", dict(jobId="32")),
                            ("dispatches", dict(total_count=3)), ("facts", dict(success=True))):
            with self.subTest(key=key, change=change), patch.dict(data[key], change), self.assertRaises(VerificationError):
                unsent._runs(self.case.release, self.row, data, unsent.now())
        with patch.dict(data["login"]["issuer"]["event"], role="upload"), self.assertRaises(VerificationError):
            unsent._runs(self.case.release, self.row, data, unsent.now())
        with patch.dict(self.row, permitAttempted=True), self.assertRaises(VerificationError):
            unsent._original(self.case.ledger(), self.row, data, self.pins)

    def test_missing_eighth_step_or_any_send(self):
        jobs = self.inputs["jobs"]
        active = jobs["jobs"][0]
        steps = active["steps"]
        for i in range(len(steps)):
            with self.subTest(missing=i), patch.dict(active, steps=steps[:i] + steps[i+1:]), \
                    self.assertRaises(VerificationError):
                unsent._jobs(self.binding, self.inputs["run"], jobs)
        for i in range(4, 9):
            for outcome in ("success", "failure", "cancelled", "timed_out"):
                with self.subTest(index=i, outcome=outcome), patch.dict(steps[i], conclusion=outcome), \
                        self.assertRaises(VerificationError):
                    unsent._jobs(self.binding, self.inputs["run"], jobs)
        for item, change in ((steps[0], dict(name="unknown")), (steps[-1], dict(conclusion="failure")),
                             (steps[1], dict(number=1)), (active, dict(run_attempt=2)), (active, dict(run_id=1)),
                             (active, dict(head_sha="0"*40)), (jobs["jobs"][1], dict(id=active["id"])),
                             (jobs["jobs"][2], dict(steps=steps)), (jobs, dict(total_count=4))):
            with self.subTest(change=next(iter(change))), patch.dict(item, change), self.assertRaises(VerificationError):
                unsent._jobs(self.binding, self.inputs["run"], jobs)

    def test_unreferenced_conflict_or_unfinished_readback(self):
        old = self.folder.parent / ("e"*32)
        copytree(self.folder, old)
        path = old / "result.json"
        receipt = stable.load(path) | dict(evidence=old.name)
        for change in (dict(accepted=True), dict(proofSha256="f"*64), dict(status="conflict"), dict(existing={}),
                       dict(facts=receipt["facts"] | dict(success=True)), dict(binding=self.binding | dict(runId="500"))):
            path.write_bytes(stable.encoded(receipt | change))
            self.anchor = self.pin()
            with self.subTest(key=next(iter(change))), self.assertRaises(VerificationError):
                self.review()
        path.write_bytes(stable.encoded(receipt))
        self.anchor = self.pin()
        self.assertFalse(self.review()["actionsAllowed"])
        (self.root / ("readback-" + self.binding["intent"])).mkdir()
        with self.assertRaises(VerificationError):
            self.review()

    def test_main_symbol_and_pdb_occupancy(self):
        target = self.gate / "target" / "receipt.json"
        data = stable.load(target)
        observations = data["symbols"]["observations"]
        for part, change in ((data["main"], dict(downloadSha256="0"*64)),
                             (data["symbols"], dict(observations=observations[:2])),
                             (observations[0], dict(httpStatus=403)), (observations[1], dict(httpStatus=200)),
                             (observations[2], dict(effectiveUrl="https://other.invalid")),
                             (data["symbols"]["debug"], dict(guid="0"*32))):
            with self.subTest(key=next(iter(change))), patch.dict(part, change):
                target.write_bytes(stable.encoded(data))
                self.anchor = self.pin()
                with self.assertRaises(VerificationError):
                    self.review()
        target.write_bytes(stable.encoded(data))
        for change in (dict(httpStatus=200), dict(bodyReturned=True), dict(effectiveUrl="https://other.invalid")):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                unsent._archive(self.binding, self.inputs["archive"] | change)
        self.inputs["symbols"] = b"wrong"
        self.save("symbols")
        self.anchor = self.pin()
        with self.assertRaisesRegex(VerificationError, "冻结主符"):
            self.review()

    def test_no_new_reader_or_changed_history(self):
        with patch.object(unsent, "_blobs", side_effect=lambda paths: dict.fromkeys(paths, b"other")), self.assertRaisesRegex(VerificationError, "原读者"):
            self.review()
        path = self.base.history.paths["summary"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(VerificationError):
            self.review()

    def test_race_or_leftover(self):
        original = unsent._observations

        def change(*args):
            result = original(*args)
            (self.materials / "facts").touch()
            return result

        with patch.object(unsent, "_observations", change), self.assertRaisesRegex(VerificationError, "漂移"):
            self.review()
        (self.folder / "orphan").touch()
        with self.assertRaisesRegex(VerificationError, "清单"):
            self.review()

    def test_duplicate_keys_and_dispatched_snapshot(self):
        dispatched = self.inputs["dispatched"]
        self.inputs["dispatched"] = dispatched.replace(b'"911"', b'"912"')
        self.save("dispatched")
        self.anchor = self.pin()
        with self.assertRaisesRegex(VerificationError, "原派发"):
            self.review()
        self.inputs["dispatched"] = dispatched.replace(b'{', b'{"records": [],', 1)
        self.save("dispatched")
        self.anchor = self.pin()
        with self.assertRaisesRegex(VerificationError, "重复"):
            self.review()

    def test_restart_old_facts_only(self):
        # 模拟外层已解析的专用行。报告读者依然会从当前路径加载账本。
        book = self.case.ledger()
        new = dict(binding=self.binding | dict(intent="d"*32, loginRun="912"), receipt="evidence-" + "d"*32,
                   status="intent", unsent=dict(prior=book.records[9]), permitAttempted=False)
        book.records[9] = new
        book.save()
        book.ledger_sha = sha256(book.path)
        with self.assertRaises(VerificationError):
            self.review()
        # 仅替代尚未接入的当前账加载，保留第九件汇总、双账、所有原件与旧失败的实际重验。
        with patch.object(stable, "Ledger", side_effect=lambda release, work: book):
            result = self.review(replacement=book)
            self.assertTrue(result["historyOnly"])
            self.assertEqual(result["original"], self.row)
            self.assertFalse(result["actionsAllowed"])
            new["unsent"]["prior"]["permitAttempted"] = True
            book.save()
            book.ledger_sha = sha256(book.path)
            with self.assertRaises(VerificationError):
                self.review(replacement=book)


if __name__ == "__main__":
    unittest.main()
