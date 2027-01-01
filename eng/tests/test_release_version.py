"""隔离版按件执行与中断测试。只替代来源、候选实测和时钟，保留传输、权限与账本。"""

from copy import deepcopy
import os
from pathlib import Path
import subprocess
from shutil import copytree
import sys
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_daily as daily
    import release_publish as publisher
    import release_version as version
    import release_scenarios as scenarios
    from release_contract import Blocked, InvalidInput, encode
    import test_release_progress as fixtures
    import test_release_publish as samples
    import test_release_topology as graphs
finally:
    sys.path.pop(0)


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.process = subprocess.Popen
        case = self.case = samples.Publishing()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.docs, self.roots = case.docs, case.roots
        self.roots["authority"] = case.root / "authority"
        self.roots["authority"].mkdir()
        self.freeze()
        self.clock = self.enterContext(patch.object(daily, "now", return_value="2026-01-01T00:01:00Z"))
        self.ticks = self.enterContext(patch.object(version, "monotonic_ns", return_value=10**9))
        self.enterContext(patch.object(publisher, "monotonic_ns", self.ticks))
        self.enterContext(patch.object(version.topology, "check_frozen_scope", autospec=True))
        self.consume = self.enterContext(patch.object(publisher, "_local_proof", autospec=True))
        self.sleep = self.enterContext(patch.object(version, "sleep", side_effect=self.advance))

    def advance(self, seconds):
        self.clock.return_value = version._after(self.clock.return_value, seconds)
        self.ticks.return_value += int(seconds * 10**9)

    def freeze(self):
        case = self.case
        self.docs["topology"] = dict(schemaVersion=2)
        self.docs["plan"].update(schemaVersion=2, topology=self.docs["topology"])
        self.docs["toolchain"]["tools"] = dict.fromkeys(version.TOOLS, "a" * 64)
        self.docs["evidence"]["consumption"] = {}
        raw, pins = fixtures.inputs(self.docs)
        self.state = case.root / ("local-" + pins["plan"])
        self.state.mkdir(exist_ok=True)
        manifest = case.frozen
        manifest["batchId"] = self.state.name
        self.docs["evidence"]["manifestSha256"] = fixtures.inputs(self.docs)[1]["manifest"]
        root = self.roots["evidence"]
        (root / (self.state.name + "-manifest.json")).write_bytes(encode(manifest))
        (root / "evidence/preflight.json").write_bytes(encode(self.docs["evidence"]))
        approval, auth = fixtures.registration(manifest, fixtures.inputs(self.docs)[1], self.docs["approval"]["tools"],
                                               "2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z",
                                               count=len(manifest["packages"]))
        grants = [auth | dict(action="verify", items=[item]) for item in auth["items"]]
        self.docs.update(approval=approval, authorization=auth,
                         verification=dict(schemaVersion=1, items=grants, maxRounds=3, waitSeconds=120))
        self.save()

    def save(self):
        for name in version.AUTHORITY:
            (self.roots["authority"] / (name + ".json")).write_bytes(encode(self.docs[name]))

    def execute(self, **kwargs):
        return version.publish(*fixtures.inputs(self.docs), roots=self.roots, state=self.state,
                               work=self.case.work(), **kwargs)

    def view(self):
        return version.status(*fixtures.inputs(self.docs), roots=self.roots, state=self.state)

    def test_rebuild_without_summary_or_second_dispatch(self):
        with patch.object(publisher, "observe", side_effect=samples.Crash), \
                self.assertRaises(samples.Crash):
            self.execute()
        self.assertEqual(self.view()["firstBlock"]["reason"], "ACCEPTED")
        result = self.execute()
        self.assertFalse(result["blocked"], result["blockers"])
        self.assertEqual(self.case.requests.call_count, 2)
        self.assertIsNone(result["verifiedPrefix"])
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual(self.view(), result | dict(writeOperations=False))
        self.assertEqual(self.execute(), result)
        self.assertEqual(self.case.requests.call_count, 2)

    def test_successful_receipt_reconciles_missing_acceptance(self):
        record = publisher.Ledger.record

        def crash(ledger, item, intent, stage, fact):
            if stage == "acceptance":
                raise samples.Crash
            return record(ledger, item, intent, stage, fact)

        with patch.object(publisher.Ledger, "record", crash), self.assertRaises(samples.Crash):
            self.execute()
        self.assertEqual(self.view()["items"][0]["latest"], "revoked")
        self.assertFalse(self.execute()["blocked"])
        self.assertEqual(self.case.requests.call_count, 2)

    def test_unknown_never_retries(self):
        self.case.requests.side_effect = samples.Crash
        with self.assertRaises(samples.Crash):
            self.execute()
        self.assertEqual(self.execute()["nextAction"], "inspect")
        self.assertEqual(self.case.requests.call_count, 1)

    def test_missing_verify_grant_or_extra_history_stops_before_dispatch(self):
        self.docs["verification"]["items"].reverse()
        self.save()
        self.assertTrue(self.execute()["blocked"])
        self.docs["legacy"] = dict(schemaVersion=1)
        with self.assertRaises(InvalidInput):
            self.execute()
        self.case.requests.assert_not_called()

    def test_pending_then_revocation_and_authority_drift(self):
        with patch.object(publisher, "indexed", return_value=False):
            self.assertEqual(self.execute()["firstBlock"]["reason"], "PENDING_PUBLIC_INDEX")
        self.assertEqual(self.sleep.call_count, 2)
        (self.roots["authority"] / "revoked").touch()
        self.assertTrue(self.execute()["revoked"])
        self.assertEqual(self.view()["nextAction"], "inspect")
        (self.roots["authority"] / "authorization.json").write_bytes(b"{}")
        with self.assertRaises(Blocked):
            self.execute()
        self.assertEqual(self.case.requests.call_count, 1)

    def test_wait_unlocks_and_restart_preserves_budget(self):
        def independent_reader(delay):
            self.assertEqual(self.view()["simulatedPrefix"], 0)
            self.advance(delay)
        self.sleep.side_effect = independent_reader
        with patch.object(publisher, "indexed", return_value=False) as index:
            self.assertTrue(self.execute()["blocked"])
            self.assertIn("version.wait.rounds", str(self.execute()["blockers"]))
            self.assertEqual(index.call_count, 3)
        self.assertEqual(self.case.requests.call_count, 1)

    def test_clock_rollback_and_empty_replacement_cannot_mutate(self):
        with patch.object(publisher, "observe", side_effect=samples.Crash), self.assertRaises(samples.Crash):
            self.execute()
        before = self.view()["ledgerSha256"]
        with patch.object(daily, "now", return_value="2026-01-01T00:00:59Z"):
            self.assertTrue(self.execute()["blocked"])
        self.assertEqual(before, self.view()["ledgerSha256"])
        self.state.rename(self.case.root / "retained")
        self.state.mkdir(exist_ok=True)
        with self.assertRaises(Blocked):
            self.execute()
        self.assertEqual(self.case.requests.call_count, 1)

    def test_same_authority_cannot_restart_in_another_directory(self):
        self.assertEqual(self.execute()["simulatedPrefix"], 2)
        self.state = self.case.root / "other" / self.state.name
        self.state.mkdir(parents=True)
        with self.assertRaisesRegex(Blocked, "state.location"):
            self.execute()
        self.assertEqual(self.case.requests.call_count, 2)

    def test_rolling_back_nonempty_prefix_does_not_resend_symbols(self):
        full = self.docs["authorization"]
        self.docs["authorization"] = full | dict(items=full["items"][:1])
        self.save()
        self.assertEqual(self.execute()["simulatedPrefix"], 1)
        old = copytree(self.state, self.case.root / "before-symbols")
        self.docs["authorization"] = full
        self.save()
        self.assertEqual(self.execute()["simulatedPrefix"], 2)
        self.state.rename(self.case.root / "complete")
        old.rename(self.state)
        for action in (self.execute, self.view):
            with self.assertRaisesRegex(Blocked, "intent.prefix"):
                action()
        self.assertEqual(self.case.requests.call_count, 2)

    def test_consumer_drift_then_resume_preserves_observation(self):
        self.consume.side_effect = [None, None, Blocked("consumer")]
        result = self.execute()
        self.assertEqual(result["items"][0]["latest"], "signature")
        self.assertEqual(self.case.requests.call_count, 1)
        self.consume.side_effect = None
        final = self.execute()
        self.assertFalse(final["blocked"])
        self.assertEqual(final["items"][0]["receipts"]["observation"], result["items"][0]["receipts"]["observation"])
        self.assertEqual(self.case.requests.call_count, 2)

    def test_symbol_delay_and_receipt_damage(self):
        with patch.object(publisher, "symbol_visible", return_value=False):
            result = self.execute()
        self.assertEqual(result["simulatedPrefix"], 1)
        path = self.state / result["items"][0]["receipts"]["consumer"]["path"]
        path.write_bytes(b"{}")
        for action in (self.view, self.execute):
            with self.assertRaises((Blocked, InvalidInput, KeyError)):
                action()
        self.assertEqual(self.case.requests.call_count, 2)

    def test_rollback_includes_deleted_dependency_not_first_release(self):
        rows = [dict(packageId="core", dependencies=[]), dict(packageId="log", dependencies=[dict(id="core", range="[1]")])]
        old = version.local.rollback_rows(dict(topology={}, baseline=dict(packages=rows)), {"log", "new"})
        self.assertEqual(set(old), {"core", "log"})

    def test_version_probe_is_separate_from_pinned_signalr_source(self):
        root = Path(version.__file__).resolve().parents[1]
        legacy = version.verifier.probe_source(root, {})
        current = version.verifier.probe_source(root, {"topology": {}})
        self.assertEqual(version.digest(legacy), "4cb3f68f03158a70e8e7ef54b37b1d75eb7d57abbf470d82f9bab2a2f4f1ce45")
        self.assertIn(b"DB_CONTEXT_MATCHER", current)
        self.assertNotIn(b"DB_CONTEXT_MATCHER", legacy)
        self.assertIn(version.verifier.VERSION_PROBE, version.TOOLS)
        self.assertNotIn(version.verifier.VERSION_PROBE, version.local.LOCAL_TOOLS)

    def test_no_change_never_reserves_a_directory(self):
        with patch.object(version, "_preflight", return_value=({}, {})):
            work = self.case.work()
            report = version.build({}, {}, roots={}, work=work)
        self.assertFalse(report["writeOperations"])
        self.assertFalse(work.exists())

    def snapshot(self):
        return {str(p.relative_to(self.case.root)): version.digest(p.read_bytes()) if p.is_file() else None
                for p in self.case.root.rglob("*")}

    def readonly_restart(self):
        # 仅把合成夹具传给新的隔离读者。保留与本进程相同的来源和冷验替身。
        report = self.view()
        before = self.snapshot()
        script = """
from test_release_version import Path, version, publisher, fixtures, daily, patch, encode
import json
import sys
docs, roots, state, now = json.load(sys.stdin)
with (patch.object(version.topology, 'check_frozen_scope'), patch.object(publisher, '_local_proof'),
      patch.object(daily, 'now', return_value=now), patch.object(publisher, 'durable', side_effect=AssertionError),
      patch.object(publisher, '_visible', side_effect=AssertionError), patch('socket.socket', side_effect=AssertionError),
      patch('subprocess.Popen', side_effect=AssertionError)):
    result = version.status(*fixtures.inputs(docs), roots={k: Path(v) for k,v in roots.items()}, state=Path(state))
    sys.stdout.buffer.write(encode(result))
"""
        payload = encode([self.docs, {k: str(v) for k, v in self.roots.items()}, str(self.state), daily.now()])
        with self.process([sys.executable, "-ESB", "-c", script], cwd=Path(__file__).parent,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env=dict(DU_RELEASE_DISABLE_WRITES="all", TMPDIR=str(self.case.root))) as child:
            output, err = child.communicate(payload, timeout=30)
        self.assertEqual(child.returncode, 0, err)
        self.assertEqual(output, encode(report))
        self.assertEqual(before, self.snapshot())

    def test_main_only_then_explicit_suffix(self):
        auth, policy = self.docs["authorization"], self.docs["verification"]
        items, grants = auth["items"], policy["items"]
        auth["items"], policy["items"] = items[:1], grants[:1]
        self.save()
        main = self.execute()
        self.assertEqual((main["simulatedPrefix"], main["nextAction"]), (1, "inspect"))
        self.assertIn("authorization.scope", self.view()["blockers"])
        self.assertEqual(self.execute()["ledgerSha256"], main["ledgerSha256"])
        self.case.requests.assert_called_once_with("main")
        auth["items"], policy["items"] = items[1:], grants[1:]
        self.save()
        self.assertEqual(self.execute()["simulatedPrefix"], 2)
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])

    def test_wait_separates_index_service_and_disposition(self):
        seen = []

        def inspect(delay):
            self.assertFalse(publisher._locks.get())
            report = self.view()
            wait = report["wait"]
            seen.append(wait["object"])
            self.assertEqual(wait["nextCheckAt"], version._after(daily.now(), delay))
            self.assertEqual(report["acceptance"]["numerator"], self.case.requests.call_count)
            self.assertEqual(report["simulatedPrefix"] + 1, self.case.requests.call_count)
            self.advance(delay)

        self.sleep.side_effect = inspect
        with patch.object(publisher, "indexed", side_effect=[404, 404, 200, 200, 200, 200]), \
                patch.object(publisher, "symbol_visible", side_effect=[404, 200, 200]), \
                patch.object(version, "_disposition", side_effect=[daily.now(), version._after(daily.now(), 6),
                                                                   version._after(daily.now(), 6)]):
            result = self.execute()
        self.assertEqual(seen, ["index", "index", "servicePdb", "credential"])
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual([row["wait"]["rounds"] for row in result["items"]], [3, 3])
        self.assertEqual([row["wait"]["elapsedSeconds"] for row in result["items"]], [3, 3])
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])
        self.assertEqual(self.case.sdk.call_count, 2)
        for attempt in result["attempts"]:
            self.assertEqual([r["status"] for r in attempt["facts"]["cliReceipt"]["requests"]], [200, 201])
        self.assertEqual(self.view(), result | dict(writeOperations=False))
        self.readonly_restart()

    def test_short_window_preserves_acceptance_and_stops_suffix(self):
        self.docs["authorization"]["validUntil"] = version._after(daily.now(), 1)
        self.save()
        with patch.object(publisher, "indexed", return_value=404) as probe:
            result = self.execute()
            self.assertEqual(result["wait"]["reason"], "version.wait.deadline")
            self.assertIsNone(result["wait"]["nextCheckAt"])
            self.advance(1)
            self.assertTrue(self.execute()["blocked"])
            probe.assert_called_once()
        self.assertEqual(result["acceptance"]["numerator"], 1)
        self.sleep.assert_not_called()
        self.case.requests.assert_called_once_with("main")

    def test_replacing_grant_never_refreshes_exhausted_rounds(self):
        with patch.object(publisher, "indexed", return_value=False) as probe:
            self.assertEqual(self.execute()["wait"]["rounds"], 3)
            self.docs["verification"]["waitSeconds"] += 1
            self.save()
            self.assertIn("version.authority.changed", str(self.execute()["blockers"]))
            self.assertEqual(self.view()["wait"]["rounds"], 3)
            self.assertEqual(probe.call_count, 3)
        self.case.requests.assert_called_once_with("main")

    def test_other_writer_completes_during_sleep(self):
        completed = []

        def finish(delay):
            self.advance(delay)
            completed.append(self.execute())

        self.sleep.side_effect = finish
        with patch.object(publisher, "indexed", side_effect=[False, True, True]) as probe:
            self.assertEqual(self.execute(), completed[0])
        self.assertEqual(probe.call_count, 3)
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])

    def test_recheck_stops_in_sleep_and_disable_keeps_reader(self):
        def recheck():
            if self.sleep.called:
                raise RuntimeError("登记撤回")

        with patch.object(publisher, "indexed", return_value=False) as probe:
            with self.assertRaisesRegex(RuntimeError, "登记撤回"):
                self.execute(recheck=recheck)
            probe.assert_called_once()
        before = self.snapshot()
        with patch.dict(os.environ, DU_RELEASE_DISABLE_WRITES="daily"):
            with self.assertRaisesRegex(Blocked, "disabled"):
                self.execute()
            self.assertEqual(self.view()["wait"]["rounds"], 1)
        self.assertEqual(before, self.snapshot())
        self.case.requests.assert_called_once_with("main")

    def test_crash_after_receipt_before_reference(self):
        save = publisher.durable
        for stage in ("revoked", "acceptance", *daily.VERIFY):
            def crash(path, raw):
                save(path, raw)
                if path.name == stage + ".json":
                    raise samples.Crash

            with self.subTest(stage=stage):
                with patch.object(publisher, "durable", crash), self.assertRaises(samples.Crash):
                    self.execute()
                report = self.view()
                self.assertEqual(report["pendingReference"]["stage"], stage)
                self.assertNotIn(stage, report["items"][0]["receipts"])
                self.assertEqual(report["simulatedPrefix"], 0)
                self.case.requests.assert_called_once_with("main")
                if stage == "acceptance":
                    self.readonly_restart()
                    (self.roots["authority"] / "revoked").touch()
                    self.assertTrue(self.execute()["blocked"])
                    self.assertEqual(self.view(), report | dict(revoked=True, blockers=["UNKNOWN", "REVOKED"]))
                    (self.roots["authority"] / "revoked").unlink()
        result = self.execute()
        self.assertEqual(result["simulatedPrefix"], 2)
        self.assertEqual([e["stage"] for e in result["attempts"][0]["events"]],
                         [s for s in daily.STAGES if s != "pending"])
        self.assertEqual(self.execute(), result)
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])

    def test_conflicting_unregistered_receipt_never_overwritten(self):
        commit = publisher.os.replace

        def crash(source, target):
            if version._json(source.read_bytes(), "pending")["events"][-1]["stage"] == "consumer":
                raise samples.Crash
            return commit(source, target)

        with patch.object(publisher.os, "replace", crash), self.assertRaises(samples.Crash):
            self.execute()
        path = self.state / self.view()["pendingReference"]["evidence"]["path"]
        path.write_bytes(path.read_bytes() + b" ")
        before = self.snapshot()
        for action in (self.view, self.execute):
            with self.assertRaises(Blocked):
                action()
        self.assertEqual(before, self.snapshot())
        self.case.requests.assert_called_once_with("main")

    def check_unknown(self, lost):
        record = publisher.Ledger.record

        def drop_response(ledger, item, intent, stage, fact):
            result = record(ledger, item, intent, stage, fact)
            if stage == lost:
                raise samples.Crash
            return result

        with patch.object(publisher.Ledger, "record", drop_response), self.assertRaises(samples.Crash):
            self.execute()
        report = self.view()
        self.assertEqual(report["firstBlock"]["reason"], "UNKNOWN")
        self.assertIn(lost, report["items"][0]["receipts"])
        self.assertEqual(self.execute()["ledgerSha256"], report["ledgerSha256"])
        self.case.requests.assert_not_called()
        self.case.sdk.assert_not_called()

    def test_unknown_dispatch_never_reissued(self):
        self.check_unknown("dispatch")

    def test_unknown_permit_never_reissued(self):
        self.check_unknown("permit")

    def test_linked_and_reused_scopes_use_actual_queue(self):
        import simulate_release_trial as trial
        for scenario in ("leaf", "linked"):
            with self.subTest(scenario=scenario):
                docs, plan = trial.plan_for(scenario)
                trial.freeze(self.case, docs, plan)
                self.freeze()
                self.case.requests.reset_mock()
                result = self.execute()
                self.assertEqual(result["simulatedPrefix"], len(plan["upload"]))
                self.assertEqual(result["reuse"], plan["reuse"])
                self.assertEqual(self.case.requests.call_args_list, [call(r["kind"]) for r in plan["upload"]])
                self.assertEqual([daily.key(a) for a in result["attempts"]], [daily.key(i) for i in plan["upload"]])
                self.assertEqual(self.view(), result | dict(writeOperations=False))

    def test_unknown_visibility_does_not_poll_again(self):
        with patch.object(publisher, "indexed", return_value=409) as probe:
            self.assertIn("verify.index.409", self.execute()["blockers"])
            self.assertEqual(self.view()["wait"]["reason"], "UNKNOWN")
            self.assertTrue(self.execute()["blocked"])
            probe.assert_called_once()
        self.case.requests.assert_called_once_with("main")

    def test_disposition_only_does_not_misreport_index(self):
        with patch.object(version, "_disposition", return_value=version._after(daily.now(), 10)):
            result = self.execute()
        self.assertEqual(result["items"][0]["latest"], "acceptance")
        self.assertEqual(result["wait"]["object"], "credential")
        self.assertEqual(result["wait"]["dispositionChecks"], 3)
        self.assertEqual(result["wait"]["queries"], 3)
        self.assertEqual(result["simulatedPrefix"], 0)
        self.case.requests.assert_called_once_with("main")

    def test_restart_keeps_original_deadline_and_next_check(self):
        self.sleep.side_effect = samples.Crash
        with patch.object(publisher, "indexed", return_value=False) as probe:
            with self.assertRaises(samples.Crash):
                self.execute()
            wait = self.view()["wait"]
            self.assertEqual(wait["nextCheckAt"], version._after(daily.now(), 1))
            self.sleep.side_effect = lambda seconds: self.advance(120)
            stopped = self.execute()
            self.assertEqual(self.sleep.call_args_list, [call(1), call(1)])
            self.assertEqual(stopped["wait"]["deadline"], daily.now())
            self.assertIn("version.wait.deadline", self.view()["blockers"])
            probe.assert_called_once()
        self.case.requests.assert_called_once_with("main")

    def test_revocation_during_unlocked_sleep(self):
        self.sleep.side_effect = lambda delay: (self.roots["authority"] / "revoked").touch()
        with patch.object(publisher, "indexed", return_value=False) as probe:
            result = self.execute()
            self.assertIn("version.revoked", str(result["blockers"]))
            self.assertTrue(result["revoked"])
            probe.assert_called_once()
        self.case.requests.assert_called_once_with("main")

    def test_late_closure_stops_before_receipt(self):
        record = publisher.Ledger.record

        def expire(ledger, item, intent, stage, fact):
            if stage == "closure":
                self.advance(120)
            return record(ledger, item, intent, stage, fact)

        with patch.object(publisher.Ledger, "record", expire):
            result = self.execute()
        self.assertIn("version.wait.deadline", str(result["blockers"]))
        self.assertEqual(self.view()["items"][0]["latest"], "consumer")
        self.assertIsNone(result["pendingReference"])
        self.case.requests.assert_called_once_with("main")

    def test_predecessor_evidence_rechecked_before_symbols(self):
        dispatch = publisher.dispatch

        def change(ledger, roots, work, item, raw, **kwargs):
            if item["kind"] == "symbols":
                control = self.state.with_name(self.state.name + "-control")
                next(control.glob("*-result.json")).write_bytes(b"{}")
            return dispatch(ledger, roots, work, item, raw, **kwargs)

        with patch.object(publisher, "dispatch", change), self.assertRaises((Blocked, InvalidInput)):
            self.execute()
        self.case.requests.assert_called_once_with("main")
        self.assertFalse(any(self.state.glob("*-symbols-*")))

    def test_monotonic_expiry_survives_restart(self):
        self.sleep.side_effect = samples.Crash
        with patch.object(publisher, "indexed", return_value=False) as probe:
            with self.assertRaises(samples.Crash):
                self.execute()
            self.ticks.return_value += 120 * 10**9
            self.assertIn("wait.deadline", str(self.execute()["blockers"]))
            probe.assert_called_once()
        self.case.requests.assert_called_once_with("main")

    def test_staged_without_receipt_never_commits(self):
        save = publisher.durable

        def before(path, raw):
            if path.name == "acceptance.json":
                raise samples.Crash
            return save(path, raw)

        with patch.object(publisher, "durable", before), self.assertRaises(samples.Crash):
            self.execute()
        self.assertEqual(len(list(self.state.glob("*.pending"))), 1)
        before_restart = self.snapshot()
        for action in (self.view, self.execute):
            with self.assertRaises(Blocked):
                action()
        self.assertEqual(before_restart, self.snapshot())
        self.case.requests.assert_called_once_with("main")

    def test_crash_after_switch_reuses_original_reference(self):
        replace = publisher.os.replace

        def after(source, target):
            replace(source, target)
            if version._json(target.read_bytes(), "ledger")["events"][-1]["stage"] == "observation":
                raise samples.Crash

        with patch.object(publisher.os, "replace", after), self.assertRaises(samples.Crash):
            self.execute()
        original = self.view()
        self.assertIsNone(original["pendingReference"])
        saved = original["items"][0]["receipts"]["observation"]
        final = self.execute()
        self.assertEqual(final["items"][0]["receipts"]["observation"], saved)
        self.assertEqual(final["simulatedPrefix"], 2)
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])

    def test_readonly_expired_before_first_item(self):
        initial = self.view()
        self.assertEqual(initial["nextAction"], "publish")
        self.advance(3540)
        before = self.snapshot()
        with patch.object(publisher, "check_current", side_effect=AssertionError):
            expired = self.view()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(expired["nextAction"], "inspect")
        self.assertFalse(expired["actionsAllowed"])
        self.assertEqual(expired["firstBlock"], initial["firstBlock"])
        self.assertEqual(expired["items"], initial["items"])
        self.assertIn("authorization.window", expired["blockers"])
        self.assertIn("verification.window", expired["blockers"])
        self.assertTrue(self.execute()["blocked"])
        self.assertEqual(self.view(), expired)
        self.case.requests.assert_not_called()

    def test_readonly_scope_window_and_invalid_grants(self):
        send = self.docs["authorization"]
        verify = self.docs["verification"]["items"][0]
        cases = ((send, "validFrom", version._after(daily.now(), 1), "authorization.window"),
                 (verify, "validUntil", daily.now(), "verification.window"),
                 (send, "action", "verify", "authorization.invalid"),
                 (verify, "action", "publish", "verification.invalid"),
                 (verify, "validUntil", "invalid", "verification.invalid"),
                 (send, "items", [], "authorization.invalid"))
        for grant, key, value, reason in cases:
            with self.subTest(reason=reason, key=key), patch.dict(grant, {key: value}):
                self.save()
                report = self.view()
                self.assertEqual(report["nextAction"], "inspect")
                self.assertIn(reason, report["blockers"])
                self.assertEqual(report["firstBlock"]["reason"], "NOT_STARTED")
        self.case.requests.assert_not_called()

    def test_readonly_preflight_age_boundary(self):
        self.docs["policy"]["maxEvidenceAgeSeconds"] = 60
        self.freeze()
        self.assertEqual(self.view()["nextAction"], "publish")
        self.advance(1)
        report = self.view()
        self.assertEqual(report["nextAction"], "inspect")
        self.assertIn("version.preflight.age", report["blockers"])
        self.case.requests.assert_not_called()

    def test_readonly_symbols_blocked_after_main_then_closed_replay(self):
        verify = self.docs["verification"]["items"][1]
        verify["validUntil"] = daily.now()
        self.save()
        self.assertTrue(self.execute()["blocked"])
        stopped = self.view()
        self.assertEqual(stopped["simulatedPrefix"], 1)
        self.assertEqual(stopped["firstBlock"]["kind"], "symbols")
        self.assertEqual(stopped["nextAction"], "inspect")
        self.assertIn("verification.window", stopped["blockers"])
        self.assertNotIn("authorization.window", stopped["blockers"])
        self.case.requests.assert_called_once_with("main")
        verify["validUntil"] = self.docs["authorization"]["validUntil"]
        self.save()
        self.assertEqual(self.view()["nextAction"], "publish")
        self.assertFalse(self.execute()["blocked"])
        complete = self.view()
        self.advance(3601)
        self.assertEqual(self.view(), complete)
        self.assertEqual(self.case.requests.call_args_list, [call("main"), call("symbols")])


