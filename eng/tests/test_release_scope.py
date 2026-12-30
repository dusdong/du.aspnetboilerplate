"""用定稿依赖和替身测试范围执行，不使用凭据或正式进度。"""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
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
                    path=row["path"], sha256=row["sha256"], sourceRole="final", prerequisites=row["dependencies"])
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
        self.enterContext(patch.object(scope.time, "sleep"))

    def plan(self, first=15, last=16):
        return scope.request(self.audit, first, last, "isolated", "2099-01-01T00:00:00Z", isolated=True)

    def execute(self, plan=None, **changes):
        plan = plan or self.plan()
        return scope.execute(self.audit, self.root, self.channel, plan, plan | changes, lambda: None)

    def test_full_restart_and_reused_prerequisites(self):
        self.assertEqual(self.execute()["remaining"], 36)
        self.assertEqual(self.execute(self.plan(last=52))["cost"]["dispatchAttempts"], 36)
        replay = self.execute(self.plan(last=52))
        self.assertEqual([c.args[0]["referenceSequence"] for c in self.send.call_args_list], list(range(15, 53)))
        self.assertEqual(replay["remaining"], 0)
        self.assertIsNone(replay["cost"]["operatorSeconds"])
        self.assertFalse(replay["releaseReady"])
        self.assertEqual([r["state"] for r in replay["items"][11:15]],
                         ["verified", "pending", "reuse", "unknown"])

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
        def lost(item, intent, work, guard):
            self.assertEqual(json.loads((work / "intent.json").read_bytes())["binding"]["intent"], intent)
            raise TimeoutError

        self.send.side_effect = lost
        with self.assertRaises(TimeoutError):
            self.execute()
        report, = self.root.glob("result-*")
        self.assertEqual(json.loads(report.read_bytes())["next"]["state"], "unknown")
        with self.assertRaises(scope.Blocked):
            self.execute(self.plan(17, 18))
        with self.assertRaises(scope.Blocked):
            self.execute()
        with patch.object(self.channel, "inspect", return_value=dict(status="accepted", runId="original")) as inspect:
            self.execute(self.plan(last=15))
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[1], inspect.call_args.args[1])

    def test_accepted_restart_and_close_only(self):
        plan = self.plan(last=15)
        with patch.object(self.channel, "verify", side_effect=[dict(status="absent"), TimeoutError]), \
                self.assertRaises(TimeoutError):
            self.execute(plan)
        with patch.object(self.channel, "closed", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.execute(plan)
        with patch.object(self.channel, "verify", side_effect=AssertionError), \
                patch.object(self.channel, "closed", side_effect=[False, True]):
            self.execute(plan)
        self.send.assert_called_once()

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
