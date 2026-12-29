"""独立合成登记及调用顺序测试。没有发行读者依赖，权限替身仅用于测试。"""

from collections import namedtuple
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import stable_106_registry as registry
    import stable_106_budget as budget
finally:
    del sys.path[0]


_TYPES = (namedtuple("Registration", "anchor directory index pins probe revoked"),
          namedtuple("Anchor", "root registration sha256"),
          namedtuple("HostedPin", "directory hosted_sha256 evidence_sha256 scope probe_run probe_job"))


def digest(raw):
    return sha256(raw).hexdigest()


def save(path, value):
    raw = budget._encoded(value)
    path.write_bytes(raw)
    return digest(raw)


def limits():
    return dict(attempts=2, requestMs=1000, titleMs=10000, readMs=5000, reserveMs=30000)


def measurements():
    return {key: dict(limitMs=5000 if key == "identity" else 1000, observedNs=10_000_000)
            for key in budget._STEPS}


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.slot = self.root / "slot"
        self.slot.mkdir()
        self.directory = self.root / "sample"
        self.directory.mkdir()
        self.enterContext(patch.object(registry, "_SLOT", self.slot))
        self.enterContext(patch.object(registry, "_types", return_value=_TYPES))
        self.enterContext(patch.object(registry, "_seen", ()))
        self.enterContext(patch.object(registry, "_platform", return_value=True))
        self.header = self.slot / "current.json"
        self.rows = []
        self.hashes = []
        self.pins = {k: digest(k.encode()) for s in registry._ADDITIONS.values() for k in s.split()}
        self.initial = dict(source=str(self.slot), root=str(self.root), registration=str(self.root / "origin.json"),
                            sha256="a"*64, directory=str(self.directory), index="b"*64)
        self.scope = dict(beforeSha256=self.pins["before"], budget=limits())
        self.details = {"inspect": self.initial,
                        "inspect-after": dict(directory=str(self.root / "probe"), hostedSha256="c"*64,
                                              evidenceSha256="d"*64, scope=self.scope, probeRun="1", probeJob="2"),
                        "submit": dict(measurementSha256="e"*64)}

    def simulate(self):
        # 只替代本机无法真实配置的权限条件，其余打开、描述符、目录列表和全部文件均真实。
        check = registry._protect

        def protected(info, writable, directory):
            fields = list(info)
            fields[4] = 0
            fields[0] &= ~0o022
            check(os.stat_result(fields), False, directory)

        self.enterContext(patch.object(registry, "_protect", side_effect=protected))
        self.enterContext(patch.object(registry, "_check_acl"))

    def add(self, stage):
        i = len(self.rows) + 1
        row = dict(stage=stage, generation=i, previous=self.hashes[-1] if self.hashes else None,
                   detail=self.details.get(stage), pins={k: self.pins[k] for k in registry._ADDITIONS[stage].split()})
        self.rows.append(row)
        self.hashes.append(save(self.slot / f"{i}.json", row))
        save(self.header, dict(generation=i, sha256=self.hashes[-1]))

    def test_no_fallback_or_alias(self):
        self.simulate()
        with patch.dict(os.environ, REGISTRY=str(self.root)):
            self.assertIsNone(registry.registered())
            with self.assertRaises(TypeError):
                registry.registered(self.root)
        self.initial["source"] = str(self.root)
        self.add("inspect")
        with self.assertRaises(ValueError):
            registry.registered()

    def test_actual_writable_chain_is_rejected(self):
        if os.name != "posix":
            self.skipTest("需 POSIX 描述符")
        self.add("inspect")
        with self.assertRaises(ValueError):
            registry.registered()
        for path, directory in ((self.slot, True), (self.header, False)):
            with self.assertRaises(ValueError):
                registry._protect(path.stat(), os.access(path, os.W_OK), directory)

    def test_hard_link_symlink_and_unsupported_host(self):
        self.simulate()
        self.add("inspect")
        with patch.object(registry, "_platform", return_value=False):
            self.assertIsNone(registry.registered())
        link = self.root / "other"
        self.header.rename(link)
        self.header.symlink_to(link)
        with self.assertRaises(ValueError):
            registry.registered()
        self.header.unlink()
        self.header.hardlink_to(link)
        with self.assertRaises(ValueError):
            registry.registered()

    def test_revoke_retains_pins_and_blocks_all_reuse(self):
        self.simulate()
        for stage in registry._ADDITIONS:
            self.add(stage)
            reg = registry.registered()
            if stage != "revoke":
                registry.require_current(reg, stage)
            if stage == "inspect":
                (reg.directory / ("used-" + reg.pins["inspect"])).touch()
                with self.assertRaises(ValueError):
                    registry.require_current(reg, stage)
            if stage == "login":
                with self.assertRaises(ValueError):
                    registry.require_current(reg, "inspect")
        self.assertTrue(reg.revoked)
        self.assertEqual(reg.pins, self.pins)
        with patch.object(registry, "_seen", ()):
            self.assertEqual(registry.registered(), reg)
        with self.assertRaises(ValueError):
            registry.require_current(reg, "acceptance")

    def test_acceptance_can_follow_reconcile_without_polling(self):
        self.simulate()
        for stage in ("inspect", "login", "probe", "inspect-after", "submit", "reconcile", "acceptance"):
            self.add(stage)
        reg = registry.registered()
        self.assertIn("acceptance", reg.pins)
        self.assertNotIn("wait", reg.pins)
        self.add("wait")
        with self.assertRaises(ValueError):
            registry.registered()

    def test_early_stop_is_final(self):
        self.simulate()
        self.add("inspect")
        self.add("revoke")
        self.assertTrue(registry.registered().revoked)
        self.add("login")
        with self.assertRaises(ValueError):
            registry.registered()

    def test_replay_and_fork(self):
        self.simulate()
        self.add("inspect")
        self.add("login")
        registry.registered()
        save(self.header, dict(generation=1, sha256=self.hashes[0]))
        with self.assertRaises(ValueError):
            registry.registered()
        (self.slot / "2.json").unlink()
        with self.assertRaises(ValueError):
            registry.registered()
        self.rows[0]["pins"]["inspect"] = "0"*64
        stamp = save(self.slot / "1.json", self.rows[0])
        self.rows[1]["previous"] = stamp
        stamp = save(self.slot / "2.json", self.rows[1])
        save(self.header, dict(generation=2, sha256=stamp))
        with self.assertRaises(ValueError):
            registry.registered()

    def test_restart_needs_an_independent_high_water_mark(self):
        # 两份存储同时被还原时，合法旧快照本身不包含后来撤销的证据。
        self.simulate()
        self.add("inspect")
        earlier = registry.registered()
        first = self.header.read_bytes()
        used = earlier.directory / ("used-" + earlier.pins["inspect"])
        used.touch()
        self.add("revoke")
        self.assertTrue(registry.registered().revoked)
        self.header.write_bytes(first)
        (self.slot / "2.json").unlink()
        with self.assertRaises(ValueError):
            registry.registered()
        with patch.object(registry, "_seen", ()):
            with self.assertRaises(ValueError):
                registry.require_current(earlier, "inspect")
            used.unlink()
            self.assertEqual(registry.registered(), earlier)
            self.assertIsNone(registry.require_current(earlier, "inspect"))

    def test_missing_stage_duplicate_hash_bad_path(self):
        self.simulate()
        self.add("inspect")
        self.add("probe")
        with self.assertRaises(ValueError):
            registry.registered()
        self.rows[1].update(stage="login", pins=dict(before=self.pins["inspect"], login=self.pins["login"]))
        with self.assertRaises(ValueError):
            registry._project(self.rows)
        self.initial["directory"] = str(self.root / ".." / "copy")
        with self.assertRaises(ValueError):
            registry._project(self.rows[:1])

    def test_new_generation_during_read(self):
        self.simulate()
        self.add("inspect")
        project = registry._project

        def concurrent(rows):
            self.add("login")
            return project(rows)

        with patch.object(registry, "_project", concurrent), self.assertRaises(ValueError):
            registry.registered()
        self.assertIn("login", registry.registered().pins)

    def test_noncanonical_duplicate_extra_and_wrong_types(self):
        self.simulate()
        self.add("inspect")
        header = self.header.read_bytes()
        for raw in (header + b" ", header.replace(b"{", b'{"generation":1,'),
                    header.replace(b"1,", b"true,"), header.replace(b"{", b'{"extra":1,')):
            self.header.write_bytes(raw)
            with self.assertRaises(ValueError):
                registry.registered()
        self.header.write_bytes(header)
        self.assertEqual(registry.registered().index, self.initial["index"])

    def test_bound_measurement_and_tool_drift(self):
        self.simulate()
        start, end = "2026-01-01T00:00:00Z", "2026-01-01T00:10:00Z"
        self.initial.update(sha256=save(self.root / "origin.json", dict(expiresAt=end)),
                            index=save(self.directory / "index.json",
                                       dict(startsAt=start, expiresAt=end, readerSha256="a"*64)))
        self.pins["submit"] = save(self.directory / "submit.json", dict(approvedAt=start, expiresAt=end))
        self.pins["after"] = save(self.directory / "after.json", dict(queue=dict(workflows={"example": dict(id="1")})))
        self.scope.update(ghVersion="1.2.3", evidenceUntil=end, verificationUntil=end, exclusiveUntil=end,
                          approvedAt=start)
        tools = dict(gh="1", git="2", python="3", dotnet="4")
        proof = dict(schemaVersion=1, indexSha256=self.initial["index"], readerSha256="a"*64,
                     beforeSha256=self.pins["before"], afterSha256=self.pins["after"],
                     submitSha256=self.pins["submit"], hostedSha256="c"*64, tools=tools,
                     hostedGhVersion="1.2.3", budgetSha256=digest(budget._encoded(limits())),
                     pages={"actions/workflows": 1, "actions/workflows/1/runs": 2}, segments=measurements())
        path = self.directory / "measurement.json"
        self.details["submit"]["measurementSha256"] = save(path, proof)
        for stage in ("inspect", "login", "probe", "inspect-after", "submit"):
            self.add(stage)
        reg = registry.registered()
        self.assertIsInstance(budget.prepare(reg, tools=tools), budget.Window)
        with self.assertRaises(ValueError):
            budget.prepare(reg, tools=tools | {"git": "3"})
        save(path, proof | {"passed": True})
        with self.assertRaises(ValueError):
            budget.prepare(reg, tools=tools)
        self.add("revoke")
        with self.assertRaises(ValueError):
            budget.prepare(reg, tools=tools)


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.ns = 100
        self.enterContext(patch.object(budget.time, "monotonic_ns", side_effect=lambda: self.ns))
        self.at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.pages = {"actions/workflows": 1, "actions/workflows/1/runs": 2}

    def window(self, **config):
        values = limits() | config
        return budget.Window(budget._limits(values, measurements()), values, self.pages,
                             self.at, self.at + timedelta(minutes=10))

    def walk(self, window, stop=None):
        for name, calls in budget._STEPS.items():
            if stop == name:
                break
            with window.segment(name):
                requests = calls + budget._REQUIRED.get(name, 0)
                if name == "identity":
                    requests += 2
                if "remote" in name:
                    requests += 10 + sum(self.pages.values())
                for _ in range(max(1, requests)):
                    self.assertLessEqual(window.timeout(45), 5)
                self.ns += 1_000_000
                for _ in range(calls):
                    window.observe(self.at)
                if "remote" in name:
                    for endpoint, count in self.pages.items():
                        for i in range(1, count + 1):
                            window.page(endpoint, i)

    def test_complete_sequence_then_no_repeat(self):
        window = self.window()
        self.walk(window)
        with self.assertRaises(ValueError), window.segment("patch"):
            self.fail("不可重复放行")

    def test_identity_uses_earliest_title_limit(self):
        window = self.window()
        self.walk(window, "identity")
        self.ns = window.dispatched[1] + 9_750_000_000
        with self.assertRaisesRegex(ValueError, "超时"), window.segment("identity"):
            self.assertEqual(window.timeout(45), 0.25)
            self.ns += 250_000_000

    def test_timeout_shrinks_and_late_return_is_terminal(self):
        window = self.window()
        with self.assertRaises(ValueError), window.segment("initial.load"):
            self.ns += 800_000_000
            self.assertEqual(window.timeout(45), 0.2)
            self.assertEqual(window.timeout(0.1), 0.1)
            window.observe(self.at)
            self.ns += 200_000_000
        with self.assertRaises(ValueError), window.segment("initial.remote1"):
            self.fail("不能在超时后续作")

    def test_limits_and_every_missing_segment(self):
        self.window(reserveMs=164999)
        for value in (165000, 165001, 10000, True):
            with self.assertRaises(ValueError):
                self.window(reserveMs=value)
        for key in budget._STEPS:
            rows = measurements()
            del rows[key]
            with self.subTest(segment=key), self.assertRaises(ValueError):
                budget._limits(limits(), rows)
        rows = measurements()
        rows["first.remote1"]["observedNs"] = 1_000_000_000
        with self.assertRaises(ValueError):
            budget._limits(limits(), rows)

    def test_four_remote_passes_and_missing_clock(self):
        self.assertEqual(len([k for k in budget._RESERVE if ".remote" in k]), 4)
        for step in ("first.remote1", "first.remote2", "second.remote1", "second.remote2"):
            window = self.window()
            self.walk(window, step)
            with self.assertRaises(ValueError), window.segment("patch"):
                self.fail("缺少远端复核")
        with self.assertRaises(ValueError), self.window().segment("initial.load"):
            pass

    def test_more_pages_missing_workflow_and_clock_rollback(self):
        for mode in ("growth", "missing", "rollback", "backwards"):
            window = self.window()
            self.walk(window, "initial.remote1")
            with self.subTest(mode=mode), self.assertRaises(ValueError), window.segment("initial.remote1"):
                window.page("actions/workflows", 1)
                if mode == "growth":
                    window.page("actions/workflows", 2)
                if mode == "backwards":
                    self.ns -= 1
                window.observe(self.at - timedelta(seconds=int(mode == "rollback")))

    def test_dispatch_and_release_cannot_skip_timeout(self):
        for name in ("post", "patch", "final.first", "final.current", "final.draft"):
            window = self.window()
            self.walk(window, name)
            with self.subTest(step=name), self.assertRaisesRegex(ValueError, "分段限时"), window.segment(name):
                pass

    def test_clock_can_only_tighten_and_original_deadline_cannot_slip(self):
        window = self.window()
        self.walk(window, "initial.remote1")
        deadline = window.deadline
        with self.assertRaisesRegex(ValueError, "回退"), window.segment("initial.remote1"):
            window.observe(self.at + timedelta(seconds=2))
            self.assertLess(window.deadline, deadline)
            window.observe(self.at + timedelta(seconds=1))
        with self.assertRaisesRegex(ValueError, "窗口不足"):
            budget.Window(budget._limits(limits(), measurements()), limits(), self.pages,
                          self.at, self.at + timedelta(seconds=45))

    def test_last_hosted_check_needs_full_evidence_window(self):
        # 各段上限合计到第二次托管复验共 37 秒，再留 45 秒。原算法只算 17 + 45。
        values = limits()
        parts = budget._limits(values, measurements())
        for seconds in (63, 81, 82):
            with self.subTest(seconds=seconds), self.assertRaisesRegex(ValueError, "托管"):
                budget.Window(parts, values, self.pages, self.at, self.at + timedelta(seconds=seconds))
        budget.Window(parts, values, self.pages, self.at, self.at + timedelta(seconds=82, microseconds=1))

    def test_evidence_margin_uses_hosted_deadline_only(self):
        values = limits()
        parts = budget._limits(values, measurements())
        window = budget.Window(parts, values, self.pages, self.at, self.at + timedelta(seconds=63),
                               hosted_end=self.at + timedelta(seconds=83))
        self.walk(window)

    def test_earliest_deadline_before_intent(self):
        for spare in (0, -1, 1):
            values = limits()
            window = budget.Window(budget._limits(values, measurements()), values, self.pages,
                                   self.at, self.at + timedelta(minutes=5),
                                   hosted_end=self.at + timedelta(minutes=10))
            self.walk(window, "intent")
            left = sum(window.limits[k] for k in list(budget._PRE)[8:]) + window.worst
            window.deadline = self.ns + left + spare * 1000
            with ExitStack() as stack:
                if spare <= 0:
                    stack.enter_context(self.assertRaises(ValueError))
                with window.segment("intent"):
                    self.assertGreater(spare, 0)

    def test_final_request_must_fit_both_clocks(self):
        for clock in ("utc", "monotonic"):
            for spare in (-1, 0, 1):
                window = self.window()
                self.walk(window, "patch")
                seconds = 179_000_000 - spare
                if clock == "utc":
                    window.observed = (self.at + timedelta(microseconds=seconds), self.ns)
                else:
                    self.ns = window.dispatched[1] + seconds * 1000
                with self.subTest(clock=clock, spare=spare), ExitStack() as stack:
                    if spare <= 0:
                        stack.enter_context(self.assertRaises(ValueError))
                    with window.segment("patch"):
                        self.assertGreater(spare, 0)
                        window.timeout(1)


if __name__ == "__main__":
    unittest.main()