class MainVersionTests(unittest.TestCase):
    """沿用模拟工程。制备及冷验由替身记录调用，原字节和计划、冻结复读走真实入口。"""

    def setUp(self):
        self.group = graphs.TopologyTests()
        self.addCleanup(self.group.doCleanups)
        self.group.setUp()
        self.roots = self.group.roots
        self.work = self.roots["source"].parent / "result"
        self.build = self.enterContext(patch.object(version, "build_main", side_effect=self.candidate))
        self.verify = self.enterContext(patch.object(version, "verify_main", side_effect=self.proof))
        self.check = self.enterContext(patch.object(version, "_proof_main"))
        self.assets = self.enterContext(patch.object(version, "_main_assets"))

    def documents(self, change=True):
        if change:
            self.group.chosen[graphs.LEAF] = self.group.targets[graphs.LEAF] = "1.2.1"
        docs = self.group.main_documents()
        return docs | dict(plan=self.group.main_plan(docs))

    def candidate(self, docs, pins, *, roots, work):
        work.mkdir()
        (work / "feed").mkdir()
        ref = docs["plan"]["upload"][0]
        raw = b"test only"
        path = "feed/" + ref["packageId"] + "." + ref["version"] + ".nupkg"
        (work / path).write_bytes(raw)
        item = version.selection._key(ref) | dict(path=path, bytes=len(raw), sha256=version.digest(raw),
                    sourceRole="build", signature="unsigned", sourceCommit=self.group.commit,
                    repository=graphs.original.URL, targets=[])
        candidate = dict(schemaVersion=3, packages=[item], planSha256=pins["plan"], batchId="local-" + pins["plan"])
        return dict(candidate=candidate, candidateSha256=version.local.save(work / "candidate.json", candidate))

    def proof(self, docs, pins, *, roots, work):
        (work / "evidence").mkdir(parents=True)
        item = dict(schemaVersion=3, bindings=pins, observedAt="2026-12-31T00:00:00Z")
        return dict(evidence=dict(sha256=version.local.save(work / "evidence/preflight.json", item)))

    def prepare(self, docs, **options):
        inputs, pins = graphs.sample_inputs(docs)
        options.setdefault("confirm_plan", pins["plan"])
        return version.prepare_main(inputs, pins, roots=self.roots, work=self.work, **options)

    def test_signed_plan_passes_registered_projects_to_preparation_scope(self):
        docs = self.group.signed_documents()
        docs["plan"] = self.group.main_plan(docs)
        _, pins = graphs.sample_inputs(docs)
        rows = version._main_rows(docs, pins, self.roots)
        self.assertEqual(set(rows), set(graphs.GRAPH))
        self.assertEqual(rows[graphs.LEAF]["version"], "2.3.0")
        self.assertEqual(rows[graphs.BASE]["frameworks"], ["net9.0"])
        with self.assertRaisesRegex(Blocked, "preparation.scenarios"):
            self.prepare(docs)
        self.build.assert_not_called()
        for key, wrong in (("project", "src/unapproved.csproj"), ("frameworks", ["net10.0"]),
                           ("repository", "other"), ("version", "9.1.1")):
            bad = deepcopy(docs)
            bad["versions"]["packages"][0][key] = wrong
            with self.subTest(key=key), self.assertRaises(Blocked):
                version.local.check_scope(bad, docs["plan"])
        self.assertFalse(self.work.exists())

    def test_evaluated_tool_pins_and_scenario_coverage_precede_reservation(self):
        docs = self.group.signed_documents()
        self.assertEqual(version.main_tools(), version.EVALUATED_TOOLS | version.prepare.PACK_TOOLS
                         | scenarios.SCENARIO_TOOLS | {"eng/release_freeze.py"})
        tools = docs["toolchain"]["tools"]
        for name in version.main_tools() - tools.keys():
            path = self.roots["source"] / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"sample")
            tools[name] = version.digest(b"sample")
        docs["plan"] = self.group.main_plan(docs)
        for missing in version.main_tools() - version.TOOLS:
            bad = deepcopy(docs)
            del bad["toolchain"]["tools"][missing]
            with self.subTest(missing=missing), self.assertRaisesRegex(Blocked, "scenarios.tools"):
                version._check_build_topology(bad)
        # 已通过选件的合成 net9.0 组合没有受信消费程序集，不能留下制备目录。
        with self.assertRaisesRegex(Blocked, "net9.0.*scenario"):
            self.prepare(docs)
        (self.roots["source"] / "eng/release-probe/scenarios.json").write_bytes(b"changed")
        with self.assertRaisesRegex(Blocked, "toolchain.tools.sha256"):
            self.prepare(docs)
        self.build.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_zero_skips_build_and_writes(self):
        result = self.prepare(self.documents(change=False))
        self.assertTrue(result["unchanged"])
        self.assertFalse(result["writeOperations"])
        self.assertFalse(self.work.exists())
        self.build.assert_not_called()
        self.verify.assert_not_called()

    def test_recompute_before_build_and_reject_old_readers(self):
        docs = self.documents()
        with self.assertRaisesRegex(Blocked, "confirmPlan"):
            self.prepare(docs, confirm_plan="0" * 64)
        with self.assertRaises(InvalidInput):
            version.build(*graphs.sample_inputs(docs), roots=self.roots, work=self.work)
        for patch_row in (dict(sequence=True), dict(kind="symbols"), dict(prerequisites=[]), dict(permission=True)):
            bad = deepcopy(docs)
            bad["plan"]["upload"][0].update(patch_row)
            with self.subTest(patch_row), self.assertRaisesRegex(Blocked, "planSha256"):
                self.prepare(bad)
        for schema in (1, 2, 4):
            docs["plan"]["schemaVersion"] = schema
            with self.assertRaises(InvalidInput):
                self.prepare(docs)
        self.build.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_frozen_reentry_checks_originals_and_never_builds_twice(self):
        docs = self.documents()
        result = self.prepare(docs)
        self.assertTrue(result["writeOperations"])
        manifest = result["manifest"]
        self.assertEqual([p["packageId"] for p in manifest["packages"]], [graphs.LEAF])
        self.assertEqual([p["packageId"] for p in manifest["reuse"]], [graphs.BASE, graphs.MIDDLE])
        self.assertEqual([p["packageId"] for p in manifest["excluded"]], [graphs.OTHER])
        registered = version.subset(result["bindings"], version.MAIN_RESULT)
        self.assertEqual(self.prepare(docs, existing=registered), result | dict(writeOperations=False))
        with self.assertRaises(Blocked):
            self.prepare(docs)
        for role in registered:
            with self.subTest(role), self.assertRaises(Blocked):
                self.prepare(docs, existing=registered | {role: "a" * 64})
        (self.work / "candidate" / manifest["packages"][0]["path"]).write_bytes(b"different")
        with self.assertRaisesRegex(Blocked, "archive"):
            self.prepare(docs, existing=registered)
        self.build.assert_called_once()
        self.verify.assert_called_once()

    def test_trusted_manifest_rejects_wrong_binding_or_scope(self):
        result = self.prepare(self.documents())
        manifest = result["manifest"]
        folder = self.work / "candidate"
        with self.assertRaises(Blocked):
            version.read_main(encode(manifest), "a" * 64, candidate=folder)
        for change in (dict(schemaVersion=2), dict(authorization={}), dict(target="public"), dict(batchId="other"),
                       dict(packages=manifest["packages"] * 2), dict(packages=[]),
                       dict(source=manifest["source"] | dict(executionCommit="d" * 40))):
            raw = encode(manifest | change)
            with self.subTest(fields=change.keys()), self.assertRaises((InvalidInput, Blocked)):
                version.read_main(raw, version.digest(raw), candidate=folder)
        for change in (dict(signature="test"), dict(path="../new.nupkg"), dict(sequence=True), dict(kind="symbols"),
                       dict(sourceRole="reuse"), dict(sourceCommit="b" * 40), dict(prerequisites=[])):
            bad = deepcopy(manifest)
            bad["packages"][0].update(change)
            raw = encode(bad)
            with self.subTest(change), self.assertRaises((InvalidInput, Blocked)):
                version.read_main(raw, version.digest(raw), candidate=folder)

    def test_failed_preflight_leaves_no_frozen_manifest(self):
        self.check.side_effect = Blocked("preflight")
        with self.assertRaisesRegex(Blocked, "preflight"):
            self.prepare(self.documents())
        self.assertTrue((self.work / "candidate/candidate.json").exists())
        self.assertFalse((self.work / "verify/manifest.json").exists())
