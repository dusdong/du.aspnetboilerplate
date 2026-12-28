"""新批隔离主符。仅替换冷验环境、SDK 和时钟，真实落事件、归档及逐次凭据替身。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import test_release_publish as old
    import release_component as component
    import release_component_evidence as evidence
    import release_daily as daily
    import release_publish as publisher
    from release_contract import encode
    from release_mapping import digest, _json
finally:
    sys.path.pop(0)


class PairTests(unittest.TestCase):
    def setUp(self):
        self.case = old.Publishing()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.root = self.case.root / "registration"
        self.root.mkdir()
        self.runs = self.case.root / "runs"
        self.runs.mkdir()
        self.batch = self.case.frozen["batchId"]
        self.state = self.root / self.batch
        self.state.mkdir()
        self.tools = {}
        for name in component.TOOLS | {component.WORKFLOW}:
            raw = (Path(publisher.__file__).parents[1] / name).read_bytes()
            tool = self.case.roots["source"] / name
            tool.parent.mkdir(exist_ok=True, parents=True)
            tool.write_bytes(raw)
            if name in component.TOOLS:
                self.tools[name] = digest(raw)
        self.enterContext(patch.object(component, "load", side_effect=self.load))
        self.enterContext(patch.object(evidence, "cold", return_value={"local": "probe"}))
        self.enterContext(patch.object(component, "leaf"))
        self.enterContext(patch.object(publisher, "execute", side_effect=AssertionError("禁止落入整批循环")))
        self.records = []
        record = publisher.Ledger.record

        def save(book, item, intent, stage, fact):
            result = record(book, item, intent, stage, fact)
            self.records.append((item["kind"], stage))
            return result

        self.enterContext(patch.object(publisher.Ledger, "record", save))
        self.inputs, self.pins = old.fixtures.inputs(publisher.subset(
            self.case.docs, publisher.FROZEN | {"evidence"}))
        self.registration = dict(schemaVersion=1, batchId=self.batch, target="isolated", tools=self.tools,
                                 directorySha256=digest(bytes(self.root)), runsSha256=digest(bytes(self.runs)),
                                 requestSha256="1"*64, reviewSha256="2"*64,
                                 source="isolated-audit-A", allowEquivalent=True, identity=component.IDENTITY)
        self.common = dict(schemaVersion=1, validFrom="2026-01-01T00:00:00Z",
                           validUntil="2026-01-11T00:00:00Z", exclusiveUntil="2026-01-11T00:00:00Z")
        self.diagnose()
        self.answer = self.common | dict(registrationSha256=self.pin, diagnosticSha256=self.diagnostic,
            items=[component.row(self.case.docs, item) | dict(actions=list(component.ACTIONS), seconds=300,
                   rounds=3, skipDiagnostic=True) for item in self.case.frozen["packages"]])
        self.grant()

    def load(self, *_):
        return self.inputs, self.pins, self.case.roots

    def store(self, name, doc):
        raw = encode(doc)
        (self.root / name).write_bytes(raw)
        return digest(raw)

    def diagnose(self):
        self.pin = self.store("registration.json", self.registration)
        self.approved = self.store("diagnose.json", self.common | dict(registrationSha256=self.pin, action="diagnose"))
        result = self.call("diagnose")
        self.assertFalse(result["blocked"], result)
        self.assertFalse(self.records)
        self.diagnostic = result["diagnosticSha256"]

    def grant(self):
        self.approved = self.store("answer.json", self.answer)

    def call(self, action="run", **options):
        result = component.run(action, directory=self.root, runs=self.runs, batch=self.batch,
                               registration_sha256=self.pin, answer_sha256=self.approved, **options)
        self.assertIsNone(result["verifiedPrefix"])
        self.assertFalse(result["actionsAllowed"] or result["externalWrites"] or result["externalReads"])
        self.assertNotIn(str(self.root).encode(), encode(result))
        return result

    def no_symbol(self):
        self.assertFalse(any(k == "symbols" for k, _ in self.records))
        self.assertNotIn("symbols", [r.args[0] for r in self.case.requests.call_args_list])

    def test_source_diagnostic_tool_and_scope_before_first_event(self):
        for source in (None, "login", "B", "C", "public"):
            with self.subTest(source=source):
                self.pin = self.store("registration.json", self.registration | dict(source=source))
                self.answer["registrationSha256"] = self.pin
                self.grant()
                self.assertTrue(self.call()["blocked"])
        self.pin = self.store("registration.json", self.registration)
        self.answer["registrationSha256"] = self.pin
        for key, val in (("diagnosticSha256", "0"*64), ("items", self.answer["items"][::-1]),
                         ("validUntil", daily.now()), ("exclusiveUntil", daily.now())):
            with self.subTest(key=key), patch.dict(self.answer, {key: val}):
                self.grant()
                self.assertTrue(self.call()["blocked"])
        for change in (dict(skipDiagnostic=False), dict(actions=["append"]), dict(seconds=True), dict(rounds=0)):
            with self.subTest(change=change), patch.dict(self.answer["items"][0], change):
                self.grant()
                self.assertTrue(self.call()["blocked"])
        self.grant()
        workflow = self.case.roots["source"] / component.WORKFLOW
        original = workflow.read_bytes()
        workflow.write_bytes(original + b"\n")
        self.assertEqual(self.call()["reason"], "WORKFLOW_CHANGED")
        workflow.write_bytes(original)
        (self.case.roots["source"] / "eng/release_publish.py").write_text("changed")
        self.assertTrue(self.call()["blocked"])
        self.assertEqual(self.records, [])
        self.assertEqual(self.case.requests.call_count, 0)

    def test_both_independent_and_read_only(self):
        result = self.call()
        self.assertFalse(result["blocked"], result)
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual([a.args[0] for a in self.case.requests.call_args_list], ["main", "symbols"])
        self.assertEqual(self.records, [(k, s) for k in ("main", "symbols") for s in daily.STAGES if s != "pending"])
        self.assertEqual(len({i["runId"] for i in result["items"]}), 2)
        for item in result["items"]:
            self.assertEqual(item["cost"]["requests"], 2)
            self.assertTrue(item["closed"])
        before = self.snapshot()
        self.assertEqual(self.call("status")["items"], result["items"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.case.requests.call_count, 2)

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_main_only(self):
        self.answer["items"][1]["actions"] = []
        self.grant()
        self.assertEqual(self.call()["simulatedPrefix"], 1)
        self.no_symbol()

    def test_only_send(self):
        self.answer["items"][0]["actions"] = ["send"]
        self.grant()
        self.assertTrue(self.call()["blocked"])
        self.no_symbol()
        self.assertNotIn(("main", "observation"), self.records)

    def test_missing_audit_stops_after_acceptance(self):
        with patch.object(evidence, "capture", return_value=None):
            self.assertTrue(self.call()["blocked"])
        self.assertIn(("main", "acceptance"), self.records)
        self.assertNotIn(("main", "closure"), self.records)
        self.no_symbol()

    def test_missing_consumption_after_acceptance(self):
        with patch.object(evidence, "cold", side_effect=[{"local": "probe"}, publisher.Blocked("consumer"), publisher.Blocked("consumer")]):
            self.assertTrue(self.call()["blocked"])
        self.no_symbol()

    def test_occupied_pdb(self):
        with patch.object(component, "occupancy", side_effect=lambda *args: (404, 200)):
            self.assertTrue(self.call()["blocked"])
        self.no_symbol()

    def test_delayed_and_revoked(self):
        def revoke(_):
            self.assertFalse(publisher._locks.get())
            (self.root / "revoked").touch()

        with patch.object(publisher, "indexed", return_value=False), patch.object(publisher, "sleep", revoke):
            self.assertTrue(self.call()["blocked"])
        self.assertNotIn(("main", "observation"), self.records)
        self.no_symbol()
        before = self.snapshot()
        self.assertTrue(self.call("resume-main")["blocked"])
        self.assertEqual(before, self.snapshot())

    def test_unknown_or_conflict_never_wait(self):
        self.case.requests.side_effect = lambda _: ([dict(phase="package-push", status=409)], 1)
        with patch.object(publisher, "sleep", side_effect=AssertionError):
            self.assertTrue(self.call()["blocked"])
            self.assertTrue(self.call("resume-main")["blocked"])
        self.assertEqual(self.case.requests.call_count, 1)
        self.no_symbol()

    def test_interrupt_resume_one_then_separate_symbols(self):
        self.assertTrue(self.call(interrupt_after_acceptance=True)["blocked"])
        before = self.snapshot()
        self.assertEqual(self.call("status")["items"][0]["accepted"], True)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(self.call()["blocked"])
        self.assertEqual(self.call("resume-main")["simulatedPrefix"], 1)
        before = self.snapshot()
        self.call("resume-main")
        self.assertEqual(self.snapshot(), before)
        self.no_symbol()
        self.assertEqual(self.call("symbols")["simulatedPrefix"], 2)
        self.assertEqual(self.case.requests.call_count, 2)

    def test_budget_not_reset(self):
        self.answer["items"][0]["rounds"] = 1
        self.grant()
        with patch.object(publisher, "indexed", return_value=False) as indexed:
            self.assertTrue(self.call()["blocked"])
            self.assertTrue(self.call("resume-main")["blocked"])
            self.assertEqual(indexed.call_count, 1)
        self.no_symbol()

    def test_forged_or_missing_close_and_unsafe_fields(self):
        self.call(interrupt_after_acceptance=True)
        self.call("resume-main")
        close = self.root / "main/close.json"
        original = close.read_bytes()
        for raw in (original + b" ", encode({"secret": "sensitive-value"}), None):
            if raw is None:
                close.unlink()
            else:
                close.write_bytes(raw)
            result = self.call("symbols")
            self.assertTrue(result["blocked"])
            self.assertNotIn(b"sensitive-value", encode(result))
            self.assertTrue(result["items"][0]["accepted"])
            self.no_symbol()

    def test_wrong_role_reuse_clock_conflict_and_pin(self):
        self.call(interrupt_after_acceptance=True)
        work = self.root / "main"
        accepted = evidence.original(work, "accepted.json")
        proof = evidence.original(work, "audit.json")
        subject = proof["subject"]
        for change in (dict(subject=subject | dict(role="diagnostic")),
                       dict(subject=subject | dict(item=subject["item"] | dict(kind="symbols"))),
                       dict(subject=subject | dict(runId="1")), dict(observedAt="2026-01-11T00:00:00Z"),
                       dict(observedAt="2026-01-09T00:00:00Z"), dict(conflict=True), dict(source="C")):
            with self.subTest(change=change):
                pin = self.store("main/audit.json", proof | change)
                with self.assertRaises(publisher.Blocked):
                    evidence.audit(work, subject, pin, daily.now())
                result = self.call("resume-main")
                self.assertTrue(result["items"][0]["accepted"])
                self.assertFalse(result["items"][0]["disposition"])
                self.assertTrue(result["blocked"])
        self.store("main/audit.json", proof)
        self.store("main/accepted.json", accepted | dict(tick=1))
        self.assertTrue(self.call("resume-main")["blocked"])
        self.no_symbol()

    def test_restart_after_each_verified_event(self):
        self.call(interrupt_after_acceptance=True)
        save = publisher.Ledger.record
        for stage in daily.VERIFY:
            def crash(*args):
                event = save(*args)
                if event["stage"] == stage:
                    raise old.Crash
                return event

            with self.subTest(stage=stage), patch.object(publisher.Ledger, "record", crash), \
                    self.assertRaises(old.Crash):
                self.call("resume-main")
            self.call("status")
            self.no_symbol()
        self.assertEqual(self.call("resume-main")["simulatedPrefix"], 1)
        for stage in daily.VERIFY:
            self.assertEqual(self.records.count(("main", stage)), 1)
        self.assertEqual(self.case.requests.call_count, 1)

    def test_restart_after_ready_then_partial_proof(self):
        with patch.object(publisher, "verify", side_effect=old.Crash), self.assertRaises(old.Crash):
            self.call()
        before = self.root / "main-wait/index.json"
        pin = digest(before.read_bytes())
        save = evidence.save

        def crash(root, name, doc):
            if name == "proof.json":
                raise old.Crash
            return save(root, name, doc)

        with patch.object(evidence, "save", crash), self.assertRaises(old.Crash):
            self.call("resume-main")
        self.assertTrue((self.root / "main-proof/continuation.json").is_file())
        self.assertTrue(self.call("resume-main")["blocked"])
        self.assertEqual(digest(before.read_bytes()), pin)
        self.assertEqual(self.case.requests.call_count, 1)
        self.assertNotIn(("main", "observation"), self.records)
        self.no_symbol()

    def test_only_append_without_dispatch(self):
        with patch.object(publisher, "append_verified", side_effect=old.Crash), self.assertRaises(old.Crash):
            self.call()
        with patch.object(publisher, "dispatch", side_effect=AssertionError), \
                patch.object(publisher, "verify", side_effect=AssertionError):
            self.assertEqual(self.call("append-main")["simulatedPrefix"], 1)
            before = self.snapshot()
            self.call("append-main")
            self.assertEqual(before, self.snapshot())
        self.no_symbol()

    def test_invalid_response_not_delay(self):
        self.case.requests.side_effect = lambda _: ([dict(phase="package-push", status=None)], 1)
        with patch.object(publisher, "wait_for_index", side_effect=AssertionError):
            self.assertTrue(self.call()["blocked"])
            self.assertTrue(self.call("resume-main")["blocked"])
        self.no_symbol()
        self.assertEqual(self.case.requests.call_count, 1)

    def test_sdk_retry_and_late_pdb(self):
        def retry(kind):
            phase = "package-push" if kind == "main" else "symbol-push"
            return [dict(phase=phase, status=s) for s in (503, 201)], 0

        self.case.requests.side_effect = retry
        with patch.object(publisher, "symbol_visible", side_effect=[False, True, True]), \
                patch.object(publisher, "sleep") as pause:
            result = self.call()
        pause.assert_called_once_with(5)
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual(result["items"][1]["cost"]["rounds"], 2)
        self.assertEqual([r["cost"]["requests"] for r in result["items"]], [2, 2])
        self.assertEqual(self.case.sdk.call_count, 2)

    def test_replacing_ledger_after_wait_stops(self):
        def replace(_):
            path = self.state / daily.ledger_name(self.case.frozen)
            path.write_bytes(path.read_bytes() + b" ")

        with patch.object(publisher, "indexed", return_value=False), patch.object(publisher, "sleep", replace):
            self.assertTrue(self.call()["blocked"])
        self.assertFalse((self.root / "main-proof").exists())
        self.no_symbol()

    def test_revoke_before_process(self):
        def revoke(*args, **kwargs):
            (self.root / "revoked").touch()
            return self.case.version(*args, **kwargs)

        self.case.sdk.side_effect = revoke
        self.assertTrue(self.call()["blocked"])
        self.assertIn(("main", "revoked"), self.records)
        self.assertNotIn(("main", "start"), self.records)
        self.assertEqual(self.case.requests.call_count, 0)
        self.no_symbol()

    def test_window_and_budget_right_endpoint(self):
        self.call(interrupt_after_acceptance=True)
        accepted = evidence.original(self.root / "main", "accepted.json")
        for at, tick in ((self.answer["validUntil"], accepted["tick"]),
                         (daily.now(), accepted["tick"] + 300 * 10**9), (daily.now(), accepted["tick"] - 1)):
            with self.subTest(at=at, tick=tick), patch.object(daily, "now", return_value=at), \
                    patch.object(publisher, "monotonic_ns", return_value=tick):
                self.assertTrue(self.call("resume-main")["blocked"])
                self.assertFalse((self.root / "main-wait").exists())
        self.no_symbol()

    def test_readonly_missing_proof_symlink_and_untrusted_fields(self):
        self.call(interrupt_after_acceptance=True)
        self.call("resume-main")
        path = self.root / "main-proof/continuation.json"
        other = self.case.root / "moved"
        path.rename(other)
        for link in (False, True):
            if link:
                path.symlink_to(other)
            before = self.snapshot()
            result = self.call("status")
            self.assertTrue(result["items"][0]["accepted"])
            self.assertFalse(result["items"][0]["closed"])
            self.assertEqual(before, self.snapshot())
        self.registration["tools"]["eng/release_publish.py"] = "sensitive-value"
        self.pin = self.store("registration.json", self.registration)
        self.answer["registrationSha256"] = self.pin
        self.grant()
        self.assertNotIn(b"sensitive-value", encode(self.call("status")))
        self.no_symbol()

    def test_old_writer_cannot_take_over(self):
        self.call(interrupt_after_acceptance=True)
        with self.assertRaises(publisher.Blocked):
            publisher.publish(*old.fixtures.inputs(self.case.docs), roots=self.case.roots,
                              state=self.state, work=self.case.work())
        self.no_symbol()

    def test_independent_inputs_cannot_move(self):
        location = self.case.root / "wrong"
        location.mkdir()
        with patch.object(self, "runs", location):
            self.assertEqual(self.call()["reason"], "UNPROVEN_REGISTRATION")
        self.assertFalse(self.records)

    def test_historical_diagnostic_is_checked_at_start_even_after_expiry(self):
        result = self.call()
        before = self.snapshot()
        self.assertFalse(result["blocked"])
        for when in ("2026-01-10T02:00:00Z", self.answer["exclusiveUntil"]):
            with self.subTest(at=when), patch.object(daily, "now", return_value=when):
                view = self.call("status")
                self.assertFalse(view["diagnosticCurrent"])
                self.assertIsNone(view["firstUnclosed"])
                self.assertEqual(view["items"], result["items"])
                self.assertTrue(self.call("symbols")["blocked"])
        (self.root / "revoked").touch()
        self.assertEqual(self.call("status")["items"], result["items"])
        (self.root / "revoked").unlink()
        self.assertEqual(before, self.snapshot())
        (self.root / "diagnostic/audit.json").unlink()
        incomplete = self.call("status")
        self.assertTrue(all(r["accepted"] and not r["closed"] for r in incomplete["items"]))
        self.assertEqual(incomplete["reason"], "DIAGNOSTIC_REQUIRED")

    def test_expired_between_acceptance_and_resumption_stops_before_wait(self):
        with patch.object(daily, "now", return_value="2026-01-10T00:59:59Z"):
            self.call(interrupt_after_acceptance=True)
        before = self.snapshot()
        with patch.object(daily, "now", return_value="2026-01-10T01:00:01Z"):
            for action in ("status", "resume-main"):
                result = self.call(action)
                self.assertTrue(result["items"][0]["accepted"])
                self.assertEqual(result["reason"], "DIAGNOSTIC_EXPIRED")
                self.assertEqual(result["nextAction"], "inspect")
                self.assertFalse(result["writeOperations"])
                self.assertEqual(self.snapshot(), before)
        self.no_symbol()

    def test_diagnostic_expires_between_items(self):
        self.call(interrupt_after_acceptance=True)
        self.call("resume-main")
        before = self.snapshot()
        with patch.object(daily, "now", return_value="2026-01-10T02:00:00Z"):
            for action in ("status", "symbols"):
                result = self.call(action)
                self.assertTrue(result["items"][0]["closed"])
                self.assertIsNone(result["reviewCandidate"])
                self.assertEqual(result["firstUnclosed"]["kind"], "symbols")
                self.assertEqual(result["reason"], "DIAGNOSTIC_EXPIRED")
                self.assertEqual(before, self.snapshot())
        self.no_symbol()

    def test_current_window_and_revocation_precede_diagnostic_age(self):
        self.call(interrupt_after_acceptance=True)
        with patch.object(daily, "now", return_value=self.answer["validUntil"]):
            for reason in ("WINDOW", "REVOKED_OR_CONFLICT"):
                if reason == "REVOKED_OR_CONFLICT":
                    (self.root / "revoked").touch()
                before = self.snapshot()
                for action in ("status", "resume-main"):
                    result = self.call(action)
                    self.assertEqual((result["reason"], result["nextAction"]), (reason, "inspect"))
                    self.assertIsNone(result["reviewCandidate"])
                    self.assertEqual(before, self.snapshot())
        self.no_symbol()

    def test_partial_rights_are_identical_in_status_and_execution(self):
        for actions, reason in ((["send"], "NOT_APPROVED"), (["send", "audit"], "NOT_APPROVED")):
            self.answer["items"][0]["actions"] = actions
            self.grant()
            first = self.call("status")
            self.assertEqual(bool(first["reviewCandidate"]), len(actions) == 2)
            result = self.call()
            before = self.snapshot()
            for response in (result, self.call("status")):
                self.assertEqual((response["reason"], response["nextAction"]), (reason, "request-approval"))
                self.assertIsNone(response["reviewCandidate"])
            self.assertEqual(self.case.requests.call_count, len(actions) - 1)
            if len(actions) == 2:
                self.assertTrue(result["items"][0]["accepted"])
                self.assertEqual(self.call("resume-main")["reason"], reason)
            self.assertEqual(self.snapshot(), before)
            self.no_symbol()

    def test_proof_without_append_rights_does_not_recommend_resume(self):
        self.answer["items"][0]["actions"].remove("append")
        self.grant()
        self.assertTrue(self.call()["blocked"])
        self.assertTrue((self.root / "main/proof.json").is_file())
        before = self.snapshot()
        for action in ("status", "resume-main", "append-main"):
            result = self.call(action)
            self.assertEqual((result["reason"], result["nextAction"]), ("NOT_APPROVED", "request-approval"))
            self.assertEqual(self.snapshot(), before)
        self.no_symbol()

    def test_incomplete_proof_cannot_be_recommended(self):
        with patch.object(publisher, "append_verified", side_effect=old.Crash), self.assertRaises(old.Crash):
            self.call()
        (self.root / "main/proof.json").unlink()
        before = self.snapshot()
        for action in ("status", "resume-main", "append-main"):
            result = self.call(action)
            self.assertEqual((result["reason"], result["nextAction"]), ("PROOF_ORPHAN", "inspect"))
            self.assertEqual(self.snapshot(), before)
        self.no_symbol()

    def test_disabled_no_writes(self):
        import os
        before = self.snapshot()
        with patch.dict(os.environ, DU_RELEASE_DISABLE_COMPONENT="1"):
            self.assertTrue(self.call()["blocked"])
            self.call("status")
        self.assertEqual(before, self.snapshot())
        self.assertFalse(self.records)


if __name__ == "__main__":
    unittest.main()
