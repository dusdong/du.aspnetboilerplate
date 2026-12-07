from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ENG = Path(__file__).resolve().parents[1]
SCRIPT = ENG / "match_r5_nuget_consumer_graphs.py"
FIXTURES = ENG / "tests/fixtures/r5_nuget_consumer_graphs"


class NuGetConsumerGraphTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory(prefix="r5 graphs ")))
        self.fixtures = self.work / "relocated inputs"
        shutil.copytree(FIXTURES, self.fixtures)
        self.snapshot = self.fixtures / "snapshot/manifest.json"
        self.graphs = self.fixtures / "graphs/new.json"
        self.manifest = json.loads(self.graphs.read_bytes())

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return path.read_bytes()

    def find(self, entry, kind="final"):
        return next(row for row in self.manifest["graphs"] if (row["entry"], row["kind"]) == (entry, kind))

    def run_match(self, *, variant="new", exit_code=0):
        result = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT),
                                 "--snapshot", str(self.snapshot.relative_to(self.work)),
                                 "--graphs", str(self.graphs.with_name(variant + ".json").relative_to(self.work))],
                                cwd=self.work, capture_output=True, encoding="utf-8", timeout=135)
        self.assertEqual(result.returncode, exit_code, result.stderr)
        report = json.loads(result.stdout)
        self.assertIs(report["complete"], exit_code == 0)
        if exit_code == 0:
            self.assertEqual(result.stderr, "")
        else:
            self.assertTrue(result.stderr)
        coverage = {(row["entry"], row["kind"]): row for row in report["graphs"]}
        return report, coverage, result.stderr

    def test_old_and_new_selected_graphs_match_exact_advisory_records(self):
        consumer = "consumer", "final"
        core_package = {"id": "Fixture.Shared", "version": "6.0.0", "path": ["Fixture.Core", "Fixture.Shared/6.0.0"],
                        "upstreamStatus": "not-required"}
        for variant, version, consumer_count in (("old", "2.0.0", 1), ("new", "3.0.0", 3)):
            with self.subTest(variant=variant):
                report, graphs, _ = self.run_match(variant=variant)
                snapshot = report["snapshot"]
                self.assertEqual((snapshot["round"], snapshot["packageIds"], snapshot["records"]),
                                 ("consumer-graph-fixture", 4, 7))
                self.assertEqual(snapshot["manifestSha256"], sha256(self.snapshot.read_bytes()).hexdigest())
                manifest_path = self.graphs.with_name(variant + ".json")
                self.assertEqual(report["graphManifest"]["sha256"], sha256(manifest_path.read_bytes()).hexdigest())
                manifest_rows = json.loads(manifest_path.read_bytes())["graphs"]
                self.assertEqual(len(report["graphs"]), 5)
                for row in manifest_rows:
                    graph = graphs[row["entry"], row["kind"]]
                    self.assertTrue(graph["complete"])
                    self.assertEqual(graph["errors"], [])
                    self.assertNotIn("packageCount", graph)
                    for field in ("project", "tfm", "rid", "target", "stage", "path", "sha256", "bytes"):
                        self.assertEqual(graph[field], row[field])

                graph = graphs[consumer]
                self.assertEqual((graph["actualMatchCount"], graph["upstreamMatchCount"]), (consumer_count, 1))
                paths = {item["id"]: item["path"] for item in graph["packages"]}
                linked = ["Fixture.Consumer", "Fixture.Parent/1.0.0", "Fixture.MultiRange/" + version]
                mapper = ["Fixture.Consumer", "Du.Fixture.Mapper/2.0.0"]
                self.assertEqual(paths, {"Fixture.Parent": linked[:2], "Fixture.MultiRange": linked,
                                         "Du.Fixture.Mapper": mapper})
                expected = {
                    ("actual", "Du.Fixture.Mapper", "2.0.0", "/mapper-package", "[2.0.0]", 1, tuple(mapper)),
                    ("upstream", "Fixture.Mapper", "1.0.0", "/mapper-upstream", "[1.0.0]", 3, tuple(mapper)),
                }
                if variant == "new":
                    expected.update({
                        ("actual", "Fixture.MultiRange", "3.0.0", "/multi", "[3.0.0, 3.5.0)", 2, tuple(linked)),
                        ("actual", "Fixture.MultiRange", "3.0.0", "/closed-upper", "(2.0.0, 3.0.0]", 1, tuple(linked)),
                    })
                actual = {(hit["identity"], hit["packageId"], hit["version"],
                           hit["url"].removeprefix("https://advisories.example.invalid"), hit["range"],
                           hit["severity"], tuple(hit["path"])) for hit in graph["matches"]}
                self.assertEqual(actual, expected)
                upstream = next(hit for hit in graph["matches"] if hit["identity"] == "upstream")
                self.assertEqual((upstream["actualId"], upstream["actualVersion"]), ("Du.Fixture.Mapper", "2.0.0"))
                self.assertEqual(upstream["upstream"], self.manifest["mappings"][0])
                for entry in ("host", "job"):
                    final = graphs[entry, "final"]
                    core = graphs[entry, "subgraph"]
                    self.assertEqual((final["actualMatchCount"], final["upstreamMatchCount"], final["matches"]),
                                     (0, 0, []))
                    self.assertEqual(final["packages"], [{"id": "Fixture.Shared", "version": "9.0.0",
                                                          "path": [final["project"], "Fixture.Shared/9.0.0"],
                                                          "upstreamStatus": "not-required"}])
                    self.assertEqual((core["actualMatchCount"], core["upstreamMatchCount"]), (1, 0))
                    self.assertEqual(core["packages"], [core_package])
                    hit, = core["matches"]
                    self.assertEqual((hit["url"], hit["range"], hit["severity"], hit["path"]),
                                     ("https://advisories.example.invalid/shared", "(, 6.0.0]", 2,
                                      core_package["path"]))

    def test_explicit_package_count_accepts_selected_packages_and_zero(self):
        self.find("consumer")["packageCount"] = 3
        host = self.find("host")
        path = self.graphs.parent / host["path"]
        assets = json.loads(path.read_bytes())
        nodes = assets["targets"][host["target"]]
        del nodes["Fixture.Shared/9.0.0"]
        del nodes["Fixture.Core/1.0.0"]["dependencies"]
        del assets["project"]["frameworks"][host["tfm"]]["dependencies"]
        content = self.write(path, assets)
        host.update(bytes=len(content), sha256=sha256(content).hexdigest(), packageCount=0)
        self.write(self.graphs, self.manifest)

        _, graphs, _ = self.run_match()
        consumer = graphs["consumer", "final"]
        self.assertIs(consumer["graphVerified"], True)
        self.assertEqual((consumer["packageCount"], len(consumer["packages"])), (3, 3))
        final = graphs["host", "final"]
        self.assertIs(final["complete"], True)
        self.assertIs(final["graphVerified"], True)
        self.assertEqual((final["packageCount"], final["packages"]), (0, []))
        self.assertEqual((final["actualMatchCount"], final["upstreamMatchCount"]), (0, 0))

    def test_mismatched_or_invalid_package_count_is_reported_by_graph(self):
        _, original, _ = self.run_match()
        target = "host", "subgraph"
        host = self.find(*target)
        host["stage"] = "baseline"
        cases = (("mismatch", 99, "packageCount 不符"),
                 ("zero-mismatch", 0, "packageCount 不符"),
                 ("negative", -1, "packageCount 须为非负整数"),
                 ("boolean", True, "packageCount 须为非负整数"),
                 ("float", 1.0, "packageCount 须为非负整数"),
                 ("text", "1", "packageCount 须为非负整数"),
                 ("null", None, "packageCount 须为非负整数"))
        for case, count, reason in cases:
            with self.subTest(case=case):
                host["packageCount"] = count
                self.write(self.graphs, self.manifest)
                report, graphs, stderr = self.run_match(exit_code=1)
                self.assertIs(report["snapshotComplete"], True)
                self.assertEqual(report["errors"], [])
                graph = graphs.pop(target)
                self.assertEqual(graphs, {key: row for key, row in original.items() if key != target})
                self.assertIs(graph["complete"], False)
                self.assertIs(graph["graphVerified"], False)
                self.assertIsNone(graph["actualMatchCount"])
                self.assertIsNone(graph["upstreamMatchCount"])
                self.assertEqual(graph["matches"], [])
                self.assertIs(type(graph["packageCount"]), type(count))
                self.assertEqual(graph["packageCount"], count)
                error, = graph["errors"]
                for detail in ("entry='host'", "stage='baseline'", "kind='subgraph'", "target='net10.0'",
                               reason, f"登记 {count!r}，实算 1"):
                    self.assertIn(detail, error)
                self.assertIn(error, stderr)

    def test_missing_corrupt_and_wrong_project_files_cannot_be_zero_hit(self):
        host = self.find("host")
        path = self.graphs.parent / host["path"]
        original = path.read_bytes()
        wrong_project = (self.graphs.parent / self.find("job")["path"]).read_bytes()
        for case in ("missing", "corrupt", "swapped"):
            with self.subTest(case=case):
                path.write_bytes(original)
                diagnosis = ["Fixture.Host", host["path"]]
                if case == "missing":
                    path.unlink()
                    diagnosis.append("缺少文件")
                elif case == "corrupt":
                    path.write_bytes(original.replace(b"Fixture.Host", b"Fixture.Test"))
                    diagnosis.append("SHA-256 不符")
                else:
                    path.write_bytes(wrong_project)
                    host.update(bytes=len(wrong_project), sha256=sha256(wrong_project).hexdigest())
                    self.write(self.graphs, self.manifest)
                    diagnosis.extend(("根项目与清单不符", "Fixture.Job"))
                _, graphs, stderr = self.run_match(exit_code=1)
                final = graphs["host", "final"]
                self.assertFalse(final["graphVerified"])
                self.assertIsNone(final["actualMatchCount"])
                self.assertIsNone(final["upstreamMatchCount"])
                for detail in diagnosis:
                    self.assertIn(detail, final["errors"][0])
                    self.assertIn(detail, stderr)
                self.assertEqual(graphs["host", "subgraph"]["actualMatchCount"], 1)
                self.assertEqual(graphs["job", "final"]["actualMatchCount"], 0)

    def test_unverifiable_upstream_preserves_actual_match_and_unknown_count(self):
        mapper = self.manifest["mappings"][0]
        source = self.graphs.parent / mapper["source"]["path"]
        original = source.read_bytes()
        for case in ("missing-source", "wrong-source", "missing-mapping"):
            with self.subTest(case=case):
                source.write_bytes(original)
                if case == "missing-source":
                    source.unlink()
                    diagnosis = "缺少文件"
                elif case == "wrong-source":
                    evidence = json.loads(original)
                    evidence["mappings"][0]["upstreamVersion"] = "3.0.0"
                    mapper["source"]["sha256"] = sha256(self.write(source, evidence)).hexdigest()
                    diagnosis = "五个映射字段一致"
                else:
                    self.manifest["mappings"] = []
                    diagnosis = "缺少所需的上游映射"
                self.write(self.graphs, self.manifest)
                _, graphs, stderr = self.run_match(exit_code=1)
                consumer = graphs["consumer", "final"]
                self.assertTrue(consumer["graphVerified"])
                self.assertFalse(consumer["complete"])
                self.assertEqual(consumer["actualMatchCount"], 3)
                self.assertIsNone(consumer["upstreamMatchCount"])
                self.assertIn("Du.Fixture.Mapper 2.0.0", stderr)
                self.assertIn(diagnosis, stderr)
                self.assertEqual(consumer["packages"][0]["upstreamStatus"], "unknown")
                self.assertEqual({hit["identity"] for hit in consumer["matches"]}, {"actual"})
                self.assertIn("https://advisories.example.invalid/mapper-package",
                              {hit["url"] for hit in consumer["matches"]})

    def test_rid_target_uses_reachable_edges_and_preserves_stage(self):
        consumer = self.find("consumer")
        consumer.update(rid="osx-arm64", target="net10.0/osx-arm64", stage="upgrade", packageCount=3)
        path = self.graphs.parent / consumer["path"]
        original = json.loads(path.read_bytes())
        base_nodes = original["targets"]["net10.0"]
        target_nodes = dict(base_nodes)
        old_node = "Fixture.MultiRange/2.0.0"
        new_node = "Fixture.MultiRange/3.0.0"
        base_nodes[old_node] = base_nodes.pop(new_node)
        original["libraries"][old_node] = original["libraries"][new_node]
        original["targets"][consumer["target"]] = target_nodes
        for case in ("selected", "dangling", "unreachable"):
            with self.subTest(case=case):
                data = json.loads(json.dumps(original))
                nodes = data["targets"][consumer["target"]]
                if case == "dangling":
                    del nodes[new_node]
                elif case == "unreachable":
                    del nodes["Fixture.Parent/1.0.0"]["dependencies"]
                content = self.write(path, data)
                consumer.update(bytes=len(content), sha256=sha256(content).hexdigest())
                self.write(self.graphs, self.manifest)
                _, rows, stderr = self.run_match(exit_code=int(case != "selected"))
                final = rows["consumer", "final"]
                self.assertEqual(final["stage"], "upgrade")
                self.assertEqual(final["target"], "net10.0/osx-arm64")
                if case == "selected":
                    self.assertEqual(final["actualMatchCount"], 3)
                    self.assertEqual({hit["version"] for hit in final["matches"]
                                      if hit["actualId"] == "Fixture.MultiRange"}, {"3.0.0"})
                    self.assertTrue(all(new_node in hit["path"] for hit in final["matches"]
                                        if hit["actualId"] == "Fixture.MultiRange"))
                else:
                    self.assertIsNone(final["actualMatchCount"])
                    self.assertIn({"dangling": "依赖 'Fixture.MultiRange'", "unreachable": "不可达"}[case], stderr)
                    self.assertIn("net10.0/osx-arm64", stderr)

    def test_invalid_range_in_unconsumed_package_invalidates_full_snapshot(self):
        manifest = json.loads(self.snapshot.read_bytes())
        update = next(page for page in manifest["pages"] if page["name"] == "update")
        page = self.snapshot.parent / update["path"]
        payload = json.loads(page.read_bytes())
        payload["Fixture.Unconsumed"] = [{"url": "https://advisories.example.invalid/invalid",
                                          "versions": "[not-a-version)", "severity": 3}]
        update["sha256"] = sha256(self.write(page, payload)).hexdigest()
        self.write(self.snapshot, manifest)
        report, rows, stderr = self.run_match(exit_code=1)
        self.assertFalse(report["snapshotComplete"])
        self.assertIn("consumer-graph-fixture", stderr)
        self.assertIn("fixture.unconsumed", stderr)
        self.assertIn("/invalid", stderr)
        self.assertIn("[not-a-version)", stderr)
        self.assertEqual(rows["consumer", "final"]["actualMatchCount"], 3)


if __name__ == "__main__":
    unittest.main()
