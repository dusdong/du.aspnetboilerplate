"""日常和恢复共用的中断矩阵。仅在隔离样例内截断真实事件落盘和索引切换。"""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import test_release_recovery as samples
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
