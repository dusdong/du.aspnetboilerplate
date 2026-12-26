"""停用隔离写入入口后，沿用原意向和完整的只读工具组。"""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import publish_106_stable as legacy
    import test_release_interruptions as interruptions
    from release_contract import Blocked, require_entry
    from release_mapping import _json
    from release_daily import key
    import release_progress as progress
    import release_publish as daily
    import release_recovery as recovery
finally:
    sys.path.pop(0)


class Rollback(unittest.TestCase):
    def check_stop(self, recovering):
        sample = interruptions.samples.Recovery()
        self.addCleanup(sample.doCleanups)
        sample.setUp()
        if recovering:
            sample.authorize()
        with interruptions.stop_record(recovering, "intent", True), self.assertRaises(interruptions.samples.batch.Crash):
            (sample.recover if recovering else sample.run_batch)()

        before = interruptions.snapshot(sample.root)
        # 只撤下写入口。恢复读者仍需原日常模块中的共享校验。
        for module in ((recovery, daily) if recovering else (daily,)):
            self.enterContext(patch.multiple(module, publish=None, verify=None))
            for name in ("publish", "verify"):
                with self.assertRaises(Blocked):
                    require_entry(module, name)

        with (patch.object(legacy, "main", side_effect=AssertionError),
              patch.object(daily, "exclusive", side_effect=AssertionError),
              patch("pathlib.Path.mkdir", side_effect=AssertionError),
              patch("os.open", side_effect=AssertionError)):
            self.assertIs(require_entry(progress, "status"), progress.status)
            original = sample.view()
            sample.item = key(original["attempts"][0])
            if not recovering:
                sample.docs["ledger"] = _json(sample.path.read_bytes(), "ledger")
            read = sample.restart if recovering else sample.check
            report = read(require_entry(recovery, "inspect"))
            proposal = read(require_entry(recovery, "prepare"))

        self.assertEqual(report["attempts"], original["attempts"])
        self.assertEqual(report["nextAction"], "inspect")
        self.assertIsNone(proposal["recoveryPlan"])
        self.assertIsNone(report["verifiedPrefix"])
        if recovering:
            self.assertEqual(report["attempts"][0], sample.prior)
            self.assertEqual(report["recoveryAttempt"]["priorIntentId"], sample.prior["intentId"])
        attempt = report["recoveryAttempt"] if recovering else report["attempts"][0]
        self.assertEqual([e["stage"] for e in attempt["events"]], ["preflight", "intent"])
        self.assertEqual(sample.requests.call_count, int(recovering))
        self.assertEqual(interruptions.snapshot(sample.root), before)

    def test_daily_intent(self):
        self.check_stop(False)

    def test_recovery_intent_and_prior_failure(self):
        self.check_stop(True)
