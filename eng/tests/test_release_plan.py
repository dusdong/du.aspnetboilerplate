"""离线核对只读演练，复用本机源码验证的合成构建夹具。"""

from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_plan as plan
    if __package__:
        from . import test_verify_local_106 as fixture
    else:
        import test_verify_local_106 as fixture
finally:
    sys.path.pop(0)


def invoke(*args):
    output = StringIO()
    with redirect_stdout(output):
        code = plan.main(args)
    return code, json.loads(output.getvalue())


class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen, cls.inventory = plan.baseline()
        cls.packages = cls.frozen["packages"]

    def test_frozen_pairs(self):
        self.assertEqual((len(self.packages), self.frozen["newArchives"], self.frozen["edges"]), (27, 52, 40))
        self.assertEqual([p["id"] for p in self.packages if p["source"] == "reuse"], ["Du.AutoMapper"])
        seen = set()
        for p in self.packages:
            self.assertLessEqual(p["requires"].keys(), seen)
            seen.add(p["id"])
            stem = p["id"] + "." + p["version"]
            self.assertEqual((p["main"], p["symbols"]), (stem + ".nupkg", stem + ".snupkg"))

    def test_corrupt_freeze_and_pair(self):
        with patch.object(plan.public, "MIT14_SHA", "0" * 64):
            self.assertEqual(invoke()[0], 2)
        inputs = plan.public.mit14_inputs()
        inputs[1]["Du.Abp", "snupkg"]["prerequisites"] = []
        with patch.object(plan.public, "mit14_inputs", return_value=inputs):
            self.assertRaisesRegex(plan.Invalid, "前置", plan.baseline)

    def test_reverse_closure_and_order(self):
        for root, affected, edges in [("Du.Abp", 25, 37), ("Du.Abp.Extension", 4, 4),
                                      ("Du.AutoMapper.Collection", 6, 6)]:
            target = plan.frozen.VERSIONS[root].split("-")[0] + "-preview.10"
            change = plan.rehearse(self.packages, [f"{root}={target}"])
            self.assertEqual((len(change["affected"]), len(change["missing"]), len(change["relock"])),
                             (affected, affected - 1, edges))
            self.assertEqual(change["affected"][0]["id"], root)
            for edge in change["relock"]:
                self.assertEqual(edge["to"], f"[{target}]" if edge["dependency"] == root else None)

    def test_overlapping_targets(self):
        targets = ["Du.Abp=10.6.0-preview.3", "Du.Abp.Extension=0.2.0-preview.3"]
        change = plan.rehearse(self.packages, targets)
        self.assertEqual(change, plan.rehearse(self.packages, targets[::-1]))
        self.assertEqual(len(change["missing"]), 23)
        self.assertEqual(len({(e["consumer"], e["dependency"]) for e in change["relock"]}), 37)
        self.assertNotIn("Du.Abp.Extension", change["missing"])

    def test_stable_target_and_transitive_preview(self):
        change = plan.rehearse(self.packages, ["Du.Abp.Extension=0.2.0"])
        self.assertIn("Du.Abp", {c["dependency"] for c in change["stableConflicts"]})
        targets = [p["id"] + "=" + p["version"].split("-")[0] for p in self.packages if "-" in p["version"]]
        complete = plan.rehearse(self.packages, targets)
        self.assertEqual(len(complete["affected"]), 26)
        self.assertEqual(complete["missing"], [])
        self.assertEqual(complete["stableConflicts"], [])

    def test_illegal_targets(self):
        target = "Du.Abp=10.6.0"
        for args in [[target, target], ["unknown=1.0.0"], ["Du.Abp=10.6.0-preview.2"],
                     ["Du.Abp=10.6.0-preview.1"], ["Du.Abp=11.0.0"], ["Du.Abp=10.6.00"],
                     ["Du.Abp=10.6.0-preview.03"], ["Du.Abp=10.6.0+cache"], ["Du.Abp=10.6"]]:
            with self.subTest(args=args):
                self.assertRaises(plan.Invalid, plan.rehearse, self.packages, args)

    def test_checkout_missing_dirty_and_skew(self):
        coordinated = self.inventory["gitlinks"] | {plan.local.CLASSIC: self.inventory["extensionCommit"]}
        raw = "\n".join(f"160000 commit {sha}\t{name}" for name, sha in coordinated.items())
        actual = {"head": "0" * 40, "state": "clean"}
        repos = {name: {"head": sha, "state": "clean"} for name, sha in coordinated.items()}
        with (patch.object(plan, "git", return_value=raw),
              patch.object(plan, "checkout", side_effect=lambda p: repos.get(p.name, actual))):
            self.assertFalse(plan.workspace(self.inventory)["blocked"])
            for state, head in [("dirty", coordinated[plan.ADAPTER]), ("missing", None), ("clean", "f" * 40)]:
                repos[plan.ADAPTER] = {"state": state, "head": head}
                self.assertTrue(plan.workspace(self.inventory)["blocked"])

    def test_future_gitlink_and_historical_drift_are_separate(self):
        original = self.inventory["gitlinks"][plan.ADAPTER]
        current = self.inventory["gitlinks"] | {plan.local.CLASSIC: self.inventory["extensionCommit"],
                                               plan.ADAPTER: "f" * 40}
        actual = current.copy()

        def tree():
            return "\n".join(f"160000 commit {sha}\t{name}" for name, sha in current.items())

        def checkout(repo):
            return {"state": "clean", "head": actual.get(repo.name, "a" * 40)}

        with (patch.object(plan, "git", side_effect=lambda *args: tree()),
              patch.object(plan, "checkout", side_effect=checkout)):
            result = plan.workspace(self.inventory)
            self.assertFalse(result["blocked"])
            adapter = result["modules"][plan.ADAPTER]
            self.assertTrue(adapter["matches"])
            self.assertTrue(adapter["historicalDrift"])
            self.assertEqual(adapter["coordinated"], original)
            self.assertFalse(result["modules"][plan.local.CLASSIC]["historicalDrift"])
            actual[plan.ADAPTER] = original
            self.assertTrue(plan.workspace(self.inventory)["blocked"])
            del current[plan.ADAPTER]
            missing = plan.workspace(self.inventory)
            self.assertTrue(missing["blocked"])
            self.assertFalse(missing["modules"][plan.ADAPTER]["matches"])
            self.assertIsNone(missing["modules"][plan.ADAPTER]["historicalDrift"])

    def test_python_version_checked_before_inputs(self):
        with (patch.object(sys, "version_info", (3, 9, 6)),
              patch.object(plan, "baseline", side_effect=AssertionError("不得读取输入"))):
            for args in ([], ["--ledger", "/private/secret", "not-a-digest"]):
                code, result = invoke(*args)
                self.assertEqual(code, 2)
                self.assertIn("Python 3.11", result["error"])
                self.assertNotIn("secret", json.dumps(result))

    def test_npm_uses_production_manifest_only(self):
        with TemporaryDirectory() as temp, patch.object(plan, "ROOT", Path(temp)):
            project = plan.ROOT / plan.ADAPTER / "projects" / plan.ADAPTER
            project.mkdir(parents=True)
            (plan.ROOT / plan.ADAPTER / "package.json").write_text('{"version":"13.0.0"}')
            path = project / "package.json"
            prod = {"name": plan.npm.NAME, "version": "13.1.0", "publishConfig": plan.npm.TARGET}
            path.write_text(json.dumps(prod))
            self.assertEqual(plan.adapter_plan(["13.10.0"])["version"], "13.1.0")
            self.assertFalse(plan.rehearse(self.packages, [])["affected"])
            for targets in [["13.1.0"], ["13.0.9"], ["14.0.0"], ["13.2.0-preview.1"],
                            ["13.01.1"], ["13.1.1", "13.2.0"]]:
                self.assertRaises(plan.Invalid, plan.adapter_plan, targets)
            for override in [{"name": "wrong"}, {"publishConfig": {}}]:
                path.write_text(json.dumps(prod | override))
                self.assertRaises(plan.Invalid, plan.adapter_plan, [])

    def test_command_rejects_unsafe_or_malformed_arguments(self):
        for args in [("--stage", "/private/secret"), ("--ledger", "/private/secret")]:
            code, report = invoke(*args)
            self.assertEqual(code, 2)
            self.assertNotIn("secret", json.dumps(report))


