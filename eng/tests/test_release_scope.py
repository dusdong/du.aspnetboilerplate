"""用定稿依赖和替身测试范围执行，不使用凭据或正式进度。"""
from concurrent.futures import Future
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ENG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENG))
try:
    import release_scope as scope
finally:
    del sys.path[0]


def sample():
    data = json.loads((ENG / "stable_106_inventory.json").read_bytes())
    engine, = data["reuse"]
    items = [dict(referenceSequence=None, sourceRole="reuse", kind="main", prerequisites={},
                  version=data["reuse"][engine], packageId=engine, path="engine.nupkg", sha256="a" * 64)]
    for row in data["archives"]:
        n = row["sequence"]
        kind = "main" if row["kind"] == "nupkg" else "symbols"
        item = dict(referenceSequence=n, packageId=row["id"], version=row["version"], kind=kind,
                    path=row["path"], bytes=row["bytes"], sha256=row["sha256"], sourceRole="final", prerequisites=row["dependencies"])
        if n in (13, 14):
            item.update(sourceRole="revision", revisionKey="otel-" + kind, parentSha256=item["sha256"],
                        sha256=str(n) * 32)
        items.append(item)
    for n in [*range(12), 13]:
        items[n]["prior"] = dict(state="reuse", sha256=items[n]["sha256"])
    items[11]["prior"].update(state="verified", signedMainSha256="1" * 64, closureSha256="2" * 64)
    return dict(items=items, materialsVerified=True, differences=[], sources=dict(executionCommit="a" * 40),
                manifestSha256=data["manifestSha256"], revisionManifestSha256="c" * 64)


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.channel = scope.Rehearsal(self.root)
        self.audit = sample()
        self.items = self.audit["items"]
        self.send = self.enterContext(patch.object(self.channel, "send", wraps=self.channel.send))
        self.dispatch = self.enterContext(patch.object(self.channel, "send_batch", wraps=self.channel.send_batch))
        self.enterContext(patch.object(scope.time, "sleep"))

    def plan(self, first=15, last=16):
        return scope.request(self.audit, first, last, "isolated", "2099-01-01T00:00:00Z", isolated=True)

    def execute(self, plan=None, **changes):
        plan = plan or self.plan()
        return scope.execute(self.audit, self.root, self.channel, plan, plan | changes, lambda: None)

    def test_full_restart_and_reused_prerequisites(self):
        self.assertEqual(self.execute()["remaining"], 36)
        self.assertEqual(self.execute(self.plan(last=52))["cost"]["dispatchAttempts"], 1)
        replay = self.execute(self.plan(last=52))
        self.assertEqual([call.args[0]["positions"] for call in self.dispatch.call_args_list],
                         [[15, 16], list(range(17, 53))])
        self.send.assert_not_called()
        self.assertEqual(replay["remaining"], 0)
        self.assertIsNone(replay["cost"]["operatorSeconds"])
        self.assertFalse(replay["releaseReady"])
        self.assertEqual([r["state"] for r in replay["items"][11:15]],
                         ["verified", "pending", "reuse", "unknown"])

    def test_batch_wait_polls_without_source_and_checks_before_record(self):
        scans = []

        def source():
            scans.append(True)

        def verify(item, work, check):
            before = len(scans)
            scope.wait(65, dict(seconds=0), "seconds", check.poll)
            self.assertEqual(len(scans), before)
            (self.root / "STOP").touch()
            return dict(status="verified")

        plan = self.plan(last=15)
        with patch.object(self.channel, "verify_batch", verify), self.assertRaisesRegex(scope.Blocked, "停止"):
            scope.execute(self.audit, self.root, self.channel, plan, plan, source)
        self.assertTrue(scans)
        self.assertEqual(scope.current(self.root, self.items[15], True)[0], "accepted")
        (self.root / "STOP").unlink()
        self.assertEqual(self.execute(self.live_plan(last=15))["cost"]["targetRequests"], 0)

    def test_separate_symbol_and_handoff(self):
        plan = self.plan(12, 12)
        with self.assertRaises(scope.Blocked):
            self.plan(12, 15)
        with self.assertRaises(scope.Blocked):
            self.execute(plan, handoff=None)
        result = self.execute(plan)
        self.assertEqual(result["legacyPending"], [14])
        self.assertEqual(result["ordinaryPending"], 38)
        self.assertEqual(self.execute(plan)["cost"]["dispatchAttempts"], 0)
        self.send.assert_called_once()
        del self.items[11]["prior"]
        with self.assertRaises(scope.Blocked):
            self.plan(12, 12)

    def test_index_wait_deadline_and_resume(self):
        plan = self.plan(12, 12)
        self.audit["indexWaitSeconds"] = 65
        elapsed = [0]

        def advance(seconds):
            elapsed[0] += seconds

        with patch.object(scope.time, "monotonic", lambda: elapsed[0]), patch.object(scope.time, "sleep", advance), \
                patch.object(self.channel, "verify", side_effect=[dict(status="absent")] +
                             [dict(status="pending", reason="restore-index")] * 3), \
                self.assertRaisesRegex(scope.Blocked, "超时"):
            self.execute(plan)
        self.assertEqual(elapsed[0], 65)
        with self.assertRaisesRegex(scope.Blocked, "跳项"):
            self.execute()
        with patch.object(self.channel, "verify", return_value=dict(status="failed")), \
                self.assertRaisesRegex(scope.Blocked, "校验失败"):
            self.execute(plan)
        result = self.execute(plan)
        self.assertEqual(result["cost"]["resumed"], [12])
        self.send.assert_called_once()

    def test_late_visibility_and_expiry_share_one_intent(self):
        plan = self.plan(12, 12)
        elapsed = [0]

        def advance(seconds):
            elapsed[0] += seconds

        responses = [dict(status="absent"), dict(status="absent"), dict(status="pending", reason="public-index"),
                     dict(status="pending", reason="restore-index"), dict(status="verified")]
        self.send.return_value = dict(status="accepted", runId="1", credentialUntil="2026-12-30T01:00:00+00:00")
        with patch.object(scope, "datetime", wraps=scope.datetime) as clock, \
                patch.object(scope.time, "monotonic", lambda: elapsed[0]), patch.object(scope.time, "sleep", advance), \
                patch.object(self.channel, "verify", side_effect=responses), \
                patch.object(self.channel, "closed", side_effect=[False, True]) as closed:
            clock.now.return_value = scope.datetime.fromisoformat("2026-12-30T00:58:55+00:00")
            result = self.execute(plan)
        stats = result["cost"]
        self.assertEqual((stats["verificationAttempts"], stats["indexWaitSeconds"], stats["expiryWaitSeconds"]),
                         (4, 70, 65))
        self.assertEqual(closed.call_count, 2)
        self.send.assert_called_once()

    def test_revoke_while_waiting(self):
        plan = self.plan(12, 12)
        stop = self.root / "STOP"
        with patch.object(scope.time, "sleep", side_effect=lambda _: stop.touch()), \
                patch.object(self.channel, "closed", return_value=False), self.assertRaises(scope.Blocked):
            self.execute(plan)
        self.assertEqual(scope.current(self.root, self.items[12], True)[0], "verified-open")
        stop.unlink()
        self.execute(plan)
        self.send.assert_called_once()

    def test_preconditions(self):
        for n in (16, 23, 25, 51):
            with self.assertRaisesRegex(scope.Blocked, "前置"):
                self.execute(self.plan(n, n))
        with self.assertRaises(scope.Blocked):
            self.plan(14)
        with self.assertRaises(scope.Blocked):
            self.execute(actions=[])
        with self.assertRaises(scope.Blocked):
            self.execute(self.plan() | {"expires": "2000-01-01T00:00:00Z"})
        with scope.exclusive(self.root), self.assertRaises(scope.Blocked):
            self.execute()
        with patch.object(self.channel, "preflight", side_effect=scope.Blocked("预检失败")), self.assertRaises(scope.Blocked):
            self.execute()
        self.assertFalse(scope.location(self.root, self.items[15]).exists())
        (self.root / "STOP").touch()
        with self.assertRaises(scope.Blocked):
            self.execute()
        self.send.assert_not_called()

    def test_lost_response_only_original_intent(self):
        def lost(group, work, check, accept, stats):
            for n in group["positions"]:
                binding = scope.current(self.root, self.items[n], True)[1]
                self.assertEqual(binding["batch"], group)
                self.assertEqual(binding["intent"], scope.batch.item_intent(group["intent"], n))
            raise TimeoutError

        self.dispatch.side_effect = lost
        with self.assertRaises(TimeoutError):
            self.execute()
        report, = self.root.glob("result-*")
        result = json.loads(report.read_bytes())
        self.assertEqual(result["ordinary"]["unknown"], [15, 16])
        self.assertIsNone(result["cost"]["targetRequests"])
        with self.assertRaises(scope.Blocked):
            self.execute(self.plan(17, 18))
        with self.assertRaises(scope.Blocked):
            self.execute()
        plan = self.live_plan()
        self.assertEqual(plan["actions"], ["inspect", "verify"])
        self.assertEqual(plan["writeCandidates"], [])

        def inspect(group, work, check, accept):
            self.assertEqual(group, self.dispatch.call_args.args[0])
            for n in group["positions"]:
                accept(self.receipt(group, n))

        with patch.object(self.channel, "inspect_batch", side_effect=inspect) as observation:
            result = self.execute(plan)
        self.assertEqual(result["cost"]["acceptedReceipts"], 2)
        self.assertEqual(result["cost"]["dispatchAttempts"], 0)
        self.dispatch.assert_called_once()
        observation.assert_called_once()
        self.send.assert_not_called()

    def test_accepted_restart_and_close_only(self):
        # 合成已有单件意向，批量入口不能替它直接关闭。
        plan = self.plan(last=15)
        item = self.items[15]
        folder = scope.location(self.root, item)
        folder.mkdir()
        link = dict(key=scope.identity(item), sha256=item["sha256"], intent="b" * 32, isolated=True,
                    approval=dict(actions=scope.ACTIONS))
        for phase in ("intent", "accepted", "verified"):
            scope.record(folder, phase, link, dict(status=phase))
        with patch.object(self.channel, "closed", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.execute(plan)
        self.assertEqual(scope.current(self.root, item, True)[0], "verified-open")
        with patch.object(self.channel, "verify", side_effect=AssertionError), \
                patch.object(self.channel, "closed", side_effect=[False, True]):
            self.execute(plan)
        self.assertEqual(scope.current(self.root, item, True)[0], "verified")
        self.dispatch.assert_not_called()
        self.send.assert_not_called()

    def live_plan(self, first=15, last=16):
        return scope.request(self.audit, first, last, "isolated", "2099-01-01T00:00:00Z", isolated=True,
                             root=self.root)

    @staticmethod
    def receipt(group, n, status="accepted"):
        return scope.batch.receipt_key(group, n) | dict(runId="original", status=status)

    def test_full_batch_receipts_and_zero_replay(self):
        with patch.object(self.channel, "closed", side_effect=AssertionError):
            result = self.execute(self.live_plan(last=52))
        stats = result["cost"]
        self.assertEqual([stats[k] for k in scope.batch.METRICS], [1, 1, 1, 38, 38])
        self.assertEqual((stats["acceptedReceipts"], stats["expiryWaitSeconds"]), (38, 0))
        self.assertEqual(result["ordinary"]["verified"], list(range(15, 53)))
        self.assertEqual(result["revisionSymbols"], "investigate")
        self.assertFalse(result["releaseReady"])
        receipts = [json.loads(path.read_bytes())["result"] for path in self.root.glob("*/accepted.json")]
        self.assertEqual(len({r["intent"] for r in receipts}), 38)
        self.assertEqual(len({r["runId"] for r in receipts}), 1)
        self.assertEqual(len({r["selectionSha256"] for r in receipts}), 1)
        self.assertFalse(list(self.root.glob("*/closed.json")))
        replay = self.execute(self.live_plan(last=52))["cost"]
        self.assertEqual([replay[k] for k in scope.batch.METRICS], [0] * 5)
        self.assertEqual((replay["reused"], replay["verificationAttempts"]), (38, 0))
        self.dispatch.assert_called_once()
        self.send.assert_not_called()

    def test_ready_uses_only_verified_mains(self):
        def available(*positions):
            return {self.items[i]["packageId"].lower(): self.items[i]["version"] for i in positions}
        ready = scope.batch.ready
        rows = self.items[16:18]
        self.assertIs(ready(rows, available(1, 7)), self.items[17])
        self.assertIs(ready(rows, available(1, 7, 15)), self.items[16])
        wrong = available(1, 7, 15)
        wrong[rows[0]["packageId"].lower()] = "0.0.1"
        self.assertIs(ready(rows, wrong), self.items[17])
        for n, parents in [(23, [1, 17]), (51, [23, 27, 33, 45])]:
            row = self.items[n]
            self.assertIs(ready([row], available(*parents)), row)
            for parent in parents:
                with self.subTest(n=n, missing=parent):
                    self.assertIsNone(ready([row], available(*(set(parents) - {parent}))))
        with self.assertRaisesRegex(scope.Blocked, "同版"):
            ready([rows[0] | dict(prerequisites={})], available(15))

    def test_partial_acceptance_and_interrupted_accounting(self):
        original = scope.record

        def broken(folder, phase, link, data):
            if phase == "accepted" and data["sequence"] == 17:
                raise KeyboardInterrupt
            original(folder, phase, link, data)

        def deliver(group, work, check, accept, *args):
            for n in group["positions"]:
                accept(self.receipt(group, n))

        self.dispatch.side_effect = deliver
        with patch.object(scope, "record", side_effect=broken), \
                patch.object(self.channel, "verify_batch", side_effect=TimeoutError), self.assertRaises(KeyboardInterrupt):
            self.execute(self.plan(last=17))
        report = scope.report(self.items, self.root, True)
        self.assertEqual(report["ordinary"]["accepted"], [15, 16])
        self.assertEqual(report["ordinary"]["unknown"], [17])
        with patch.object(self.channel, "inspect_batch", side_effect=deliver):
            result = self.execute(self.live_plan(last=17))
        self.assertEqual(result["cost"]["acceptedReceipts"], 1)
        self.assertEqual(result["ordinary"]["verified"], [15, 16, 17])
        self.dispatch.assert_called_once()
        self.send.assert_not_called()

    def test_concurrent_verification_starts_at_acceptance(self):
        started = Event()
        barrier = Barrier(2, timeout=3)

        def verify(item, work, check):
            started.set()
            barrier.wait()
            return dict(status="verified")

        def send(group, work, check, accept, stats):
            accept(self.receipt(group, 15))
            self.assertTrue(started.wait(3))
            accept(self.receipt(group, 16))

        self.dispatch.side_effect = send
        with patch.object(self.channel, "verify_batch", side_effect=verify):
            self.assertTrue(self.execute()["completed"])

    def test_only_confirmed_outcomes_with_new_approval(self):
        def incomplete(group, work, check, accept, stats):
            accept(self.receipt(group, 15, "rejected"))
            accept(self.receipt(group, 16, "not-started"))

        original = self.live_plan()
        with patch.object(self.channel, "send_batch", side_effect=incomplete), self.assertRaises(scope.Blocked):
            self.execute(original)
        with self.assertRaises(scope.Blocked):
            self.execute(original)
        with self.assertRaisesRegex(scope.Blocked, "另批"):
            self.execute()
        new = self.live_plan()
        self.assertEqual(new["recoveries"]["15"]["status"], "rejected")
        self.assertEqual(new["recoveries"]["16"]["status"], "not-started")
        result = self.execute(new)
        self.assertEqual(result["cost"]["targetRequests"], 2)
        self.assertEqual(len(list(self.root.glob("*/outcome.json"))), 2)
        self.assertEqual(len(list(self.root.glob("*/next/accepted.json"))), 2)
        self.assertEqual(self.execute(self.live_plan())["cost"]["dispatchAttempts"], 0)

    def test_conflict_or_wrong_run_halts_writes(self):
        def wrong(group, work, check, accept, stats):
            accept(self.receipt(group, 15))
            accept(self.receipt(group, 16) | dict(runId="another"))

        self.dispatch.side_effect = wrong
        with self.assertRaisesRegex(scope.Blocked, "运行不唯一"):
            self.execute()
        with self.assertRaises(scope.Blocked):
            self.execute()
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "unknown")
        self.dispatch.assert_called_once()

    def test_budget_shared_across_rounds_and_restart(self):
        self.audit.update(indexWaitSeconds=15, batchWaitSeconds=35)
        elapsed = [0]

        def sleep(seconds):
            elapsed[0] += seconds

        def verify(item, work, check):
            if item["referenceSequence"] == 15:
                return dict(status="verified")
            return dict(status="pending", reason="pdb-index")

        with patch.object(scope.time, "monotonic", lambda: elapsed[0]), patch.object(scope.time, "sleep", sleep), \
                patch.object(self.channel, "verify_batch", side_effect=verify) as reads, \
                self.assertRaisesRegex(scope.Blocked, "总预算"):
            self.execute()
        self.assertEqual(elapsed[0], 35)
        self.assertEqual([call.args[0]["referenceSequence"] for call in reads.call_args_list].count(15), 1)
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "accepted")
        real = scope.datetime
        now = real.now(scope.timezone.utc).timestamp()
        with patch.object(scope, "datetime", wraps=real) as clock:
            clock.now.return_value = real.fromtimestamp(now + 60, scope.timezone.utc)
            with self.assertRaisesRegex(scope.Blocked, "总预算"):
                self.execute(self.live_plan())
            renewed = self.live_plan() | dict(expires="2099-01-02T00:00:00Z")
            with patch.object(self.channel, "verify_batch", side_effect=TimeoutError), self.assertRaises(TimeoutError):
                self.execute(renewed)
            clock.now.return_value = real.fromtimestamp(now + 120, scope.timezone.utc)
            with self.assertRaisesRegex(scope.Blocked, "总预算"):
                self.execute(renewed)
            result = self.execute(self.live_plan() | dict(expires="2099-01-03T00:00:00Z"))
        self.assertEqual(result["cost"]["verificationAttempts"], 1)
        self.dispatch.assert_called_once()

    def test_no_single_fallback_or_expired_dispatch(self):
        with patch.object(self.channel, "send_batch", None), self.assertRaisesRegex(scope.Blocked, "未接通"):
            self.execute()
        with self.assertRaisesRegex(scope.Blocked, "到期"):
            self.execute(self.plan() | dict(expires="2020-01-01T00:00:00Z"))
        self.dispatch.assert_not_called()
        self.send.assert_not_called()

    def test_new_process_reads_original_receipts(self):
        accepted = Barrier(2, timeout=3)

        def interrupt(*args):
            accepted.wait()
            raise TimeoutError

        with patch.object(self.channel, "verify_batch", side_effect=interrupt), self.assertRaises(TimeoutError):
            self.execute()
        self.assertEqual(scope.report(self.items, self.root, True)["ordinary"]["accepted"], [15, 16])
        script = """
from pathlib import Path
import json
import sys
from test_release_scope import sample, scope

root = Path(sys.argv[1])
audit = sample()
plan = scope.request(audit, 15, 16, "isolated", "2099-01-01T00:00:00Z", isolated=True, root=root)
result = scope.execute(audit, root, scope.Rehearsal(root), plan, plan, lambda: None)
print(json.dumps(result["cost"]))
"""
        for expected in (2, 0):
            out = subprocess.check_output([sys.executable, "-ESB", "-c", script, str(self.root)], cwd=ENG / "tests")
            stats = json.loads(out)
            self.assertEqual((stats["verificationAttempts"], stats["targetRequests"]), (expected, 0))
        self.dispatch.assert_called_once()

    def test_verification_fails_before_next_send(self):
        failed = Future()
        failed.set_exception(TimeoutError())
        with patch.object(scope, "ThreadPoolExecutor") as executor, self.assertRaises(TimeoutError):
            executor.return_value.__enter__.return_value.submit.return_value = failed
            self.execute()
        result, = self.root.glob("result-*")
        self.assertEqual(json.loads(result.read_bytes())["cost"]["targetRequests"], 1)
        report = scope.report(self.items, self.root, True)
        self.assertEqual(report["ordinary"]["accepted"], [15])
        self.assertEqual(report["ordinary"]["unknown"], [16])
        with self.assertRaisesRegex(scope.Blocked, "模拟响应不明"):
            self.execute(self.live_plan())
        self.dispatch.assert_called_once()

    def test_partial_registration_is_provably_local(self):
        plan = self.live_plan(last=17)

        def stop():
            if list(self.root.glob("*/intent.json")):
                raise scope.Blocked("登记中断")

        with self.assertRaisesRegex(scope.Blocked, "登记中断"):
            scope.execute(self.audit, self.root, self.channel, plan, plan, stop)
        self.dispatch.assert_not_called()
        report = scope.report(self.items, self.root, True)
        self.assertEqual(report["ordinary"]["not-started"], [15])
        self.assertEqual(report["ordinary"]["unknown"], [])
        original, = self.root.glob("*/intent.json")
        raw = original.read_bytes()
        resumed = self.execute(self.live_plan(last=17))
        self.assertEqual(resumed["cost"]["targetRequests"], 3)
        self.assertEqual(original.read_bytes(), raw)
        self.assertEqual(self.execute(self.live_plan(last=17))["cost"]["targetRequests"], 0)
        (original.parent / "next").rename(self.root / "missing-retry")
        plan = self.live_plan(last=17)
        self.assertEqual(plan["writeCandidates"], [])
        with self.assertRaisesRegex(scope.Blocked, "意向落盘不明"):
            self.execute(plan)
        self.dispatch.assert_called_once()

    def test_missing_intent_after_dispatch_never_authorizes_replay(self):
        self.dispatch.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.execute(self.live_plan(last=15))
        scope.location(self.root, self.items[15]).rename(self.root / "lost")
        with self.assertRaisesRegex(scope.Blocked, "意向落盘不明"):
            self.execute(self.live_plan(last=15))
        self.dispatch.assert_called_once()

    def test_restart_can_schedule_symbols_while_accepted_main_consumption_waits(self):
        with patch.object(self.channel, "verify_batch", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.execute(self.live_plan(last=15))
        signed = Event()

        def verify(item, work, check):
            if item["referenceSequence"] == 15:
                self.assertTrue(signed.wait(3))
            return dict(status="verified")

        def host(group, work, check, accept, stats):
            self.assertEqual(group["positions"], [16])
            row = self.items[16]
            self.assertIsNone(scope.batch.ready([row], {}))
            self.assertEqual(scope.current(self.root, self.items[15], True)[0], "accepted")
            available = {row["packageId"].lower(): row["version"]}
            self.assertIs(scope.batch.ready([row], available), row)
            accept(self.receipt(group, 16))
            signed.set()

        self.dispatch.side_effect = host
        with patch.object(self.channel, "verify_batch", side_effect=verify):
            result = self.execute(self.live_plan())
        self.assertEqual([c.args[0]["positions"] for c in self.dispatch.call_args_list], [[15], [16]])
        self.assertEqual(result["ordinary"]["verified"], [15, 16])

    def test_unconfirmed_request_and_missing_scope_member(self):
        def partial(group, work, check, accept, stats):
            accept(self.receipt(group, 15))
            raise scope.Blocked("409")

        self.dispatch.side_effect = partial
        with self.assertRaisesRegex(scope.Blocked, "409"):
            self.execute()
        folder = scope.location(self.root, self.items[16])
        folder.rename(self.root / "interrupted")
        self.assertEqual(scope.report(self.items, self.root, True)["ordinary"]["unknown"], [16])
        with self.assertRaisesRegex(scope.Blocked, "意向落盘不明"):
            self.execute()
        self.dispatch.assert_called_once()

    def test_stop_between_receipts_prevents_next_request(self):
        def stop(group, work, check, accept, stats):
            accept(self.receipt(group, 15))
            (self.root / "STOP").touch()
            check()
            self.fail("撤销后不得继续")

        self.dispatch.side_effect = stop
        with self.assertRaisesRegex(scope.Blocked, "已停止"):
            self.execute()
        self.assertIn(scope.current(self.root, self.items[15], True)[0], {"accepted", "verified"})
        self.assertEqual(scope.current(self.root, self.items[16], True)[0], "unknown")

    def test_occupied_conflict_or_reuse(self):
        with patch.object(self.channel, "verify", return_value={"status": "failed"}), self.assertRaises(scope.Blocked):
            self.execute()
        with patch.object(self.channel, "verify", return_value={"status": "verified"}):
            self.execute()
        self.items[15]["sha256"] = "f" * 64
        with self.assertRaisesRegex(scope.Blocked, "异物"):
            self.execute()
        self.send.assert_not_called()

    def test_draft_only_effective_material(self):
        result = scope.draft(self.audit)
        self.assertEqual(len(result["candidateChecksums"].splitlines()), 53)
        self.assertEqual(result["attachments"], [])
        for row in self.items[13:15]:
            self.assertIn(row["sha256"], result["candidateChecksums"])
            self.assertNotIn(row["parentSha256"], result["candidateChecksums"])
        self.assertNotIn(str(ENG), str(result))
        self.assertEqual(scope.symbol_action("verified"), "reuse")
        self.items[14]["prior"] = dict(state="reuse", sha256=self.items[14]["sha256"])
        report = scope.report(self.items, self.root, True)
        self.assertEqual(report["revisionSymbols"], "reuse")
        self.assertEqual(report["legacyPending"], [12])
        self.assertEqual(scope.symbol_action("confirmed-unused-no-inflight"), "separate-approval")
        self.assertEqual(scope.symbol_action("accepted"), "verify-only")
        self.assertEqual(scope.symbol_action("404"), "investigate")
        self.items[14]["sha256"] = self.items[14]["parentSha256"]
        with self.assertRaises(scope.Blocked):
            scope.draft(self.audit)

    def test_prepare_dispatch_and_final_guard_before_marker(self):
        def prepare(group, work, check):
            self.assertTrue(scope.registering(self.root, group))
            work.mkdir()
            (work / "dispatch.json").write_text("{}")

        def stop():
            if list(self.root.rglob("dispatch.json")):
                raise scope.Blocked("最后核权失败")

        plan = self.live_plan()
        with patch.object(self.channel, "prepare_dispatch", side_effect=prepare, create=True), \
                self.assertRaisesRegex(scope.Blocked, "最后核权失败"):
            scope.execute(self.audit, self.root, self.channel, plan, plan, stop)
        self.dispatch.assert_not_called()
        original, = self.root.glob("result-*.json")
        self.assertEqual(json.loads(original.read_bytes())["cost"]["dispatchAttempts"], 0)
        self.assertEqual(scope.report(self.items, self.root, True)["ordinary"]["not-started"], [15, 16])
        self.assertEqual(self.execute(self.live_plan())["cost"]["targetRequests"], 2)
        self.dispatch.assert_called_once()

    def test_response_lost_after_prepare_dispatch_only_inspects(self):
        def send(group, work, check, accept, stats):
            self.assertFalse(scope.registering(self.root, group))
            self.assertTrue((self.root / ("dispatching-" + group["intent"] + ".json")).is_file())
            raise TimeoutError

        self.dispatch.side_effect = send
        with patch.object(self.channel, "prepare_dispatch", create=True) as prepare:
            with self.assertRaises(TimeoutError):
                self.execute(self.live_plan())
            self.assertEqual(scope.report(self.items, self.root, True)["ordinary"]["unknown"], [15, 16])
            with self.assertRaisesRegex(scope.Blocked, "模拟响应不明"):
                self.execute(self.live_plan())
            prepare.assert_called_once()
        self.dispatch.assert_called_once()


class AcceptanceTimingTests(unittest.TestCase):
    """正式接口的本地替身。回执事件与控制端验证耗时分别计量。"""

    def setUp(self):
        self.audit = sample()
        self.start = "2026-12-30T09:10:00.250000+00:00"
        self.stamps = ["2026-12-30T09:10:03Z", "2026-12-30T09:10:05.500000+00:00"]
        self.channel = SimpleNamespace(
            prepare_batch=lambda items, work, check: {i["referenceSequence"]: {"status": "absent"} for i in items},
            send_batch=self.send, inspect_batch=self.fail,
            verify_batch=lambda item, work, check: dict(status="verified"))

    def send(self, group, work, check, accept, stats):
        positions = group["positions"]
        stats.update(dispatches=1, permits=1, exchanges=1, uploadAttempts=len(positions), targetRequests=len(positions))
        for n in positions:
            receipt = scope.batch.receipt_key(group, n) | dict(runId="42", status="accepted")
            if self.stamps[n-15] is not None:
                receipt["completedAt"] = self.stamps[n-15]
            accept(receipt)
            accept(receipt)  # 终态重复读取同一份实时回执。

    def execute(self, root, last=16):
        plan = scope.request(self.audit, 15, last, "22", "2099-01-01T00:00:00Z", isolated=False, root=root)
        return scope.execute(self.audit, root, self.channel, plan, plan, lambda: None,
                             confirmation_seconds=30, confirmed_at=self.start)["cost"]

    def test_complete_segment_uses_receipt_time(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cost = self.execute(root)
            self.assertEqual(cost["confirmedAt"], self.start)
            self.assertEqual(cost["lastAcceptedAt"], self.stamps[-1])
            self.assertEqual(cost["confirmationToAcceptanceSeconds"], 5.25)
            self.assertEqual(cost["acceptedReceipts"], 2)
            self.assertIsNone(self.execute(root)["confirmationToAcceptanceSeconds"])

    def test_incomplete_or_reversed_clock_is_unmeasured(self):
        for bad in (None, "异常", "2026-12-30T09:10:01", "2026-12-30T09:10:02Z", "2026-12-30T09:09:59Z"):
            with self.subTest(bad=bad), TemporaryDirectory() as directory:
                self.stamps[-1] = bad
                self.assertIsNone(self.execute(Path(directory))["confirmationToAcceptanceSeconds"])

    def test_unconfirmed_and_isolated_segments_stay_unmeasured(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            plan = scope.request(self.audit, 15, 16, "isolated", "2099-01-01T00:00:00Z", isolated=True, root=root)
            channel = scope.Rehearsal(root)
            with patch.object(channel, "send_batch", side_effect=self.send):
                result = scope.execute(self.audit, root, channel, plan, plan, lambda: None,
                                       confirmation_seconds=1, confirmed_at=self.start)
            self.assertIsNone(result["cost"]["confirmationToAcceptanceSeconds"])
        with TemporaryDirectory() as directory:
            self.start = None
            self.assertIsNone(self.execute(Path(directory))["confirmationToAcceptanceSeconds"])

    def test_accepted_restart_is_not_one_continuous_segment(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(self.channel, "verify_batch", side_effect=TimeoutError), self.assertRaises(TimeoutError):
                self.execute(root, last=15)
            original, = root.glob("result-*.json")
            self.assertIsNone(json.loads(original.read_bytes())["cost"]["confirmationToAcceptanceSeconds"])
            cost = self.execute(root)
            self.assertEqual(cost["resumed"], [15])
            self.assertEqual(cost["targetRequests"], 1)
            self.assertIsNone(cost["confirmationToAcceptanceSeconds"])
