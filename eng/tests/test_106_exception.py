"""在隔离双账上复核历史决定，不接触正式目录、托管服务或真实凭据。"""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    from existing_106_proof import digest, utc
    import publish_106_stable as stable
    import stable_106_acceptance as gate
    import stable_106_exception as exception
    import test_106_acceptance as fixture
    from verify import sha256, VerificationError
finally:
    del sys.path[:2]


class HistoricalTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(exception, "SCOPE", "offline-106-simulation"))
        self.enterContext(patch.object(exception, "now", return_value=utc("2026-01-01T03:00:00Z")))
        sample = fixture.component.HandoffTests
        original = sample.upload_files

        def upload(case):
            original(case)
            case.cli["requests"] = [dict(phase="package-push", status=201)]

        case = self.case = fixture.AcceptanceTests()
        self.addCleanup(case.doCleanups)
        with patch.object(sample, "upload_files", upload), patch.object(
                sample, "close_item", lambda obj, root: setattr(obj.args, "main_close", None)):
            case.setUp()
        self.root = case.root
        self.main = case.sample.args.main
        self.book = case.case.ledger()
        self.paths = {name: self.root / (name + ".json") for name in
                      ("approval", "rule", "close", "evidence", "summary", "audit", "post_scope")}
        report = stable.load(self.main / "report.json")
        binding = report["binding"]
        self.runs = {role: report[role]["runId"] for role in gate.ROLES}
        record = self.root / "record.txt"
        approval = sha256(self.main / "approval.json")
        record.write_text(" ".join([*self.runs.values(), binding["intent"], approval, self.book.ledger_sha]))
        entry = case.entries["9"]
        entry.update(missingDisposition=dict(reference=record.name, sha256=sha256(record), runs=self.runs))
        self.args = case.options()
        case.sample.args.command = "summary"
        summary = gate.consume.summary(case.sample.args, self.book)
        self.assertIsNone(summary["firstFailure"], summary)
        summary.update(ledgerSha256=self.book.ledger_sha, pairLedgerSha256=self.book.pair.ledger_sha)
        self.paths["summary"].write_bytes(stable.encoded(summary))
        files = {p.relative_to(self.root).as_posix(): sha256(p)
                 for folder in (self.book.work, case.case.folder) for p in folder.rglob("*") if p.is_file()}
        self.paths["audit"].write_bytes(stable.encoded(files))
        self.post = dict(runId=binding["runId"], soleChange=binding["fileName"], assets=52, marked=7,
                         labelsSha256=digest(stable.encoded(self.book.expected_labels())),
                         queue=dict(queuesCheckedAt="2026-01-01T00:01:00Z", queues={"test": dict(unfinished=0)}),
                         remaining=dict(workflows={"test": {}}), observedAt="2026-01-01T00:02:00Z")
        self.roles = {role: dict(run=run, job=report[role]["jobId"], attempt=1, observation=None,
                                 credential=report[role]["credential"]) for role, run in self.runs.items()}
        self.proof = dict(batch="sample", sequence=9, archive=binding["fileName"], intent=binding["intent"],
                          releaseWorkflowCommit=binding["workflowCommit"], uploadSha256=binding["uploadSha256"],
                          signedSha256=summary["consumption"]["archives"][binding["packageId"]],
                          approvalSha256=approval, ledgerSha256=self.book.ledger_sha,
                          pairLedgerSha256=self.book.pair.ledger_sha, receiptSha256=entry["consumptionSha256"],
                          reportSha256=entry["reportSha256"], summarySha256=sha256(self.paths["summary"]),
                          indexSha256=self.args.acceptance_sha256, recordSha256=sha256(record),
                          auditSha256=sha256(self.paths["audit"]), roles=self.roles, observedAt="2026-01-01T01:01:00Z")

    def decide(self, *, proof=None, rule=None, close=None, approval=None, post=None):
        def save(name, value):
            path = self.paths[name]
            path.write_bytes(stable.encoded(value))
            return sha256(path)

        scope = save("post_scope", self.post | (post or {}))
        evidence = save("evidence", self.proof | dict(postScopeSha256=scope) | (proof or {}))
        policy = save("rule", dict(id=exception.RULE, roles=list(gate.ROLES), reason="测试", scope="单件",
                                   evidenceSha256=evidence) | (rule or {}))
        pin = save("close", dict(evidenceSha256=evidence, ruleSha256=policy, actionsAllowed=False,
                                 decision="单件复核") | (close or {}))
        return save("approval", dict(schemaVersion=1, actionsAllowed=False, roles=self.runs,
                    conditions="仅合成", source="测试", ruleDecision="规则通过", closeDecision="关闭通过",
                    recordedAt="2026-01-01T02:00:00Z", evidenceSha256=evidence,
                    ruleSha256=policy, closeSha256=pin) | (approval or {}))

    def review(self, pin):
        return exception.review(self.book, self.args, batch="sample", approval_sha256=pin, **self.paths)

    def joint(self, pin, **extra):
        return exception.review_joint(self.book, self.args, batch="sample", approval_sha256=pin, **self.paths, **extra)

    def test_no_successor_after_historical_decision_or_inventory_drift(self):
        pin = self.decide()
        summary = self.paths["summary"].read_bytes()
        calls = list(self.case.case.calls)
        self.assertEqual((len(self.book.records), self.book.verified_prefix()), (9, 9))
        self.assertEqual(self.review(pin)["pausedSequence"], 10)
        with self.assertRaises(VerificationError):
            gate.prerequisite(self.book, 10, self.args)
        # 只注入第十个意向，不运行预检、计划或提交。第九件仍是连续前缀末件。
        self.book.records.append(dict(status="intent"))
        self.assertEqual((len(self.book.records), self.book.verified_prefix()), (10, 9))
        with self.assertRaises(VerificationError):
            self.review(pin)
        self.book.records.pop()
        for marker in (self.book.work / "extra.lock", self.root / "revoked"):
            with self.subTest(marker=marker.name):
                marker.touch()
                with self.assertRaises(VerificationError):
                    self.review(pin)
                marker.unlink()
        self.assertEqual(self.paths["summary"].read_bytes(), summary)
        self.assertEqual(self.case.case.calls, calls)

    def test_joint_reuses_only_its_own_review(self):
        pin = self.decide()
        with patch.object(gate, "review", wraps=gate.review) as review, \
                patch.object(gate.consume, "summary", wraps=gate.consume.summary) as summary:
            before = gate.review(self.book, self.args), self.review(pin)
            self.assertEqual((review.call_count, summary.call_count), (2, 3))
            for _ in range(2):
                review.reset_mock()
                summary.reset_mock()
                current, decision = self.joint(pin)
                self.assertEqual((review.call_count, summary.call_count), (1, 2))
                self.assertEqual(stable.encoded((current, decision)), stable.encoded(before))
                self.assertEqual(current["firstUnclosed"]["missing"],
                                 ["login.disposition", "upload.disposition", "close"])
                self.assertFalse(current["actionsAllowed"] or decision["actionsAllowed"])
                self.assertEqual(decision["pausedSequence"], 10)
                self.assertIsNone(decision["reviewCandidate"])
        for key, value in (("current", before[0]), ("review", gate.review), ("cache", {})):
            with self.subTest(key=key), self.assertRaises(TypeError):
                self.joint(pin, **{key: value})
        with self.assertRaises(VerificationError):
            gate.prerequisite(self.book, 10, self.args)

    def test_joint_separates_initial_exception_failure(self):
        expected = gate.review(self.book, self.args)

        def unchecked(pin):
            current, decision = self.joint(pin)
            self.assertEqual(current, expected)
            self.assertEqual(decision["status"], "unchecked")
            self.assertTrue(decision["reason"])
            self.assertFalse(decision["actionsAllowed"])
            self.assertNotIn(str(self.root), json.dumps(decision))

        pin = self.decide()
        unchecked(None)
        unchecked("a" * 64)
        unchecked(self.decide(proof=dict(intent="wrong")))
        # 自洽的核准摘要也不能替代旧汇总的字节比较。
        self.paths["summary"].write_bytes(self.paths["summary"].read_bytes() + b" ")
        unchecked(self.decide(proof=dict(summarySha256=sha256(self.paths["summary"]))))
        self.paths["approval"].unlink()
        unchecked(pin)

    def test_joint_rejects_changes_during_read(self):
        pin = self.decide()
        original = gate.review
        for path in (*self.paths.values(), self.args.acceptance, self.root / "record.txt", self.main / "approval.json",
                     self.main / "report.json", self.case.sample.args.receipt / "receipt.json",
                     self.book.work / "ledger.lock", self.case.case.folder / "extra.lock",
                     self.main / "login-observation.txt", self.main / "upload-observation.txt", self.main / "close.json",
                     self.root / "revoked", self.root / "conflict"):
            saved = path.read_bytes() if path.exists() else None

            def change(*args):
                result = original(*args)
                if saved is None:
                    path.touch()
                elif path.name == "ledger.lock":
                    path.unlink()
                else:
                    path.write_bytes(saved + b" ")
                return result

            try:
                with self.subTest(name=path.name), patch.object(gate, "review", change), self.assertRaises(gate.consume.ERRORS):
                    self.joint(pin)
            finally:
                if saved is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(saved)

    def test_joint_rejects_conflicting_replay(self):
        pin = self.decide()
        original = gate.consume.summary
        seen = []

        def conflict(*args):
            old = original(*args)
            if seen:
                old["firstFailure"] = dict(status="failed")
            seen.append(old)
            return old

        with patch.object(gate.consume, "summary", conflict), self.assertRaises(VerificationError):
            self.joint(pin)
        self.assertEqual(len(seen), 2)

    def test_joint_detects_restored_input_and_clock_rollback(self):
        pin = self.decide()
        original = gate.review

        def restore(*args):
            result = original(*args)
            path = self.paths["rule"]
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            path.write_bytes(raw)
            return result

        with patch.object(gate, "review", restore), self.assertRaises(VerificationError):
            self.joint(pin)
        with patch.object(exception, "now", side_effect=[utc("2026-01-01T03:00:00Z"), utc("2026-01-01T02:59:59Z")]):
            with self.assertRaisesRegex(VerificationError, "回退"):
                self.joint(pin)
        self.assertEqual(self.joint(pin)[1]["status"], "closed-by-exception")
        (self.root / "revoked").touch()
        self.book = self.case.case.ledger()
        self.assertEqual(self.joint(pin)[1]["status"], "unchecked")

    def test_joint_rejects_changed_reader(self):
        pin = self.decide()
        self.assertIn("stable_106_preflight.py", gate.READERS)
        original = gate.review
        for source in (Path(gate.__file__).with_name("stable_106_preflight.py"), Path(exception.__file__)):
            changed = False

            def review(*args):
                nonlocal changed
                result = original(*args)
                changed = True
                return result

            def checksum(path):
                return "0" * 64 if changed and path == source else sha256(path)

            with self.subTest(source=source), patch.object(gate, "review", review), \
                    patch.object(gate, "sha256", checksum), patch.object(exception, "sha256", checksum), \
                    self.assertRaises(VerificationError):
                self.joint(pin)

    def test_independent_result_does_not_open_successor(self):
        pin = self.decide()
        before = gate.review(self.book, self.args)
        data = self.review(pin)
        self.assertEqual(data, self.review(pin))
        self.assertEqual(data["status"], "closed-by-exception")
        self.assertEqual(data["approvalSha256"], pin)
        self.assertEqual(data["close"], {"status": "missing"})
        self.assertFalse(data["complete"])
        self.assertFalse(data["actionsAllowed"])
        self.assertIsNone(data["reviewCandidate"])
        self.assertEqual(data["pausedSequence"], 10)
        self.assertNotIn(str(self.root), json.dumps(data))
        for role, run in self.runs.items():
            fact = data["roles"][role]
            self.assertEqual((fact["runId"], fact["disposition"], fact["evidence"]), (run, "missing", "C"))
            self.assertTrue(fact["acceptedByException"])
        self.assertEqual(before, gate.review(self.case.case.ledger(), self.args))
        with self.assertRaises(VerificationError):
            gate.prerequisite(self.book, 10, self.args)
        self.assertFalse((self.main / "close.json").exists())

    def test_independent_pins_and_two_decisions(self):
        pin = self.decide()
        for bad in (None, "a" * 64, sha256(self.paths["rule"])):
            with self.subTest(pin=bad), self.assertRaises(VerificationError):
                self.review(bad)
        for name in self.paths:
            path = self.paths[name]
            saved = path.read_bytes()
            path.write_bytes(saved + b" ")
            with self.subTest(name=name), self.assertRaises(VerificationError):
                self.review(pin)
            path.write_bytes(saved)
        for changes in (dict(approval=dict(ruleDecision=None)), dict(approval=dict(closeDecision="")),
                        dict(approval=dict(roles={"login": self.runs["login"]})), dict(approval=dict(actionsAllowed=True)),
                        dict(rule=dict(roles=["upload"])), dict(rule=dict(id="other")), dict(rule=dict(reason="")),
                        dict(close=dict(ruleSha256="b" * 64)), dict(close=dict(actionsAllowed=True)),
                        dict(close=dict(evidenceSha256="c" * 64))):
            with self.subTest(changes=changes), self.assertRaises(VerificationError):
                self.review(self.decide(**changes))

    def test_wrong_original_or_run(self):
        for key in ("batch", "archive", "intent", "releaseWorkflowCommit", "uploadSha256", "signedSha256",
                    "ledgerSha256", "pairLedgerSha256", "approvalSha256", "reportSha256", "receiptSha256",
                    "indexSha256", "recordSha256"):
            with self.subTest(key=key), self.assertRaises(VerificationError):
                self.review(self.decide(proof={key: "wrong"}))
        with self.assertRaises(VerificationError):
            self.review(self.decide(proof=dict(sequence=10)))
        for change in (dict(run="1"), dict(job="2"), dict(attempt=2), dict(observation="expired"),
                       dict(credential=self.roles["login"]["credential"])):
            roles = self.roles | dict(upload=self.roles["upload"] | change)
            with self.subTest(change=change), self.assertRaises(VerificationError):
                self.review(self.decide(proof=dict(roles=roles)))

    def test_clock_and_policy(self):
        for stamp in ("2026-01-01T00:59:59Z", "2026-01-01T01:00:00Z", "2026-01-01T02:00:01Z",
                      "2026-01-01T01:01:00"):
            with self.subTest(stamp=stamp), self.assertRaises(VerificationError):
                self.review(self.decide(proof=dict(observedAt=stamp)))
        with self.assertRaises(VerificationError):
            self.review(self.decide(approval=dict(recordedAt="2026-01-02T00:00:00Z")))
        with patch.object(exception, "now", side_effect=[utc("2026-01-01T03:00:00Z"), utc("2026-01-01T02:59:59Z")]):
            with self.assertRaisesRegex(VerificationError, "回退"):
                self.review(self.decide())
        report = stable.load(self.main / "report.json")
        for role in gate.ROLES:
            for change in (dict(seconds=1), dict(source="other"), dict(measured=True)):
                with patch.dict(report[role]["credential"]["policyUpperBound"], change), self.assertRaises(VerificationError):
                    exception._roles(report, utc("2026-01-01T03:00:00Z"))

    def test_scope_history_and_conflicts(self):
        for change in (dict(soleChange="other"), dict(labelsSha256="a" * 64), dict(runId="1"), dict(marked=8),
                       dict(observedAt="2026-01-01T00:00:00Z"),
                       dict(queue=self.post["queue"] | dict(queues={"test": dict(unfinished=1)}))):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                self.review(self.decide(post=change))
        pin = self.decide()
        for path in (self.main / "approval.json", self.main / "report.json", self.root / "record.txt",
                     self.case.sample.args.receipt / "receipt.json", self.book.work / "ledger.lock"):
            saved = path.read_bytes()
            path.write_bytes(saved + b" ")
            with self.subTest(path=path), self.assertRaises(VerificationError):
                self.review(pin)
            path.write_bytes(saved)
        (self.main / "upload-observation.txt").touch()
        with self.assertRaises(VerificationError):
            self.review(pin)

    def test_revocation_during_review_and_restart(self):
        pin = self.decide()
        original = gate.review

        def revoke(*args):
            result = original(*args)
            (self.root / "revoked").touch()
            return result

        with patch.object(gate, "review", revoke), self.assertRaises(VerificationError):
            self.review(pin)
        with self.assertRaises(VerificationError):
            self.review(pin)

    def test_dangling_conflict_marker(self):
        (self.root / "conflict").symlink_to("missing")
        with self.assertRaises(VerificationError):
            self.review(self.decide())


if __name__ == "__main__":
    unittest.main()
