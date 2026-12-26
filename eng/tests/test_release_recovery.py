"""隔离新批的单件恢复。原始失败通过日常执行器产生，外部处理结论仅为受控替身。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_daily as daily
    import release_publish as writer
    import release_recovery as recovery
    import test_release_publish as batch
    from release_contract import Blocked, InvalidInput, encode
    from release_mapping import _json, digest
    from test_release_progress import inputs
finally:
    sys.path.pop(0)


success = writer.responses


def refusal(kind):
    target = "package-push" if kind == "main" else "symbol-push"
    return [dict(phase=target, status=503), dict(phase=target, status=403)], 1


def reconciliation(docs, attempt):
    """测试的独立来源。生产工具不会根据日志生成未受理证明。"""
    pins = inputs(docs)[1]
    rows = [dict(ordinal=i, phase=request["phase"], status=request["status"], outcome="not-accepted")
            for i, request in enumerate(attempt["facts"]["cliReceipt"]["requests"], 1)]
    return daily.binding(docs["manifest"], pins) | dict(
        item=daily.scope(attempt), ledgerSha256=pins["ledger"], approvalSha256=pins["approval"],
        intentId=attempt["intentId"], runId=attempt["facts"]["dispatch"]["runId"],
        failure=next(e["evidence"] for e in attempt["events"] if e["stage"] == "cliReceipt"),
        requests=rows, registration="vacant", download="vacant", conflict=False, inFlight=False,
        observedAt=daily.now())


class Sample(unittest.TestCase):
    setUp = batch.Publishing.setUp
    version = batch.Publishing.version
    work = batch.Publishing.work
    run_batch = batch.Publishing.run_batch
    view = batch.Publishing.view

    def setup_attempt(self, reply=refusal, *, symbol=False):
        self.requests.side_effect = lambda kind: reply(kind) if not symbol or kind == "symbols" else success(kind)
        result = self.run_batch()
        self.requests.side_effect = None
        self.docs["ledger"] = _json(self.path.read_bytes(), "ledger")
        self.prior = result["attempts"][-1]
        self.item = daily.key(self.prior)
        if self.prior.get("outcome") == "failed":
            self.docs["reconciliation"] = reconciliation(self.docs, self.prior)

    def check(self, method=recovery.prepare):
        docs = writer.subset(self.docs, self.docs.keys() & (recovery.VIEW | recovery.OPTIONAL))
        roots = dict(ledger=self.state, evidence=self.roots["evidence"])
        with (patch("os.open", side_effect=AssertionError), patch("pathlib.Path.mkdir", side_effect=AssertionError),
              patch.object(writer, "exclusive", side_effect=AssertionError)):
            result = method(*inputs(docs), roots=roots, item=self.item)
        self.assertFalse(result["writeOperations"] or result["externalReads"] or result["externalWrites"])
        return result


class ReadOnly(Sample):
    def test_independent_request_proof(self):
        self.setup_attempt()
        report = self.check(recovery.inspect)
        self.assertEqual(report["nextAction"], "prepare")
        self.assertNotIn("recoveryPlan", report)
        plan = self.check()["recoveryPlan"]
        self.assertEqual(plan["intentId"], self.prior["intentId"])
        self.assertEqual(plan["maximumStarts"], 1)
        self.assertEqual(plan["ledgerSha256"], digest(self.path.read_bytes()))
        proof = self.docs["reconciliation"]
        for changes in (dict(inFlight=True), dict(conflict=True), dict(registration="listed"),
                        dict(download="404"), dict(observedAt="2026-01-08T00:00:00Z"),
                        dict(observedAt="2026-01-11T00:00:00Z"), dict(requests=proof["requests"][1:]),
                        dict(requests=proof["requests"][::-1]), dict(requests=[])):
            self.docs["reconciliation"] = proof | changes
            self.assertIsNone(self.check()["recoveryPlan"])
        for changes in (dict(ledgerSha256="f"*64), dict(failure={}), dict(intentId="f"*32),
                        dict(target="public"), dict(inFlight=0), dict(ignore=True)):
            self.docs["reconciliation"] = proof | changes
            with self.assertRaises((Blocked, InvalidInput)):
                self.check()
        self.docs.pop("reconciliation")
        self.assertIsNone(self.check()["recoveryPlan"])
        self.assertEqual(self.requests.call_count, 1)

    def test_no_ledger_no_intent(self):
        result = recovery.prepare(*inputs(writer.subset(self.docs, recovery.progress.VIEW)), roots={},
                                  item=daily.key(self.frozen["packages"][0]))
        self.assertIsNone(result["recoveryPlan"])
        self.assertEqual(result["disposition"], "UNPROVEN")

    def test_accepted_pending_only_verify(self):
        with patch.object(writer, "indexed", return_value=False):
            self.setup_attempt(success)
        report = self.check()
        self.assertEqual(report["nextAction"], "verify")
        self.assertIsNone(report["recoveryPlan"])
        self.assertEqual(report["disposition"], "PENDING_PUBLIC_INDEX")
        self.assertEqual(self.requests.call_count, 1)

    def test_conflict(self):
        self.setup_attempt(lambda _: ([dict(phase="package-push", status=409)], 1))
        self.assertEqual(self.check()["disposition"], "CONFLICT")
        self.assertIsNone(self.check()["recoveryPlan"])

    def test_timeout(self):
        self.setup_attempt(lambda _: ([dict(phase="package-push", status=None)], 1))
        self.assertEqual(self.check()["disposition"], "UNKNOWN")
        self.assertIsNone(self.check()["recoveryPlan"])

    def test_nonzero_after_acceptance_status(self):
        self.setup_attempt(lambda _: ([dict(phase="package-push", status=201)], 1))
        self.assertEqual(self.check()["disposition"], "CONFLICT")
        self.assertIsNone(self.check()["recoveryPlan"])

    def test_wrong_item_and_unstarted_symbol(self):
        self.setup_attempt()
        self.item["packageId"] = "Du.Other"
        with self.assertRaises(InvalidInput):
            self.check()
        self.item = daily.key(self.frozen["packages"][1])
        self.assertIsNone(self.check()["recoveryPlan"])


class Recovery(Sample):
    def authorize(self, *, symbol=False):
        self.setup_attempt(symbol=symbol)
        plan = self.check()["recoveryPlan"]
        self.docs["recoveryPlan"] = plan
        tools = {}
        for name in recovery.log.TOOLS:
            raw = (Path(writer.__file__).parents[1] / name).read_bytes()
            (self.roots["source"] / name).write_bytes(raw)
            tools[name] = digest(raw)
        self.daily_auth = self.docs["authorization"]
        self.docs["authorization"] = self.daily_auth | dict(
            action="recover", items=[daily.scope(self.prior)], recoveryPlanSha256=digest(encode(plan)),
            priorIntentId=self.prior["intentId"], failureSha256=plan["failure"]["sha256"], tools=tools)
        self.originals = self.snapshot()
        self.folder = recovery._folder(self.state)
        self.index = self.folder / (self.folder.name + "-ledger.json")

    def snapshot(self):
        return {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()}

    def recover(self):
        return recovery.publish(*inputs(self.docs), roots=self.roots, state=self.state, work=self.work(), item=self.item)

    def restart(self, method=recovery.inspect):
        docs = writer.subset(self.docs, recovery.VIEW) | dict(recoveryLedger=_json(self.index.read_bytes(), "index"))
        roots = dict(ledger=self.state, evidence=self.roots["evidence"])
        with (patch("os.open", side_effect=AssertionError), patch("pathlib.Path.mkdir", side_effect=AssertionError),
              patch.object(writer, "exclusive", side_effect=AssertionError)):
            return method(*inputs(docs), roots=roots, item=self.item)

    def test_one_main_no_suffix_no_daily_replay(self):
        self.authorize()
        report = self.recover()
        self.assertFalse(report["blocked"], report["blockers"])
        self.assertEqual(report["disposition"], "CLOSED")
        self.assertEqual(report["simulatedPrefix"], 0)
        self.assertIsNone(report["verifiedPrefix"])
        attempt = report["recoveryAttempt"]
        self.assertEqual(attempt["priorIntentId"], self.prior["intentId"])
        self.assertNotEqual(attempt["intentId"], self.prior["intentId"])
        self.assertEqual([e["stage"] for e in report["events"]], [s for s in daily.STAGES if s != "pending"])
        self.assertEqual(report["events"][1]["status"], "RECOVERY_AUTHORIZED")
        self.assertEqual(report["events"][5]["status"], "UPLOADING_ONCE")
        self.assertEqual(self.originals, self.snapshot())
        self.assertEqual(self.restart()["recoveryAttempt"], attempt)
        self.assertIsNone(self.restart(recovery.prepare)["recoveryPlan"])
        with self.assertRaises(Blocked):
            self.recover()
        daily_docs = writer.subset(self.docs, writer.REQUIRED) | dict(authorization=self.daily_auth)
        daily_result = writer.publish(*inputs(daily_docs), roots=self.roots, state=self.state, work=self.work())
        self.assertEqual(daily_result["events"], [])
        self.assertEqual(self.requests.call_count, 2)
        self.assertEqual(self.snapshot(), self.originals)

    def test_symbol_uses_original_main(self):
        self.authorize(symbol=True)
        report = self.recover()
        self.assertTrue(report["recoveryClosed"])
        recovered = self.restart()["recoveryAttempt"]
        self.assertEqual(recovered["facts"]["observation"]["mainSha256"], digest(self.archives[0]))
        self.assertEqual(recovered["kind"], "symbols")
        self.assertEqual(self.requests.call_count, 3)
        self.assertEqual(self.snapshot(), self.originals)

    def test_rejected_grant_and_competing_call(self):
        self.authorize()
        auth = self.docs["authorization"]
        with writer.exclusive(self.state), self.assertRaises(Blocked):
            self.recover()
        for changes in (dict(action="publish"), dict(validUntil=daily.now()), dict(target="public"),
                        dict(items=self.daily_auth["items"]), dict(recoveryPlanSha256="e"*64),
                        dict(priorIntentId="0"*32), dict(failureSha256="a"*64),
                        dict(tools=dict.fromkeys(recovery.log.TOOLS, "e"*64))):
            self.docs["authorization"] = auth | changes
            with self.assertRaises(Blocked):
                self.recover()
        self.docs["authorization"] = self.daily_auth
        with self.assertRaises(InvalidInput):
            self.recover()
        self.docs["authorization"] = auth
        self.docs["reconciliation"]["inFlight"] = True
        with self.assertRaises(Blocked):
            self.recover()
        self.docs["reconciliation"]["inFlight"] = False
        self.docs["recoveryPlan"]["maximumStarts"] = 2
        with self.assertRaises(Blocked):
            self.recover()
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.requests.call_count, 1)

    def test_expired_after_permit(self):
        self.authorize()

        def expire(args, **kwargs):
            daily.now.return_value = self.daily_auth["validUntil"]
            return self.version(args, **kwargs)

        self.sdk.side_effect = expire
        report = self.recover()
        self.assertTrue(report["blocked"])
        self.assertIn("revoked", report["recoveryAttempt"]["facts"])
        self.assertNotIn("start", self.restart()["recoveryAttempt"]["facts"])
        self.assertEqual(self.requests.call_count, 1)

    def test_failed_once(self):
        self.authorize()
        self.requests.side_effect = refusal
        self.assertEqual(self.recover()["disposition"], "RECOVERY_FAILED")
        self.assertEqual(self.restart()["disposition"], "RECOVERY_FAILED")
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 2)

    def test_pending_not_resent(self):
        self.authorize()
        with patch.object(writer, "indexed", return_value=False):
            self.assertEqual(self.recover()["disposition"], "PENDING_PUBLIC_INDEX")
        self.assertEqual(self.restart()["nextAction"], "verify")
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 2)

    def test_interrupted_transport(self):
        self.authorize()
        self.requests.side_effect = batch.Crash
        with self.assertRaises(batch.Crash):
            self.recover()
        report = self.restart()
        self.assertEqual(report["disposition"], "UNKNOWN")
        self.assertIn("revoked", report["recoveryAttempt"]["facts"])
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 2)

    def test_drift_rejected_on_restart(self):
        self.authorize()
        self.recover()
        original = self.index.read_bytes()
        for change in (dict(authorization=self.daily_auth), dict(intentId=self.prior["intentId"]),
                       dict(reconciliation=self.docs["reconciliation"] | dict(inFlight=True))):
            self.index.write_bytes(encode(_json(original, "index") | change))
            with self.assertRaises((InvalidInput, Blocked)):
                self.restart()
        self.index.write_bytes(original)
        path = self.folder / self.restart()["recoveryAttempt"]["events"][1]["evidence"]["path"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(Blocked):
            self.restart()
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 2)

    def test_proof_expires_at_start(self):
        self.authorize()
        original = recovery.Recovery.record

        def drift(job, stage, fact):
            if stage == "start":
                daily.now.return_value = "2026-01-10T01:00:01Z"
            return original(job, stage, fact)

        with patch.object(recovery.Recovery, "record", drift):
            self.assertTrue(self.recover()["blocked"])
        self.assertNotIn("start", self.restart()["recoveryAttempt"]["facts"])
        self.assertEqual(self.requests.call_count, 1)

    def test_orphan_between_receipt_and_index(self):
        self.authorize()
        original = writer.durable

        def interrupt(path, raw):
            original(path, raw)
            if path.name == "intent.json":
                raise batch.Crash

        with patch.object(writer, "durable", interrupt), self.assertRaises(batch.Crash):
            self.recover()
        before = self.index.read_bytes()
        with self.assertRaises(Blocked):
            self.restart()
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(before, self.index.read_bytes())
        self.assertEqual(self.snapshot(), self.originals)
        self.assertEqual(self.requests.call_count, 1)

    def test_previous_index_cannot_be_replaced(self):
        self.authorize()
        self.folder.mkdir()
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 1)
        self.assertFalse(any(self.folder.iterdir()))

    def test_old_evidence_drift_before_start(self):
        self.authorize()

        def tamper(args, **kwargs):
            path = self.state / self.docs["recoveryPlan"]["failure"]["path"]
            path.write_bytes(path.read_bytes() + b" ")
            return self.version(args, **kwargs)

        self.sdk.side_effect = tamper
        with self.assertRaises(Blocked):
            self.recover()
        self.assertEqual(self.requests.call_count, 1)
        self.assertTrue(self.index.exists())
        with self.assertRaises(Blocked):
            self.restart()


class Continuation(Sample):
    authorize = Recovery.authorize
    recover = Recovery.recover
    restart = Recovery.restart
    snapshot = Recovery.snapshot

    def pending(self, symbol=False):
        self.authorize(symbol=symbol)
        with patch.object(writer, "indexed", return_value=False):
            result = self.recover()
        self.assertEqual(result["disposition"], "PENDING_PUBLIC_INDEX")
        self.initial = self.index.read_bytes()
        self.calls = self.requests.call_count
        self.prior_events = result["events"]
        self.accepted = writer.accepted_event(result["recoveryAttempt"])
        self.verify_auth = self.docs["authorization"] | dict(
            action="verify-recovery", recoveryIntentId=self.accepted["intentId"],
            acceptanceSha256=self.accepted["evidence"]["sha256"])

    def continuation_inputs(self, authorization):
        return writer.subset(self.docs, writer.REQUIRED | {"ledger"}) | dict(
            recoveryLedger=_json(self.index.read_bytes(), "recoveryLedger"), authorization=authorization)

    def verify(self, *, scope="isolated"):
        self.check_dir = self.work()
        before = {p: p.read_bytes() for p in self.folder.rglob("*") if p.is_file()}
        report = recovery.verify(*inputs(self.continuation_inputs(self.verify_auth)),
                                 roots=self.roots | dict(ledger=self.state), work=self.check_dir,
                                 item=self.item, scope=scope)
        self.assertEqual(before, {p: p.read_bytes() for p in self.folder.rglob("*") if p.is_file()})
        self.assertEqual(self.snapshot(), self.originals)
        self.assertEqual(self.requests.call_count, self.calls)
        self.proof = report["continuation"]
        self.assertEqual(encode(self.proof), (self.check_dir / "continuation.json").read_bytes())
        self.resume_auth = self.verify_auth | dict(action="resume-recovery",
                                                   continuationSha256=report["continuationSha256"])
        return report

    def resume(self):
        docs = self.continuation_inputs(self.resume_auth) | dict(continuation=self.proof)
        with (patch.object(writer, "simulate_cli", side_effect=AssertionError),
              patch.object(recovery, "uuid4", side_effect=AssertionError),
              patch.object(recovery.Recovery, "execute", side_effect=AssertionError)):
            return recovery.publish(*inputs(docs), roots=self.roots | dict(continuation=self.check_dir),
                                    state=self.state, work=self.work(), item=self.item)

    def test_recovery_verify_and_resume(self):
        self.pending(symbol=True)
        self.assertEqual(self.verify()["nextAction"], "publish")
        result = self.resume()
        self.assertEqual([e["stage"] for e in result["events"]], list(daily.VERIFY))
        self.assertTrue(result["recoveryClosed"])
        self.assertTrue(result["dailyBlocked"])
        self.assertEqual(result["simulatedPrefix"], 1)
        self.assertEqual(self.restart()["nextAction"], "review-remaining")
        self.assertEqual(self.resume()["events"], [])
        self.assertEqual(self.snapshot(), self.originals)
        self.assertEqual(self.requests.call_count, self.calls)

    def test_interrupted_at_each_missing_stage(self):
        self.pending()
        self.verify()
        original = recovery.Recovery.record
        for stage in daily.VERIFY:
            for after in (False, True):
                def crash(job, current, fact):
                    self.assertEqual(stage, current)
                    if after:
                        original(job, current, fact)
                    raise batch.Crash
                with patch.object(recovery.Recovery, "record", crash), self.assertRaises(batch.Crash):
                    self.resume()
                report = self.restart()
                self.assertEqual(report["recoveryAttempt"]["events"][:len(self.prior_events)], self.prior_events)
                self.assertEqual(self.requests.call_count, self.calls)
        self.assertTrue(self.restart()["recoveryClosed"])
        self.assertEqual(self.resume()["events"], [])
        self.assertEqual(self.snapshot(), self.originals)

    def test_no_expired_or_foreign_proof(self):
        self.pending()
        with patch.object(writer, "indexed", return_value=False), self.assertRaises(Blocked):
            self.verify()
        with self.assertRaises(Blocked):
            self.verify(scope="public")
        auth = self.verify_auth
        for change in (dict(validUntil=daily.now()), dict(action="recover"), dict(recoveryIntentId="e"*32),
                       dict(acceptanceSha256="b"*64), dict(items=self.daily_auth["items"])):
            self.verify_auth = auth | change
            with self.assertRaises(Blocked):
                self.verify()
        self.verify_auth = auth
        self.verify()
        with writer.exclusive(self.state), self.assertRaises(Blocked):
            self.resume()
        resume = self.resume_auth
        for change in (dict(action="verify-recovery"), dict(validUntil=daily.now()), dict(target="public"),
                       dict(continuationSha256="e"*64), dict(recoveryIntentId=self.prior["intentId"])):
            self.resume_auth = resume | change
            with self.assertRaises(Blocked):
                self.resume()
        self.resume_auth = resume
        with patch.object(daily, "now", return_value="2026-01-10T01:00:01Z"), self.assertRaises(Blocked):
            self.resume()
        (self.check_dir / "continuation.json").write_bytes(b"{}")
        with self.assertRaises(Blocked):
            self.resume()
        self.assertEqual(self.index.read_bytes(), self.initial)
        self.assertEqual(self.snapshot(), self.originals)
        self.assertEqual(self.calls, self.requests.call_count)

    def test_changed_acceptance_blocks_append(self):
        self.pending()
        self.verify()
        path = self.folder / self.accepted["evidence"]["path"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(Blocked):
            self.resume()
        self.assertEqual(self.index.read_bytes(), self.initial)
        self.assertEqual(self.calls, self.requests.call_count)

    def test_new_verify_grant_after_original_permit_expires(self):
        self.pending()
        daily.now.return_value = "2027-01-01T00:00:00Z"
        self.verify_auth.update(validFrom=daily.now(), validUntil="2027-01-02T00:00:00Z")
        self.verify()
        report = self.resume()
        self.assertTrue(report["recoveryClosed"])
        self.assertEqual(self.snapshot(), self.originals)
        self.assertEqual(self.calls, self.requests.call_count)

    def test_unknown_receipt_cannot_be_resumed(self):
        self.authorize()
        self.requests.side_effect = lambda _: ([dict(phase="package-push", status=None)], 1)
        report = self.recover()
        self.assertEqual(report["disposition"], "UNKNOWN")
        original = self.index.read_bytes()
        self.verify_auth = self.docs["authorization"] | dict(
            action="verify-recovery", recoveryIntentId=report["recoveryAttempt"]["intentId"],
            acceptanceSha256="e"*64)
        with self.assertRaises(Blocked):
            self.verify()
        self.assertEqual(self.index.read_bytes(), original)
        self.assertEqual(self.requests.call_count, 2)

    def test_expired_mid_append_preserves_verified_steps(self):
        self.pending()
        self.verify()
        original = recovery.Recovery.record

        def expire(job, stage, fact):
            if stage == "consumer":
                daily.now.return_value = "2026-01-10T01:00:01Z"
            return original(job, stage, fact)

        with patch.object(recovery.Recovery, "record", expire), self.assertRaises(Blocked):
            self.resume()
        partial = self.restart()
        self.assertEqual(partial["disposition"], "ACCEPTED")
        previous = partial["recoveryAttempt"]["events"]
        self.assertEqual(previous[-1]["stage"], "signature")
        self.verify()
        result = self.resume()
        self.assertEqual([entry["stage"] for entry in result["events"]], ["consumer", "closure"])
        self.assertEqual(self.restart()["recoveryAttempt"]["events"][:len(previous)], previous)
        self.assertEqual(self.calls, self.requests.call_count)