class LocalEvidenceTests(unittest.TestCase):
    def setUp(self):
        # 由真实验证入口产生 25 步报告，仅替身执行 dotnet。
        run = fixture.Local106Tests()
        run.setUp()
        self.addCleanup(run.doCleanups)
        with patch.object(plan.local, "digest", plan.sha256):
            self.report = run.run_snapshot()
        self.root = (run.out / "src").resolve()
        self.snapshot = run.root / "review.zip"
        self.path = run.root / "review.json"
        info = self.report["input"]
        info["release"] = "b" * 40
        self.tree = {"blocked": False, "release": {"head": info["release"]}, "modules": {
            plan.ADAPTER: {"head": "c" * 40}}}
        self.files = {}
        with ZipFile(run.root / "input.zip") as original, ZipFile(self.snapshot, "x") as archive:
            for repo, identity in info["repos"].items():
                identity["changes"] = []
                self.tree["modules"][repo] = identity.copy()
                self.files[repo] = []
            for key in original.namelist():
                if key != "input.json":
                    repo, rel = key.split("/", 1)
                    self.files[repo].append(rel)
                    archive.writestr(key, original.read(key))
            archive.writestr("input.json", json.dumps(info))
        self.report.update(platform="Linux-fixture", arch="aarch64", snapshot_sha256=plan.sha256(self.snapshot))
        self.path.write_text(json.dumps(self.report))
        self.ledger = Mock()
        self.ledger.inspect_ledger.return_value = {"blocked": False}
        self.args = ["--j2", str(self.path), str(self.snapshot), "--ledger", "private-file", "a" * 64]
        for change in (patch.object(plan, "ROOT", self.root),
                       patch.object(plan, "git", side_effect=self.git),
                       patch.object(plan, "workspace", return_value=self.tree),
                       patch.object(plan, "adapter_plan", return_value={"version": "13.1.0"}),
                       patch.dict(sys.modules, {"release_ledger": self.ledger}),
                       patch("socket.socket", side_effect=AssertionError("不应联网")),
                       patch.object(plan.subprocess, "Popen", side_effect=AssertionError("不应执行外部命令"))):
            change.start()
            self.addCleanup(change.stop)

    def git(self, repo, action, *args):
        self.assertIn(action, {"status", "ls-files"})
        return "" if action == "status" else "\0".join(self.files[repo.name])

    def test_view_strict_and_ledger(self):
        before = [plan.sha256(p) for p in (self.path, self.snapshot)]
        code, report = invoke()
        self.assertEqual((code, report["blocked"], report["ledger"], report["j2"]), (0, True, None, []))
        self.assertEqual(invoke("--strict")[0], 1)
        self.ledger.inspect_ledger.assert_not_called()
        code, report = invoke("--strict", *self.args)
        self.assertEqual((code, report["blocked"], report["j2"][0]["steps"]), (0, False, 25))
        self.assertNotIn(str(self.root.parent), json.dumps(report))
        self.ledger.inspect_ledger.assert_called_once_with(Path("private-file"), "a" * 64)
        self.assertEqual(invoke("--strict", *self.args, "--nuget", "Du.Abp=10.6.0")[0], 1)
        self.ledger.inspect_ledger.return_value = {"blocked": True}
        self.assertEqual(invoke("--strict", *self.args)[0], 1)
        self.ledger.inspect_ledger.side_effect = ValueError("private-file")
        code, report = invoke(*self.args)
        self.assertEqual(code, 2)
        self.assertNotIn("private-file", json.dumps(report))
        self.assertEqual(before, [plan.sha256(p) for p in (self.path, self.snapshot)])

    def test_ledger_errors_keep_safe_location_and_category(self):
        archive = "Du.Abp.10.6.0-preview.2.nupkg"
        for message, expected in [
                ("账本：独立 SHA-256 不匹配", "独立 SHA-256 不匹配"),
                ("账本：无法读取或字段格式错误", "无法读取或字段格式错误"),
                (f"{archive} 第 2 次：查账状态与受理或公开核验矛盾", f"{archive} 第 2 次：查账状态与受理或公开核验矛盾"),
                (f"{archive} 第 1 次：/private/secret", f"{archive} 第 1 次：记录核验失败"),
                ("/private/secret：/private/secret", "账本核验失败")]:
            self.ledger.inspect_ledger.side_effect = ValueError(message)
            code, report = invoke(*self.args)
            self.assertEqual(code, 2)
            self.assertIn(expected, report["error"])
            self.assertNotIn("secret", json.dumps(report))

    def test_ignored_file_becomes_visible(self):
        self.files[plan.local.CLASSIC].append(".DS_Store")
        (self.root / plan.local.CLASSIC / ".DS_Store").write_bytes(b"changed")
        code, report = invoke("--strict", *self.args)
        self.assertEqual(code, 1)
        self.assertFalse(report["j2"][0]["matched"])

    def test_content_change_without_name_change(self):
        (self.root / plan.local.CLASSIC / "global.json").write_text("{}")
        code, report = invoke("--strict", *self.args)
        self.assertEqual(code, 1)
        self.assertIn("内容", report["j2"][0]["reason"])

    def test_changed_source_set_is_stale(self):
        self.files[plan.local.CLASSIC].remove("global.json")
        code, report = invoke("--strict", *self.args)
        self.assertEqual(code, 1)
        self.assertIn("集合", report["j2"][0]["reason"])

    def test_wrong_snapshot_digest_rejected_even_in_view(self):
        self.report.update(snapshot_sha256="0" * 64)
        self.path.write_text(json.dumps(self.report))
        code, report = invoke(*self.args)
        self.assertEqual(code, 2)
        self.assertIn("摘要", report["error"])

    def test_current_snapshot_but_incomplete_results(self):
        for bad in (lambda r: r["commands"].pop(),
                    lambda r: r["commands"].__setitem__(9, r["commands"][7]),
                    lambda r: r["commands"][0].update(exit=1),
                    lambda r: r["assemblies"].popitem(),
                    lambda r: r["tests"]["AutoMapper"].update(log="unrelated"),
                    lambda r: r["tests"]["Abp.Tests"].update(passed=0),
                    lambda r: r["tests"]["Abp.Tests"].update(skipped=[]),
                    lambda r: r.update(tests_not_run=["Abp.Tests"])):
            data = deepcopy(self.report)
            bad(data)
            self.path.write_text(json.dumps(data))
            code, report = invoke("--strict", *self.args)
            self.assertEqual(code, 1)
            self.assertFalse(report["j2"][0]["matched"])


if __name__ == "__main__":
    unittest.main()
