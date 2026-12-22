"""合成工程只验证本机入口的判定，真实构建结果由各环境分别出具。"""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify_local_106 as local


class Local106Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "result"
        self.sdk = {"version": "10.0.405", "rollForward": "disable", "allowPrerelease": False}
        self.classic = ["Abp", *[f"Project{i}" for i in range(40)]]
        self.extra = ["Abp.Infrastructure", "Abp.SqlSugar", "Abp.Web.Extension", "Abp.Serilog", "Abp.OpenTelemetry"]
        self.calls = []

    def snapshot(self, missing=None):
        path = self.root / "input.zip"
        with ZipFile(path, "w") as archive:
            inputs = {p: {"head": "a", "gitlink": "a"} for p in local.REPOS}
            archive.writestr("input.json", json.dumps({"tool": local.digest(Path(local.__file__)), "repos": inputs}))
            for repo in inputs:
                archive.writestr(f"{repo}/global.json", json.dumps({"sdk": self.sdk}))
            archive.writestr("aspnetboilerplate/Abp.sln", "\n".join(
                f'Project("guid") = "{p}", "src/{p}/{p}.csproj", "id"' for p in self.classic))
            for p in [*self.classic, *self.extra, local.LEGACY]:
                if p != missing:
                    archive.writestr(f"aspnetboilerplate/src/{p}/{p}.csproj", "<Project />")
        return path

    def run_snapshot(self, missing=None, **kwargs):
        path = self.snapshot(missing)
        args = ["check", "--output", str(self.out), "--snapshot", str(path), local.digest(path)]
        with (patch.object(sys, "argv", args),
              patch.object(local.subprocess, "call", side_effect=lambda *a, **kw: self.dotnet(*a, **kw, **kwargs)),
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            code = local.main()
        report = json.loads((self.out / "report.json").read_text())
        self.assertEqual(code, int(not report["passed"]))
        return report

    def dotnet(self, cmd, cwd, stdout, *, bad_sdk=None, no_dll=None, **kwargs):
        self.calls.append((cwd.name, *cmd[1:]))
        if cmd[1] == "--version":
            stdout.write(b"10.0.404" if cwd.name == bad_sdk else b"10.0.405")
        if cmd[1] == "build":
            project = Path(cmd[2]).stem
            if cwd.name != local.CLASSIC:
                projects = [cwd.name]
                check = cwd / "maintenance/bin/Release/net10.0"
                check.mkdir(parents=True)
                (check / f"{cwd.name}.dll").write_bytes(b"dll")
            else:
                projects = self.classic if project == "Abp" else [project]
            for name in projects:
                if name != no_dll:
                    target = "net8.0" if name in local.MAPPERS else "net10.0"
                    folder = cwd / "src" / name / "bin/Release" / target
                    folder.mkdir(parents=True)
                    (folder / f"{name}.dll").write_bytes(b"dll")
            if project in self.extra[:3]:
                self.assertIn("-p:DuMaintenanceSource=true", cmd)
                refs = {str(cwd / "src/Abp.Extension/Abp.Extension.csproj"): {}}
                items = {p + "/1": {"type": "package"} for p in (
                    "SqlSugarCoreNoDrive", "Microsoft.Data.SqlClient", "Microsoft.Data.Sqlite", "Npgsql")}
                items["Du.Abp.Extension/1"] = {"type": "project"}
                assets = {"project": {"restore": {"frameworks": {"net10.0": {"projectReferences": refs}}}},
                          "targets": {"net10.0": items}}
                obj = cwd / "src" / project / "obj"
                obj.mkdir()
                (obj / "project.assets.json").write_text(json.dumps(assets))
        if cmd[1] == "test":
            suite = Path(cmd[2]).stem
            skipped = local.SKIPS if suite == "Abp.Tests" else []
            rows = ''.join(f'<UnitTestResult testName="{n}" outcome="NotExecuted"/>' for n in skipped)
            trx = (f'<TestRun><Results>{rows}<UnitTestResult outcome="Passed"/></Results>'
                   f'<ResultSummary><Counters passed="1" executed="1" total="{1 + len(skipped)}" '
                   'failed="0" notExecuted="0"/></ResultSummary></TestRun>')
            (self.out / f"{suite}.trx").write_text(trx)
        return 0

    def test_success_requires_all_entries(self):
        report = self.run_snapshot()
        self.assertTrue(report["passed"], report.get("error"))
        self.assertEqual(len(report["assemblies"]), 48)
        self.assertEqual(set(report["tests"]), {"Abp.Tests", "Abp.AspNetCore.Tests", "Abp.EntityFrameworkCore.Tests",
                                               "AutoMapper", "AutoMapper.Collection"})
        for action in ("restore", "build"):
            actual = [Path(c[2]).stem for c in self.calls if c[:2] == (local.CLASSIC, action)]
            self.assertCountEqual(actual, ["Abp", *self.extra])

    def test_missing_repository(self):
        with patch.object(local, "ROOT", self.root), patch.object(local, "git", return_value=""):
            with self.assertRaisesRegex(ValueError, "aspnetboilerplate"):
                local.snapshot(self.root / "empty.zip", False)

    def test_commit_mismatch(self):
        (self.root / local.CLASSIC / ".git").mkdir(parents=True)
        with patch.object(local, "ROOT", self.root), patch.object(local, "git", side_effect=[
                "release", "160000 commit expected aspnetboilerplate", "unexpected"]):
            with self.assertRaisesRegex(ValueError, "unexpected"):
                local.snapshot(self.root / "wrong.zip", False)

    def test_wrong_sdk_selection_blocks_build(self):
        report = self.run_snapshot(bad_sdk="AutoMapper.Collection")
        self.assertIn("10.0.404", report["error"])
        self.assertTrue(all(c[1] == "--version" for c in self.calls))
        self.assertEqual(len(report["tests_not_run"]), 5)

    def test_roll_forward_rejected_even_if_version_matches(self):
        self.sdk["rollForward"] = "latestPatch"
        self.assertIn("latestPatch", self.run_snapshot()["error"])

    def test_missing_module(self):
        self.assertIn("Abp.Web.Extension", self.run_snapshot(missing="Abp.Web.Extension")["error"])

    def test_duplicate_instead_of_required_module(self):
        with patch.object(local, "EXTRA", self.extra[:-1] + ["Abp.Serilog"]):
            self.assertIn("Abp.OpenTelemetry", self.run_snapshot()["error"])

    def test_no_dll_despite_exit_zero(self):
        self.assertIn("Abp.SqlSugar.dll", self.run_snapshot(no_dll="Abp.SqlSugar")["error"])

    def test_source_graph_rejects_old_package_or_unapproved_driver(self):
        repo = self.root / local.CLASSIC
        self.dotnet(["dotnet", "build", "Abp.SqlSugar.csproj", "-p:DuMaintenanceSource=true"], repo, None)
        path = repo / "src/Abp.SqlSugar/obj/project.assets.json"
        initial = path.read_text()
        for name, kind in (("Du.Abp.Extension/1", "package"), ("Oscar.Data.SqlClient/1", "package"),
                           ("SqlSugarCore/1", "package")):
            with self.subTest(name=name):
                graph = json.loads(initial)
                graph["targets"]["net10.0"][name] = {"type": kind}
                path.write_text(json.dumps(graph))
                with self.assertRaises(ValueError):
                    local.source_graph(repo, "Abp.SqlSugar")

    def test_bad_trx(self):
        path = self.root / "bad.trx"
        for row in ("", '<UnitTestResult outcome="NotExecuted"/>', '<UnitTestResult outcome="Failed"/>',
                    '<UnitTestResult outcome="Passed"/>'):
            with self.subTest(row=row):
                path.write_text(f'<TestRun><Results>{row}</Results><ResultSummary><Counters passed="2" '
                                'total="2" executed="2" failed="0" notExecuted="0"/></ResultSummary></TestRun>')
                with self.assertRaisesRegex(ValueError, "测试结果"):
                    local.trx_result(path, "Abp.AspNetCore.Tests")

    def test_changed_snapshot(self):
        path = self.snapshot()
        expected = local.digest(path)
        with path.open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "摘要"):
            local.unpack(path, expected, self.root / "copy")


if __name__ == "__main__":
    unittest.main()
