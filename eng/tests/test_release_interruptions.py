"""日常和恢复共用的中断矩阵。仅在隔离样例内截断真实事件落盘和索引切换。"""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import test_release_recovery as samples
    import test_release_progress as progress
    from release_contract import InvalidInput, encode
    import release_main_progress as main_progress
    from release_contract import Blocked
    from release_mapping import _json
    import release_publish as writer
    import release_recovery as recovery
finally:
    sys.path.pop(0)


STAGES = ("intent", "dispatch", "credential", "permit", "start", "cliReceipt", "revoked", "acceptance")


def snapshot(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def stop_record(recover, stage, after):
    cls = recovery.Recovery if recover else writer.Ledger
    original = cls.record

    def interrupt(job, *args):
        current = args[0] if recover else args[2]
        if current != stage:
            return original(job, *args)
        if after:
            original(job, *args)
        raise samples.batch.Crash

    return patch.object(cls, "record", interrupt)


def stop_reference(index, after):
    original = os.replace

    def interrupt(source, destination):
        if destination != index or _json(source.read_bytes(), "index")["events"][-1]["stage"] != "intent":
            return original(source, destination)
        if after:
            original(source, destination)
        raise samples.batch.Crash

    return patch.object(os, "replace", interrupt)


class Interruptions(unittest.TestCase):
    def scenario(self, recover, stage, after):
        sample = samples.Recovery()
        try:
            sample.setUp()
            if recover:
                sample.authorize()
            folder = sample.folder if recover else sample.state
            index = sample.index if recover else sample.path
            publish = sample.recover if recover else sample.run_batch
            inspect = sample.restart if recover else sample.view
            stop = stop_reference(index, after) if stage == "reference" else stop_record(recover, stage, after)
            with stop, self.assertRaises(samples.batch.Crash):
                publish()
            before = snapshot(folder)
            events = _json(index.read_bytes(), "ledger")["events"]
            orphan = stage == "reference" and not after
            if orphan:
                with self.assertRaises(Blocked):
                    inspect()
            else:
                report = inspect()
                attempt = report["recoveryAttempt"] if recover else report["attempts"][0]
                self.assertEqual(attempt["events"], events)
                expected_stage = "intent" if stage == "reference" else stage
                self.assertEqual(expected_stage in attempt["facts"], after)
                self.assertNotIn("closure", attempt["facts"])
                self.assertEqual(report["nextAction"], "verify" if stage == "acceptance" and after else "inspect")
                if recover:
                    self.assertEqual(attempt["priorIntentId"], sample.prior["intentId"])
                    self.assertEqual(report["attempts"][-1], sample.prior)
            if recover or orphan:
                with self.assertRaises(Blocked):
                    publish()
            else:
                self.assertEqual(publish()["events"], [])
            self.assertEqual(before, snapshot(folder))
            self.assertTrue(all(e["sequence"] == 1 for e in events))
            self.assertEqual(len({e["intentId"] for e in events}), 1)
            self.assertEqual(len(events), len({e["stage"] for e in events}))
            launched = stage in ("cliReceipt", "revoked", "acceptance")
            self.assertEqual(sample.requests.call_count, int(recover) + int(launched))
            if recover:
                self.assertEqual(sample.snapshot(), sample.originals)
        finally:
            sample.doCleanups()

    def test_daily_and_recovery(self):
        for recover in (False, True):
            for stage in (*STAGES, "reference"):
                for after in (False, True):
                    with self.subTest(recover=recover, stage=stage, after=after):
                        self.scenario(recover, stage, after)


class MainInterruptions(progress.MainCase):
    def test_power_loss_retains_only_actual_attempts_and_partial_rerun(self):
        self.begin(201, 201, 201)
        path = self.state / "attempts.jsonl"
        lines = path.read_bytes().splitlines(keepends=True)
        # 模拟第二件只留下 start，第三件仅在筛选范围。
        path.write_bytes(b"".join(lines[:5]))
        inputs = self.inputs()
        report = main_progress.status(**inputs)
        self.assertEqual([p["status"] for p in report["packages"]], ["accepted", "unknown", "notStarted"])
        self.assertIsNone(report["cliStarts"])
        self.assertIsNone(report["httpCount"])
        self.assertIsNone(report["runs"][0]["stopped"])
        self.assertEqual(report["confirmedStarts"], 1)
        self.assertEqual([e["sequence"] for e in self.retry(inputs, selected=(2,)) if e["event"] == "start"], [2])
        audit = main_progress.Review(self.pin, "a"*64, verified=(1, 2), consumed=True)
        partial = main_progress.status(**self.inputs(review=audit))
        self.assertEqual((partial["total"], partial["exitCode"]), (3, 1))
        self.assertEqual(partial["firstFailure"], report["firstFailure"])
        self.assertEqual([e["sequence"] for e in self.retry(self.inputs()) if e["event"] == "start"], [3])
        self.assertTrue(path.read_bytes().startswith(b"".join(lines[:5])))

    def test_ambiguous_response_full_rerun_and_prerequisite_release(self):
        self.begin(None, 400)
        inputs = self.inputs()
        self.assertEqual([e["sequence"] for e in self.retry(inputs) if e["event"] == "start"], [1, 2, 3])
        report = main_progress.status(**self.inputs())
        self.assertEqual(report["firstFailure"]["outcome"], "unknown")
        self.assertEqual((report["total"], report["cliStarts"], report["exitCode"]), (3, 5, 1))
        self.assertEqual(report["repeatedStarts"], 2)
        self.assertIsNone(report["httpCount"])
        self.assertEqual(self.retry(self.inputs()), [])

    def test_reject_stale_filter_even_if_another_writer_has_finished(self):
        self.begin(400, 400)
        before = self.inputs()
        with writer.exclusive(self.state), self.assertRaises(Blocked):
            self.retry(before)
        self.retry(before, selected=(3,))
        after = snapshot(self.state)
        with self.assertRaisesRegex(Blocked, "staleHistory"):
            self.retry(before)
        old = encode(main_progress.status(**before)["failures"])
        with self.assertRaises(InvalidInput):
            self.retry(self.inputs(), failures=old)
        self.assertEqual(after, snapshot(self.state))

    def test_filter_never_grants_or_changes_authority(self):
        self.begin(400, 201)
        inputs = self.inputs()
        before = snapshot(self.state)
        failures = main_progress.status(**inputs)["failures"]
        for change in (dict(verified=[1]), dict(target="other"), dict(packages=failures["packages"][:-1])):
            with self.assertRaises(InvalidInput):
                self.retry(inputs, failures=encode(failures | change))
        for selected in ((2, 1), (False,), (1, 1), (4,), (3,)):
            with self.assertRaises(InvalidInput):
                self.retry(inputs, selected=selected)
        for raw in (encode(failures), encode(self.grant | dict(maxStarts=999))):
            with self.assertRaises(Blocked):
                self.retry(inputs, authorization=raw, authorization_sha256=progress.digest(raw))
        self.port.clock += 21600
        with self.assertRaisesRegex(Blocked, "budget"):
            self.retry(inputs)
        self.assertEqual(before, snapshot(self.state))

    def test_retry_without_rerun_permission_is_rejected(self):
        self.grant["actions"] = ["push", "retry"]
        self.begin(None, 400)
        before = snapshot(self.state)
        with self.assertRaisesRegex(Blocked, "rerun"):
            self.retry(self.inputs())
        self.assertEqual(before, snapshot(self.state))

    def test_interrupted_before_start_and_during_process(self):
        with patch.object(self.port, "exchange", side_effect=samples.batch.Crash), self.assertRaises(samples.batch.Crash):
            self.begin()
        first = main_progress.status(**self.inputs())
        self.assertEqual(first["firstFailure"]["outcome"], "interrupted")
        self.assertEqual(first["cliStarts"], 0)
        with patch.object(self.port, "process", side_effect=samples.batch.Crash), self.assertRaises(samples.batch.Crash):
            self.retry(self.inputs())
        current = main_progress.status(**self.inputs())
        self.assertEqual(current["firstFailure"], first["firstFailure"])
        self.assertIsNone(current["cliStarts"])
        self.assertEqual(current["packages"][0]["status"], "unknown")
        self.assertEqual(current["packages"][2]["status"], "notStarted")
        self.assertEqual([e["sequence"] for e in self.retry(self.inputs()) if e["event"] == "start"], [1, 2, 3])
