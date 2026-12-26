"""假设序号 5–6 接续，验证所有分支均无发送、写入或授权。"""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_readiness_simulation as sim
finally:
    sys.path.pop(0)


class SimulationTests(unittest.TestCase):
    def setUp(self):
        index = json.loads(Path(__file__).resolve().parents[1].joinpath("stable_106_inventory.json").read_bytes())
        self.items = []
        for item in index["archives"]:
            revision = item["sequence"] in (13, 14)
            self.items.append(dict(packageId=item["id"], version=item["version"],
                                   kind="main" if item["kind"] == "nupkg" else "symbols",
                                   sequence=None if revision else item["sequence"],
                                   sourceRole="revision" if revision else "final",
                                   manifestSha256="dummy-revision" if revision else index["manifestSha256"],
                                   sha256="dummy" if revision else item["sha256"]))
        self.prefix = [sim.identity(row) for row in self.items[:12]]

    def inspect(self, n, *, prefix=None, **facts):
        key = sim.identity(self.items[n - 1])[:3]
        with patch("builtins.open", side_effect=AssertionError), patch("pathlib.Path.open", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            result = sim.simulate(self.items, prefix=self.prefix[:n-1] if prefix is None else prefix,
                                  observations={key: sim.Observation(**facts)})
        self.assertFalse(result["actionsAllowed"])
        self.assertFalse(result["writeOperations"])
        self.assertNotIn("next", result)
        return result

    def test_normal_fifth_and_sixth(self):
        for n in (5, 6):
            result = self.inspect(n, attempt="none", registration=404, download=404)
            self.assertEqual(result["verifiedPrefix"], n - 1)
            self.assertEqual(result["firstBlock"], dict(position=n, reason="LOCAL_PREFLIGHT_ONLY"))
            self.assertEqual(result["items"][n]["barrier"], "PREDECESSOR_UNVERIFIED")

    def test_visible_not_verified_and_never_resent(self):
        for facts in (dict(download=200), dict(registration=200, listed=False), dict(response=409),
                      dict(download=200, payload="matched", attempt="timeout"), dict(listed=True, download=404)):
            result = self.inspect(5, **facts)
            self.assertEqual(result["firstBlock"]["reason"], "VERIFY_ONLY")
            self.assertEqual(result["verifiedPrefix"], 4)
        symbols = self.inspect(6, registration=200, listed=True, download=404)
        self.assertFalse(symbols["items"][5]["occupied"])

    def test_conflicting_content(self):
        for n in (5, 6):
            result = self.inspect(n, download=200, payload="conflict")
            self.assertEqual(result["firstBlock"]["reason"], "CONFLICT")

    def test_pending_index_only_for_accepted_response(self):
        for n, code, state in ((5, 201, "PENDING_PUBLIC_INDEX"), (5, 202, "PENDING_PUBLIC_INDEX"),
                               (6, 201, "PENDING_PUBLIC_INDEX"), (6, 202, "UNKNOWN"),
                               (5, 400, "UNKNOWN"), (6, 403, "UNKNOWN"), (5, 500, "UNKNOWN")):
            self.assertEqual(self.inspect(n, response=code, attempt="completed", cli_exit_code=0, download=404)["firstBlock"]["reason"], state)

    def test_cli_failure_or_missing_result_never_proves_acceptance(self):
        for n, response in ((5, 201), (5, 202), (6, 201)):
            for extra in ({}, {"cli_exit_code": 0}, {"attempt": "completed"},
                          {"attempt": "completed", "cli_exit_code": 1}, {"attempt": "completed", "cli_exit_code": False},
                          {"cli_exit_code": 0, "attempt": "interrupted"},
                          {"cli_exit_code": 0, "attempt": "timeout"}):
                with self.subTest(n=n, response=response, extra=extra):
                    result = self.inspect(n, response=response, **extra)
                    self.assertEqual(result["firstBlock"]["reason"], "UNKNOWN")
                    self.assertTrue(result["items"][n-1]["targetResponseMatched"])
                    self.assertFalse(result["items"][n-1]["acceptedResponse"])
                    visible = self.inspect(n, response=response, download=200, **extra)
                    self.assertEqual(visible["firstBlock"]["reason"], "VERIFY_ONLY")
                    self.assertFalse(visible["items"][n-1]["acceptedResponse"])
        self.assertEqual(self.inspect(5, cli_exit_code=0)["firstBlock"]["reason"], "UNKNOWN")

    def test_second_recovery_failure_stops_at_history(self):
        for facts in (dict(attempt="timeout"), dict(attempt="interrupted"), dict(response=500, cli_exit_code=1),
                      dict(attempt="not-accepted"), dict(response=201, cli_exit_code=1)):
            result = self.inspect(5, recovery=True, **facts)
            self.assertEqual(result["firstBlock"], dict(position=5, reason="INSPECT_HISTORY"))
            self.assertEqual(result["items"][5]["barrier"], "PREDECESSOR_UNVERIFIED")
            self.assertEqual(self.inspect(5, recovery=True, **facts), result)

    def test_no_implicit_retry(self):
        for attempt in ("unknown", "timeout", "interrupted"):
            first = self.inspect(5, attempt=attempt, download=404, registration=404)
            self.assertEqual(first["firstBlock"]["reason"], "UNKNOWN")
            self.assertEqual(self.inspect(5, attempt=attempt, download=404, registration=404), first)
        for attempt in ("not-sent", "not-accepted"):
            self.assertEqual(self.inspect(5, attempt=attempt)["firstBlock"]["reason"], "RECOVERY_REQUIRED")
            self.assertEqual(self.inspect(5, attempt=attempt, recovery=True)["firstBlock"]["reason"], "INSPECT_HISTORY")
            self.assertEqual(self.inspect(5, attempt=attempt, download=200)["firstBlock"]["reason"], "CONFLICT")

    def test_non_contiguous_or_changed_prefix(self):
        for prefix in (self.prefix[1:4], self.prefix[:1] * 2, self.prefix[:2][::-1],
                       [self.prefix[0][:-1] + ("other",)], [self.prefix[0][:-2] + ("batch", "other")]):
            self.assertEqual(self.inspect(5, prefix=prefix)["firstBlock"]["reason"], "PREFIX_MISMATCH")
        observed = self.inspect(5, prefix=[], download=200)
        self.assertEqual(observed["firstBlock"]["position"], 1)
        self.assertTrue(observed["items"][4]["occupied"])

    def test_prior_history_stops_on_conflicting_new_evidence(self):
        for facts in (dict(registration=404), dict(download=404), dict(payload="conflict"),
                      dict(response=409), dict(attempt="interrupted"), dict(attempt="timeout", recovery=True)):
            result = self.inspect(5, prefix=self.prefix[:5], **facts)
            self.assertEqual(result["firstBlock"], dict(position=5, reason="CONTRADICTORY_HISTORY"))
            self.assertEqual(result["verifiedPrefix"], 4)

    def test_revision_is_not_a_replacement(self):
        result = self.inspect(13, download=200, payload="matched")
        self.assertEqual(result["firstBlock"], dict(position=13, reason="REVISION_NOT_IN_ORIGINAL_INDEX"))
        self.assertEqual(result["items"][13]["barrier"], "REVISION_NOT_IN_ORIGINAL_INDEX")
        self.assertEqual(result["items"][14]["barrier"], "PREDECESSOR_UNVERIFIED")

    def test_different_scope_and_duplicate(self):
        small = [dict(self.items[0], version="11.2.3")]
        self.assertEqual(sim.simulate(small)["items"][0]["version"], "11.2.3")
        with self.assertRaises(ValueError):
            sim.simulate(small * 2)
        with self.assertRaises(ValueError):
            sim.simulate(small, observations={self.prefix[0][:3]: sim.Observation()})

    def daily_steps(self):
        steps = []
        for key in self.prefix[4:6]:
            main = key[2] == "main"
            public = ({"repository-signature", "owner", "timestamp", "revocation-check"} if main
                      else {"public-dll", "source-link", "pdb"})
            observations = {
                "PREFLIGHTED": sim.Observation(attempt="none", registration=404, download=404),
                "ACCEPTED": sim.Observation(attempt="completed", cli_exit_code=0, response=202 if main else 201),
                "PUBLIC_VERIFIED": sim.Observation(registration=200, listed=True, download=200, payload="matched"),
            }
            expected = {
                "PLANNED": set(),
                "PREFLIGHTED": {"source", "size", "sha256", "closure", "pdb", "source-link", "target-free", "no-pending"},
                "AUTHORIZED": {"single-item-approval", "scoped-short-lived-credential"},
                "UPLOADING": {"pinned-sdk", "official-cli", "exact-target"},
                "ACCEPTED": set(),
                "PUBLIC_VERIFIED": {"content"} | public,
                "CONSUMER_VERIFIED": {"empty-cache", "public-source", "restore", "build", "process", "loaded", "behavior"},
                "CLOSED": {"credential-revoked", "closure-evidence"},
            }
            for state, checks in expected.items():
                stamp = datetime(2026, 12, 26, tzinfo=timezone.utc) + timedelta(seconds=len(steps))
                steps.append(sim.DailyStep(key, state, stamp, f"{len(steps):064x}",
                                           frozenset(checks),
                                           observations.get(state, sim.Observation()),
                                           self.prefix[4] if not main and state == "PUBLIC_VERIFIED" else None))
        return steps

    def replay(self, steps, prefix=None):
        with patch("builtins.open", side_effect=AssertionError), patch("pathlib.Path.open", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            result = sim.replay_daily(self.items[:6], steps, prefix=self.prefix[:4] if prefix is None else prefix)
        self.assertFalse(result["actionsAllowed"])
        self.assertFalse(result["writeOperations"])
        self.assertNotIn("next", result)
        return result

    def test_complete_daily_path_for_main_and_symbols(self):
        steps = self.daily_steps()
        result = self.replay(steps)
        states = ["PLANNED", "PREFLIGHTED", "AUTHORIZED", "UPLOADING", "ACCEPTED",
                  "PUBLIC_VERIFIED", "CONSUMER_VERIFIED", "CLOSED"]
        self.assertIsNone(result["firstBlock"])
        self.assertEqual([row["state"] for row in result["history"]], states * 2)
        self.assertEqual([row["identity"] for row in result["history"]], [self.prefix[4]]*8 + [self.prefix[5]]*8)
        self.assertEqual(self.replay(steps), result)

    def test_missing_evidence_halts_before_following_item(self):
        steps = self.daily_steps()
        for i, step in enumerate(steps):
            for check in step.checks:
                with self.subTest(i=i, check=check):
                    changed = replace(step, checks=step.checks - {check})
                    result = self.replay(steps[:i] + [changed] + steps[i+1:])
                    self.assertEqual(result["firstBlock"]["reason"], "MISSING_" + check)
                    self.assertEqual(len(result["history"]), i)
        for i, updates in (
            (1, {"observation": sim.Observation(download=200)}),
            (4, {"observation": sim.Observation(response=201)}),
            (5, {"observation": sim.Observation(download=200, payload="matched", listed=False)}),
            (7, {"evidence_sha256": ""}),
            (12, {"observation": sim.Observation(attempt="completed", cli_exit_code=0, response=202)}),
            (13, {"main": self.prefix[2]}),
            (13, {"observation": sim.Observation(download=404)}),
            (13, {"observation": sim.Observation(download=200, payload="conflict")}),
        ):
            result = self.replay(steps[:i] + [replace(steps[i], **updates)] + steps[i+1:])
            self.assertIsNotNone(result["firstBlock"])
            self.assertEqual(len(result["history"]), i)

    def test_reject_duplicate_skip_reorder_and_mixed_identity(self):
        steps = self.daily_steps()
        for changed in (steps[1:], steps[:3] + steps[2:], steps[:-1], steps + steps[-1:],
                        steps[8:] + steps[:8], [replace(steps[0], item=self.prefix[0])] + steps[1:],
                        steps[:3] + [replace(steps[3], at=steps[0].at)] + steps[4:]):
            self.assertIsNotNone(self.replay(changed)["firstBlock"])
        result = self.replay(steps, prefix=self.prefix[1:4])
        self.assertEqual(result["firstBlock"]["reason"], "PREFIX_MISMATCH")
        self.assertEqual(result["history"], [])
