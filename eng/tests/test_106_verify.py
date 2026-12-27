"""仅合成账本和脱敏输入，禁用网络、子进程和发布动作。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import existing_106 as existing
    import publish_106_stable as stable
    import stable_106_report as report
    import stable_106_verify as verify
    import test_existing_106 as fixture
    from verify import sha256, VerificationError
finally:
    del sys.path[:2]


class VerifyTests(unittest.TestCase):
    seed = fixture.ExistingTests.seed
    ledger = fixture.ExistingTests.ledger

    def setUp(self):
        fixture.ExistingTests.setUp(self)
        self.root = self.work.parent
        (self.work / "ledger.lock").touch()
        self.enterContext(patch.object(stable.Ledger, "submit", side_effect=AssertionError("禁止提交")))
        self.enterContext(patch.object(verify.release_pair.release_history, "_payload"))
        self.unique = self.enterContext(patch.object(stable.Release, "unique_run", side_effect=lambda b: b["runId"]))
        self.facts = self.enterContext(patch.object(stable.Release, "facts", return_value=dict(success=True)))
        self.readback = self.enterContext(patch.object(stable.Release, "readback", side_effect=self.observe))
        self.enterContext(redirect_stderr(StringIO()))
        self.now = 0
        self.responses = [404, 200]
        self.enterContext(patch.object(verify.time, "monotonic", side_effect=lambda: self.now))
        self.sleep = self.enterContext(patch.object(verify.time, "sleep", side_effect=self.pause))
        self.binding = self.root / "binding.json"
        self.pending()

    def pending(self):
        book = self.ledger()
        row = book.records[-1]
        self.b = row["binding"]
        self.binding.write_bytes(stable.encoded(self.b))
        self.folder = self.work / row["receipt"]
        (self.folder / row.pop("observation")).rename(self.root / row["receipt"])
        row.pop("receiptSha256")
        row["status"] = "intent"
        book.save()

    def pause(self, seconds):
        with existing.locked(self.work):
            self.now += seconds

    def observe(self, item, folder):
        with self.assertRaises(BlockingIOError), existing.locked(self.work):
            self.fail("查账须持有原账锁")
        status = self.responses.pop(0)
        symbols = item["kind"] == "snupkg"
        url = report.public.fetch.endpoint(stable.public.package_url(item["id"], item["version"]))
        event = dict(httpStatus=200 if symbols else status, url=url, effectiveUrl=url)
        result = dict(status={200: "verified", 409: "failed"}.get(status, "pending"), packageId=item["id"],
                      version=item["version"], manifestSha256=stable.MANIFEST_SHA,
                      main=dict(observations=[event], downloadSha256="1" * 64))
        if symbols:
            debug = dict(name="Abp.pdb", guid="A" * 32)
            result["symbols"] = dict(debug=debug, observations=[
                dict(httpStatus=status, url=u, effectiveUrl=u) for u in report.public.pdb_urls(debug)])
        folder.mkdir()
        (folder / "receipt.json").write_bytes(stable.encoded(result))
        return result

    def args(self):
        return ["--binding", self.binding, "--binding-sha256", sha256(self.binding),
                "--work", self.work, "--ledger-sha256", sha256(self.path)]

    def wait(self, code=0, rounds=3, seconds=60, extra=()):
        with redirect_stdout(StringIO()):
            args = ["wait", *self.args(), "--seconds", seconds, "--rounds", rounds, *extra]
            self.assertEqual(verify.main(list(map(str, args))), code)

    def test_first_start_then_idempotent(self):
        self.wait()
        self.assertEqual(self.readback.call_count, 2)
        self.assertEqual(self.sleep.call_count, 1)
        self.assertEqual(self.ledger().verified_prefix(), 1)
        self.assertEqual(len(list(self.folder.glob("*/result.json"))), 2)
        state = self.path.read_bytes()
        self.wait()
        self.assertEqual(self.path.read_bytes(), state)
        self.assertEqual(self.unique.call_count, 2)
        self.assertEqual(self.facts.call_count, 2)
        self.assertEqual(self.readback.call_count, 2)

    def test_service_pdb_delay(self):
        self.responses = [200, 404, 200]
        self.wait()
        self.seed(2)
        self.pending()
        self.wait()
        self.assertEqual(self.ledger().verified_prefix(), 2)
        self.assertEqual(self.sleep.call_count, 1)

    def test_service_pdb_visible_after_1530_seconds(self):
        self.responses = [200]
        self.wait()
        self.seed(2)
        self.pending()
        starts = []

        def delayed(item, folder):
            starts.append(self.now)
            self.responses.append(200 if self.now >= 1530 else 404)
            self.now += 8
            return self.observe(item, folder)

        self.readback.side_effect = delayed
        self.wait(rounds=12, seconds=1800)
        self.assertEqual(self.ledger().verified_prefix(), 2)
        self.assertGreaterEqual(starts[-1], 1530)
        self.assertLessEqual(starts[-1], 1680)
        self.assertEqual(self.sleep.call_count, len(starts) - 1)
        self.assertTrue(all(c.args[0] >= 15 for c in self.sleep.call_args_list))

    def test_max_rounds_still_cover_late_index(self):
        with patch.object(verify, "check_once", side_effect=lambda *a: (self.now >= 1530, a[1])):
            self.wait(rounds=60, seconds=1800)
        self.assertGreaterEqual(self.now, 1530)
        self.assertLess(self.now, 1800)
        self.assertLess(self.sleep.call_count, 60)

    def test_limits(self):
        self.wait(1, rounds=61)
        self.wait(1, seconds=0)
        self.wait(1, extra=["--seconds", 9])
        self.wait(1, extra=["--proof", "bad"])
        self.readback.assert_not_called()
        self.wait(2, rounds=1)
        self.sleep.assert_not_called()
        self.assertEqual(self.ledger().verified_prefix(), 0)
        self.wait()

    def test_deadline(self):
        self.wait(124, seconds=3)
        self.assertEqual(self.now, 3)
        self.assertEqual(self.readback.call_count, 1)
        self.assertEqual(self.ledger().records[-1]["status"], "pending")

    def test_clock_expires_during_confirmation(self):
        def complete(binding):
            self.now += 11
            return {"success": True}
        self.facts.side_effect = complete
        self.wait(124, seconds=10)
        self.readback.assert_not_called()
        self.assertEqual(self.ledger().records[-1]["status"], "intent")

    def test_cancel_and_resume(self):
        self.sleep.side_effect = KeyboardInterrupt
        self.wait(130)
        original, = self.folder.glob("*/result.json")
        expected = sha256(original)
        self.wait()
        self.assertEqual(sha256(original), expected)
        self.assertEqual(self.ledger().verified_prefix(), 1)

    def test_interrupted_readback_resume(self):
        self.readback.side_effect = TimeoutError
        self.wait(1)
        self.assertEqual(self.ledger().records[-1]["status"], "intent")
        self.readback.side_effect = self.observe
        self.wait()

    def test_unknown_and_conflict(self):
        self.responses = [429, 200]
        self.wait(1)
        self.wait(1)
        self.sleep.assert_not_called()
        self.assertEqual(self.readback.call_count, 1)

    def test_conflict_is_retained(self):
        self.responses = [409, 200]
        self.wait(1)
        self.wait(1)
        self.assertEqual(self.ledger().records[-1]["status"], "conflict")
        self.assertEqual(self.readback.call_count, 1)

    def test_wrong_run_and_unknown_acceptance(self):
        with existing.locked(self.work):
            self.wait(1)
        self.unique.side_effect = lambda b: "999"
        self.wait(1)
        self.unique.side_effect = lambda b: b["runId"]
        self.facts.return_value = {"success": False}
        self.wait(1)
        self.readback.assert_not_called()

    def test_interleaved_change(self):
        def change(seconds):
            with existing.locked(self.work):
                self.path.write_bytes(self.path.read_bytes() + b"\n")
        self.sleep.side_effect = change
        self.wait(1)
        self.assertEqual(self.readback.call_count, 1)
        self.assertFalse(self.ledger().complete_prefix())

    def test_binding_reread_and_pinned(self):
        self.sleep.side_effect = lambda _: self.binding.write_bytes(stable.encoded(self.b | {"runId": "999"}))
        self.wait(1)
        self.assertEqual(self.readback.call_count, 1)
        self.assertFalse(self.ledger().complete_prefix())

    def test_wrong_binding_and_missing_permit(self):
        self.binding.write_bytes(stable.encoded(self.b | {"runId": "999"}))
        self.wait(1)
        self.binding.write_bytes(stable.encoded(self.b))
        book = self.ledger()
        book.records[-1]["permitAttempted"] = False
        book.save()
        self.wait(1)
        self.unique.assert_not_called()
        self.readback.assert_not_called()

    def upload_files(self):
        b = self.b
        url = f"https://github.com/{stable.oidc.REPO}/actions/runs/{b['runId']}"
        at = "2026-01-01T00:00:00Z"
        jobs = []
        for n, name in enumerate((stable.MODE, stable.login.MODE, stable.oidc.JOB), 1):
            steps = [dict(name=s, conclusion="success", status="completed", startedAt=at,
                          completedAt=at) for s in stable.PUSH_STEPS] if n == 1 else []
            jobs.append(dict(name=name, status="completed", conclusion="success" if steps else "skipped",
                             databaseId=n, url=url + "/job/" + str(n), steps=steps))
        self.run_data = dict(jobs=jobs, status="completed", conclusion="success", createdAt=at, updatedAt=at,
                             headSha=b["workflowCommit"], event="workflow_dispatch", headBranch="main", attempt=1,
                             displayTitle=stable.oidc.run_title(stable.MODE, b["intent"], self.release.batch), url=url)
        self.cli = {k: b[k] for k in ("intent", "runId", "workflowCommit", "fileName", "kind", "packageId",
                                      "packageVersion", "uploadSha256")}
        self.cli.update(requests=[dict(phase="package-push", status=x) for x in (429, 202)],
                        result="success", started=True, exitCode=0, runAttempt=1, sdk=stable.oidc.SDK,
                        bindingSha256=report.digest(json.dumps(b, sort_keys=True, separators=(",", ":")).encode()))
        self.start = stable.MODE + "\t" + stable.oidc.PUSH_STEP + "\t" + at + " NUGET_CLI "

    def line(self):
        return (self.start + json.dumps(self.cli) + "\n").encode()

    def login_run(self):
        mode = stable.login.MODE
        url = f"https://github.com/{stable.oidc.REPO}/actions/runs/{self.b['loginRun']}"
        at = "2025-12-31T23:59:21Z"
        jobs = []
        for job in self.run_data["jobs"]:
            steps = [dict(name=s, conclusion="success", status="completed", startedAt=at,
                          completedAt=at) for s in stable.LOGIN_STEPS] if job["name"] == mode else []
            jobs.append(job | dict(url=url + "/job/" + str(job["databaseId"]), steps=steps,
                                   conclusion="success" if steps else "skipped"))
        return self.run_data | dict(url=url, createdAt=at, updatedAt=at, jobs=jobs,
                                    displayTitle=stable.oidc.run_title(mode, "", self.release.batch))

    def test_report(self):
        self.upload_files()
        self.facts.return_value, _ = report.upload(self.release, self.b, self.run_data, self.line())
        self.wait()
        run, cli = self.root / "run.json", self.root / "cli.txt"
        run.write_bytes(stable.encoded(self.run_data))
        cli.write_bytes(self.line())
        observation = self.root / "observation.json"
        sample = fixture.original(self.root, "archive")
        observation.write_bytes(stable.encoded(dict(files=[sample], draft=None,
                                 binding=report.target(self.release, self.b))))
        key = self.b["packageId"] + "." + self.b["packageVersion"]
        args = ["report", *self.args(), "--run", run, "--run-sha256", sha256(run),
                "--cli", cli, "--cli-sha256", sha256(cli), "--public", self.root,
                "--public-sha256", sha256(observation)]
        def invoke():
            return verify.main(list(map(str, args)))
        state = sha256(self.path)
        with patch.object(report.public, "verify_downloads", return_value={key: dict(downloadSha256="1" * 64)}):
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(invoke(), 0)
            data = json.loads(output.getvalue())
            self.assertTrue(data["accepted"])
            self.assertFalse(data["actionsAllowed"])
            self.assertEqual(data["upload"]["cliStarts"], 1)
            self.assertEqual(data["upload"]["targetRequests"], 2)
            self.assertIsNone(data["upload"]["credential"]["expiresAt"])
            policy = data["upload"]["credential"]["policyUpperBound"]
            self.assertEqual(policy["latestExpiry"], "2026-01-01T01:00:00+00:00")
            self.assertFalse(policy["measured"])
            self.assertIsNone(data["login"])
            self.assertEqual(data["nextToCheck"]["sequence"], 2)
            login = self.root / "login.json"
            login.write_bytes(stable.encoded(self.login_run()))
            args.extend(["--login", login])
            self.assertEqual(invoke(), 1)
            args.extend(["--login-sha256", sha256(login)])
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(invoke(), 0)
            login_data = json.loads(output.getvalue())["login"]
            self.assertEqual(login_data["runId"], self.b["loginRun"])
            self.assertEqual(login_data["credential"]["policyUpperBound"]["latestExpiry"],
                             "2026-01-01T00:59:21+00:00")
            (self.root / "archive").write_bytes(b"changed")
            self.assertEqual(invoke(), 1)
        self.assertEqual(sha256(self.path), state)

    def test_mismatched_login_evidence(self):
        self.upload_files()
        for update in ({"attempt": 2}, {"headSha": "f" * 40}, {"url": self.run_data["url"]}):
            with self.subTest(update=update), self.assertRaises(VerificationError):
                report.run_evidence(self.release, self.b, self.login_run() | update, login_only=True)
        failed = self.login_run()
        failed["jobs"][1]["steps"][2]["conclusion"] = "failure"
        with self.assertRaises(VerificationError):
            report.run_evidence(self.release, self.b, failed, login_only=True)

    def test_cli_mismatch(self):
        self.upload_files()
        for update in (dict(started=False), dict(exitCode=False), dict(runId="99"), dict(bindingSha256="a" * 64),
                       dict(requests=[dict(phase="symbol-push", status=201)]),
                       dict(requests=[dict(phase="package-push", status=409)])):
            with self.subTest(update=update), patch.dict(self.cli, update), self.assertRaises(VerificationError):
                report.upload(self.release, self.b, self.run_data, self.line())
        with self.assertRaises(VerificationError):
            report.upload(self.release, self.b, self.run_data, self.line() * 2)
        self.run_data["attempt"] = 2
        with self.assertRaises(VerificationError):
            report.upload(self.release, self.b, self.run_data, self.line())

    def test_remote_bytes_and_source_binding(self):
        doc = dict(document="/_/a.cs", url="https://raw.githubusercontent.com/demo/a.cs",
                   sha256=report.digest(b"demo"))
        folder = self.root / "sources"
        with patch.object(report, "HTTPSConnection") as connection:
            client = connection.return_value
            response = client.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b"demo"
            result = report.fetch_sources(folder, [doc])
            client.request.assert_called_once_with("GET", "/demo/a.cs")
        args = SimpleNamespace(remote=folder / "remote.json", remote_sha256=result["remoteSha256"], sources_root=folder)
        self.assertEqual(report.remote_sources(args, [doc])["documents"], 1)
        with self.assertRaises(VerificationError):
            report.remote_sources(args, [doc | {"url": "https://other.invalid/a.cs"}])
        (folder / "document-00.cs").write_bytes(b"other")
        with self.assertRaises(VerificationError):
            report.remote_sources(args, [doc])
        args.remote = None
        with self.assertRaises(VerificationError):
            report.remote_sources(args, [doc])

    def test_sources_timeout_and_redirect_stop(self):
        doc = dict(document="/_/a.cs", url="https://raw.githubusercontent.com/demo/a.cs",
                   sha256=report.digest(b"demo"))
        with patch.object(report, "HTTPSConnection") as connection:
            response = connection.return_value.getresponse
            response.return_value.__enter__.return_value.status = 302
            with self.assertRaises(VerificationError):
                report.fetch_sources(self.root / "redirect", [doc])
            self.assertEqual(stable.load(self.root / "redirect/request-00.json")["http"], 302)
            response.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                report.fetch_sources(self.root / "timeout", [doc])
            self.assertEqual(stable.load(self.root / "timeout/failure-00.json")["error"], "TimeoutError")
            self.assertFalse((self.root / "timeout/remote.json").exists())

    def test_capture_anonymous_only(self):
        output = self.root / "public"
        self.bundle.mkdir()
        manifest = self.bundle / "manifest.json"
        manifest.write_bytes(b"{}")
        args = ["capture", "--binding", self.binding, "--binding-sha256", sha256(self.binding),
                "--bundle", self.bundle, "--output", output]
        with patch.object(report.public, "capture", return_value=b"anonymous") as capture:
            self.assertEqual(verify.main(list(map(str, args))), 1)
            capture.assert_not_called()
            with (patch.object(stable, "Release", return_value=self.release),
                  patch.object(stable, "MANIFEST_SHA", sha256(manifest)), redirect_stdout(StringIO())):
                self.assertEqual(verify.main(list(map(str, args))), 0)
            book, _, target, destination = capture.call_args.args
            self.assertIsNone(book)
            self.assertEqual(target, report.target(self.release, self.b))
            self.assertEqual(destination, output)
            self.unique.assert_not_called()

    def test_reject_ledger_outputs(self):
        self.bundle.mkdir()
        link = self.root / "alias"
        link.symlink_to(self.work)
        for folder in (self.root / stable.PAIR_ROOT, self.root / existing.LEDGER):
            folder.mkdir()
        for folder in (self.work, self.folder, link, self.root / stable.PAIR_ROOT, self.root / existing.LEDGER,
                       self.bundle):
            with self.subTest(folder=folder), self.assertRaises(VerificationError):
                report.output_path(folder / "output", self.bundle)
            self.assertFalse((folder / "output").exists())
