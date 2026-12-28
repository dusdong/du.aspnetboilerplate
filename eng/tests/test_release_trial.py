"""只验隔离样例。未知事实、删权和单件未关都必须保留停止位置。"""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import simulate_release_trial as trial
finally:
    sys.path.pop(0)


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = trial.examples()
        cls.cases = cls.report["cases"]

    def test_scopes_and_single_attempts(self):
        for name, count in (("leaf", 2), ("linked", 6)):
            case = self.cases[name]
            view = case["view"]
            self.assertIsNone(case["stop"])
            self.assertEqual(view["simulatedPrefix"], count)
            self.assertIsNone(view["verifiedPrefix"])
            self.assertIsNone(view["firstBlock"])
            self.assertEqual(case["calls"]["exchanges"], count)
            self.assertEqual(case["calls"]["starts"], count)
            self.assertEqual(self.report["loginComparison"][name],
                             dict(withRoutineLogin=count, equivalent=0, uploadExchanges=count))
            self.assertEqual(case["calls"]["requests"], count * 2)
            self.assertEqual(case["calls"]["appended"], 4)
            self.assertEqual(case["calls"]["reentryEvents"], 0)
            self.assertEqual(case["calls"]["perItemPrompts"], 0)
            self.assertEqual(len(case["authorization"]["items"]), count)
            self.assertEqual(case["wait"]["rounds"], 2)
            self.assertEqual(case["wait"]["intentId"], view["attempts"][0]["intentId"])
            for attempt in view["attempts"]:
                stages = [e["stage"] for e in attempt["events"] if e["stage"] != "pending"]
                self.assertEqual(stages, [k for k in trial.daily.STAGES if k != "pending"])
                self.assertEqual(attempt["facts"]["credential"], attempt["facts"]["revoked"])
        self.assertEqual(len(self.cases["leaf"]["plan"]["reuse"]), 2)
        self.assertEqual(len(self.cases["leaf"]["plan"]["excluded"]), 2)
        self.assertEqual([r["reason"] for r in self.cases["linked"]["plan"]["upload"][::2]],
                         ["requested", "exact-dependency", "exact-dependency"])
        self.assertEqual(self.cases["unchanged"]["plan"]["checks"]["emptyReason"], "unchanged")
        self.assertIsNone(self.cases["noScenario"]["plan"])

    def test_stop_before_unauthorized_operation(self):
        for case in self.cases.values():
            self.assertLessEqual(case["calls"]["starts"], 1 if case["stop"] else 6)
            if case["stop"] and case["view"]:
                self.assertEqual(len(case["view"]["attempts"]), 1)
                self.assertEqual(case["calls"]["laterStarts"], 0)
        for name in ("noSend", "noScenario", "unchanged", "drift"):
            self.assertEqual(self.cases[name]["calls"]["starts"], 0)
        for name in ("noVerify", "unknown", "interrupted"):
            self.assertIsNone(self.cases[name]["wait"])
        for name in ("noAppend", "revoked", "expired", "budget", "wrongBinding"):
            self.assertEqual(self.cases[name]["calls"]["appended"], 0)
        self.assertIsNotNone(self.cases["noAppend"]["proofSha256"])
        self.assertIsNone(self.cases["budget"]["proofSha256"])
        self.assertEqual(self.cases["unknown"]["view"]["firstBlock"]["reason"], "UNKNOWN")
        self.assertEqual(self.cases["consumer"]["view"]["consumption"]["numerator"], 0)
        self.assertEqual(self.cases["policy"]["view"]["consumption"]["numerator"], 1)
        self.assertEqual(self.cases["policy"]["view"]["simulatedPrefix"], 0)
        self.assertEqual(self.cases["window"]["view"]["simulatedPrefix"], 1)
        self.assertEqual(self.cases["window"]["view"]["firstBlock"]["kind"], "symbols")
        self.assertEqual(self.cases["interrupted"]["view"]["nextAction"], "inspect")
        self.assertFalse(self.report["disposition"]["simulatedClosed"])
        for row in self.report["disposition"]["roles"].values():
            self.assertEqual(row, dict(evidence="C", elapsed=True, eligible=False))

    def test_diagnosis_and_timing(self):
        for name, diagnostic in self.report["diagnostics"].items():
            self.assertEqual(diagnostic["requiresDiagnosis"], name != "equivalent")
            self.assertEqual(diagnostic["uploads"], 0)
        for name, expected in (("serial", (6960, 2, 1)), ("batch", (3480, 1, 2))):
            row = self.report["timelines"][name]
            self.assertEqual((row["waiting"], row["crossings"], row["peak"]), expected)
            self.assertEqual(row["lateConflictAffected"], row["peak"])
            self.assertEqual(row["interruptedBeforeFirstExpiry"], row["peak"])
            self.assertIsNone(row["missingEvidenceClose"])
            self.assertFalse(row["actionsAllowed"])

    def test_frozen_decisions_and_bindings(self):
        leaf, linked = self.cases["leaf"], self.cases["linked"]
        self.assertNotEqual(leaf["pins"]["approval"], linked["pins"]["approval"])
        self.assertNotEqual(leaf["pins"]["authorization"], linked["pins"]["authorization"])
        self.assertNotEqual(leaf["approval"]["executionCommit"], linked["approval"]["executionCommit"])
        self.assertEqual(leaf["approval"]["tools"], linked["approval"]["tools"])
        for case in (leaf, linked):
            for role, pin in case["plan"]["bindings"].items():
                self.assertEqual(case["pins"][role], pin)
            for role in ("manifest", "approval", "authorization", "rights"):
                self.assertEqual(case["pins"][role], trial.digest(trial.encode(case[role])))
            self.assertEqual(case["rights"]["authorizationSha256"], case["pins"]["authorization"])
            self.assertEqual(case["wait"]["ledgerSha256"], case["appendLedgerSha256"])
            self.assertEqual(case["wait"]["item"], case["authorization"]["items"][0])
            self.assertEqual(case["wait"]["acceptanceSha256"],
                             trial.publish.accepted_event(case["view"]["attempts"][0])["evidence"]["sha256"])
        self.assertEqual(self.cases["revoked"]["revokedSha256"], self.cases["revoked"]["pins"]["rights"])
        self.assertEqual(self.cases["partial"]["calls"]["appended"], 2)
        self.assertEqual(self.cases["budget"]["wait"]["rounds"], 1)
        self.assertEqual(self.cases["timeBudget"]["wait"]["rounds"], 1)
        self.assertFalse(self.cases["noSend"]["calls"]["publish"])
        self.assertFalse(self.cases["noVerify"]["calls"]["wait"])
        self.assertEqual(self.cases["noAppend"]["calls"]["publish"], 1)

    def test_batch_timing_and_combined_rights_cannot_enter_daily(self):
        s = trial.batch.Publishing()
        self.addCleanup(s.doCleanups)
        s.setUp()
        original = s.docs["authorization"]
        for extra in (dict(timeline=self.report["timelines"]["batch"]), self.cases["leaf"]["rights"]):
            with self.subTest(extra=extra):
                s.docs["authorization"] = original | extra
                with self.assertRaises(trial.publish.InvalidInput):
                    s.run_batch()
                self.assertFalse(any(s.state.iterdir()))
                s.requests.assert_not_called()
