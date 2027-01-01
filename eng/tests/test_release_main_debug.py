"""按实际模块与断点命中核对调试记录，不启动外部工具。"""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_main_debug as debug
    from release_contract import Blocked
finally:
    sys.path.pop(0)


class DebugTests(unittest.TestCase):
    def setUp(self):
        self.app = Path("/work/app")
        self.points = {"Adapter": dict(document="/_/src/log.cs", line=12, sha256="a" * 64)}
        self.module = dict(path="/work/app/Adapter.dll", id="module", symbolStatus="Symbols loaded.")

    def modules(self, hits, *, copied=True, explicit=True, **changes):
        events = [dict(event="module", body=dict(reason="new", module=self.module | changes))]
        with patch.object(Path, "is_file", return_value=copied):
            return debug._modules(self.app, events, self.points, hits, explicit)

    def test_default_without_pdb_is_not_reported_as_hit(self):
        row = self.modules([], copied=False, explicit=False, symbolStatus="Symbols not found.")["Adapter"]
        self.assertFalse(row["hit"])
        self.assertFalse(row["copied"])
        self.assertEqual(row["document"], "/_/src/log.cs")

    def test_explicit_and_default_with_symbols_require_hits(self):
        for explicit in (True, False):
            with self.assertRaisesRegex(Blocked, "debug.hits.Adapter"):
                self.modules([], explicit=explicit)
            row = self.modules(["Adapter"], explicit=explicit)["Adapter"]
            self.assertTrue(row["hit"])
            self.assertEqual((row["moduleId"], row["line"]), ("module", 12))

    def test_reject_wrong_path_or_symbols(self):
        for invalid in (dict(path="/cache/Adapter.dll"), dict(symbolStatus="Missing"), dict(copied=False)):
            with self.subTest(invalid=invalid), self.assertRaises(Blocked):
                self.modules(["Adapter"], **invalid)

    def test_reject_incomplete_or_ambiguous_evidence(self):
        for hits in (["Other"], ["Adapter", "Adapter"]):
            with self.subTest(hits=hits), self.assertRaises(Blocked):
                self.modules(hits)
        with self.assertRaisesRegex(Blocked, "debug.module.Adapter"):
            debug._modules(self.app, [], self.points, [], False)

    def sessions(self, *, legacy=False, pid=7):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        output = root / "output"
        output.mkdir()
        cli = SimpleNamespace(work=root, dotnet="/tools/dotnet", env={})
        expected = {"Adapter": "a" * 64}
        runtime = Mock(return_value=dict(pid=pid))
        self.enterContext(patch.dict(sys.modules, release_verify=SimpleNamespace(runtime=runtime)))
        self.enterContext(patch.object(debug, "tool", return_value="/tools/netcoredbg"))
        proc = self.enterContext(patch.object(debug.subprocess, "Popen")).return_value.__enter__.return_value
        proc.wait.return_value = proc.poll.return_value = 0

        def session(proc, trace, dotnet, work, points, *, explicit):
            self.assertEqual(explicit, None if legacy else True)
            trace.write(b"trace")
            (work / "app/probe.log").write_text("probe")
            (work / "runtime.json").write_text("{}")
            return dict(pid=7, hits=["Adapter"])

        with patch.object(debug, "_session", session):
            results = debug.check(cli, output, expected, self.points, (root, {}), explicit=True,
                                  runtime=None if legacy else runtime)
        self.assertEqual(runtime.call_count, 2)
        return root / "debug", results

    def test_callback_binds_two_receipts_and_separate_logs(self):
        work, results = self.sessions()
        self.assertEqual([item["session"] for item in results], ["cold", "warm"])
        self.assertEqual(results[0]["runtimeSha256"], debug.sha256(work / "cold.json"))
        self.assertEqual(results[1]["traceSha256"], debug.sha256(work / "warm.jsonl"))
        self.assertEqual((work / "cold-probe.log").read_text(), "probe")
        self.assertEqual((work / "cold.log").read_bytes(), b"")

    def test_mismatched_runtime_pid_blocks(self):
        with self.assertRaisesRegex(Blocked, "debug.hits"):
            self.sessions(pid=8)

    def test_legacy_without_callback_keeps_receipt(self):
        work, results = self.sessions(legacy=True)
        self.assertEqual(results, [dict(pid=7, hits=["Adapter"])] * 2)
        self.assertEqual((work / "cold.log").read_text(), "probe")
