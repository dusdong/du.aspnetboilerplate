from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import replay_r5_window_samples as replay

SNAPSHOT_FIXTURE = Path(__file__).resolve().parent / "fixtures/r5_nuget_snapshots/before"
GRAPH_FIXTURE = Path(__file__).resolve().parent / "fixtures/r5_nuget_consumer_graphs"


class AdvisoryWindow:
    def __init__(self, ghsa, overrides=None):
        self.ghsa = ghsa
        self.overrides = overrides or {}

    def endpoint(self, group, label, path, query):
        if (group, label, path, query) != ("packages", f"global-advisory-{self.ghsa}",
                                          f"advisories/{self.ghsa}", {}):
            raise AssertionError("请求范围不符")
        body = {"ghsa_id": self.ghsa, "url": f"{replay.API}advisories/{self.ghsa}",
                "html_url": replay.PUBLIC_URL + self.ghsa, "withdrawn_at": None,
                "vulnerabilities": [{"package": {"name": "System.Text.Json", "ecosystem": "nuget"},
                                     "vulnerable_version_range": ">= 6.0.0, <= 6.0.9"}],
                **self.overrides}
        return [body], {"pages": [{"body": f"packages/raw/global-advisory-{self.ghsa}.body"}]}


class WindowSamplesTests(unittest.TestCase):
    def test_shared_snapshot_missing_base_names_exact_window_piece_in_all_outputs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / Path(replay.CURRENT).parent
            shutil.copytree(SNAPSHOT_FIXTURE, destination)
            manifest = destination / "manifest.json"
            content = manifest.read_bytes()
            base = next(item["path"] for item in json.loads(content)["pages"] if item["name"] == "base")
            (destination / base).unlink()
            registration = {"path": replay.CURRENT, "bytes": len(content), "sha256": sha256(content).hexdigest()}
            snapshot, error = replay.inspect_snapshot(root, replay.CURRENT, registration, replay.WINDOW_CUSTODIAN)
            self.assertIsNone(snapshot)
            args = SimpleNamespace(window_materials=root, samples_materials=root / "samples",
                                   history_materials=root / "history", output=root / "out")
            args.output.mkdir()
            rows = replay.replay_outputs(args, {}, {}, error)
            self.assertEqual(len(rows), 4)
            self.assertEqual(list(args.output.iterdir()), [])
            for row in rows:
                self.assertEqual((row["status"], row["stage"]), ("unverified", "input"))
                self.assertEqual(row["reference"], str(Path(replay.CURRENT).parent / base))
                self.assertEqual(row["custodian"], replay.WINDOW_CUSTODIAN)
                self.assertIsNone(row["commandExit"])
                self.assertIsNone(row["cmpExit"])

    def test_missing_history_manifest_points_to_a_batch_material(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(window_materials=root, samples_materials=root, history_materials=root,
                                   output=root / "out")
            args.output.mkdir()
            site_index = {"replayFiles": {ref: {"path": ref, "bytes": 1, "sha256": "0" * 64}
                                        for ref in (replay.PREVIOUS, replay.FIELD9, replay.FIELD10)}}
            old = replay.replay_outputs(args, {}, site_index, None)[1]
            self.assertEqual((old["output"], old["status"], old["stage"]), ("nuget-old.json", "unverified", "input"))
            self.assertEqual((old["reference"], old["custodian"]), (replay.HISTORICAL, replay.HISTORY_CUSTODIAN))
            self.assertIn("缺少原件", old["diagnostic"])
            self.assertIsNone(old["commandExit"])
            self.assertIsNone(old["cmpExit"])

    def test_history_manifest_identity_and_archived_output_fail_at_distinct_steps(self):
        for case in ("original", "history-lf", "archived-output", "history-lf-archived-unreadable"):
            with self.subTest(case=case), TemporaryDirectory() as directory:
                root = Path(directory)
                args = SimpleNamespace(window_materials=root / "window", samples_materials=root / "samples",
                                       history_materials=root / "history", output=root / "out")
                args.output.mkdir()
                previous = args.samples_materials / replay.PREVIOUS
                shutil.copytree(SNAPSHOT_FIXTURE, previous.parent)
                inputs = {
                    "diff": (args.window_materials / replay.CURRENT, previous.read_bytes()),
                    "old": (args.history_materials / replay.HISTORICAL, b'{"graphs": [], "mappings": []}'),
                    "field9": (args.samples_materials / replay.FIELD9, b'{"graphs": ["net9.0"]}'),
                    "field10": (args.samples_materials / replay.FIELD10, b'{"graphs": ["net10.0"]}'),
                }

                def record(ref, data):
                    return {"path": ref, "sha256": sha256(data).hexdigest(), "bytes": len(data)}

                replay_files = {replay.PREVIOUS: record(replay.PREVIOUS, previous.read_bytes())}
                replay_evidence = {}
                for name, (source, data) in inputs.items():
                    source.parent.mkdir(parents=True, exist_ok=True)
                    source.write_bytes(data)
                    if name in ("field9", "field10"):
                        ref = source.relative_to(args.samples_materials).as_posix()
                        replay_files[ref] = record(ref, data)
                    ref = f"packages/nuget-{name}.json"
                    (args.window_materials / ref).write_bytes(data)
                    replay_evidence[ref] = record(ref, data)

                # 独立测试进程逐字节回显输入，窗口入口仍走真实的复算与 cmp 流程。
                for script in ("compare_r5_nuget_snapshots.py", "match_r5_nuget_consumer_graphs.py"):
                    (root / script).write_text(
                        "from pathlib import Path\nimport sys\n"
                        "sys.stdout.buffer.write(Path(sys.argv[-1]).read_bytes())\n", encoding="utf-8")

                manifest, original = inputs["old"]
                if case.startswith("history-lf"):
                    manifest.write_bytes(original + b"\n")
                    self.assertEqual(json.loads(manifest.read_bytes()), json.loads(original))
                archived = args.window_materials / "packages/nuget-old.json"
                if case == "archived-output":
                    archived.write_bytes(inputs["field9"][1])
                elif case == "history-lf-archived-unreadable":
                    archived.unlink()
                    archived.mkdir()

                with patch.object(replay, "ENG", root), patch.object(replay, "HISTORICAL_SHA256", sha256(original).hexdigest()):
                    rows = replay.replay_outputs(args, {"replayEvidence": replay_evidence},
                                                 {"replayFiles": replay_files}, None)
                self.assertEqual([row["output"] for row in rows], [
                    "nuget-diff.json", "nuget-old.json", "nuget-field9.json", "nuget-field10.json"])
                diff, old, field9, field10 = rows
                for row in (diff, field9, field10):
                    self.assertEqual((row["status"], row["commandExit"], row["cmpExit"]), ("verified", 0, 0))
                if case == "original":
                    self.assertEqual((old["status"], old["commandExit"], old["cmpExit"]), ("verified", 0, 0))
                    self.assertEqual((args.output / old["output"]).read_bytes(), original)
                elif case == "archived-output":
                    self.assertEqual((old["status"], old["stage"], old["commandExit"], old["cmpExit"]),
                                     ("unverified", "comparison", 0, 1))
                    self.assertEqual(old["reference"], "packages/nuget-old.json")
                    self.assertEqual(old["custodian"], replay.WINDOW_CUSTODIAN)
                    self.assertIn("SHA-256 不符", old["diagnostic"])
                    self.assertEqual((args.output / old["output"]).read_bytes(), original)
                else:
                    self.assertEqual((old["status"], old["stage"], old["commandExit"], old["cmpExit"]),
                                     ("unverified", "input", None, None))
                    self.assertEqual(old["reference"], replay.HISTORICAL)
                    self.assertEqual(old["custodian"], replay.HISTORY_CUSTODIAN)
                    self.assertIn("SHA-256 不符", old["diagnostic"])
                    self.assertNotIn("cmpCommand", old)
                    self.assertFalse((args.output / old["output"]).exists())

    def test_match_failure_names_missing_mapping_file_and_custodian(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / replay.FIELD9
            manifest.parent.mkdir()
            manifest.write_text(json.dumps({"graphs": [], "mappings": [
                {"source": {"path": "evidence/upstream-mappings.json"}}]}), encoding="utf-8")
            output = root / "out"
            output.mkdir()
            command = [sys.executable, "-I", "-B", "-c", "raise SystemExit(1)"]
            row = replay.run_output("field9", command, root, {}, output,
                                    (root, replay.FIELD9, replay.SAMPLES_CUSTODIAN))
            self.assertEqual((row["status"], row["stage"]), ("unverified", "input"))
            self.assertEqual(row["reference"], "graphs/evidence/upstream-mappings.json")
            self.assertEqual(row["custodian"], replay.SAMPLES_CUSTODIAN)
            self.assertEqual(row["commandExit"], 1)
            self.assertIsNone(row["cmpExit"])

    def test_match_reports_missing_dotnet_and_keeps_other_sdk_failures(self):
        manifest = GRAPH_FIXTURE / "graphs/old.json"
        reference = manifest.relative_to(GRAPH_FIXTURE).as_posix()
        command = [sys.executable, "-I", "-B", str(replay.ENG / "match_r5_nuget_consumer_graphs.py"),
                   "--snapshot", str(GRAPH_FIXTURE / "snapshot/manifest.json"), "--graphs", str(manifest)]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bin_path = root / "bin"
            bin_path.mkdir()
            (bin_path / "cmp").symlink_to(shutil.which("cmp"))
            with patch.dict(os.environ, PATH=str(bin_path)):
                missing = replay.run_output("old", command, root, {}, root,
                                            (GRAPH_FIXTURE, reference, replay.HISTORY_CUSTODIAN))
                self.assertEqual((missing["status"], missing["stage"], missing["tool"], missing["custodian"]),
                                 ("unverified", "replay", "dotnet", replay.REPLAY_OPERATOR))
                self.assertEqual((missing["reference"], missing["commandExit"], missing["cmpExit"]),
                                 (reference, 1, None))
                self.assertIn("dotnet --list-sdks", missing["diagnostic"])
                partial = json.loads((root / missing["output"]).read_bytes())
                self.assertTrue(partial["graphs"][0]["graphVerified"])
                self.assertIsNone(partial["graphs"][0]["actualMatchCount"])

                (root / missing["output"]).unlink()
                dotnet = bin_path / "dotnet"
                dotnet.write_text("#!/bin/sh\nexit 23\n", encoding="utf-8")
                dotnet.chmod(0o755)
                broken = replay.run_output("old", command, root, {}, root,
                                           (GRAPH_FIXTURE, reference, replay.HISTORY_CUSTODIAN))
            self.assertEqual((broken["status"], broken["stage"], broken["custodian"]),
                             ("unverified", "replay", replay.HISTORY_CUSTODIAN))
            self.assertEqual((broken["reference"], broken["commandExit"], broken["cmpExit"]),
                             (reference, 1, None))
            self.assertNotIn("tool", broken)
            self.assertIn("退出 23", broken["diagnostic"])

    def test_missing_cmp_preserves_recomputed_bytes_and_material_failure(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bin_path = root / "bin"
            bin_path.mkdir()
            (bin_path / "dotnet").symlink_to(shutil.which("dotnet"))
            (root / "packages").mkdir()
            output = root / "out"
            output.mkdir()
            content = b"recomputed"
            command = [sys.executable, "-I", "-B", "-c", "print('recomputed', end='')"]
            records = {}
            for name in ("diff", "old", "field9", "field10"):
                ref = f"packages/nuget-{name}.json"
                (root / ref).write_bytes(content if name != "old" else b"substitute")
                records[ref] = {"path": ref, "bytes": len(content), "sha256": sha256(content).hexdigest()}
            with patch.dict(os.environ, PATH=str(bin_path)):
                rows = [replay.run_output(name, command, root, {"replayEvidence": records}, output,
                                          (root, replay.HISTORICAL, replay.HISTORY_CUSTODIAN))
                        for name in ("diff", "old", "field9", "field10")]
            for row in rows:
                self.assertEqual((row["status"], row["stage"], row["commandExit"], row["cmpExit"]),
                                 ("unverified", "comparison", 0, None))
                self.assertEqual(row["reference"], f"packages/{row['output']}")
                self.assertEqual((row["bytes"], row["sha256"]), (len(content), sha256(content).hexdigest()))
                self.assertEqual((output / row["output"]).read_bytes(), content)
            for row in (rows[0], *rows[2:]):
                self.assertEqual((row["tool"], row["custodian"]), ("cmp", replay.REPLAY_OPERATOR))
                self.assertIn("字节对照待核实", row["diagnostic"])
            self.assertNotIn("tool", rows[1])
            self.assertEqual(rows[1]["custodian"], replay.WINDOW_CUSTODIAN)
            self.assertIn("SHA-256 不符", rows[1]["diagnostic"])

    def test_core_without_dotnet_keeps_independent_evidence_and_marks_ranges_pending(self):
        ghsa = "GHSA-8g4q-xg66-9fp4"
        interval = "[6.0.0, 6.0.9]"
        snapshot = SimpleNamespace(identity={"round": "fixture"},
                                   advisories={("system.text.json", replay.PUBLIC_URL + ghsa): {(interval, 2)}})
        graph = {"source": "core.json", "packageCount": 48, "dependencyEdgeCount": 76}
        args = SimpleNamespace(site_materials=Path("site"), samples_materials=Path("samples"))
        index = {"sourceNet9": {"graphs": [{**replay.CORE, "originalPath": graph["source"]}]}}
        with (patch.dict(os.environ, PATH="/nonexistent"),
              patch.object(replay, "inspect_graph", return_value=(graph, [])),
              patch.object(replay, "inspect_mapping", side_effect=ValueError("缺少映射出处"))):
            core = replay.replay_core(args, AdvisoryWindow(ghsa), index, None, snapshot, None)
        self.assertEqual((core["status"], core["stage"], core["tool"], core["custodian"]),
                         ("unverified", "versioning", "dotnet", replay.REPLAY_OPERATOR))
        self.assertIn("依赖要求与 GitHub／NuGet 公告的版本区间待核实", core["diagnostic"])
        self.assertEqual(core["graph"], {**graph, "status": "unverified"})
        self.assertEqual(core["snapshot"], snapshot.identity)
        self.assertEqual(core["mapping"]["custodian"], replay.SAMPLES_CUSTODIAN)
        actual, *upstream = core["advisories"]
        self.assertEqual((actual["status"], actual["stage"], actual["tool"]), ("unverified", "versioning", "dotnet"))
        self.assertEqual(actual["githubRanges"], [(">= 6.0.0, <= 6.0.9", interval)])
        self.assertEqual(actual["nugetRanges"], [(interval, 2)])
        self.assertNotIn("verifiedMatches", core)
        self.assertEqual(len(upstream), 3)
        for row in upstream:
            self.assertEqual((row["status"], row["reference"]), ("unverified", "graphs/evidence/upstream-mappings.json"))
            self.assertNotIn("tool", row)
        self.assertEqual(core["history"]["status"], "unverified")
        self.assertIsNone(core["history"]["recomputedField9Matches"])

    def test_history_is_unverified_when_all_four_advisories_are_unverified(self):
        rows = [{"status": "unverified", "ghsa": ghsa} for ghsa in replay.ADVISORIES]
        report = replay.historical_check(None, rows, None)
        self.assertEqual(report["status"], "unverified")
        self.assertEqual(report["historicalMatches"], [])
        self.assertIsNone(report["recomputedField9Matches"])
        self.assertIn("按各公告诊断补件", report["diagnostic"])

    def test_select_core_requires_exact_entry_stage_target_and_explicit_null_rid(self):
        other = [{**replay.CORE, field: "other"} for field in replay.CORE]
        missing_rid = {key: value for key, value in replay.CORE.items() if key != "rid"}
        self.assertIs(replay.select_core([*other, missing_rid, replay.CORE], "graphs"), replay.CORE)
        with self.assertRaisesRegex(replay.ReplayError, "须唯一，找到 2 项"):
            replay.select_core([replay.CORE, replay.CORE], "graphs")

    def test_same_name_wrong_graph_fails_when_original_bytes_differ(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "core.json"
            archived = b'{"entry": "site-net9.0-Web.Host"}'
            path.write_bytes(b'{"entry": "site-net9.0-Migrator"}')
            row = {**replay.CORE, "originalPath": path.name, "path": path.name,
                   "bytes": len(archived), "sha256": sha256(archived).hexdigest()}
            with self.assertRaisesRegex(ValueError, r"core\.json.*SHA-256 不符"):
                replay.inspect_graph(root, row)

    def test_missing_required_edge_is_diagnosed_before_traversing_graph(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "core.json"
            path.write_text(json.dumps({"targets": {"net9.0": {"Castle.Windsor.MsDependencyInjection/4.1.0": {
                "type": "package", "dependencies": {}}}}, "project": {"frameworks": {"net9.0": {
                    "dependencies": {"Castle.Windsor.MsDependencyInjection": {
                        "target": "Package", "version": "[4.1.0, )"}}}}}}), encoding="utf-8")
            content = path.read_bytes()
            row = {**replay.CORE, "originalPath": path.name, "path": path.name,
                   "bytes": len(content), "sha256": sha256(content).hexdigest()}
            with self.assertRaisesRegex(replay.ReplayError,
                                        r"Castle\.Windsor\.MsDependencyInjection/4\.1\.0 → Castle\.Windsor/6\.0\.0"):
                replay.inspect_graph(root, row)

    def test_unmapped_upstream_keeps_actual_and_checks_range_inclusivity(self):
        ghsa = "GHSA-8g4q-xg66-9fp4"
        interval = "[6.0.0, 6.0.9]"
        snapshot = SimpleNamespace(advisories={("system.text.json", replay.PUBLIC_URL + ghsa): {(interval, 2)}})
        graph = {"source": "core.json"}
        mapping_error = {"status": "unverified", "reference": "graphs/evidence/upstream-mappings.json"}
        rows = replay.source_rows(AdvisoryWindow(ghsa), snapshot, graph, [], None, mapping_error)
        self.assertEqual([(row["identity"], row["status"]) for row in rows],
                         [("actual", "verified")] + [("upstream", "unverified")] * 3)
        self.assertEqual(rows[0]["githubRange"], ">= 6.0.0, <= 6.0.9")

        altered = [{"package": {"name": "System.Text.Json", "ecosystem": "nuget"},
                    "vulnerable_version_range": ">= 6.0.0, < 6.0.9"}]
        rows = replay.source_rows(AdvisoryWindow(ghsa, {"vulnerabilities": altered}), snapshot,
                                  graph, [], None, mapping_error)
        self.assertEqual(rows[0]["status"], "unverified")
        self.assertEqual(rows[0]["ghsa"], ghsa)
        self.assertIn("适用区间不符", rows[0]["diagnostic"])
        self.assertIn("[6.0.0, 6.0.9)", rows[0]["diagnostic"])

    def test_withdrawn_original_names_affected_advisory(self):
        ghsa = "GHSA-8g4q-xg66-9fp4"
        window = AdvisoryWindow(ghsa, {"withdrawn_at": "2026-12-07T06:06:59Z"})
        with self.assertRaisesRegex(replay.ReplayError, "公告已撤回") as caught:
            replay.inspect_advisory(window, ghsa, "System.Text.Json")
        self.assertIn(ghsa, caught.exception.reference)

    def test_output_comparison_keeps_verified_sibling_and_reports_wrong_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "packages").mkdir()
            output = root / "out"
            output.mkdir()
            records = {}
            for name, archived in (("old", b"expected"), ("field9", b"changed!")):
                reference = f"packages/nuget-{name}.json"
                (root / reference).write_bytes(archived)
                records[reference] = {"path": reference, "bytes": 8, "sha256": sha256(b"expected").hexdigest()}
            command = [sys.executable, "-I", "-B", "-c", "print('expected', end='')"]
            reports = [replay.run_output(name, command, root, {"replayEvidence": records}, output,
                                         (root, replay.HISTORICAL, replay.HISTORY_CUSTODIAN))
                       for name in ("old", "field9")]
            self.assertEqual([(row["status"], row["commandExit"], row["cmpExit"]) for row in reports],
                             [("verified", 0, 0), ("unverified", 0, 1)])
            self.assertEqual(reports[1]["reference"], "packages/nuget-field9.json")
            self.assertEqual(reports[1]["custodian"], replay.WINDOW_CUSTODIAN)
            self.assertEqual(reports[1]["stage"], "comparison")
            self.assertIn("SHA-256 不符", reports[1]["diagnostic"])


if __name__ == "__main__":
    unittest.main()
