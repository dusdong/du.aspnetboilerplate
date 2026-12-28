"""合成两账，拒绝网络、进程及写入，复核单件预检到原底稿的边界。"""

from contextlib import redirect_stdout
from hashlib import sha256 as hash_bytes
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import publish_106_stable as stable
    import stable_106_preflight as check
    import stable_106_acceptance as acceptance
    import test_release_pair as pair
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


HEAD = "4" * 40
SAVE = stable.Ledger.save


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle = self.root / "bundle"
        self.versions = self.root / "versions.json"
        self.versions.write_bytes(b"{}")
        index = stable.load(stable.INDEX)
        for row in index["archives"][8:10]:
            path = self.bundle / row["path"]
            path.parent.mkdir(parents=True)
            path.write_bytes(b"x" * row["bytes"])
            row["sha256"] = sha256(path)
        frozen = self.root / "index"
        frozen.write_bytes(stable.encoded(index))
        self.enterContext(patch.object(stable, "INDEX", frozen))
        self.enterContext(patch.object(stable, "INDEX_SHA", sha256(frozen)))
        self.inventory = self.enterContext(patch.object(check, "inventory", return_value=index))

        # 沿用已有离线夹具建立有效原账、独立账及引用。构造完成后禁用模拟写入。
        case = self.case = pair.PairTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.start_seven()
        case.indexed.add(7)
        case.check_seven(0)
        self.advance(8)
        self.enterContext(patch.object(stable.Release, "check_source"))
        self.enterContext(patch.object(stable.Ledger, "save", side_effect=AssertionError("禁止改账")))
        self.enterContext(patch.object(stable, "github_write", side_effect=AssertionError("禁止写入")))
        stable.Release.check_login.return_value = {"success": True}
        self.user = dict(id=3461709, login="dusdong")
        self.repo = dict(id=1469580541, owner=self.user.copy(), full_name=check.oidc.REPO,
                         default_branch="main", permissions={"push": True})
        self.enterContext(patch.object(check, "command", side_effect=self.command))
        self.workflows = [dict(id=i, path=str(p.relative_to(check.ROOT)), state="active") for i, p in enumerate(
            sorted((check.ROOT / ".github/workflows").glob("publish-*.yml")), 1)]
        self.runs = [self.run_row(i) for i in range(1000, 1101)]
        self.enterContext(patch.object(check.oidc, "github", side_effect=self.get))
        case.archive.get.side_effect = self.nuget
        self.registration = self.symbol = 404

    def advance(self, n):
        case = self.case
        fields = case.plan_args_for_seven() | dict(fileName=case.names[n - 1], assetId=str(300 + n), loginRun=str(100 + n))
        plan = stable.encoded(case.release.approval(fields))
        case.invoke("submit", *case.submit_args(plan.decode()), cli=stable.main)
        case.indexed.add(n)
        case.invoke("reconcile", "--archive", case.names[n-1], cli=stable.main)

    def command(self, *args):
        if args[0] == "git":
            return {"branch": "main", "rev-parse": HEAD, "remote": f"https://github.com/{check.oidc.REPO}.git",
                    "--no-optional-locks": ""}[args[1]]
        if args[1] == "auth":
            self.assertEqual(args, ("gh", "auth", "status", "--hostname", "github.com"))
            return ""
        self.assertEqual(args[:6], ("gh", "api", "--hostname", "github.com", "--method", "GET"))
        return json.dumps(self.user if args[6] == "user" else self.repo)

    def run_row(self, run_id):
        workflow = next(w for w in self.workflows if w["path"] == stable.login.WORKFLOW)
        return dict(id=run_id, path=workflow["path"], workflow_id=workflow["id"], head_sha=HEAD, status="completed",
                    run_attempt=1, conclusion="success", updated_at="2026-12-27T00:00:00Z")

    def get(self, endpoint):
        if endpoint == "environments/nuget-r5":
            return dict(id=8, name="nuget-r5", protection_rules=[], deployment_branch_policy=None)
        if endpoint == "actions/workflows?per_page=100&page=1":
            return dict(total_count=len(self.workflows), workflows=self.workflows)
        page = int(endpoint.split("=")[-1])
        rows = [row for row in self.runs if str(row["workflow_id"]) == endpoint.split("/")[2]]
        return dict(total_count=len(rows), workflow_runs=rows[(page - 1) * 100:page * 100])

    def nuget(self, url):
        code = self.symbol if "/symbolpackage/" in url else self.registration
        url = check.fetch.endpoint(url)
        return {"url": url, "effectiveUrl": url, "httpStatus": code}, None

    def invoke(self, sequence=9, *, code=0, before=None, login="1200", pin=None):
        output = self.root / uuid4().hex
        args = ["--work", self.case.work, "--bundle", self.bundle, "--versions", self.versions,
                "--workflow-commit", HEAD, "--sequence", sequence, "--output", output]
        if before:
            args.extend(["--login-run", login, "--before", before, "--before-sha256", pin or sha256(before)])

        def snapshot():
            return {p: sha256(p) for p in self.case.root.rglob("*") if p.is_file()}

        original = snapshot()
        with redirect_stdout(StringIO()) as stream:
            result = check.main(list(map(str, args)))
        self.assertEqual(result, code, stream.getvalue())
        self.assertEqual(original, snapshot())
        self.assertNotIn(str(self.root), stream.getvalue())
        self.assertNotIn("secret-marker", stream.getvalue())
        self.assertNotIn("private", stream.getvalue())
        report = json.loads(stream.getvalue())
        self.assertIs(report["actionsAllowed"], False)
        self.assertEqual(report, stable.load(output / "report.json"))
        self.assertNotIn("receiptSha256", stream.getvalue())
        self.assertEqual({p.name for p in output.iterdir()},
                         {"report.json", "approval.json"} if before and not code else {"report.json"})
        return output, report

    def test_main_and_login_plan(self):
        directory, before = self.invoke()
        self.assertEqual((before["status"], before["verifiedPrefix"], before["firstBlock"]), ("observed", 8, 9))
        self.assertEqual(before["scope"]["priorRuns"], 101)
        self.assertEqual(before["scope"]["item"]["path"], "feed/Du.Abp.HangFire.AspNetCore.0.2.0.nupkg")
        self.assertNotIn("loginRun", before)
        self.runs.append(self.run_row(1200))
        output, after = self.invoke(before=directory / "report.json")
        raw = (output / "approval.json").read_bytes()
        self.assertEqual(check.digest(raw), after["approvalSha256"])
        self.assertEqual(stable.encoded(self.case.ledger().plan(json.loads(raw), None)), raw)
        self.assertEqual(json.loads(raw)["loginRun"], "1200")

    def test_wrong_sequence_and_material(self):
        for n in (5, 6, 8, 10, 13, 14):
            self.assertEqual(self.invoke(n, code=1)[1]["stage"], "ledger")
        target = self.bundle / "feed" / self.case.names[8]
        target.write_bytes(b"y" * target.stat().st_size)
        self.assertEqual(self.invoke(code=1)[1]["stage"], "inventory")
        self.inventory.return_value = {}
        self.assertEqual(self.invoke(code=1)[1]["stage"], "inventory")

    def test_paginated_queue(self):
        self.runs[-1]["status"] = "waiting"
        output, stopped = self.invoke(code=1)
        self.assertEqual(stopped["stage"], "queues")
        check_record = self.reopen(output)["githubChecks"][0]
        self.assertEqual(len(check_record["queues"]), len(self.workflows))
        self.assertEqual(check_record["queues"][stable.login.WORKFLOW], dict(pages=2, runs=101, unfinished=1))
        self.assertNotIn("draft", check_record)
        self.runs[-1] = self.run_row(1000)
        self.assertEqual(self.invoke(code=1)[1]["stage"], "queues")
        self.runs.clear()
        self.workflows.pop()
        self.assertEqual(self.invoke(code=1)[1]["stage"], "queues")

    def test_github_and_marker(self):
        self.user["login"] = "other"
        self.assertEqual(self.invoke(code=1)[1]["stage"], "github")
        self.user["login"] = "dusdong"
        self.case.labels[self.case.names[8]] = "secret-marker"
        self.assertEqual(self.invoke(code=1)[1]["stage"], "draft")

    def test_gate_and_drift(self):
        self.registration = 200
        self.assertEqual(self.invoke(code=1)[1]["observations"]["registration"], 200)
        self.registration = 404
        self.inventory.side_effect = [self.inventory.return_value, {}]
        self.assertEqual(self.invoke(code=1)[1]["stage"], "inventory")

    def test_login_scope_and_reuse(self):
        before = self.invoke()[0] / "report.json"
        for login in ("100", "105", "108", "501", "801"):
            self.assertEqual(self.invoke(before=before, code=1, login=login)[1]["stage"], "ledger")
        self.runs.append(self.run_row(1200) | dict(head_sha="8" * 40))
        self.assertEqual(self.invoke(before=before, code=1)[1]["stage"], "queues")
        self.runs[-1] = self.run_row(1200)
        self.assertEqual(self.invoke(before=before, code=1, pin="0" * 64)[1]["stage"], "login-scope")
        stable.Release.check_login.side_effect = VerificationError("private")
        self.assertEqual(self.invoke(before=before, code=1)[1]["stage"], "login-scope")
        stable.Release.check_login.side_effect = None
        self.runs.append(self.run_row(1300))
        self.assertEqual(self.invoke(before=before, code=1)[1]["stage"], "login-scope")

    def test_interrupted_gate_and_invalid_prerequisite(self):
        stable.Release.verify_public.return_value = dict(status="failed", version="10.6.0")
        self.assertEqual(self.invoke(code=1)[1]["stage"], "gate")
        stable.Release.verify_public.side_effect = TimeoutError("private")
        self.assertEqual(self.invoke(code=1)[1]["error"], "TimeoutError")

    def reopen(self, output):
        report = json.loads((output / "report.json").read_bytes())
        evidence = {k: report[k] for k in ("githubChecks", "observations")}
        canonical = json.dumps(evidence, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        self.assertEqual(hash_bytes(canonical.encode()).hexdigest(), report["evidenceSha256"])
        return report

    @staticmethod
    def prerequisite(name, folder, *, reuse):
        folder.mkdir(parents=True)
        signature = dict(owners=["dusdong"], certificateSha256="c" * 64, timestampCertificateSha256="d" * 64,
                         timestampUtc=stable.timestamp(), log="private signature text")
        main = dict(signature=signature, downloadSha256="e" * 64,
                    observations=[dict(httpStatus=200, effectiveUrl="https://example.org/?private")])
        record = dict(packageId=name, version="10.6.0", main=main, recordedAt=stable.timestamp(),
                      status="verified", path=str(folder))
        (folder / "receipt.json").write_bytes(stable.encoded(record))
        return record

    def test_reopen_evidence_and_reject_altered_observation(self):
        stable.Release.verify_public.side_effect = self.prerequisite
        output, _ = self.invoke()
        report = self.reopen(output)
        self.assertEqual(len(report["githubChecks"]), 2)
        for check_record in report["githubChecks"]:
            self.assertLessEqual(check_record["startedAt"], check_record["queuesCheckedAt"])
            self.assertLessEqual(check_record["draftStartedAt"], check_record["draft"]["checkedAt"])
            self.assertEqual(check_record["draft"]["assets"], 52)
            self.assertEqual(check_record["draft"]["marked"], 6)
            self.assertTrue(check_record["draft"]["targetUnmarked"])
            self.assertEqual(sum(q["unfinished"] for q in check_record["queues"].values()), 0)
        self.assertEqual(report["observations"]["Du.Abp"]["signature"]["certificateSha256"], "c" * 64)
        self.assertEqual(report["observations"]["target"]["main"], [404])
        report["observations"]["target"]["main"] = [200]
        altered = self.root / "altered.json"
        altered.write_bytes(stable.encoded(report))
        self.runs.append(self.run_row(1200))
        self.assertEqual(self.invoke(before=altered, code=1)[1]["reason"], "登录前脱敏证据摘要不符")

    def test_reopen_interrupted_evidence(self):
        def interrupt(name, folder, *, reuse):
            record = self.prerequisite(name, folder, reuse=reuse)
            (folder / "receipt.json").rename(folder / "source.json")
            record.update(status="interrupted", error="private error")
            (folder / "interrupted.json").write_bytes(stable.encoded(record))
            raise TimeoutError("private")

        stable.Release.verify_public.side_effect = interrupt
        output, _ = self.invoke(code=1)
        report = self.reopen(output)
        self.assertEqual(report["error"], "TimeoutError")
        row = report["observations"]["Du.Abp"]
        self.assertEqual((row["status"], row["main"]), ("interrupted", [200]))
        self.assertNotIn("target", report["observations"])

    def test_missing_pair_and_tampered_reference(self):
        book = stable.load(self.case.path)
        book["records"][4]["planSha256"] = "0" * 64
        self.case.path.write_bytes(stable.encoded(book))
        self.assertEqual(self.invoke(code=1)[1]["stage"], "ledger")
        self.case.folder.rename(self.case.root / "parked")
        self.assertEqual(self.invoke(code=1)[1]["stage"], "ledger")

    def test_unclosed_blocks_every_controlled_entry(self):
        case = self.case
        with patch.object(stable.Ledger, "save", SAVE), patch.object(stable, "github_write", case.write):
            self.advance(9)
        stable.Release.verify_public.return_value = {"status": "verified", "version": "0.2.0"}
        fields = case.plan_args_for_seven() | dict(fileName=case.names[9], assetId="310", loginRun="110")
        approval = stable.encoded(case.release.approval(fields))
        argv = ["plan", "--archive", case.names[9], "--login-run", "110", "--tag-commit", "2" * 40,
                "--tag-object", "3" * 40, "--workflow-commit", "1" * 40, "--draft-id", "200", "--asset-id", "310"]
        with self.subTest(entry="plan without work"), redirect_stdout(StringIO()) as out:
            self.assertEqual(stable.main(argv), 1)
            self.assertEqual(out.getvalue(), "")
        with self.subTest(entry="direct plan"), self.assertRaises(VerificationError):
            case.ledger().plan(fields, None)
        with self.subTest(entry="preflight"), patch.object(check, "remote", wraps=check.remote) as remote:
            self.invoke(10, code=1)
            remote.assert_not_called()
        stable.Release.check_login.reset_mock()
        with self.subTest(entry="submit"), patch.object(stable.oidc, "push_archive") as push:
            case.invoke("submit", *case.submit_args(approval.decode()), cli=stable.main, code=1)
            stable.Release.check_login.assert_not_called()
            stable.Ledger.save.assert_not_called()
            stable.github_write.assert_not_called()
            push.assert_not_called()
            self.assertEqual(case.ledger().verified_prefix(), 9)

    def assume_closed_main(self):
        # 下列旧测试只验证符号的远端约束。完整的准入复核由单独的合成双账测试覆盖。
        return self.enterContext(patch.object(acceptance, "prerequisite", return_value={
            key: "f" * 64 for key in ("ledgerSha256", "pairLedgerSha256", "readerSha256", "acceptanceSha256")}))

    def test_symbol_archive_and_service(self):
        self.assume_closed_main()
        # 只在离线夹具中构造已验主包，随后重新禁止写入。
        with patch.object(stable.Ledger, "save", SAVE), patch.object(stable, "github_write", self.case.write):
            self.advance(9)
        stable.Release.verify_public.return_value = {"status": "verified", "version": "0.2.0"}
        self.symbol = 200
        observations = self.reopen(self.invoke(10, code=1)[0])["observations"]
        self.assertEqual(observations["symbolArchive"], 200)
        self.assertEqual(observations["target"]["symbols"], [404])
        self.symbol = 404
        self.case.indexed.add(10)
        self.assertEqual(self.invoke(10, code=1)[1]["observations"]["target"]["status"], "verified")
        self.case.indexed.remove(10)
        result = self.invoke(10)[1]
        self.assertEqual(result["scope"]["item"]["path"], "symbols/Du.Abp.HangFire.AspNetCore.0.2.0.snupkg")
        self.assertEqual(result["observations"]["target"]["symbols"], [404])

    def test_symbol_needs_its_own_login_report_and_approval(self):
        self.assume_closed_main()
        case = self.case
        main = self.invoke()[0] / "report.json"
        self.runs.append(self.run_row(1200))
        output, planned = self.invoke(before=main)
        # 用主包的实际预检底稿推进合成前缀，外部写入仍只进夹具。
        with patch.object(stable.Ledger, "save", SAVE), patch.object(stable, "github_write", case.write):
            case.invoke("submit", "--bundle", self.bundle, "--versions", self.versions,
                        "--approval", output / "approval.json", "--approval-sha256", planned["approvalSha256"],
                        cli=stable.main)
            case.indexed.add(9)
            case.invoke("reconcile", "--archive", case.names[8], cli=stable.main)

        stable.Release.verify_public.return_value = {"status": "verified", "version": "0.2.0"}
        symbol = self.invoke(10)[0] / "report.json"
        self.assertEqual(self.invoke(10, before=symbol, code=1)[1]["stage"], "ledger")
        self.runs.append(self.run_row(1300))
        self.assertEqual(self.invoke(10, before=main, login="1300", code=1)[1]["stage"], "login-scope")
        target, report = self.invoke(10, before=symbol, login="1300")
        approval = target / "approval.json"
        self.assertEqual(report["beforeSha256"], sha256(symbol))
        self.assertEqual(report["approvalSha256"], sha256(approval))
        self.assertEqual(stable.load(approval)["loginRun"], "1300")
        before = sha256(case.path)
        case.invoke("submit", "--bundle", self.bundle, "--versions", self.versions,
                    "--approval", approval, "--approval-sha256", planned["approvalSha256"], cli=stable.main, code=1)
        self.assertEqual(sha256(case.path), before)
        stable.github_write.assert_not_called()

    def test_output_cannot_touch_book_or_overwrite(self):
        for target in (self.case.work / "new", self.case.folder / "new", self.bundle / "new", self.root):
            with redirect_stdout(StringIO()):
                self.assertEqual(check.main(["--work", str(self.case.work), "--bundle", str(self.bundle),
                    "--versions", str(self.versions), "--workflow-commit", HEAD, "--sequence", "9",
                    "--output", str(target)]), 1)
            if target != self.root:
                self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
