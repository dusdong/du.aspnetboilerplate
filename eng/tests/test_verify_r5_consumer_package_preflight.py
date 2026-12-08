"""采用方包图命令的定向回归。"""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ENG = Path(__file__).resolve().parents[1]
CLI = ENG / "verify_r5_consumer_package_preflight.py"
TABLES = ENG.parent / "docs/maintenance/r5-webhook-public-evidence"
PROJECT = "Northwind.Dispatch.Job"


class R5ConsumerPackageGraphTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory(prefix="r5 consumer graph ")))
        self.assets = self.directory / "external.project.assets.json"

    def graph(self, nodes, *, direct=None, project_ref=None, tfm="net10.0"):
        libraries = {name: {"type": "package"} for name in nodes}
        targets = {name: {"type": "package", "dependencies": deps} for name, deps in nodes.items()}
        references = {}
        if project_ref is not None:
            targets["Dispatch.Shared/1.0.0"] = {"type": "project", "dependencies": project_ref}
            libraries["Dispatch.Shared/1.0.0"] = {"type": "project", "msbuildProject": "../Dispatch.Shared/Shared.csproj"}
            path = "/app/Dispatch.Shared/Shared.csproj"
            references[path] = {"projectPath": path}
        root = f"/app/{PROJECT}/Dispatch.csproj"
        return {
            "version": 3,
            "targets": {tfm: targets},
            "libraries": libraries,
            "project": {
                "restore": {"projectName": PROJECT, "projectStyle": "PackageReference", "projectPath": root,
                            "projectUniqueName": root, "frameworks": {tfm: {"projectReferences": references}}},
                "frameworks": {tfm: {"dependencies": {key: {"version": version, "target": "Package"}
                                                      for key, version in (direct or {}).items()}}},
            },
        }

    def collection(self, version="14.0.1", *, direct_engine=False):
        roots = {"Du.AutoMapper.Collection": "[11.0.1, 11.0.1]"}
        if direct_engine:
            roots["Du.AutoMapper"] = f"[{version}]"
        return self.graph({"Du.AutoMapper.Collection/11.0.1": {"Du.AutoMapper": "[14.0.1]"},
                           f"Du.AutoMapper/{version}": {"fixture.Options": "8.0.0"},
                           "fixture.Options/8.0.0": {}}, direct=roots)

    def invoke(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", str(CLI), *args], cwd=self.directory,
                              capture_output=True, encoding="utf-8", timeout=30)

    def run_graph(self, data, exit_code=0, *, project=PROJECT, target="net10.0", extra=()):
        if data is not None:
            self.assets.write_text(json.dumps(data), encoding="utf-8")
        process = self.invoke("graph", "--assets", self.assets.name, "--project", project, "--target", target, *extra)
        self.assertEqual(process.returncode, exit_code, (process.stdout, process.stderr))
        self.assertEqual(process.stderr, "")
        report = json.loads(process.stdout)
        self.assertEqual((report["project"], report["target"], report["complete"]),
                         (project, target, exit_code == 0))
        return report

    @staticmethod
    def package(report, name):
        return next(package for package in report["packages"] if package["id"] == name)

    def test_explicit_tfm_rid_and_project_reference_with_case_insensitive_package_identity(self):
        data = self.graph({"du.abp.web.common/10.5.1": {"DU.ABP": "10.5.1"}, "DU.Abp/10.5.4": {},
                           "Abp.Custom.Plugin/7.0.0": {}},
                          project_ref={"Du.Abp.Web.Common": "[10.5.1]", "Abp.Custom.Plugin": "7.0.0"})
        data["libraries"]["Du.Abp.Web.Common/10.5.1"] = data["libraries"].pop("du.abp.web.common/10.5.1")
        data["targets"]["net10.0/osx-arm64"] = deepcopy(data["targets"]["net10.0"])
        data["targets"]["net10.0"]["du.abp.web.common/10.5.1"]["dependencies"]["DU.ABP"] = "[10.5.1]"
        base = self.run_graph(data, 1)
        self.assertEqual(base["graphStatus"], "maintenance-mismatch")
        rid = self.run_graph(data, target="net10.0/osx-arm64")
        self.assertEqual((rid["tfm"], rid["rid"], rid["maintenancePackageCount"]), ("net10.0", "osx-arm64", 2))
        path = [PROJECT, "Dispatch.Shared/1.0.0", "du.abp.web.common/10.5.1", "DU.Abp/10.5.4"]
        web = self.package(rid, "du.abp.web.common")
        self.assertEqual(self.package(rid, "DU.Abp")["path"], path)
        self.assertEqual(web["expectedId"], "Du.Abp.Web.Common")
        edge, = web["maintenanceEdges"]
        self.assertEqual((edge["path"], edge["expectedConstraint"], edge["constraintKind"],
                          edge["resolvedVersion"], edge["status"]), (path, "10.5.1", "minimum", "10.5.4", "verified"))
        self.assertEqual(rid["projects"], [{"node": "Dispatch.Shared/1.0.0", "path": path[:2]}])
        self.assertEqual(self.package(rid, "Abp.Custom.Plugin")["classification"], "third-party")
        net9 = self.graph({"Du.Abp/10.5.4": {}}, direct={"Du.Abp": "[10.5.4]"}, tfm="net9.0")
        self.assertEqual(self.package(self.run_graph(net9, target="net9.0"), "Du.Abp")["dependencyGroup"], "net9.0")

    def test_collection_checks_the_small_closure_and_uses_net8_dependency_group(self):
        report = self.run_graph(self.collection())
        self.assertEqual(report["maintenancePackageCount"], 2)
        self.assertEqual(report["release"]["baselinePackageCount"], 13)
        self.assertEqual(len(report["release"]["packages"]), 13)
        self.assertTrue(report["release"]["complete"])
        collection = self.package(report, "Du.AutoMapper.Collection")
        self.assertEqual(collection["dependencyGroup"], "net8.0")
        edge, = collection["maintenanceEdges"]
        self.assertEqual((edge["path"], edge["expectedConstraint"], edge["status"]),
                         ([PROJECT, "Du.AutoMapper.Collection/11.0.1", "Du.AutoMapper/14.0.1"], "[14.0.1]", "verified"))
        self.assertIsNone(self.package(report, "fixture.Options")["expectedVersion"])

    def test_no_applicable_packages_and_standalone_direct_engine_are_distinct(self):
        none = self.graph({"Du.Abp.Custom/3.0.0": {}}, direct={"Du.Abp.Custom": "3.0.0"})
        self.assertEqual(self.run_graph(none, 1)["graphStatus"], "no-applicable-packages")
        standalone = self.graph({"Du.AutoMapper/14.0.2": {}, "fixture.Options/8.0.0": {}},
                                direct={"Du.AutoMapper": "[14.0.2]", "fixture.Options": "8.0.0"})
        report = self.run_graph(standalone, 1)
        self.assertEqual(report["graphStatus"], "standalone-automapper-14.0.2")
        mapper = self.package(report, "Du.AutoMapper")
        self.assertEqual((mapper["version"], mapper["expectedVersion"], mapper["path"]),
                         ("14.0.2", "14.0.1", [PROJECT, "Du.AutoMapper/14.0.2"]))
        transitive = self.graph({"Du.AutoMapper/14.0.2": {}}, project_ref={"Du.AutoMapper": "[14.0.2]"})
        self.assertEqual(self.run_graph(transitive, 1)["graphStatus"], "maintenance-mismatch")

    def test_old_ids_mixed_versions_and_historical_adapter_edge(self):
        data = self.collection()
        target = data["targets"]["net10.0"]
        framework = data["project"]["frameworks"]["net10.0"]["dependencies"]
        for name in ("Abp", "ABP.AspNetCore", "AutoMapper", "AutoMapper.Collection"):
            key = f"{name}/1.0.0"
            target[key] = {"type": "package"}
            data["libraries"][key] = {"type": "package"}
            framework[name] = {"version": "[1.0.0]"}
        mixed = self.run_graph(data, 1)
        self.assertEqual(mixed["graphStatus"], "maintenance-mismatch")
        for name in ("Abp", "ABP.AspNetCore", "AutoMapper", "AutoMapper.Collection"):
            old = self.package(mixed, name)
            self.assertEqual((old["classification"], old["path"]), ("legacy", [PROJECT, f"{name}/1.0.0"]))
        old_only = self.graph({"Abp/9.1.0": {}}, direct={"Abp": "9.1.0"})
        self.assertEqual(self.run_graph(old_only, 1)["graphStatus"], "legacy-packages")
        historical = self.graph({"Du.Abp/10.5.4": {}, "Du.Abp.AutoMapper/10.5.2": {
            "Du.Abp": "[10.5.1]", "Du.AutoMapper": "[14.0.1]", "Du.AutoMapper.Collection": "[11.0.1]"},
            "Du.AutoMapper/14.0.1": {}, "Du.AutoMapper.Collection/11.0.1": {"Du.AutoMapper": "[14.0.1]"}},
            direct={"Du.Abp.AutoMapper": "[10.5.2]"})
        report = self.run_graph(historical, 1)
        adapter = self.package(report, "Du.Abp.AutoMapper")
        core = next(edge for edge in adapter["maintenanceEdges"] if edge["id"] == "Du.Abp")
        self.assertEqual((adapter["expectedVersion"], adapter["dependencyBasis"], core["expectedConstraint"],
                          core["resolvedVersion"], core["status"]),
                         ("10.5.4", "historical-adapter-10.5.2", "[10.5.1]", "10.5.4", "mismatch"))

    def test_exact_adapter_and_collection_edges_remain_visible_when_engine_is_direct(self):
        data = self.graph({"Du.Abp/10.5.4": {}, "Du.Abp.AutoMapper/10.5.4": {
            "Du.Abp": "[10.5.4, 10.5.4]", "Du.AutoMapper": "[14.0.1]", "Du.AutoMapper.Collection": "[11.0.1]"},
            "Du.AutoMapper/14.0.2": {}, "Du.AutoMapper.Collection/11.0.1": {"Du.AutoMapper": "[14.0.1]"}},
            direct={"Du.AutoMapper": "[14.0.2]", "Du.AutoMapper.Collection": "[11.0.1]"},
            project_ref={"Du.Abp.AutoMapper": "[10.5.4]"})
        report = self.run_graph(data, 1)
        self.assertEqual(self.package(report, "Du.AutoMapper")["path"], [PROJECT, "Du.AutoMapper/14.0.2"])
        wanted = {"Du.Abp.AutoMapper": [PROJECT, "Dispatch.Shared/1.0.0", "Du.Abp.AutoMapper/10.5.4"],
                  "Du.AutoMapper.Collection": [PROJECT, "Du.AutoMapper.Collection/11.0.1"]}
        for package, path in wanted.items():
            edges = self.package(report, package)["maintenanceEdges"]
            edge = next(edge for edge in edges if edge["id"] == "Du.AutoMapper")
            self.assertEqual((edge["status"], edge["expectedConstraint"], edge["constraintKind"], edge["path"],
                              edge["resolvedVersion"]), ("mismatch", "[14.0.1]", "exact",
                                                        [*path, "Du.AutoMapper/14.0.2"], "14.0.2"))
        core = next(edge for edge in self.package(report, "Du.Abp.AutoMapper")["maintenanceEdges"]
                    if edge["id"] == "Du.Abp")
        self.assertEqual((core["requested"], core["status"]), ("[10.5.4, 10.5.4]", "verified"))

    def test_minimum_is_distinct_from_exact_and_checks_the_resolved_version(self):
        for case, claim, core, expected_exit in (("equivalent", "[10.5.1, )", "10.5.4", 0),
                                                 ("narrowed", "[10.5.1]", "10.5.4", 1),
                                                 ("downgrade", "10.5.1", "10.5.0", 1)):
            with self.subTest(case=case):
                data = self.graph({f"Du.Abp/{core}": {}, "Du.Abp.Web.Common/10.5.1": {"Du.Abp": claim}},
                                  direct={"Du.Abp.Web.Common": "10.5.1"})
                report = self.run_graph(data, expected_exit)
                edge, = self.package(report, "Du.Abp.Web.Common")["maintenanceEdges"]
                self.assertEqual((edge["requested"], edge["expectedConstraint"], edge["constraintKind"],
                                  edge["path"][-1]), (claim, "10.5.1", "minimum", f"Du.Abp/{core}"))
                self.assertEqual(edge["errors"], {"equivalent": [], "narrowed": ["维护依赖声明不符"],
                                                  "downgrade": ["解析版本不满足维护依赖约束"]}[case])

    def test_direct_maintenance_range_checks_both_bounds(self):
        cases = (
            ("closed-lower", "[14.0.1,15.0.0)", True, "interval"),
            ("closed-upper", "(14.0.0,14.0.1]", True, "interval"),
            ("unbounded-lower", "(,14.0.1]", True, "maximum"),
            ("unbounded-upper", "(14.0,)", True, "minimum"),
            ("stable-above-prerelease", "(14.0.1-rc.10,14.0.1]", True, "interval"),
            ("legacy-revision", "[14.0.1.0]", True, "exact"),
            ("outside-lower", "[14.0.2,15.0.0)", False, "interval"),
            ("excluded-lower", "(14.0.1,15.0.0]", False, "interval"),
            ("excluded-upper", "[13.0.0,14.0.1)", False, "interval"),
            ("prerelease-upper", "(,14.0.1-rc.10]", False, "maximum"),
        )
        for case, declared, accepted, kind in cases:
            with self.subTest(case=case):
                data = self.graph({"Du.AutoMapper/14.0.1": {}}, direct={"Du.AutoMapper": declared})
                report = self.run_graph(data, int(not accepted))
                edge, = report["referenceEdges"]
                status = "verified" if accepted else "mismatch"
                self.assertEqual(report["graphStatus"], "verified" if accepted else "maintenance-mismatch")
                self.assertEqual((edge["requested"], edge["constraintKind"], edge["constraintStatus"],
                                  edge["constraintSatisfied"], edge["resolvedVersion"], edge["path"]),
                                 (declared, kind, status, accepted, "14.0.1", [PROJECT, "Du.AutoMapper/14.0.1"]))
                self.assertEqual(bool(edge["errors"]), not accepted)

    def test_all_reachable_maintenance_references_keep_independent_constraints(self):
        data = self.graph({"Du.AutoMapper/14.0.1": {}, "Du.Abp/10.5.4": {}, "Fixture.Parent/1.0.0": {
            "Du.AutoMapper": "[14.0.1]", "Fixture.Child": "[2.0.0]"}, "Fixture.Child/1.0.0": {}},
            direct={"Du.AutoMapper": "[14.0.1]", "Du.Abp": "10.5.4"},
            project_ref={"Du.AutoMapper": "[14.0.1]", "Fixture.Parent": "[1.0.0]"})
        accepted = self.run_graph(data)
        self.assertEqual(accepted["graphStatus"], "verified")
        edges = {tuple(edge["path"]): edge for edge in accepted["referenceEdges"]}
        root = (PROJECT, "Du.AutoMapper/14.0.1")
        project = (PROJECT, "Dispatch.Shared/1.0.0", root[-1])
        indirect = (PROJECT, "Dispatch.Shared/1.0.0", "Fixture.Parent/1.0.0", root[-1])
        self.assertTrue(all(edges[path]["constraintSatisfied"] for path in (root, project, indirect)))
        self.assertNotIn("Fixture.Child", {edge["id"] for edge in accepted["referenceEdges"]})
        for case, source, failed_path in (("project", "Dispatch.Shared/1.0.0", project),
                                          ("third-party-introducer", "Fixture.Parent/1.0.0", indirect)):
            with self.subTest(case=case):
                invalid = deepcopy(data)
                invalid["targets"]["net10.0"][source]["dependencies"]["Du.AutoMapper"] = "[14.0.2]"
                report = self.run_graph(invalid, 1)
                self.assertEqual(report["graphStatus"], "maintenance-mismatch")
                edges = {tuple(edge["path"]): edge for edge in report["referenceEdges"]}
                failed = edges[failed_path]
                self.assertEqual((failed["requested"], failed["resolvedVersion"], failed["constraintSatisfied"],
                                  failed["constraintStatus"]), ("[14.0.2]", "14.0.1", False, "mismatch"))
                for path in {root, project, indirect} - {failed_path}:
                    self.assertTrue(edges[path]["constraintSatisfied"])
                self.assertEqual(self.package(report, "Du.Abp")["version"], "10.5.4")

    def test_unverifiable_maintenance_reference_preserves_other_verified_paths(self):
        data = self.graph({"Du.AutoMapper/14.0.1": {}}, direct={"Du.AutoMapper": "[14.0.1]"},
                          project_ref={"Du.AutoMapper": "[14.*, )]"})
        report = self.run_graph(data, 1)
        self.assertEqual(report["graphStatus"], "unverified")
        direct, project = [edge for edge in report["referenceEdges"] if edge["id"] == "Du.AutoMapper"]
        self.assertEqual(direct["constraintStatus"], "verified")
        self.assertEqual((project["requested"], project["resolvedVersion"], project["path"],
                          project["constraintSatisfied"], project["constraintStatus"]),
                         ("[14.*, )]", "14.0.1", [PROJECT, "Dispatch.Shared/1.0.0", "Du.AutoMapper/14.0.1"],
                          None, "unverified"))
        self.assertTrue(project["errors"])

    def test_nuget_errors_and_conflict_warnings_keep_original_fields_and_conflict_paths(self):
        for case, code, level in (("downgrade-error", "NU1605", "Error"), ("downgrade-warning", "NU1605", "Warning"),
                                  ("constraint-warning", "NU1608", "Warning"), ("version-conflict", "NU1107", "Error")):
            with self.subTest(case=case):
                data = self.collection()
                log = {"code": code, "level": level, "libraryId": "DU.AutoMapper",
                       "message": "Conflict for Du.AutoMapper via Du.AutoMapper.Collection.",
                       "targetGraphs": ["net10.0"]}
                data["logs"] = [log]
                report = self.run_graph(data, 1)
                diagnostic, = report["diagnostics"]
                self.assertEqual((diagnostic["original"], diagnostic["blocking"], diagnostic["pathStatus"]),
                                 (log, True, "found"))
                self.assertIn([PROJECT, "Du.AutoMapper.Collection/11.0.1", "Du.AutoMapper/14.0.1"],
                              diagnostic["paths"])
                self.assertEqual(self.package(report, "Du.AutoMapper")["version"], "14.0.1")
                self.assertEqual(self.package(report, "Du.AutoMapper.Collection")["maintenanceEdges"][0]["status"],
                                 "verified")

    def test_nuget_warning_for_another_framework_does_not_block_or_attach_paths(self):
        data = self.collection()
        data["targets"]["net9.0"] = deepcopy(data["targets"]["net10.0"])
        for container in (data["project"], data["project"]["restore"]):
            frameworks = container["frameworks"]
            frameworks["net9.0"] = deepcopy(frameworks["net10.0"])
        log = {"code": "NU1608", "level": "Warning", "warningLevel": 1, "libraryId": "Du.AutoMapper",
               "message": "Du.AutoMapper version mismatch", "targetGraphs": ["net9.0"]}
        data["logs"] = [log]
        other, = self.run_graph(data)["diagnostics"]
        self.assertEqual(other, {"original": log, "blocking": False, "targetApplicability": "other-target",
                                 "pathStatus": "not-applicable", "paths": []})
        current, = self.run_graph(data, 1, target="net9.0")["diagnostics"]
        self.assertEqual((current["original"], current["blocking"], current["targetApplicability"]),
                         (log, True, "selected-target"))
        self.assertIn([PROJECT, "Du.AutoMapper.Collection/11.0.1", "Du.AutoMapper/14.0.1"], current["paths"])

    def test_nuget_warning_matches_exact_rid_and_accepts_alias_and_legacy_moniker(self):
        data = self.collection()
        for rid in ("osx-arm64", "linux-x64"):
            data["targets"][f"net10.0/{rid}"] = deepcopy(data["targets"]["net10.0"])
        data["project"]["frameworks"]["net10.0"]["targetAlias"] = "consumer-framework"
        for case, names, selected, applicable in (
            ("other-rid", ["net10.0/linux-x64"], "net10.0/osx-arm64", False),
            ("rid-vs-base", ["net10.0/linux-x64"], "net10.0", False),
            ("base-vs-rid", ["net10.0"], "net10.0/osx-arm64", False),
            ("merged-graphs", ["net10.0", "net10.0/linux-x64", "net10.0/osx-arm64"], "net10.0/osx-arm64", True),
            ("alias", ["consumer-framework/osx-arm64"], "net10.0/osx-arm64", True),
            ("legacy", [".NETCoreApp,Version=v10.0/osx-arm64"], "net10.0/osx-arm64", True),
            ("legacy-other-framework", [".NETFramework,Version=v4.7.2"], "net10.0", False),
        ):
            with self.subTest(case=case):
                log = {"code": "NU1608", "level": "Warning", "libraryId": "Du.AutoMapper",
                       "message": "Du.AutoMapper version mismatch", "targetGraphs": names}
                data["logs"] = [log]
                diagnostic, = self.run_graph(data, int(applicable), target=selected)["diagnostics"]
                self.assertEqual((diagnostic["original"], diagnostic["blocking"], diagnostic["targetApplicability"],
                                  diagnostic["pathStatus"], bool(diagnostic["paths"])),
                                 (log, applicable, "selected-target" if applicable else "other-target",
                                  "found" if applicable else "not-applicable", applicable))

    def test_global_and_unknown_scope_nuget_conflict_warnings_do_not_pass(self):
        data = self.collection()
        log = {"code": "NU1608", "level": "Warning", "libraryId": "Du.AutoMapper",
               "message": "Du.AutoMapper version mismatch"}
        for case, fields, applicability, paths in (
            ("omitted", {}, "global", True),
            ("empty", {"targetGraphs": []}, "global", True),
            ("invalid", {"targetGraphs": "net9.0"}, "unverified", False),
            ("unknown-name", {"targetGraphs": ["unmapped-alias"]}, "unverified", False),
        ):
            with self.subTest(case=case):
                original = {**log, **fields}
                data["logs"] = [original]
                diagnostic, = self.run_graph(data, 1)["diagnostics"]
                self.assertEqual((diagnostic["original"], diagnostic["blocking"], diagnostic["targetApplicability"],
                                  bool(diagnostic["paths"])), (original, True, applicability, paths))

    def test_restore_error_for_other_target_still_blocks_without_current_graph_paths(self):
        data = self.collection()
        log = {"code": "NU1107", "level": "Error", "libraryId": "Du.AutoMapper",
               "message": "Version conflict for Du.AutoMapper", "targetGraphs": [".NETCoreApp,Version=v9.0"]}
        data["logs"] = [log]
        report = self.run_graph(data, 1)
        self.assertEqual(report["graphStatus"], "unverified")
        self.assertEqual(report["maintenancePackageCount"], 2)
        self.assertEqual(report["diagnostics"], [{"original": log, "blocking": True,
                                                  "targetApplicability": "other-target",
                                                  "pathStatus": "not-applicable", "paths": []}])

    def test_failed_restore_with_dangling_dependency_preserves_independent_nodes(self):
        data = self.collection()
        del data["targets"]["net10.0"]["Du.AutoMapper/14.0.1"]
        data["targets"]["net10.0"]["Du.Abp/10.5.4"] = {"type": "package"}
        data["libraries"]["Du.Abp/10.5.4"] = {"type": "package"}
        data["project"]["frameworks"]["net10.0"]["dependencies"]["Du.Abp"] = {"version": "[10.5.4]"}
        log = {"code": "NU1107", "level": "Error", "libraryId": "Du.AutoMapper", "message": "Resolve conflict."}
        data["logs"] = [log]
        report = self.run_graph(data, 1)
        self.assertEqual(self.package(report, "Du.Abp")["path"], [PROJECT, "Du.Abp/10.5.4"])
        edge, = self.package(report, "Du.AutoMapper.Collection")["maintenanceEdges"]
        self.assertEqual((edge["path"], edge["status"], edge["resolvedVersion"]),
                         ([PROJECT, "Du.AutoMapper.Collection/11.0.1", "Du.AutoMapper"], "mismatch", None))
        diagnostic, = report["diagnostics"]
        self.assertEqual((diagnostic["original"], diagnostic["pathStatus"]), (log, "unverified"))
        self.assertTrue(any("不可达" in error for error in report["errors"]))

    def test_missing_invalid_and_wrong_entry_or_target_assets(self):
        missing = self.run_graph(None, 1)
        self.assertIn(self.assets.name, missing["assets"]["errors"][0])
        self.assertTrue(missing["release"]["complete"])
        self.assets.write_bytes(b'{"broken":')
        invalid = self.run_graph(None, 1)
        self.assertTrue(invalid["assets"]["errors"])
        data = self.collection()
        data["logs"] = [{"code": "NU1107", "level": "Error", "message": "Unresolved."}]
        wrong_entry = self.run_graph(data, 1, project="Northwind.Dispatch.Other")
        self.assertIn(PROJECT, wrong_entry["errors"][0])
        self.assertEqual(wrong_entry["diagnostics"][0]["original"], data["logs"][0])
        wrong_target = self.run_graph(data, 1, target="net9.0")
        self.assertIn("net10.0", wrong_target["errors"][0])
        self.assertEqual(wrong_target["diagnostics"][0]["pathStatus"], "unverified")
        wrong_sha = self.run_graph(data, 1, extra=("--assets-sha256", "0" * 64))
        self.assertEqual(wrong_sha["assets"]["sha256"], sha256(self.assets.read_bytes()).hexdigest())
        self.assertFalse(wrong_sha["packages"])

    def test_root_identity_and_independent_node_validation(self):
        data = self.collection(direct_engine=True)
        for field, value, message in (("projectStyle", "PackageConfig", "PackageReference"),
                                      ("projectUniqueName", "/elsewhere/Entry.csproj", "projectUniqueName"),
                                      ("frameworks", {"net9.0": {}}, "project.restore.frameworks")):
            with self.subTest(field=field):
                invalid = deepcopy(data)
                invalid["project"]["restore"][field] = value
                report = self.run_graph(invalid, 1)
                self.assertIn(message, report["errors"][0])
                self.assertFalse(report["packages"])
        data["libraries"]["Du.AutoMapper.Collection/11.0.1"]["type"] = "project"
        report = self.run_graph(data, 1)
        self.assertTrue(any("类型不符" in error for error in report["errors"]))
        self.assertEqual(self.package(report, "Du.AutoMapper")["path"], [PROJECT, "Du.AutoMapper/14.0.1"])
        edge = next(edge for edge in report["referenceEdges"] if edge["id"] == "Du.AutoMapper.Collection")
        self.assertEqual((edge["path"], edge["to"]), ([PROJECT, "Du.AutoMapper.Collection"], None))

    def test_each_table_rejects_a_single_changed_byte_without_losing_the_other(self):
        for name, field, other in (("verified-downloads", "verifiedDownloads", "packageEvidence"),
                                   ("package-evidence", "packageEvidence", "verifiedDownloads")):
            with self.subTest(table=name):
                source = TABLES / f"{name}.json"
                path = self.directory / source.name
                content = source.read_bytes().replace(b'"schemaVersion"', b'"SchemaVersion"', 1)
                path.write_bytes(content)
                report = self.run_graph(self.collection(), 1, extra=(f"--{name}", path.name))
                self.assertFalse(report["release"]["complete"])
                self.assertEqual(report["release"][field]["sha256"], sha256(content).hexdigest())
                self.assertIn("SHA-256 不符", report["release"][field]["errors"][0])
                self.assertFalse(report["release"][other]["errors"])
                mapper = self.package(report, "Du.AutoMapper")
                self.assertEqual((mapper["version"], mapper["expectedVersion"]), ("14.0.1", "14.0.1"))
                baseline_row = next(row for row in report["release"]["packages"] if row["id"] == "Du.AutoMapper")
                self.assertTrue(baseline_row[f"{other}Sha256"])
                self.assertIsNone(baseline_row[f"{field}Sha256"])

    def test_invalid_cli_usage_returns_two(self):
        required = ("graph", "--assets", "missing.json", "--project", PROJECT, "--target", "net10.0")
        for case, arguments in (("missing-mode", ()), ("missing-project", ("graph", "--assets", "x")),
                                ("bad-target-syntax", required[:-1] + ("net10.0/",)),
                                ("bad-digest", required + ("--assets-sha256", "missing")),
                                ("unknown-option", required + ("--unknown",))):
            with self.subTest(case=case):
                result = self.invoke(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("usage:", result.stderr)
                self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
