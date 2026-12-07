from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import replay_r5_window_samples as replay

SNAPSHOT_FIXTURE = Path(__file__).resolve().parent / "fixtures/r5_nuget_snapshots/before"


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
            self.assertIsNone(old["commandExit"])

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
