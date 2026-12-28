"""真实入口的隔离续接。沿用原双账和原消费替身，禁网且不读取正式凭据。"""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import stable_106_continue as continuation
    import stable_106_issuer as issuer
    import stable_106_preflight as preflight
    import publish_106_stable as stable
    import test_106_exception as fixture
    from existing_106_proof import digest, utc
    from verify import VerificationError, sha256
finally:
    del sys.path[:2]


def steps(mode):
    if mode == stable.MODE:
        return stable.PUSH_STEPS + [stable.ISSUE_PUSH], stable.PUSH_STEPS[3:]
    return stable.LOGIN_STEPS[:-1] + [stable.ISSUE_LOGIN, stable.LOGIN_STEPS[-1]], stable.LOGIN_STEPS[2:4]


def event(binding, role, at):
    return issuer.identity(binding, role) | dict(startedAt=at, completedAt=at, expires="2026-01-01T01:00:00.0000000Z")


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        history = self.history = fixture.HistoricalTests()
        self.addCleanup(history.doCleanups)
        history.setUp()
        self.root = history.root
        self.case = history.case.case
        self.sample = history.case.sample
        self.enterContext(patch.object(continuation, "APPROVAL", history.decide()))
        self.enterContext(patch.object(continuation, "LOCATION", digest(b"approval.json")))
        self.refs = {k: p.name for k, p in history.paths.items()} | dict(index=history.args.acceptance.name)
        self.entries = {}
        self.path = self.root / "v2.json"
        self.remote = {}
        self.enterContext(patch.object(issuer, "source"))
        self.enterContext(patch.object(issuer, "clock", return_value=utc("2026-01-01T01:00:00Z")))
        self.enterContext(patch.object(issuer, "fetch", side_effect=lambda _, b, r: self.remote[b["sequence"], r]))
        self.enterContext(patch.object(stable.Release, "gate"))

    def options(self):
        book = self.case.ledger()
        index = dict(schemaVersion=2, inventorySha256=stable.INDEX_SHA, ledgerSha256=book.ledger_sha,
                     pairLedgerSha256=book.pair.ledger_sha, history=self.refs, items=self.entries)
        self.path.write_bytes(stable.encoded(index))
        return SimpleNamespace(acceptance=self.path, acceptance_sha256=sha256(self.path), evidence_root=self.root,
                               ledger_sha256=book.ledger_sha, pair_ledger_sha256=book.pair.ledger_sha)

    def result(self, *, live=True):
        return continuation.review(self.case.ledger(), self.options(), live=live)

    def command(self, n=10):
        args = self.options()
        options = ["--acceptance", self.path, "--acceptance-sha256", args.acceptance_sha256,
                   "--ledger-sha256", args.ledger_sha256, "--pair-ledger-sha256", args.pair_ledger_sha256,
                   "--evidence-root", self.root]
        draft = self.case.invoke("plan", "--archive", self.case.names[n - 1], "--login-run", str(900 + n),
            "--tag-commit", "2" * 40, "--tag-object", "3" * 40, "--workflow-commit", "1" * 40,
            "--draft-id", "200", "--asset-id", str(300 + n), *options, cli=stable.main)
        self.assertEqual(json.loads(draft)["acceptance"]["historySha256"], continuation.APPROVAL)
        self.start = len(self.case.calls)
        path = self.root / "new-approval.json"
        path.write_text(draft)
        return ["--bundle", self.case.bundle, "--versions", self.case.versions,
                "--approval", path, "--approval-sha256", sha256(path), *options]

    def test_preflight_submit_restart(self):
        args = self.options()
        args.work, args.sequence, args.login_run = self.case.work, 10, None
        args.bundle = self.root
        args.versions = self.path
        with patch.object(preflight, "inventory", return_value=stable.load(stable.INDEX)), \
                patch.object(stable.Release, "check_file"), patch.object(preflight, "regular", side_effect=lambda x: x):
            book, item, local = preflight.candidate(args, {})
            self.assertEqual(item["sequence"], 10)
            self.assertEqual(local["acceptance"]["historySha256"], continuation.APPROVAL)
        original = self.history.paths["summary"].read_bytes()
        command = self.command()
        self.case.invoke("submit", *command, cli=stable.main)
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])
        self.case.invoke("submit", *command, cli=stable.main, code=1)
        self.assertEqual(self.case.calls[self.start:], ["POST", "PATCH"])
        result = self.result()
        self.assertEqual(result["firstBlock"]["reason"], "INTENT")
        self.assertIsNone(result["reviewCandidate"])
        self.assertEqual(result["exception"]["status"], "closed-by-exception")
        self.assertFalse(result["exception"]["complete"])
        self.assertEqual(original, self.history.paths["summary"].read_bytes())
        with self.assertRaises(VerificationError):
            continuation.history.review(self.case.ledger(), self.history.args, batch="sample",
                                        approval_sha256=continuation.APPROVAL, **self.history.paths)

    def test_revocation_after_dispatch_no_permit(self):
        command = self.command()
        write = self.case.write

        def revoke(*args):
            result = write(*args)
            (self.root / "revoked").touch()
            return result

        with patch.object(stable, "github_write", revoke):
            self.case.invoke("submit", *command, cli=stable.main, code=1)
        self.assertEqual(self.case.calls[self.start:], ["POST"])
        self.assertFalse(self.case.ledger().records[-1]["permitAttempted"])
        with self.assertRaises(VerificationError):
            self.result()

    def test_cancel_after_registration(self):
        command = self.command()
        start = stable.Ledger.save

        def cancel(book):
            start(book)
            raise KeyboardInterrupt

        with patch.object(stable.Ledger, "save", cancel), self.assertRaises(KeyboardInterrupt):
            self.case.invoke("submit", *command, cli=stable.main)
        self.assertFalse(self.case.calls[self.start:])
        self.assertIsNone(self.result()["reviewCandidate"])

    def test_approval_copy_tamper_or_changed_during_read(self):
        copy = self.root / "copy.json"
        copy.write_bytes(self.history.paths["approval"].read_bytes())
        with patch.dict(self.refs, approval=copy.name), self.assertRaises(VerificationError):
            self.result()
        for path in (self.history.paths["audit"], self.history.paths["summary"], self.history.paths["approval"],
                     self.case.work / "ledger.lock", self.history.main / "report.json"):
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.subTest(file=path.name), self.assertRaises(VerificationError):
                self.result()
            path.write_bytes(raw)
        replay = continuation.replay

        def change(*args):
            result = replay(*args)
            self.history.paths["summary"].touch()
            return result

        with patch.object(continuation, "replay", change), self.assertRaises(VerificationError):
            self.result()

    def finish(self, n):
        sample = self.sample
        book = self.case.ledger()
        args = self.options()
        evidence = continuation.gate.prerequisite(book, n, args)
        seed, upload, login = sample.seed, sample.upload_files, sample.login_run

        def staged(pos, **kwargs):
            seed(pos, **kwargs)
            rowbook = self.case.ledger()
            row = rowbook.records[-1]
            row["acceptance"] = evidence
            approval = rowbook.release.historical_approval(row["binding"]) | dict(acceptance=evidence)
            row["approvalSha256"] = digest(stable.encoded(approval))
            rowbook.save()

        def scoped(run, mode):
            job, = [j for j in run["jobs"] if j["name"] == mode]
            job["databaseId"] += n * 10
            job["url"] = run["url"] + "/job/" + str(job["databaseId"])
            names, skipped = steps(mode)
            job["steps"] = [job["steps"][0] | dict(name=name, conclusion="skipped" if name in skipped else "success")
                            for name in names]
            return run

        def upload_files():
            upload()
            scoped(sample.run_data, stable.MODE)
            sample.start = sample.start.replace(stable.oidc.PUSH_STEP, stable.ISSUE_PUSH)

        def close(_, folder):
            report = stable.load(folder / "report.json")
            b = report["binding"]
            for role in issuer.ROLES:
                run = report[role]
                at = run["credential"]["stepStartedAt"]
                self.remote[n, role] = issuer.check(event(b, role, at), b, role, run["jobId"], at, at)
            proof = issuer.collect(sample.release, b)
            (folder / "issuer.json").write_bytes(stable.encoded(proof))
            (folder / "scope.txt").write_text("范围核准")
            sample.pin_close(folder, dict(intent=b["intent"], reportSha256=sha256(folder / "report.json"),
                consumptionSha256=sample.args.receipt_sha256, approvalSha256=sha256(folder / "approval.json"),
                authorized=True, outsideWrites=0, historyUnchanged=True, applicable=True,
                scopeSha256=sha256(folder / "scope.txt"), issuerSha256=sha256(folder / "issuer.json"), rule=issuer.RULE))

        with patch.object(sample, "seed", staged), patch.object(sample, "upload_files", upload_files), \
                patch.object(sample, "login_run", lambda: scoped(login(), stable.login.MODE)), \
                patch.object(type(sample), "close_item", close):
            self.history.case.add(n)
        self.entries[str(n)] = self.history.case.entries[str(n)]

    def test_three_successors_and_no_fourth(self):
        for n in range(10, 13):
            result = self.result()
            self.assertEqual(result["reviewCandidate"]["sequence"], n)
            self.assertFalse(result["actionsAllowed"])
            self.finish(n)
            result = self.result()
            self.assertTrue(result["complete"])
            offline = self.result(live=False)
            self.assertFalse(offline["complete"])
            self.assertIsNone(offline["reviewCandidate"])
            self.assertEqual(offline["items"][str(n)]["close"]["status"], "unchecked")
            facts = result["items"][str(n)]
            self.assertEqual(facts["credentials"]["login"]["disposition"], "term-elapsed")
            self.assertIsNone(facts["credentials"]["upload"]["observation"])
            if n % 2 == 0:
                self.assertEqual(facts["reusedConsumption"], self.history.case.entries[str(n-1)]["consumptionSha256"])
        self.assertIsNone(result["reviewCandidate"])
        self.assertEqual(result["firstBlock"]["reason"], "REVISION_REFERENCE_REQUIRED")
        for n in (13, 14):
            with self.assertRaises(VerificationError):
                self.case.release.permit_new(n)

    def test_not_yet_due_missing_conflicting_or_forged(self):
        self.finish(10)
        folder = self.root / "10"
        with patch.dict(self.entries["10"], closeSha256=None):
            self.assertIsNone(self.result()["reviewCandidate"])
        with patch.object(issuer, "clock", return_value=utc("2026-01-01T00:59:59.999999Z")), \
                self.assertRaises(VerificationError):
            self.result()
        with patch.dict(self.remote[10, "login"], jobId="999"), self.assertRaises(VerificationError):
            self.result()
        path = folder / "issuer.json"
        valid = stable.load(path)
        for change in (dict(role="login"), dict(runAttempt=2), dict(workflowCommit="a" * 40),
                       dict(source="policyUpperBound"), dict(fileName="wrong"), dict(expires="2026-01-01T00:10:00.0000000Z")):
            with patch.dict(valid["upload"]["event"], change), self.subTest(change=change):
                path.write_bytes(stable.encoded(valid))
                data = stable.load(folder / "close.json") | dict(issuerSha256=sha256(path))
                self.sample.pin_close(folder, data)
                self.entries["10"]["closeSha256"] = sha256(folder / "close.json")
                with self.assertRaises(VerificationError):
                    self.result()


if __name__ == "__main__":
    unittest.main()
