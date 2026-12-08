"""同一入口两代还原图比较的命令行回归。"""

from collections import Counter
from hashlib import sha256
from io import DEFAULT_BUFFER_SIZE
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().parents[1] / "compare_r5_consumer_restore_graphs.py"
PROJECT = "Northwind.调度.Web.Host"


class R5ConsumerRestoreComparisonTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory(prefix="r5 restore comparison ")))

    @staticmethod
    def graph(target, *, project=PROJECT, nodes=None, direct=None, project_packages=None):
        tfm, _, rid = target.partition("/")
        packages = {"Du.Abp/10.5.4": {}, **(nodes or {})}
        libraries = {node: {"type": "package"} for node in packages}
        selected = {node: {"type": "package", "dependencies": deps} for node, deps in packages.items()}
        references = {}
        if project_packages is not None:
            selected["Dispatch.Shared/1.0.0"] = {"type": "project", "dependencies": project_packages}
            libraries["Dispatch.Shared/1.0.0"] = {"type": "project", "msbuildProject": "../Shared/Shared.csproj"}
            references["/app/Shared/Shared.csproj"] = {"projectPath": "/app/Shared/Shared.csproj"}
        root = f"/app/{project}/{project}.csproj"
        dependencies = {"Du.Abp": "[10.5.4]", **(direct or {})}
        assets = {
            "version": 3, "targets": {target: selected}, "libraries": libraries,
            "project": {
                "restore": {"projectName": project, "projectStyle": "PackageReference", "projectPath": root,
                            "projectUniqueName": root, "frameworks": {tfm: {"projectReferences": references}}},
                "frameworks": {tfm: {"dependencies": {name: {"version": version}
                                                      for name, version in dependencies.items()}}},
            },
        }
        if rid:
            assets["targets"][tfm] = {}
        return assets

    def material(self, name, target, graph=None):
        path = self.directory / f"{name}.project.assets.json"
        content = json.dumps(graph if graph is not None else self.graph(target), ensure_ascii=False).encode("utf-8")
        path.write_bytes(content)
        return path, target, sha256(content).hexdigest()

    @staticmethod
    def arguments(side, material):
        path, target, digest = material
        return [f"--{side}-assets", path.name, f"--{side}-target", target, f"--{side}-assets-sha256", digest]

    def invoke(self, *arguments, isolated=True, env=None, stdout=subprocess.PIPE):
        python_options = ["-I", "-B"] if isolated else ["-B"]
        return subprocess.run([sys.executable, *python_options, str(CLI), "--project", PROJECT, *arguments],
                              cwd=self.directory, stdout=stdout, stderr=subprocess.PIPE, timeout=30, env=env)

    def compare(self, source, destination, exit_code=0, *, env=None):
        result = self.invoke(*self.arguments("from", source), *self.arguments("to", destination),
                             isolated=env is None, env=env)
        self.assertEqual(result.returncode, exit_code, (result.stdout, result.stderr))
        self.assertEqual(result.stderr, b"")
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(report["scope"], "selected-restore-graph")
        self.assertEqual(report["project"], PROJECT)
        self.assertEqual(report["complete"], exit_code == 0)
        for side, (path, target, digest) in (("from", source), ("to", destination)):
            self.assertEqual((report[side]["project"], report[side]["target"]), (PROJECT, target))
            self.assertEqual((report[side]["assets"]["path"], report[side]["assets"]["expectedSha256"]),
                             (path.name, digest.lower()))
        if exit_code:
            self.assertTrue({"rows", "counts"}.isdisjoint(report))
        return report

    def assert_verified_side(self, side, material):
        self.assertTrue(side["complete"])
        self.assertTrue(side["preflightComplete"])
        self.assertEqual(side["graphStatus"], "verified")
        self.assertEqual(side["assets"]["sha256"], material[2].lower())

    def test_package_union_sorts_by_id_preserves_paths_and_recalculates_counts(self):
        before = self.graph("net9.0", nodes={
            "Fixture.Options/01.2.003.0-BETA.1+source": {"fixture.driver": "5.1.6"},
            "Fixture.Driver/5.1.6": {}, "zeta.Removed/1.0.0": {},
        }, direct={"zeta.Removed": "1.0.0"}, project_packages={"Fixture.Options": "1.2.3-beta.1"})
        after = self.graph("net10.0", nodes={
            "alpha.Added/2.0.0": {"FIXTURE.OPTIONS": "1.2.3-beta.1"},
            "fixture.options/1.2.3-beta.1+target": {"Fixture.Driver": "6.1.7"}, "FIXTURE.Driver/6.1.7": {},
        }, direct={"alpha.Added": "2.0.0"})
        source = self.material("from", "net9.0", before)
        destination = self.material("to", "net10.0", after)
        report = self.compare(source, destination, env={**os.environ, "PYTHONIOENCODING": "ascii"})
        self.assert_verified_side(report["from"], source)
        self.assert_verified_side(report["to"], destination)
        rows = report["rows"]
        self.assertEqual([(row["from"] or row["to"])["id"] for row in rows],
                         ["alpha.Added", "Du.Abp", "Fixture.Driver", "Fixture.Options", "zeta.Removed"])
        added, maintained, changed, equivalent, removed = rows
        from_options_path = [PROJECT, "Dispatch.Shared/1.0.0", "Fixture.Options/01.2.003.0-BETA.1+source"]
        to_options_path = [PROJECT, "alpha.Added/2.0.0", "fixture.options/1.2.3-beta.1+target"]
        self.assertEqual((added["status"], added["from"], added["to"]),
                         ("added", None, {"id": "alpha.Added", "version": "2.0.0", "path": to_options_path[:2]}))
        maintained_package = {"id": "Du.Abp", "version": "10.5.4", "path": [PROJECT, "Du.Abp/10.5.4"]}
        self.assertEqual(maintained, {"status": "versionUnchanged", "from": maintained_package,
                                      "to": maintained_package})
        self.assertEqual(changed, {
            "status": "versionChanged",
            "from": {"id": "Fixture.Driver", "version": "5.1.6", "path": [*from_options_path, "Fixture.Driver/5.1.6"]},
            "to": {"id": "FIXTURE.Driver", "version": "6.1.7", "path": [*to_options_path, "FIXTURE.Driver/6.1.7"]},
        })
        self.assertEqual(equivalent, {
            "status": "versionUnchanged",
            "from": {"id": "Fixture.Options", "version": "01.2.003.0-BETA.1+source", "path": from_options_path},
            "to": {"id": "fixture.options", "version": "1.2.3-beta.1+target", "path": to_options_path},
        })
        self.assertEqual(removed, {"status": "removed", "from": {"id": "zeta.Removed", "version": "1.0.0",
                                                               "path": [PROJECT, "zeta.Removed/1.0.0"]}, "to": None})
        recounted = Counter(row["status"] for row in rows)
        recounted.update({side: sum(row[side] is not None for row in rows) for side in ("from", "to")})
        self.assertEqual(report["counts"], recounted)

    def test_valid_nuget_core_components_and_label_forms_keep_original_versions(self):
        versions = {
            "CoreOne": ("1", "1.0.0"),
            "CoreTwo": ("0000000000000000000000000000001.02", "1.2.0"),
            "CoreThree": ("1.2.3+001.01", "1.2.3"),
            "CoreFour": ("1.2.3.000000000000000000000002147483647", "1.2.3.2147483647"),
            "CoreSpaces": ("  0001  .002.03.0  -beta+foo  ", "1.2.3-BETA"),
            "LabelZero": ("1.2.3-a.0", "1.2.3-A.0+test"),
            "LabelMixed": ("1.2.3-01a", "1.2.3-01A"),
            "LabelLarge": ("1.2.3-18446744073709551616", "1.2.3-18446744073709551616+abc"),
        }
        materials = []
        for index, (side, target) in enumerate((("from", "net9.0"), ("to", "net10.0"))):
            nodes = {f"{package}/{pair[index]}": {} for package, pair in versions.items()}
            direct = dict.fromkeys(versions, "1.0.0")
            materials.append(self.material(side, target, self.graph(target, nodes=nodes, direct=direct)))
        report = self.compare(*materials)
        rows = {row["from"]["id"]: row for row in report["rows"]}
        for package, expected in versions.items():
            with self.subTest(case=package):
                row = rows[package]
                self.assertEqual(row["status"], "versionUnchanged")
                self.assertEqual(tuple(row[side]["version"] for side in ("from", "to")), expected)

    def test_invalid_nuget_versions_fail_their_side_even_if_the_package_is_unmatched(self):
        package = "Fixture.Options"
        for case, failed_side, bad_version, other_version in (
            ("original-misclassification", "from", "01.2.003.0-BETA.01+source", "1.2.3-beta.1+target"),
            ("destination-only-leading-zero", "to", "1.2.3-00", None),
            ("source-only-core-overflow", "from", "2147483648", None),
            ("destination-only-padded-overflow", "to", "1.2.3.000000000000000000000002147483648", None),
            ("source-only-extra-component", "from", "1.2.3.4.5", None),
        ):
            with self.subTest(case=case):
                materials = {}
                for side, target in (("from", "net9.0"), ("to", "net10.0")):
                    version = bad_version if side == failed_side else other_version
                    nodes = {f"{package}/{version}": {}} if version is not None else {}
                    direct = {package: "1.0.0"} if nodes else {}
                    materials[side] = self.material(side, target, self.graph(target, nodes=nodes, direct=direct))
                report = self.compare(materials["from"], materials["to"], 1)
                self.assertTrue(report[failed_side]["preflightComplete"])
                self.assertFalse(report[failed_side]["complete"])
                diagnostic, = report[failed_side]["errors"]
                self.assertIn(f"包 {package!r} 的解析版本 {bad_version!r}", diagnostic)
                self.assertIn(repr([PROJECT, f"{package}/{bad_version}"]), diagnostic)
                other_side = "to" if failed_side == "from" else "from"
                self.assert_verified_side(report[other_side], materials[other_side])

    def test_closed_stdout_pipe_exits_one_on_buffered_flush_and_large_writes(self):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        for size in ("small", "large"):
            for expected_exit in (0, 1):
                with self.subTest(size=size, expected_exit=expected_exit):
                    direct = {f"Fixture.Package{i:03}": "1.0.0" for i in range(700)} if size == "large" else {}
                    nodes = {f"{name}/1.0.0": {} for name in direct}
                    target = "net10.0"
                    graph = self.graph(target, nodes=nodes, direct=direct)
                    if expected_exit:
                        message = "x" * (3 * DEFAULT_BUFFER_SIZE if size == "large" else 1)
                        graph["logs"] = [{"level": "Error", "code": "NU1101", "message": message}]
                    source = self.material("from", "net9.0")
                    destination = self.material("to", target, graph)
                    args = [*self.arguments("from", source), *self.arguments("to", destination)]
                    baseline = self.invoke(*args)
                    self.assertEqual((baseline.returncode, baseline.stderr), (expected_exit, b""))
                    if size == "small":
                        self.assertLess(len(baseline.stdout), DEFAULT_BUFFER_SIZE)
                    else:
                        self.assertGreater(len(baseline.stdout), DEFAULT_BUFFER_SIZE)
                    read, write = os.pipe()
                    os.close(read)
                    with os.fdopen(write, "wb") as pipe:
                        process = self.invoke(*args, stdout=pipe, isolated=False, env=env)
                    self.assertEqual(process.returncode, 1, process.stderr)
                    self.assertIn("比较报告写出失败".encode("utf-8"), process.stderr)
                    self.assertNotIn(b"Traceback", process.stderr)
                    self.assertNotIn(b"Exception ignored", process.stderr)

    def test_same_explicit_rid_selects_that_target_and_accepts_zero_changes(self):
        source = self.material("from", "net9.0/osx-arm64")
        destination = self.material("to", "net10.0/osx-arm64")
        report = self.compare(source, destination)
        self.assertEqual((report["from"]["rid"], report["to"]["rid"]), ("osx-arm64", "osx-arm64"))
        self.assertEqual(report["counts"], {"from": 1, "to": 1, "added": 0, "removed": 0, "versionChanged": 0,
                                            "versionUnchanged": 1})
        self.assertEqual(report["rows"][0]["status"], "versionUnchanged")

    def test_wrong_project_with_correct_digest_leaves_other_side_verified(self):
        source = self.material("from", "net9.0")
        wrong_project = "Northwind.调度.Migrator"
        destination = self.material("to", "net10.0", self.graph("net10.0", project=wrong_project))
        report = self.compare(source, destination, 1)
        self.assert_verified_side(report["from"], source)
        self.assertEqual(report["to"]["assets"]["sha256"], destination[2])
        self.assertFalse(report["to"]["complete"])
        self.assertIn(wrong_project, report["to"]["errors"][0])
        self.assertIn("根项目", report["to"]["errors"][0])

    def test_reversed_migration_reports_expected_framework_for_each_side(self):
        source = self.material("from", "net10.0")
        destination = self.material("to", "net9.0")
        report = self.compare(source, destination, 1)
        for side, expected in (("from", "net9.0"), ("to", "net10.0")):
            self.assertTrue(report[side]["preflightComplete"])
            self.assertFalse(report[side]["complete"])
            self.assertIn(f"迁移方向要求 {expected}", report[side]["errors"][0])

    def test_different_rid_targets_report_both_selections(self):
        source = self.material("from", "net9.0/osx-arm64")
        for case, target in (("distinct", "net10.0/linux-arm64"), ("omitted", "net10.0")):
            with self.subTest(case=case):
                destination = self.material("to", target)
                report = self.compare(source, destination, 1)
                self.assert_verified_side(report["from"], source)
                self.assert_verified_side(report["to"], destination)
                self.assertIn("RID", report["errors"][0])
                self.assertIn(source[1], report["errors"][0])
                self.assertIn(target, report["errors"][0])

    def test_wrong_full_target_with_correct_digest_does_not_fall_back(self):
        source = self.material("from", "net9.0/osx-arm64")
        destination = self.material("to", "net10.0/osx-arm64", self.graph("net10.0"))
        report = self.compare(source, destination, 1)
        self.assert_verified_side(report["from"], source)
        self.assertEqual(report["to"]["assets"]["sha256"], destination[2])
        self.assertIn("缺少指定目标 'net10.0/osx-arm64'", report["to"]["errors"][0])

    def test_missing_or_changed_source_keeps_other_side_and_restoration_repeats_rows(self):
        source = self.material("from", "net9.0")
        destination = self.material("to", "net10.0")
        initial = self.compare(source, destination)
        content = source[0].read_bytes()
        source[0].unlink()
        missing = self.compare(source, destination, 1)
        self.assert_verified_side(missing["to"], destination)
        self.assertIsNone(missing["from"]["assets"]["sha256"])
        self.assertIn(source[0].name, missing["from"]["assets"]["errors"][0])

        changed_content = content.replace(b'"version": 3', b'"version": 4', 1)
        self.assertEqual(sum(left != right for left, right in zip(content, changed_content)), 1)
        source[0].write_bytes(changed_content)
        mismatch = self.compare(source, destination, 1)
        self.assert_verified_side(mismatch["to"], destination)
        self.assertEqual(mismatch["from"]["assets"]["sha256"], sha256(changed_content).hexdigest())
        self.assertIn("SHA-256 不符", mismatch["from"]["assets"]["errors"][0])

        source[0].write_bytes(content)
        self.assertEqual(self.compare(source, destination), initial)

    def test_anchored_failed_graph_keeps_original_diagnostic_and_valid_source(self):
        source = self.material("from", "net9.0")
        bad_package = "Fixture.Options/1.2.3-01"
        invalid = self.graph("net10.0", nodes={bad_package: {}}, direct={"Fixture.Options": "1.2.3"})
        diagnostic = {"code": "NU1605", "level": "Warning", "libraryId": "Du.Abp", "message": "Du.Abp 版本下降",
                      "targetGraphs": ["net10.0"]}
        invalid["logs"] = [diagnostic]
        destination = self.material("to", "net10.0", invalid)
        report = self.compare(source, destination, 1)
        self.assert_verified_side(report["from"], source)
        self.assertEqual(report["to"]["assets"]["sha256"], destination[2])
        self.assertEqual(report["to"]["graphStatus"], "unverified")
        failure, = report["to"]["diagnostics"]
        self.assertEqual(failure["original"], diagnostic)
        self.assertTrue(failure["blocking"])
        self.assertEqual(failure["paths"], [[PROJECT, "Du.Abp/10.5.4"]])
        self.assertIn(bad_package, report["to"]["errors"][0])

    def test_maintenance_mismatch_keeps_package_and_reference_diagnostics(self):
        source = self.material("from", "net9.0")
        invalid = self.graph("net10.0")
        for container in (invalid["targets"]["net10.0"], invalid["libraries"]):
            container["Du.Abp/10.5.3"] = container.pop("Du.Abp/10.5.4")
        destination = self.material("to", "net10.0", invalid)
        report = self.compare(source, destination, 1)
        self.assert_verified_side(report["from"], source)
        self.assertEqual(report["to"]["graphStatus"], "maintenance-mismatch")
        package, = report["to"]["packageErrors"]
        self.assertEqual((package["id"], package["version"], package["expectedVersion"], package["path"]),
                         ("Du.Abp", "10.5.3", "10.5.4", [PROJECT, "Du.Abp/10.5.3"]))
        edge, = report["to"]["referenceErrors"]
        self.assertEqual((edge["constraintStatus"], edge["path"]), ("mismatch", package["path"]))

    def test_unparseable_third_party_version_cannot_be_reported_as_equal(self):
        source = self.material("from", "net9.0", self.graph("net9.0", nodes={"Fixture.Options/not-version": {}},
                                                           direct={"Fixture.Options": "1.0.0"}))
        destination = self.material("to", "net10.0")
        report = self.compare(source, destination, 1)
        self.assert_verified_side(report["to"], destination)
        self.assertTrue(report["from"]["preflightComplete"])
        self.assertIn("Fixture.Options/not-version", report["from"]["errors"][0])

    def test_both_digest_arguments_are_required_and_malformed_digest_exits_two(self):
        source = self.arguments("from", self.material("from", "net9.0"))
        destination = self.arguments("to", self.material("to", "net10.0"))
        for case, args, field in (("missing-source", [*source[:-2], *destination], b"--from-assets-sha256"),
                                  ("missing-destination", [*source, *destination[:-2]], b"--to-assets-sha256"),
                                  ("invalid-source", [*source[:-1], "bad", *destination], b"--from-assets-sha256")):
            with self.subTest(case=case):
                result = self.invoke(*args)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertIn(field, result.stderr)


if __name__ == "__main__":
    unittest.main()
