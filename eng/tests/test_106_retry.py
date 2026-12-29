"""断网测试原第 10 件。使用既有临时双账、虚构登录与 GitHub 替身。"""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import timedelta
from io import StringIO
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_retry as retry
    import release_history
    import test_release_pair as pair
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]

stable = retry.stable
HEAD = "4" * 40
PROBE = "a" * 32
TITLE = "登录诊断 " + PROBE


def run(title=TITLE, status="in_progress", **changes):
    repo = dict(full_name=retry.oidc.REPO)
    actor = dict(login=retry.oidc.OWNER)
    return dict(id=101, workflow_id=12, path=retry.DIAGNOSTIC, head_sha=HEAD, head_branch="main",
                repository=repo, head_repository=repo, actor=actor, triggering_actor=actor,
                event="workflow_dispatch", run_attempt=1, created_at="2026-12-25T00:00:00Z",
                updated_at="2026-12-25T00:00:01Z", display_title=title, status=status, conclusion=None) | changes


class DiagnosticTests(unittest.TestCase):
    def watch(self, *runs):
        with patch.object(retry.time, "sleep"), patch.object(retry.oidc, "github", side_effect=runs):
            return retry.observe("101", HEAD, retry.DIAGNOSTIC, "12", TITLE)

    def test_late_title_with_identity_preserved(self):
        queued = run(retry.GENERIC[retry.DIAGNOSTIC], "queued")
        self.assertEqual(self.watch(*([queued] * 12), run(), run()), run())
        for bad in (run("wrong"), run(head_sha="1" * 40), run(workflow_id=11), run(run_attempt=2),
                    run(actor=dict(login="other")), run(status="completed", conclusion="success")):
            with self.subTest(bad=bad), self.assertRaises(VerificationError):
                self.watch(queued, queued, bad, bad)
        with self.assertRaises(VerificationError):
            self.watch(run(retry.GENERIC[retry.DIAGNOSTIC]), run(), queued, queued)

    def test_first_read_404_and_completion_between_gets(self):
        missing = retry.oidc.GitHubHTTPError(404, "actions/runs/101")
        self.assertEqual(self.watch(missing, run(), run()), run())
        with self.assertRaises(retry.oidc.GitHubHTTPError):
            self.watch(retry.oidc.GitHubHTTPError(403, "actions/runs/101"))
        end = run(status="completed", conclusion="success")
        with patch.object(retry.oidc, "github", side_effect=[run(), end, end, end]):
            self.assertEqual(retry.observe("101", HEAD, retry.DIAGNOSTIC, "12", TITLE, terminal=True), end)

    def test_deadline_not_extended_by_reads(self):
        with patch.object(retry.time, "monotonic", side_effect=[0, 0, 151]), self.assertRaises(VerificationError):
            self.watch(run(), run())

    def test_hosted_read_only(self):
        env = dict(GITHUB_JOB="login-diagnostic", GITHUB_ACTOR=retry.oidc.OWNER, GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REPOSITORY=retry.oidc.REPO, GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1",
                   GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD, GITHUB_EVENT_PATH="event",
                   GITHUB_WORKFLOW_REF=f"{retry.oidc.REPO}/{retry.DIAGNOSTIC}@refs/heads/main")
        release = stable.Release()
        event = dict(inputs=dict(workflow_commit=HEAD, login_run="101", intent=PROBE))
        with patch.dict(os.environ, env, clear=True), patch.object(stable, "load", return_value=event), \
                patch.object(stable, "Release", return_value=release), patch.object(release, "head"), \
                patch.object(retry.preflight, "command", return_value=HEAD), redirect_stdout(StringIO()), \
                patch.object(retry.issuer, "fetch", return_value={"jobId": "12"}) as fetch, \
                patch.object(retry.issuer, "exchange", side_effect=AssertionError("不允许交换")), \
                patch.object(stable.Ledger, "github_writer", side_effect=AssertionError("不允许写入")):
            retry.hosted()
            self.assertEqual(fetch.call_args.args[1]["fileName"], retry.NAME)
            fetch.side_effect = VerificationError("日志不可读")
            with self.assertRaises(VerificationError):
                retry.hosted()
            with patch.dict(os.environ, GITHUB_RUN_ATTEMPT="2"), self.assertRaises(VerificationError):
                retry.hosted()
            self.assertEqual(fetch.call_count, 2)

    def test_log_error_never_exposes_download_url(self):
        failure = SimpleNamespace(returncode=1, stdout=b"private", stderr=b"unprintable (HTTP 403)")
        with patch.object(retry.issuer, "log_options", return_value=()), \
                patch.object(stable.subprocess, "run", return_value=failure) as call, \
                self.assertRaisesRegex(VerificationError, "HTTP 403") as error:
            retry.issuer.job_line("101", retry.issuer.PREFIX)
        call.assert_called_once()
        self.assertNotIn("unprintable", str(error.exception))

    def test_symbols_require_all_observations(self):
        data = dict(symbolArchive=404, target=dict(status="pending", main=[200], symbols=[404] * 3,
                    downloadSha256="old", signature=dict(owners=["dusdong"])))
        retry.target(data, "old")
        for change in ({"symbols": [404, 404]}, {"symbols": [404, 200, 404]}, {"downloadSha256": "new"}):
            with patch.dict(data["target"], change), self.assertRaises(VerificationError):
                retry.target(data, "old")


class RetryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        sample = self.sample = pair.PairTests()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        sample.prepare_links()
        sample.link(5)
        sample.link(6)
        for n in range(7, 11):
            sample.seed(n, login=str(100 + n))
        book = sample.ledger()
        row = book.records[-1]
        row["status"], row["permitAttempted"] = "pending", False
        b = row["binding"]
        frozen = book.release.historical_approval(b)
        row["acceptance"] = dict(ledgerSha256=retry.continuation.prefix_sha(book, 9),
                                 pairLedgerSha256=book.pair.ledger_sha, readerSha256="3" * 64,
                                 historySha256="4" * 64, acceptanceSha256="5" * 64)
        row["approvalSha256"] = retry.digest(stable.encoded(frozen | dict(acceptance=row["acceptance"])))
        jobs = [dict(id=i, name=mode, run_id=int(b["runId"]), run_attempt=1, head_sha=b["workflowCommit"],
                     status="completed", conclusion="skipped", steps=[]) for i, mode in
                enumerate([stable.MODE, stable.login.MODE, retry.oidc.JOB], 1)]
        jobs[0].update(conclusion="failure", steps=[dict(name=name, status="completed", conclusion=result)
            for name, result in zip(stable.PUSH_STEPS + [stable.ISSUE_PUSH],
                                    ["success"] * 2 + ["failure"] + ["skipped"] * 5)])
        self.jobs = dict(total_count=3, jobs=jobs)
        folder = sample.work / row["receipt"] / row["observation"]
        facts = sample.release.job_facts(self.jobs, "failure", prior_failure=True)
        original = stable.load(folder / "result.json")
        original.update(status="pending", accepted=False, facts=facts,
                        public=dict(status="pending", main=dict(downloadSha256="original")))
        (folder / "result.json").write_bytes(stable.encoded(original))
        (folder / "receipt.json").write_bytes(stable.encoded(original["public"]))
        row["receiptSha256"] = sha256(folder / "result.json")
        book.save()
        self.enterContext(patch.object(retry, "PRIOR", retry.digest(stable.encoded(row))))
        self.enterContext(patch.object(retry, "ORIGINAL", sha256(book.path)))
        self.enterContext(patch.object(retry.verify, "known_delay"))
        self.enterContext(patch.object(stable.Ledger, "check_prior_run"))
        def gate(item, root):
            (root / "target").mkdir(parents=True)
            value = dict(main=dict(downloadSha256="original"), symbols=dict(observations=[404] * 3))
            (root / "target/receipt.json").write_bytes(stable.encoded(value))
        self.enterContext(patch.object(stable.Release, "gate", side_effect=gate))
        sample.release.check_login.return_value = dict(jobId="1024")
        self.enterContext(patch.object(stable.Release, "draft", return_value=({"label": ""}, b["assetsSha256"])))
        self.enterContext(patch.object(retry, "live_failure"))
        self.enterContext(patch.object(retry, "observe"))
        self.enterContext(patch.object(retry.preflight, "queues", return_value=self.scope()))
        self.book = sample.ledger()
        self.prior = deepcopy(row)
        self.args = SimpleNamespace(work=sample.work, bundle=sample.bundle, versions=sample.versions,
                                    output=sample.root, workflow_commit=HEAD, login_run="950",
                                    until=(retry.now() + timedelta(minutes=10)).isoformat())
        self.diagnostic = dict(commit=HEAD, loginRun="950", diagnosticRun="951", intent=PROBE,
                               observedAt=retry.now().isoformat(), until=self.args.until,
                               reportSha256=retry.write(sample.root / "diagnosis.json", b"{}"))
        self.fields = frozen | dict(workflowCommit=HEAD, loginRun="950")
        self.plan = self.fields | dict(recovery=retry.recovery(self.book, row, self.fields, self.diagnostic))
        self.args.approval = sample.root / "selected.json"
        self.args.approval_sha256 = retry.write(self.args.approval, stable.encoded(self.plan))
        self.controller = retry.Retry(self.args, "original", self.scope(), self.book.release.check_login.return_value,
                                      self.diagnostic)
        write = sample.write
        sample.calls.clear()

        def next_run(path, method, data):
            reply = write(path, method, data)
            return dict(workflow_run_id="1001") if method == "POST" else reply
        sample.write = next_run
        self.enterContext(patch.object(stable, "github_write", next_run))

    def scope(self):
        return dict(priorRuns=1, priorRunsSha256="1" * 64, workflows={stable.login.WORKFLOW: {"id": "20"}})

    def submit(self):
        self.book._submit(self.args, self.plan, deepcopy(self.plan), retry=self.controller)

    def test_both_upload_steps_required_even_when_receipt_identical(self):
        self.assertEqual(retry.first_failure(self.book, self.prior, self.jobs), "original")
        for result in (None, "success", "cancelled", "failure"):
            jobs = deepcopy(self.jobs)
            steps = jobs["jobs"][0]["steps"]
            if result:
                steps[-1]["conclusion"] = result
            else:
                steps.pop()
            with self.assertRaises(VerificationError):
                retry.first_failure(self.book, self.prior, jobs)

    def test_diagnosis_to_explicit_confirmation_only(self):
        args = self.args
        args.output = self.sample.root / "new"
        args.output.mkdir()
        args.login_run = None
        expires = (retry.now() + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S.0000000Z")
        self.book.release.check_login.return_value = dict(issuer=dict(event=dict(expires=expires)))
        def inspect(book, args, main, phase):
            retry.write(args.output / (phase + ".json"), b"{}")
            return self.scope() | dict(fields=self.fields)
        job = dict(name="login-diagnostic", id=2001, conclusion="success", head_sha=HEAD, run_id=951,
                   steps=[dict(name="只读核查登录签发事件", conclusion="success")])
        replies = [dict(path=retry.DIAGNOSTIC, state="active", id=12), dict(jobs=[job])]
        self.enterContext(patch.object(retry, "inspect", side_effect=inspect))
        self.enterContext(patch.object(stable.Release, "check_source"))
        self.enterContext(patch.object(retry.oidc, "github", side_effect=replies))
        retry.observe.side_effect = [None, run(), run(status="completed", conclusion="success"), None]
        with patch.object(stable, "github_write", side_effect=[dict(workflow_run_id=n) for n in (950, 951)]) as send:
            plan, controller = retry.diagnose(self.book, args, "original")
        self.assertEqual([c.args[0] for c in send.call_args_list], [stable.hosted.DISPATCH_PATH,
                         "actions/workflows/verify-maintenance-python.yml/dispatches"])
        self.assertEqual(self.sample.ledger().records[-1], self.prior)
        self.assertEqual(plan["recovery"]["diagnosis"]["loginRun"], "950")
        self.enterContext(patch.object(retry.sys.stdin, "isatty", return_value=True))
        with patch("builtins.input", return_value="send old"), self.assertRaises(VerificationError):
            retry.confirm(args, "original", plan, controller)
        self.assertEqual(self.sample.calls, [])
        with patch("builtins.input", return_value="send " + args.approval_sha256), \
                patch.object(retry.preflight, "checkout"), patch.object(retry, "original", return_value="original"):
            self.assertEqual(retry.confirm(args, "original", plan, controller), 0)
        self.assertEqual(self.sample.calls, ["POST", "PATCH"])
        self.assertEqual(stable.load(args.output / "binding.json"), self.sample.ledger().records[-1]["binding"])

    def test_success_stops_after_one_permit_and_preserves_failure(self):
        self.submit()
        book = self.sample.ledger()
        self.assertEqual(self.sample.calls, ["POST", "PATCH"])
        row = book.records[-1]
        self.assertEqual(row["recovery"]["prior"], self.prior)
        self.assertTrue(row["permitAttempted"])
        self.assertEqual(release_history._attempt(book, row)["recovery"]["prior"]["accepted"], False)
        with self.assertRaises(VerificationError):
            retry.original(book, self.args)
        with self.assertRaises(VerificationError):
            book.plan(self.fields, "a" * 64)
        with self.assertRaises(VerificationError):
            book.plan(self.fields, None)

    def lost(self, method):
        def interrupt(path, verb, data):
            if verb == method:
                self.sample.calls.append(verb)
                raise TimeoutError
            return self.sample.write(path, verb, data)
        with patch.object(stable, "github_write", side_effect=interrupt), self.assertRaises(TimeoutError):
            self.submit()
        book = self.sample.ledger()
        self.assertEqual(book.records[-1]["permitAttempted"], method == "PATCH")
        with self.assertRaises(VerificationError):
            retry.original(book, self.args)
        self.assertEqual(self.sample.calls.count(method), 1)

    def test_lost_dispatch_never_restarts(self):
        self.lost("POST")

    def test_lost_permit_never_restarts(self):
        self.lost("PATCH")

    def test_revoked_after_dispatch_stops_before_permit(self):
        def stop(path, method, data):
            reply = self.sample.write(path, method, data)
            (self.sample.root / "stop").touch()
            return reply
        with patch.object(stable, "github_write", side_effect=stop), self.assertRaises(VerificationError):
            self.submit()
        self.assertEqual(self.sample.calls, ["POST"])
        row = self.sample.ledger().records[-1]
        self.assertFalse(row["permitAttempted"])
        self.assertIn("runId", row["binding"])

    def test_revoked_or_changed_approval_no_intent(self):
        stop = self.sample.root / "stop"
        stop.touch()
        with self.assertRaises(VerificationError):
            self.submit()
        self.assertEqual(self.sample.calls, [])
        self.assertEqual(self.sample.ledger().records[-1], self.prior)

    def test_expired_or_changed_evidence_before_intent(self):
        self.args.until = (retry.now() - timedelta(seconds=1)).isoformat()
        with self.assertRaises(VerificationError):
            self.submit()
        self.args.until = self.diagnostic["until"]
        (self.sample.root / "diagnosis.json").write_bytes(b"changed")
        with self.assertRaises(VerificationError):
            self.submit()
        self.assertEqual(self.sample.calls, [])
        self.assertEqual(self.sample.ledger().records[-1], self.prior)

    def test_changed_ledger_not_overwritten(self):
        def changed(path, method, data):
            self.sample.path.write_bytes(b"moved")
            return dict(workflow_run_id="1234")
        with patch.object(stable, "github_write", side_effect=changed), self.assertRaises(VerificationError):
            self.submit()
        self.assertEqual(self.sample.path.read_bytes(), b"moved")

    def test_creation_remains_limited_to_the_original_tenth_row(self):
        self.submit()
        book = self.sample.ledger()
        with self.assertRaisesRegex(VerificationError, "只可查证"):
            retry.original(book, self.args)
        with self.assertRaisesRegex(VerificationError, "恢复仅限"):
            retry.recovery(book, book.records[-1], self.fields, self.diagnostic)
        book.records.append(dict(status="intent"))
        with self.assertRaisesRegex(VerificationError, "恢复仅限"):
            retry.recovery(book, self.prior, self.fields, self.diagnostic)
        self.assertEqual(self.sample.calls, ["POST", "PATCH"])

    def test_reject_mixed_login_and_stale_prior(self):
        for change in (dict(loginRun=self.prior["binding"]["loginRun"]), dict(assetId="504"), dict(sequence=11)):
            with self.assertRaises(VerificationError):
                retry.recovery(self.book, self.prior, self.fields | change, self.diagnostic)
        with self.assertRaises(VerificationError):
            retry.recovery(self.book, self.prior | dict(permitAttempted=True), self.fields, self.diagnostic)
