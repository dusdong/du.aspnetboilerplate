"""发布目录和同轮留存清单预检的定向回归。"""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile
import unittest
from unittest.mock import patch

ENG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENG))
import verify_r5_consumer_package_preflight as preflight


PROJECT = "Dispatch.Job"
TFM = "net10.0"
ENGINE = "Du.AutoMapper/14.0.1"
COLLECTION = "Du.AutoMapper.Collection/11.0.1"
ENGINE_MEMBER = "lib/net8.0/AutoMapper.dll"
COLLECTION_MEMBER = "lib/net8.0/AutoMapper.Collection.dll"
DLLS = {ENGINE_MEMBER: b"engine", COLLECTION_MEMBER: b"collection"}
ABSENT = {"status": "not-provided", "verifiedMemberCount": 0}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class R5ConsumerPublishTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="r5-publish-")))
        self.directory = self.root / "publish"
        self.directory.mkdir()
        self.assets = self.root / "project.assets.json"
        self.manifest = self.root / "publish-sha256.json"
        self.retained_deps = self.root / "archived.deps.json"
        self.rows = deepcopy(preflight.release_tables(
            preflight.EVIDENCE / "verified-downloads.json", preflight.EVIDENCE / "package-evidence.json"))
        # 单元测试用可变更的 DLL 字节验证文件读取，集成验收以真实签后 DLL 核对固定表。
        for key, member in ((ENGINE, ENGINE_MEMBER), (COLLECTION, COLLECTION_MEMBER)):
            self.rows[1][key.partition("/")[0].lower()]["signedMembers"][member] = sha256(DLLS[member]).hexdigest()

    def fixture(self, target=TFM, assembly=PROJECT, project=PROJECT):
        tfm = target.partition("/")[0]
        sdk_target = ".NETCoreApp,Version=v" + target.removeprefix("net")
        nodes = {
            ENGINE: {"type": "package", "runtime": {ENGINE_MEMBER: {}}},
            COLLECTION: {"type": "package", "dependencies": {"Du.AutoMapper": "[14.0.1]"},
                         "runtime": {COLLECTION_MEMBER: {}}},
        }
        root_project = f"/fixture/{project}.csproj"
        data = {"version": 3, "targets": {target: nodes},
                "libraries": {key: {"type": "package"} for key in nodes},
                "project": {"restore": {"projectName": project, "projectStyle": "PackageReference",
                                        "projectPath": root_project, "projectUniqueName": root_project,
                                        "frameworks": {tfm: {"projectReferences": {}}}},
                            "frameworks": {tfm: {"dependencies": {"Du.AutoMapper.Collection": {
                                "version": "[11.0.1]", "target": "Package"}}}}}}
        entry_dll = f"{assembly}.dll"
        key = f"{assembly}/1.0.0"
        deps_nodes = {item: {k: deepcopy(v) for k, v in row.items() if k != "type"} for item, row in nodes.items()}
        deps_nodes[COLLECTION]["dependencies"] = {"Du.AutoMapper": "14.0.1"}
        deps_nodes[key] = {"runtime": {entry_dll: {}}, "dependencies": {"Du.AutoMapper.Collection": "11.0.1"}}
        deps = {"runtimeTarget": {"name": sdk_target}, "targets": {sdk_target: deps_nodes},
                "libraries": {**data["libraries"], key: {"type": "project"}}}
        self.deps_path = self.directory / f"{assembly}.deps.json"
        save(self.assets, data)
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        for member, payload in DLLS.items():
            (self.directory / Path(member).name).write_bytes(payload)
        (self.directory / entry_dll).write_bytes(b"entry")
        self.capture_manifest()
        return data, deps

    def capture_manifest(self):
        files = {path.relative_to(self.directory).as_posix(): digest(path) for path in self.directory.rglob("*")
                 if path.is_file()}
        save(self.manifest, files)

    def retained_args(self):
        return ["--deps", str(self.retained_deps), "--deps-sha256", digest(self.retained_deps),
                "--publish-manifest", str(self.manifest), "--manifest-sha256", digest(self.manifest),
                "--assets-sha256", digest(self.assets)]

    def cli(self, command, *args, target=TFM, expected=0, assets=None):
        argv = [str(ENG / "verify_r5_consumer_package_preflight.py"), command,
                "--assets", str(assets or self.assets), "--project", PROJECT, "--target", target, *args]
        with (TemporaryFile(mode="w+", encoding="utf-8") as stdout,
              patch.object(sys, "argv", argv), patch.object(preflight, "release_tables", return_value=self.rows),
              redirect_stdout(stdout), redirect_stderr(StringIO()) as stderr):
            if expected == 2:
                with self.assertRaises(SystemExit) as error:
                    preflight.main()
                result = error.exception.code
            else:
                result = preflight.main()
            stdout.seek(0)
            output = stdout.read()
        self.assertEqual(result, expected, (output, stderr.getvalue()))
        if expected == 2:
            self.assertEqual(output, "")
        return output, stderr.getvalue()

    def invoke(self, *args, target=TFM, expected=0, assets=None):
        stdout, stderr = self.cli("publish", *args, target=target, expected=expected, assets=assets)
        if expected == 2:
            return stderr
        self.assertEqual(stderr, "")
        report = json.loads(stdout)
        self.assertEqual((report["mode"], report["complete"], report["project"], report["target"]),
                         ("publish", expected == 0, PROJECT, target))
        return report

    def directory_args(self):
        return ["--publish-dir", str(self.directory)]

    def member(self, source, package):
        key = package.partition("/")[0]
        row = next(item for item in source["packages"] if item["id"] == key)
        member, = row["members"]
        return member

    def assert_pass(self, source):
        self.assertEqual((source["status"], source["verifiedMemberCount"]), ("verified", 2))
        member = self.member(source, ENGINE)
        self.assertEqual((member["id"], member["version"], member["member"], member["publishPath"],
                          member["sha256"], member["expectedSha256"], member["status"]),
                         ("Du.AutoMapper", "14.0.1", ENGINE_MEMBER, "AutoMapper.dll",
                          sha256(DLLS[ENGINE_MEMBER]).hexdigest(), sha256(DLLS[ENGINE_MEMBER]).hexdigest(), "verified"))

    def test_directory_retained_and_both_report_their_own_evidence(self):
        self.fixture()
        for directory, retained in ((True, False), (False, True), (True, True)):
            with self.subTest(directory=directory, retained=retained):
                args = self.directory_args() if directory else []
                args += self.retained_args() if retained else []
                report = self.invoke(*args)
                self.assertTrue(report["graphComplete"])
                self.assertEqual(report["assets"]["sha256"], digest(self.assets))
                for key, provided in (("directory", directory), ("manifest", retained)):
                    source = report["publishSources"][key]
                    if not provided:
                        self.assertTrue(ABSENT.items() <= source.items())
                        self.assertNotIn("deps", source)
                        continue
                    self.assert_pass(source)
                    self.assertEqual(source["deps"]["sha256"], digest(self.deps_path))
                    if key == "directory":
                        self.assertEqual(source["scope"], "published-file-readback")
                        self.assertNotIn("anchorBasis", source)
                    else:
                        self.assertEqual(source["scope"], "retained-publish-digest-reconciliation")
                        self.assertEqual(source["anchorBasis"], "caller-supplied-independent-same-round-sha256")
                        self.assertEqual(source["manifest"]["expectedSha256"], digest(self.manifest))

    def test_single_dll_byte_and_missing_file_preserve_other_package_and_source(self):
        self.fixture()
        file = self.directory / "AutoMapper.dll"
        for missing in (False, True):
            if missing:
                file.unlink()
            else:
                file.write_bytes(b"Engine")
            sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
            self.assert_pass(sources["manifest"])
            directory = sources["directory"]
            self.assertEqual(directory["verifiedMemberCount"], 1)
            self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")
            row = self.member(directory, ENGINE)
            if missing:
                self.assertIn("缺少发布文件", row["errors"][0])
                self.assertIsNone(row["sha256"])
            else:
                self.assertIn("发布 SHA-256 不符", row["errors"][0])
                self.assertEqual(row["sha256"], digest(file))

    def test_anchor_rejection_does_not_turn_into_semantic_mismatch(self):
        self.fixture()
        args = self.retained_args()
        content = self.manifest.read_bytes()
        self.manifest.write_bytes(content.replace(b"AutoMapper.dll", b"AutoMapper.dlx", 1))
        sources = self.invoke(*self.directory_args(), *args, expected=1)["publishSources"]
        self.assert_pass(sources["directory"])
        retained = sources["manifest"]
        self.assertIn("SHA-256 不符", retained["manifest"]["errors"][0])
        self.assertEqual(retained["manifest"]["sha256"], digest(self.manifest))
        self.assertEqual(retained["binding"]["entryDll"], f"{PROJECT}.dll")
        self.assertIsNone(self.member(retained, ENGINE)["sha256"])
        self.assertEqual(self.member(retained, COLLECTION)["status"], "unverified")

        sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
        retained = sources["manifest"]
        self.assertEqual(retained["manifest"]["errors"], [])
        self.assertIn("留存清单缺少发布路径", self.member(retained, ENGINE)["errors"][0])
        self.assertEqual(self.member(retained, COLLECTION)["status"], "verified")
        self.assert_pass(sources["directory"])

    def test_three_retained_anchors_are_independently_required(self):
        self.fixture()
        args = self.retained_args()
        for name, material in (("assets", self.assets), ("deps", self.retained_deps), ("manifest", self.manifest)):
            index = args.index(f"--{name}-sha256")
            with self.subTest(name=name):
                saved = material.read_bytes()
                material.write_bytes(saved + b" ")
                report = self.invoke(*args, expected=1)
                layer = report["publishSources"]["manifest"][name]
                self.assertIn("SHA-256 不符", layer["errors"][0])
                self.assertEqual((layer["expectedSha256"], layer["sha256"]), (args[index + 1], digest(material)))
                material.write_bytes(saved)
                incomplete = self.invoke(*(args[:index] + args[index + 2:]), expected=1)["publishSources"]["manifest"]
                errors = incomplete["errors"] if name == "assets" else incomplete[name]["errors"]
                self.assertIn("独立", errors[0])

    def test_separately_anchored_other_entry_and_tfm_are_rejected_at_binding(self):
        self.fixture()
        original = json.loads(self.retained_deps.read_bytes())
        for case, replacement in (("tfm", ".NETCoreApp,Version=v9.0"), ("rid", ".NETCoreApp,Version=v10.0/win-x64"),
                                   ("entry", "Dispatch.Other")):
            with self.subTest(case=case):
                wrong = deepcopy(original)
                expected_target = original["runtimeTarget"]["name"]
                target_nodes = wrong["targets"][expected_target]
                if case == "entry":
                    old_key = f"{PROJECT}/1.0.0"
                    new_key = f"{replacement}/1.0.0"
                    wrong["libraries"][new_key] = wrong["libraries"].pop(old_key)
                    target_nodes[new_key] = target_nodes.pop(old_key)
                    target_nodes[new_key]["runtime"] = {f"{replacement}.dll": {}}
                else:
                    wrong["runtimeTarget"]["name"] = replacement
                    wrong["targets"][replacement] = wrong["targets"].pop(expected_target)
                save(self.retained_deps, wrong)
                sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
                self.assert_pass(sources["directory"])
                retained = sources["manifest"]
                self.assertEqual(retained["deps"]["errors"], [])
                self.assertEqual(retained["packages"], [])
                errors = " ".join(retained["errors"])
                self.assertIn("deps 入口项目节点" if case == "entry" else "deps.runtimeTarget.name", errors)
                if case == "entry":
                    self.assertIn(PROJECT.lower(), errors)
                else:
                    self.assertIn(replacement, errors)
                self.assertNotIn("entry", retained)

    def test_nested_project_with_same_package_closure_is_not_the_publish_root(self):
        for assembly in (PROJECT, "Custom.Output"):
            with self.subTest(assembly=assembly):
                for path in self.directory.iterdir():
                    path.unlink()
                assets, deps = self.fixture(assembly=assembly)
                sdk_target = deps["runtimeTarget"]["name"]
                root = f"{assembly}/1.0.0"
                child = "Shared.Work/1.0.0"
                child_path = "/fixture/Shared.Work.csproj"
                assets["targets"][TFM][child] = {"type": "project"}
                assets["libraries"][child] = {"type": "project", "msbuildProject": child_path}
                restore = assets["project"]["restore"]["frameworks"][TFM]
                restore["projectReferences"][child_path] = {"projectPath": child_path}
                save(self.assets, assets)
                target = deps["targets"][sdk_target]
                deps["libraries"][child] = {"type": "project"}
                target[child] = {"runtime": {"Shared.Work.dll": {}}}
                target[root]["dependencies"] = {"Shared.Work": "1.0.0", "Du.AutoMapper.Collection": "11.0.1"}
                save(self.deps_path, deps)
                save(self.retained_deps, deps)
                self.capture_manifest()
                flags = ("--assembly", assembly) if assembly != PROJECT else ()
                good = self.invoke(*self.directory_args(), *self.retained_args(), *flags)["publishSources"]
                self.assert_pass(good["directory"])
                self.assert_pass(good["manifest"])
                self.assertEqual(good["manifest"]["binding"]["projectRoots"], [root])

                outer = "Another.Host/1.0.0"
                deps["libraries"][outer] = {"type": "project"}
                target[outer] = {"runtime": {"Another.Host.dll": {}}, "dependencies": {assembly: "1.0.0"}}
                save(self.retained_deps, deps)
                retained = json.loads(self.manifest.read_bytes())
                retained.pop(f"{assembly}.deps.json")
                retained["Another.Host.deps.json"] = digest(self.retained_deps)
                retained["Another.Host.dll"] = sha256(b"outer entry").hexdigest()
                save(self.manifest, retained)
                report = self.invoke(*self.directory_args(), *self.retained_args(), *flags, expected=1)
                self.assertTrue(report["graphComplete"])
                self.assert_pass(report["publishSources"]["directory"])
                nested = report["publishSources"]["manifest"]
                self.assertEqual((nested["status"], nested["verifiedMemberCount"], nested["deps"]["errors"],
                                  nested["manifest"]["errors"]), ("mismatch", 0, [], []))
                self.assertEqual(nested["binding"]["projectRoots"], [outer])
                self.assertIn(repr(root), nested["errors"][0])
                self.assertIn(repr(outer), nested["errors"][0])

                if assembly == PROJECT:
                    renamed = self.invoke(*self.retained_args(), "--assembly", "Another.Host", expected=1)
                    self.assertIn(repr(root), renamed["publishSources"]["manifest"]["errors"][0])

    def test_ambiguous_project_roots_and_inconsistent_project_edges_report_the_nodes(self):
        _, deps = self.fixture()
        sdk_target = deps["runtimeTarget"]["name"]
        root = f"{PROJECT}/1.0.0"
        other = "Another.Host/1.0.0"
        deps["targets"][sdk_target][other] = {"runtime": {"Another.Host.dll": {}}}
        deps["libraries"][other] = {"type": "project"}
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        self.assertEqual(set(directory["binding"]["projectRoots"]), {root, other})
        self.assertIn("无法唯一关联", directory["errors"][0])

        deps["targets"][sdk_target][other]["dependencies"] = {PROJECT: "2.0.0"}
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        self.assertIn(f"{other!r} → {PROJECT!r} '2.0.0'", directory["errors"][0])
        self.assertEqual(directory["verifiedMemberCount"], 0)

    def test_deps_target_key_and_entry_dll_are_bound_to_runtime_target(self):
        _, deps = self.fixture()
        sdk_target = deps["runtimeTarget"]["name"]
        for change, expected in (("target-not-present", "deps.targets"), ("entry-dll", "入口 DLL 不符"),
                                 ("entry-kind", "类型应为 project")):
            with self.subTest(change=change):
                wrong = deepcopy(deps)
                if change == "target-not-present":
                    wrong["targets"][".NETCoreApp,Version=v9.0"] = wrong["targets"].pop(sdk_target)
                elif change == "entry-dll":
                    wrong["targets"][sdk_target][f"{PROJECT}/1.0.0"]["runtime"] = {"Another.dll": {}}
                else:
                    wrong["libraries"][f"{PROJECT}/1.0.0"]["type"] = "package"
                save(self.deps_path, wrong)
                directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
                self.assertIn(expected, directory["errors"][0])
                self.assertEqual(directory["verifiedMemberCount"], 0)

    def test_runtime_member_mismatch_preserves_the_unchanged_member(self):
        _, deps = self.fixture()
        target = deps["targets"][deps["runtimeTarget"]["name"]]
        target[ENGINE]["runtime"] = {"ref/net8.0/AutoMapper.dll": {}}
        save(self.deps_path, deps)
        sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
        self.assert_pass(sources["manifest"])
        directory = sources["directory"]
        engine, = [p for p in directory["packages"] if p["id"] == "Du.AutoMapper"]
        self.assertEqual({row["member"] for row in engine["members"]}, {ENGINE_MEMBER, "ref/net8.0/AutoMapper.dll"})
        self.assertTrue(all("选中运行成员不符" in row["errors"][0] for row in engine["members"]))
        self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")

    def test_maintenance_version_and_library_type_mismatches_are_package_local(self):
        _, deps = self.fixture()
        for change, expected in (("version", "维护包版本不符"), ("library", "类型应为 package")):
            with self.subTest(change=change):
                wrong = deepcopy(deps)
                if change == "version":
                    nodes = wrong["targets"][wrong["runtimeTarget"]["name"]]
                    nodes["Du.AutoMapper/14.0.2"] = nodes.pop(ENGINE)
                else:
                    wrong["libraries"][ENGINE]["type"] = "project"
                save(self.deps_path, wrong)
                directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
                engine, = [row for row in directory["packages"] if row["id"] == "Du.AutoMapper"]
                self.assertIn(expected, engine["errors"][0])
                self.assertEqual(self.member(directory, COLLECTION)["status"], "mismatch")
                self.assertEqual(directory["maintenanceDependencyEdges"][0]["status"], "mismatch")

    def test_rid_specific_layout_and_explicit_custom_assembly(self):
        target, assembly = "net10.0/osx-arm64", "Dispatch.Worker"
        asset, deps = self.fixture(target, assembly)
        args = (*self.directory_args(), "--assembly", assembly)
        self.assertIn("缺少发布文件", self.invoke(*self.directory_args(), target=target, expected=1)
                      ["publishSources"]["directory"]["deps"]["errors"][0])
        nodes = deps["targets"][deps["runtimeTarget"]["name"]]
        alternatives = {"runtimes/win-x64/lib/net8.0/AutoMapper.dll": {"rid": "win-x64", "assetType": "runtime"}}
        chosen = "runtimes/osx-arm64/lib/net8.0/AutoMapper.dll"
        alternatives[chosen] = {"rid": "osx-arm64", "assetType": "runtime"}
        for row in (asset["targets"][target][ENGINE], nodes[ENGINE]):
            row["runtime"] = {"lib/net8.0/_._": {}}
            row["runtimeTargets"] = alternatives
        self.rows[1]["du.automapper"]["signedMembers"][chosen] = sha256(b"rid engine").hexdigest()
        selected = self.directory / chosen
        selected.parent.mkdir(parents=True)
        selected.write_bytes(b"rid engine")
        save(self.assets, asset)
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        self.capture_manifest()
        report = self.invoke(*args, *self.retained_args(), target=target)
        for source in report["publishSources"].values():
            self.assertEqual((source["binding"]["entryProject"], source["binding"]["entryDll"],
                              source["binding"]["target"], source["verifiedMemberCount"]),
                             (f"{assembly}/1.0.0", f"{assembly}.dll", ".NETCoreApp,Version=v10.0/osx-arm64", 2))
            row = self.member(source, ENGINE)
            self.assertEqual((row["publishPath"], row["sha256"], row["assetsSelection"]["section"]),
                             (chosen, digest(selected), "runtimeTargets"))
            engine = next(p for p in source["packages"] if p["id"] == "Du.AutoMapper")
            self.assertEqual(engine["depsAlternativeMembers"], [next(iter(alternatives))])

        # SDK 解析后的 RID 成员也可放入 runtime，这时发布到目录根。
        for row in (asset["targets"][target][ENGINE], nodes[ENGINE]):
            row["runtime"] = {chosen: {}}
            row.pop("runtimeTargets")
        save(self.assets, asset)
        save(self.deps_path, deps)
        (self.directory / "AutoMapper.dll").write_bytes(selected.read_bytes())
        row = self.member(self.invoke(*args, target=target)["publishSources"]["directory"], ENGINE)
        self.assertEqual(row["publishPath"], "AutoMapper.dll")

    def test_deps_explicit_local_path_is_used_and_invalid_paths_are_rejected(self):
        _, deps = self.fixture()
        nodes = deps["targets"][deps["runtimeTarget"]["name"]]
        original = self.directory / "AutoMapper.dll"
        renamed = self.directory / "modules/AutoMapper.dll"
        renamed.parent.mkdir()
        original.rename(renamed)
        for path, expected in (("modules/AutoMapper.dll", 0), ("../AutoMapper.dll", 1),
                               ("/tmp/AutoMapper.dll", 1), (r"C:\outside\AutoMapper.dll", 1)):
            with self.subTest(path=path):
                nodes[ENGINE]["runtime"][ENGINE_MEMBER]["localPath"] = path
                save(self.deps_path, deps)
                source = self.invoke(*self.directory_args(), expected=expected)["publishSources"]["directory"]
                self.assertEqual(self.member(source, COLLECTION)["status"], "verified")
                if expected:
                    engine = next(p for p in source["packages"] if p["id"] == "Du.AutoMapper")
                    self.assertIn("localPath", engine["errors"][0])
                    self.assertIn(repr(path), engine["errors"][0])
                else:
                    self.assertEqual(self.member(source, ENGINE)["publishPath"], path)
                    self.assertEqual(self.member(source, ENGINE)["sha256"], digest(renamed))

    def test_no_rid_ignores_declared_alternatives_and_compile_only_assets(self):
        asset, deps = self.fixture()
        alternative = "runtimes/win/lib/net8.0/AutoMapper.dll"
        for node in (asset["targets"][TFM][ENGINE], deps["targets"][deps["runtimeTarget"]["name"]][ENGINE]):
            node["runtimeTargets"] = {alternative: {"rid": "win", "assetType": "runtime"}}
            node["compile"] = {"ref/net8.0/AutoMapper.dll": {}}
            node["runtime"]["lib/net8.0/_._"] = {}
        save(self.assets, asset)
        save(self.deps_path, deps)
        source = self.invoke(*self.directory_args())["publishSources"]["directory"]
        self.assert_pass(source)
        engine = next(p for p in source["packages"] if p["id"] == "Du.AutoMapper")
        self.assertEqual(engine["depsAlternativeMembers"], [alternative])

    def test_unmapped_member_and_flattened_name_collision_do_not_use_same_named_dll(self):
        asset, deps = self.fixture()
        selected = deps["targets"][deps["runtimeTarget"]["name"]]
        selected["Third.Party/1.0.0"] = {"runtime": {"lib/custom/automapper.DLL": {}}}
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        engine = self.member(directory, ENGINE)
        self.assertIn("发布路径重名", engine["errors"][0])
        self.assertIsNone(engine["sha256"])
        self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")

        selected.pop("Third.Party/1.0.0")
        for node in (selected[ENGINE], asset["targets"][TFM][ENGINE]):
            node["runtime"] = {"ref/net8.0/AutoMapper.dll": {}}
        save(self.assets, asset)
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        engine = self.member(directory, ENGINE)
        self.assertIn("精确成员路径缺少签后摘要", engine["errors"][0])
        self.assertEqual(engine["sha256"], digest(self.directory / "AutoMapper.dll"))
        self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")

    def test_entry_and_referenced_project_dependency_versions_use_the_resolved_target(self):
        assets, deps = self.fixture()
        root, child = f"{PROJECT}/1.0.0", "Referenced.Worker/1.0.0"
        child_path = "/fixture/Referenced.Worker.csproj"
        assets["targets"][TFM][child] = {"type": "project", "dependencies": {"Du.AutoMapper": "[14.0.1]"}}
        assets["libraries"][child] = {"type": "project", "msbuildProject": child_path}
        assets["project"]["restore"]["frameworks"][TFM]["projectReferences"][child_path] = {"projectPath": child_path}
        save(self.assets, assets)
        sdk_target = deps["runtimeTarget"]["name"]
        nodes = deps["targets"][sdk_target]
        nodes[root]["dependencies"]["Referenced.Worker"] = "1.0.0"
        nodes[child] = {"runtime": {"Referenced.Worker.dll": {}}, "dependencies": {"Du.AutoMapper": "14.0.1"}}
        deps["libraries"][child] = {"type": "project"}
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        self.capture_manifest()
        report = self.invoke(*self.directory_args(), *self.retained_args())
        for source in report["publishSources"].values():
            self.assert_pass(source)
            self.assertEqual({(row["project"], row["id"], row["status"]) for row in source["projectDependencyEdges"]},
                             {(root, "Du.AutoMapper.Collection", "verified"), (child, "Du.AutoMapper", "verified")})

        for project, affected, wanted, injected, intact in (
                (root, COLLECTION, "11.0.1", "11.0.0", ENGINE),
                (child, ENGINE, "14.0.1", "14.0.2", COLLECTION)):
            key = affected.partition("/")[0]
            with self.subTest(project=project):
                bad = deepcopy(deps)
                bad["targets"][sdk_target][project]["dependencies"][key] = injected
                save(self.deps_path, bad)
                sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
                self.assert_pass(sources["manifest"])
                directory = sources["directory"]
                self.assertEqual(directory["verifiedMemberCount"], 1)
                self.assertEqual(self.member(directory, intact)["status"], "verified")
                self.assertEqual(self.member(directory, affected)["status"], "mismatch")
                edge, = [row for row in directory["projectDependencyEdges"] if row["status"] == "mismatch"]
                self.assertEqual((edge["project"], edge["id"], edge["declaredVersion"], edge["expectedVersion"],
                                  edge["targetVersion"], edge["targetNodes"]),
                                 (project, key, injected, wanted, wanted, [affected]))

    def test_invalid_runtime_member_keeps_colliding_owner_in_either_field_order(self):
        _, deps = self.fixture()
        other = "Third.Party/1.0.0"
        sdk_target = deps["runtimeTarget"]["name"]
        declarations = [("lib/net10.0/Else.dll", {"localPath": "AutoMapper.dll"}),
                        ("lib/net10.0/Bad.dll", {"localPath": "../Bad.dll"})]
        for pairs in (declarations, list(reversed(declarations))):
            with self.subTest(first=pairs[0][0]):
                changed = deepcopy(deps)
                changed["targets"][sdk_target][other] = {"runtime": dict(pairs)}
                changed["libraries"][other] = {"type": "package"}
                save(self.deps_path, changed)
                sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
                self.assert_pass(sources["manifest"])
                directory = sources["directory"]
                self.assertEqual(directory["verifiedMemberCount"], 1)
                self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")
                self.assertIn("Bad.dll", directory["runtimeDeclarationErrors"][0])
                member = self.member(directory, ENGINE)
                self.assertEqual(member["status"], "mismatch")
                self.assertIsNone(member["sha256"])
                self.assertEqual({(row["node"], row["member"]) for row in member["publishPathConflicts"]["AutoMapper.dll"]},
                                 {(ENGINE, ENGINE_MEMBER), (other, "lib/net10.0/Else.dll")})

    def test_bad_member_in_a_maintenance_node_preserves_its_other_verified_member(self):
        _, deps = self.fixture()
        deps["targets"][deps["runtimeTarget"]["name"]][ENGINE]["runtime"]["lib/net8.0/Bad.dll"] = {
            "localPath": "../Bad.dll"}
        save(self.retained_deps, deps)
        manifest = json.loads(self.manifest.read_bytes())
        manifest[self.deps_path.name] = digest(self.retained_deps)
        save(self.manifest, manifest)
        sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
        self.assert_pass(sources["directory"])
        retained = sources["manifest"]
        self.assertEqual((retained["status"], retained["verifiedMemberCount"], retained["deps"]["errors"]),
                         ("mismatch", 2, []))
        self.assertEqual(self.member(retained, ENGINE)["status"], "verified")
        package, = [row for row in retained["packages"] if row["id"] == "Du.AutoMapper"]
        self.assertEqual(package["status"], "mismatch")
        self.assertIn("Bad.dll", package["errors"][0])

    def test_explicitly_excluded_runtime_can_be_absent_from_both_publish_sources(self):
        assets, deps = self.fixture()
        target = deps["targets"][deps["runtimeTarget"]["name"]]
        root = f"{PROJECT}/1.0.0"
        references = assets["project"]["frameworks"][TFM]["dependencies"]
        references["Du.AutoMapper"] = {"target": "Package", "version": "[14.0.1]"}
        include = "Compile, Build, Native, ContentFiles, Analyzers, BuildTransitive"
        refs_collection = references["Du.AutoMapper.Collection"]
        refs_collection["include"] = include
        assets["targets"][TFM][COLLECTION]["runtime"] = {"lib/net8.0/_._": {}}
        del target[COLLECTION], deps["libraries"][COLLECTION], target[root]["dependencies"]["Du.AutoMapper.Collection"]
        target[root]["dependencies"]["Du.AutoMapper"] = "14.0.1"
        save(self.assets, assets)
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        (self.directory / "AutoMapper.Collection.dll").unlink()
        self.capture_manifest()
        report = self.invoke(*self.directory_args(), *self.retained_args())
        for source in report["publishSources"].values():
            row, = [item for item in source["packages"] if item["id"] == "Du.AutoMapper.Collection"]
            self.assertEqual((row["status"], row["runtimeExclusion"]["include"], row["depsNode"], row["members"]),
                             ("runtime-excluded", include, None, []))
            self.assertEqual((source["verifiedMemberCount"], self.member(source, ENGINE)["status"]), (1, "verified"))

        del refs_collection["include"]
        save(self.assets, assets)
        report = self.invoke(*self.directory_args(), expected=1)
        directory = report["publishSources"]["directory"]
        row, = [pkg for pkg in directory["packages"] if pkg["id"] == "Du.AutoMapper.Collection"]
        self.assertIn("维护包节点无法唯一关联", row["errors"][0])
        self.assertEqual(self.member(directory, ENGINE)["status"], "verified")

        refs_collection["include"] = include
        references["Du.AutoMapper"]["include"] = "Compile"
        assets["targets"][TFM][ENGINE]["runtime"] = {"lib/net8.0/_._": {}}
        del target[ENGINE], deps["libraries"][ENGINE], target[root]["dependencies"]["Du.AutoMapper"]
        save(self.assets, assets)
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        self.capture_manifest()
        report = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)
        for source in report["publishSources"].values():
            self.assertEqual((source["status"], source["verifiedMemberCount"]), ("unverified", 0))
            self.assertEqual({row["status"] for row in source["packages"]}, {"runtime-excluded"})
            self.assertIn("缺少可核对", source["pending"][0])

    def test_runtime_exclusion_conflicting_with_selected_members_fails_its_source(self):
        assets, deps = self.fixture()
        references = assets["project"]["frameworks"][TFM]["dependencies"]
        references["Du.AutoMapper.Collection"]["include"] = "Compile"
        save(self.assets, assets)
        report = self.invoke(*self.retained_args(), expected=1)
        retained = report["publishSources"]["manifest"]
        member = self.member(retained, COLLECTION)
        self.assertEqual(member["status"], "mismatch")
        self.assertTrue(any("排除 Runtime，与 assets 选中" in error for error in member["errors"]))
        self.assertTrue(any("排除 Runtime，与 deps 选中" in error for error in member["errors"]))
        self.assertEqual(self.member(retained, ENGINE)["status"], "verified")

        assets["targets"][TFM][COLLECTION]["runtime"] = {"lib/net8.0/_._": {}}
        save(self.assets, assets)
        target = deps["targets"][deps["runtimeTarget"]["name"]]
        del target[COLLECTION], deps["libraries"][COLLECTION]
        target[f"{PROJECT}/1.0.0"]["dependencies"].pop("Du.AutoMapper.Collection")
        save(self.deps_path, deps)
        report = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)
        self.assertEqual(report["publishSources"]["directory"]["status"], "verified")
        retained = report["publishSources"]["manifest"]
        self.assertEqual(self.member(retained, COLLECTION)["status"], "mismatch")
        self.assertEqual(self.member(retained, ENGINE)["status"], "verified")

    def test_publish_package_edges_match_exact_selected_and_signed_dependency(self):
        _, deps = self.fixture()
        sdk_target = deps["runtimeTarget"]["name"]
        good = self.invoke(*self.directory_args(), *self.retained_args())["publishSources"]["directory"]
        edge, = good["maintenanceDependencyEdges"]
        self.assertEqual((edge["package"], edge["declaredVersion"], edge["expectedConstraint"], edge["status"]),
                         (COLLECTION, "14.0.1", "[14.0.1]", "verified"))
        variants = (
            ("bad-version", {"Du.AutoMapper": "14.0.2"}),
            ("range", {"Du.AutoMapper": "[14.0.1]"}),
            ("missing", {}),
            ("case-ambiguity", {"Du.AutoMapper": "14.0.1", "DU.AUTOMAPPER": "14.0.1"}),
            ("unexpected", {"Du.AutoMapper": "14.0.1", "Du.AutoMapper.Collection": "11.0.1"}),
        )
        for label, declarations in variants:
            with self.subTest(case=label):
                wrong = deepcopy(deps)
                wrong["targets"][sdk_target][COLLECTION]["dependencies"] = declarations
                save(self.deps_path, wrong)
                sources = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)["publishSources"]
                self.assert_pass(sources["manifest"])
                directory = sources["directory"]
                self.assertEqual(directory["verifiedMemberCount"], 1)
                self.assertEqual(self.member(directory, ENGINE)["status"], "verified")
                self.assertEqual(self.member(directory, COLLECTION)["status"], "mismatch")
                bad, = [row for row in directory["maintenanceDependencyEdges"] if row["status"] == "mismatch"]
                self.assertEqual(bad["package"], COLLECTION)
                self.assertTrue(bad["errors"])
        nodes = deps["targets"][sdk_target]
        nodes[COLLECTION]["dependencies"] = {"DU.AUTOMAPPER": "14.0.1", "Unrelated.Package": "[1.0.0]"}
        nodes["du.automapper/14.0.1"] = nodes.pop(ENGINE)
        save(self.deps_path, deps)
        self.assert_pass(self.invoke(*self.directory_args())["publishSources"]["directory"])

    def test_referenced_compile_asset_requires_signed_member_project_edge_and_runtime_placeholder(self):
        asset, deps = self.fixture()
        core, member = "Du.Abp/10.5.4", "lib/net10.0/Abp.dll"
        node, path = "Referenced.Build/1.0.0", "/fixture/Referenced.Build.csproj"
        asset["targets"][TFM][core] = {"type": "package", "compile": {member: {}}, "runtime": {"lib/net10.0/_._": {}}}
        asset["targets"][TFM][node] = {"type": "project", "dependencies": {"Du.Abp": "10.5.4"}}
        asset["libraries"][core] = {"type": "package", "files": [member]}
        asset["libraries"][node] = {"type": "project", "msbuildProject": path}
        asset["project"]["restore"]["frameworks"][TFM]["projectReferences"][path] = {"projectPath": path}
        save(self.assets, asset)
        sdk = deps["runtimeTarget"]["name"]
        deps["libraries"][node] = {"type": "project"}
        deps["targets"][sdk][node] = {"runtime": {"Referenced.Build.dll": {}}}
        deps["targets"][sdk][f"{PROJECT}/1.0.0"]["dependencies"]["Referenced.Build"] = "1.0.0"
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        self.capture_manifest()
        report = self.invoke(*self.directory_args(), *self.retained_args())
        for source in report["publishSources"].values():
            self.assert_pass(source)
            row, = [row for row in source["packages"] if row["id"] == "Du.Abp"]
            self.assertEqual(row["status"], "runtime-excluded")
            self.assertEqual(row["runtimeExclusion"], {
                "id": "Du.Abp", "basis": "selected-assets-project-reference", "projectPaths": [[PROJECT, node, core]],
                "paths": [[PROJECT, node, core]], "compileMembers": [member], "runtimePlaceholders": ["lib/net10.0/_._"]})

        for sparse in ("placeholder", "signature"):
            with self.subTest(case=sparse):
                wrong = deepcopy(asset)
                if sparse == "placeholder":
                    wrong["targets"][TFM][core].pop("runtime")
                else:
                    wrong["libraries"][core]["files"] = ["no-matching-member.dll"]
                save(self.assets, wrong)
                source = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
                row, = [row for row in source["packages"] if row["id"] == "Du.Abp"]
                self.assertNotIn("runtimeExclusion", row)
                self.assertEqual(row["status"], "mismatch")
                self.assertEqual(self.member(source, ENGINE)["status"], "verified")

        asset["targets"][TFM][core]["runtime"] = {member: {}}
        # 新的入口直引或其他项目路径使所选目标真正包含运行 DLL。
        asset["project"]["frameworks"][TFM]["dependencies"]["Du.Abp"] = {"target": "Package", "version": "[10.5.4]"}
        save(self.assets, asset)
        report = self.invoke(*self.directory_args(), *self.retained_args(), expected=1)
        for source in report["publishSources"].values():
            row, = [row for row in source["packages"] if row["id"] == "Du.Abp"]
            self.assertNotIn("runtimeExclusion", row)
            self.assertIn("维护包节点无法唯一关联", row["errors"][0])

    def test_compilation_flows_through_package_and_project_reference_paths(self):
        for through_project in (False, True):
            with self.subTest(through_project=through_project):
                asset, deps = self.fixture()
                root = f"{PROJECT}/1.0.0"
                project = "Build.Library/1.0.0"
                project_path = "/fixture/Build.Library.csproj"
                core = "Du.Abp/10.5.4"
                core_member = "lib/net10.0/Abp.dll"
                self.rows[1]["du.abp"]["signedMembers"][core_member] = sha256(b"core").hexdigest()
                (self.directory / "Abp.dll").write_bytes(b"core")
                sdk = deps["runtimeTarget"]["name"]
                target = deps["targets"][sdk]
                for identity, member in ((COLLECTION, COLLECTION_MEMBER), (ENGINE, ENGINE_MEMBER)):
                    asset["targets"][TFM][identity]["compile"] = {member: {}}
                    asset["targets"][TFM][identity]["runtime"] = {"lib/net8.0/_._": {}}
                    asset["libraries"][identity]["files"] = [member]
                    del deps["libraries"][identity], target[identity]
                    (self.directory / Path(member).name).unlink()
                references = asset["project"]["frameworks"][TFM]["dependencies"]
                references["Du.Abp"] = {"target": "Package", "version": "[10.5.4]"}
                asset["targets"][TFM][core] = {"type": "package", "runtime": {core_member: {}}}
                asset["libraries"][core] = deps["libraries"][core] = {"type": "package"}
                target[core] = {"runtime": {core_member: {}}}
                target[root]["dependencies"] = {"Du.Abp": "10.5.4"}
                if through_project:
                    del references["Du.AutoMapper.Collection"]
                    asset["project"]["restore"]["frameworks"][TFM]["projectReferences"][project_path] = {
                        "projectPath": project_path}
                    asset["targets"][TFM][project] = {"type": "project", "dependencies": {
                        "Du.AutoMapper.Collection": "11.0.1"}}
                    asset["libraries"][project] = {"type": "project", "msbuildProject": project_path}
                    deps["libraries"][project] = {"type": "project"}
                    target[project] = {"runtime": {"Build.Library.dll": {}}}
                    target[root]["dependencies"]["Build.Library"] = "1.0.0"
                else:
                    references["Du.AutoMapper.Collection"]["include"] = "Compile"
                save(self.assets, asset)
                save(self.deps_path, deps)
                save(self.retained_deps, deps)
                self.capture_manifest()
                sources = self.invoke(*self.directory_args(), *self.retained_args())["publishSources"]
                path = [PROJECT, project, COLLECTION, ENGINE] if through_project else [PROJECT, COLLECTION, ENGINE]
                for source in sources.values():
                    engine, = [row for row in source["packages"] if row["id"] == "Du.AutoMapper"]
                    self.assertEqual(engine["status"], "runtime-excluded")
                    evidence = engine["runtimeExclusion"]
                    self.assertEqual((evidence["paths"], evidence["compileMembers"], evidence["runtimePlaceholders"]),
                                     ([path], [ENGINE_MEMBER], ["lib/net8.0/_._"]))
                    self.assertEqual(evidence["basis"], "selected-assets-dependency-path")
                    self.assertNotIn("projectPaths", evidence)
                    self.assertEqual(source["verifiedMemberCount"], 1)

                # 运行 DLL 一旦在当前目标选中，缺件不能按传递排除处理。
                asset["targets"][TFM][ENGINE]["runtime"] = {ENGINE_MEMBER: {}}
                save(self.assets, asset)
                source = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
                self.assertEqual(source["verifiedMemberCount"], 1)
                engine, = [row for row in source["packages"] if row["id"] == "Du.AutoMapper"]
                self.assertNotIn("runtimeExclusion", engine)
                self.assertEqual(engine["status"], "mismatch")

                # 真实还原签后版本有分歧时，编译占位也不升级包图结论。
                wrong_engine = "Du.AutoMapper/14.0.2"
                node = asset["targets"][TFM].pop(ENGINE)
                node["runtime"] = {"lib/net8.0/_._": {}}
                asset["targets"][TFM][wrong_engine] = node
                asset["libraries"][wrong_engine] = asset["libraries"].pop(ENGINE)
                save(self.assets, asset)
                report = self.invoke(*self.directory_args(), expected=1)
                self.assertEqual(report["graphStatus"], "maintenance-mismatch")
                engine, = [row for row in report["publishSources"]["directory"]["packages"]
                           if row["id"] == "Du.AutoMapper"]
                self.assertNotIn("runtimeExclusion", engine)

    def test_compile_only_mixed_parents_keep_only_projects_in_project_paths(self):
        asset, deps = self.fixture()
        library, path = "Build.Library/1.0.0", "/fixture/Build.Library.csproj"
        asset["targets"][TFM][library] = {"type": "project", "dependencies": {"Du.AutoMapper": "14.0.1"}}
        asset["libraries"][library] = {"type": "project", "msbuildProject": path}
        asset["project"]["restore"]["frameworks"][TFM]["projectReferences"][path] = {"projectPath": path}
        refs = asset["project"]["frameworks"][TFM]["dependencies"]
        refs["Du.AutoMapper.Collection"]["include"] = "Compile"
        refs["Du.Abp"] = {"target": "Package", "version": "[10.5.4]"}
        core, core_member = "Du.Abp/10.5.4", "lib/net10.0/Abp.dll"
        self.rows[1]["du.abp"]["signedMembers"][core_member] = sha256(b"core").hexdigest()
        (self.directory / "Abp.dll").write_bytes(b"core")
        asset["targets"][TFM][core] = {"type": "package", "runtime": {core_member: {}}}
        asset["libraries"][core] = {"type": "package"}
        target = deps["targets"][deps["runtimeTarget"]["name"]]
        for key, member in ((ENGINE, ENGINE_MEMBER), (COLLECTION, COLLECTION_MEMBER)):
            asset["targets"][TFM][key].update(compile={member: {}}, runtime={"lib/net8.0/_._": {}})
            asset["libraries"][key]["files"] = [member]
            del target[key], deps["libraries"][key]
            (self.directory / Path(member).name).unlink()
        target[f"{PROJECT}/1.0.0"]["dependencies"] = {"Du.Abp": "10.5.4", "Build.Library": "1.0.0"}
        target[core] = {"runtime": {core_member: {}}}
        target[library] = {"runtime": {"Build.Library.dll": {}}}
        deps["libraries"].update({library: {"type": "project"}, core: {"type": "package"}})
        save(self.assets, asset)
        save(self.deps_path, deps)
        save(self.retained_deps, deps)
        self.capture_manifest()
        sources = self.invoke(*self.directory_args(), *self.retained_args())["publishSources"]
        for source in sources.values():
            engine, = [row for row in source["packages"] if row["id"] == "Du.AutoMapper"]
            evidence = engine["runtimeExclusion"]
            self.assertEqual(evidence["basis"], "selected-assets-project-reference")
            self.assertEqual(evidence["projectPaths"], [[PROJECT, library, ENGINE]])
            self.assertEqual(evidence["paths"], [[PROJECT, library, ENGINE], [PROJECT, COLLECTION, ENGINE]])
            self.assertEqual(source["verifiedMemberCount"], 1)

    def test_relative_paths_and_symlinks_cannot_escape_publish_directory(self):
        self.fixture()
        file = self.directory / "AutoMapper.dll"
        outside = self.root / file.name
        file.rename(outside)
        file.symlink_to(outside)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        wrong = self.member(directory, ENGINE)
        self.assertIn("越出给定目录", wrong["errors"][0])
        self.assertIsNone(wrong["sha256"])
        self.assertEqual(self.member(directory, COLLECTION)["status"], "verified")

        self.deps_path.rename(self.retained_deps)
        self.deps_path.symlink_to(self.retained_deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        self.assertIn("越出给定目录", directory["deps"]["errors"][0])
        self.assertIsNone(directory["deps"]["sha256"])

    def test_no_publish_source_and_invalid_usage_exit_two(self):
        self.assertIn("请选择", self.invoke(expected=2))
        self.assertIn("程序集名", self.invoke(*self.directory_args(), "--assembly", "../Remote", expected=2))
        self.assertIn("SHA-256", self.invoke(*self.directory_args(), "--deps-sha256", "invalid", expected=2))

    def test_no_selected_managed_runtime_dll_and_self_contained_remain_pending(self):
        asset, deps = self.fixture()
        selected = deps["targets"][deps["runtimeTarget"]["name"]]
        for key in (ENGINE, COLLECTION):
            for node in (asset["targets"][TFM][key], selected[key]):
                node["runtime"] = {"lib/net8.0/_._": {}}
        save(self.assets, asset)
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        self.assertEqual((directory["status"], directory["verifiedMemberCount"]), ("unverified", 0))
        self.assertTrue(all(row["status"] == "no-runtime-dlls" for row in directory["packages"]))
        self.assertIn("缺少可核对", directory["pending"][0])

        deps["libraries"]["runtimepack.Microsoft.NETCore.App.Runtime.osx-arm64/10.0.0"] = {"type": "runtimepack"}
        save(self.deps_path, deps)
        directory = self.invoke(*self.directory_args(), expected=1)["publishSources"]["directory"]
        self.assertIn("自包含运行包", directory["pending"][0])
        self.assertEqual(directory["verifiedMemberCount"], 0)

    def capture(self, *args, output=None, target=TFM, expected=0):
        output = output or self.root / "handoff"
        stdout, stderr = self.cli("capture", *self.directory_args(), "--output", str(output), *args,
                                   target=target, expected=expected)
        if expected:
            self.assertEqual(stdout, "")
            self.assertTrue(stderr)
            self.assertFalse(list(self.root.glob(".r5-capture-*")))
            return stderr
        self.assertEqual(stderr, "")
        return json.loads(stdout)

    def assert_capture(self, output, record, assembly, runtime_paths, target=TFM, project=PROJECT):
        raw_assets = output / "project.assets.json"
        raw_deps = output / f"{assembly}.deps.json"
        manifest_path = output / "publish-sha256.json"
        self.assertEqual(set(output.iterdir()), {raw_assets, raw_deps, manifest_path})
        self.assertEqual(raw_assets.read_bytes(), self.assets.read_bytes())
        self.assertEqual(raw_deps.read_bytes(), self.deps_path.read_bytes())
        self.assertEqual(record, {"project": project, "target": target, "assembly": assembly,
                                  "assetsSha256": digest(raw_assets), "depsSha256": digest(raw_deps),
                                  "manifestSha256": digest(manifest_path)})
        manifest = json.loads(manifest_path.read_bytes())
        paths = [raw_deps.name, f"{assembly}.dll", *runtime_paths]
        self.assertEqual(manifest, {name: digest(self.directory / name) for name in paths})
        self.assertEqual(list(manifest), sorted(paths))

    def capture_process(self, output, project=PROJECT, assembly=PROJECT, *, stdout=subprocess.PIPE, env=None):
        rows_file = self.root / "test-signed-tables.json"
        save(rows_file, self.rows)
        # 子进程仅替换测试 DLL 的签后对照表，保留 CLI 返回和解释器退出。
        bootstrap = """
import json
from pathlib import Path
import sys
from unittest.mock import patch

eng, rows_file, *arguments = sys.argv[1:]
sys.path.insert(0, eng)
import verify_r5_consumer_package_preflight as preflight
sys.argv = [preflight.__file__, *arguments]
with patch.object(preflight, "release_tables", return_value=json.loads(Path(rows_file).read_bytes())):
    sys.exit(preflight.main())
"""
        return subprocess.run(
            [sys.executable, "-B", "-c", bootstrap, str(ENG), str(rows_file), "capture",
             "--assets", str(self.assets), "--project", project, "--target", TFM, "--assembly", assembly,
             *self.directory_args(), "--output", str(output)],
            stdout=stdout, stderr=subprocess.PIPE, timeout=30, env=env,
        )

    def test_capture_process_stdout_is_utf8_with_unicode_names_under_other_stdio_encodings(self):
        project, assembly = "项目 调度.Job", "调度 Worker"
        self.fixture(project=project, assembly=assembly)
        records = []
        for index, encoding in enumerate(("ascii:strict", "utf-16")):
            with self.subTest(encoding=encoding):
                output = self.root / f"handoff-{index}"
                env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "1", "PYTHONIOENCODING": encoding}
                process = self.capture_process(output, project, assembly, env=env)
                self.assertEqual((process.returncode, process.stderr), (0, b""))
                record = json.loads(process.stdout.decode("utf-8"))
                self.assertIn(project.encode("utf-8"), process.stdout)
                self.assertIn(assembly.encode("utf-8"), process.stdout)
                self.assert_capture(output, record, assembly, ["AutoMapper.dll", "AutoMapper.Collection.dll"],
                                    project=project)
                records.append(process.stdout)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0], records[1])

    def test_capture_process_closed_stdout_exits_one_and_rolls_back_only_new_handoff(self):
        self.fixture()
        prior = self.root / "prior-handoff"
        old_record = self.capture_process(prior)
        self.assertEqual((old_record.returncode, old_record.stderr), (0, b""))
        record_path = self.root / "old-capture.json"
        record_path.write_bytes(old_record.stdout)
        preserved = {path: path.read_bytes() for path in
                     (self.assets, *self.directory.iterdir(), *prior.iterdir(), record_path)}

        output = self.root / "handoff"
        read, write = os.pipe()
        os.close(read)
        with os.fdopen(write, "wb") as pipe:
            process = self.capture_process(output, stdout=pipe, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(process.returncode, 1, process.stderr)
        diagnostic = process.stderr.decode("utf-8")
        self.assertIn("构建记录写出失败", diagnostic)
        self.assertIn(str(output), diagnostic)
        self.assertNotIn("Exception ignored while flushing", diagnostic)
        self.assertFalse(output.exists())
        self.assertFalse(list(self.root.glob(".r5-capture-*")))
        self.assertEqual({path: path.read_bytes() for path in preserved}, preserved)

    def test_capture_preserves_raw_bytes_and_anchors_small_closure_for_retained_publish(self):
        self.fixture()
        self.assets.write_bytes(b"\xef\xbb\xbf" + self.assets.read_bytes() + b"\r\n")
        self.deps_path.write_bytes(self.deps_path.read_bytes() + b"\t\r\n  ")
        (self.directory / f"{PROJECT}.runtimeconfig.json").write_text("{}", encoding="utf-8")
        (self.directory / "ThirdParty.dll").write_bytes(b"not a maintained package")
        output = self.root / "handoff"
        record = self.capture()
        self.assert_capture(output, record, PROJECT, ["AutoMapper.dll", "AutoMapper.Collection.dll"])

        report = self.invoke("--assets-sha256", record["assetsSha256"], "--deps", str(output / self.deps_path.name),
                             "--deps-sha256", record["depsSha256"], "--publish-manifest",
                             str(output / "publish-sha256.json"), "--manifest-sha256", record["manifestSha256"],
                             assets=output / "project.assets.json")
        self.assertTrue(ABSENT.items() <= report["publishSources"]["directory"].items())
        retained = report["publishSources"]["manifest"]
        self.assert_pass(retained)
        for key, member in ((ENGINE, ENGINE_MEMBER), (COLLECTION, COLLECTION_MEMBER)):
            row = self.member(retained, key)
            name = Path(member).name
            actual = digest(self.directory / name)
            self.assertEqual((row["member"], row["publishPath"], row["sha256"], row["expectedSha256"]),
                             (member, name, actual, actual))

    def test_capture_custom_assembly_keeps_selected_rid_publish_path_and_omits_compile_only_member(self):
        target, assembly = "net10.0/osx-arm64", "调度 Job.Worker"
        assets, deps = self.fixture(target, assembly)
        sdk_nodes = deps["targets"][deps["runtimeTarget"]["name"]]
        selected = "runtimes/osx-arm64/lib/net8.0/AutoMapper.dll"
        other = "runtimes/win-x64/lib/net8.0/AutoMapper.dll"
        path = "modules/special Mapper.dll"
        for node in (assets["targets"][target][ENGINE], sdk_nodes[ENGINE]):
            node["runtime"] = {"lib/net8.0/_._": {}}
            node["runtimeTargets"] = {selected: {"rid": "osx-arm64", "assetType": "runtime"},
                                      other: {"rid": "win-x64", "assetType": "runtime"}}
        sdk_nodes[ENGINE]["runtimeTargets"][selected]["localPath"] = path
        self.rows[1]["du.automapper"]["signedMembers"][selected] = digest(self.directory / "AutoMapper.dll")
        (self.directory / "modules").mkdir()
        (self.directory / "AutoMapper.dll").rename(self.directory / path)
        (self.directory / other).parent.mkdir(parents=True)
        (self.directory / other).write_bytes(b"unselected RID")

        # 入口选中 Abp 的编译资产，发布目录中的同名文件无需采入。
        core, member = "Du.Abp/10.5.4", "lib/net10.0/Abp.dll"
        assets["targets"][target][core] = {"type": "package", "compile": {member: {}},
                                          "runtime": {"lib/net10.0/_._": {}}}
        assets["libraries"][core] = {"type": "package"}
        assets["project"]["frameworks"][TFM]["dependencies"]["Du.Abp"] = {
            "target": "Package", "version": "[10.5.4]", "include": "Compile"}
        (self.directory / "Abp.dll").write_bytes(b"unselected compile-only assembly")
        save(self.assets, assets)
        save(self.deps_path, deps)

        output = self.root / "handoff"
        record = self.capture("--assembly", assembly, target=target)
        self.assert_capture(output, record, assembly, [path, "AutoMapper.Collection.dll"], target)
        output_before = {file.name: file.read_bytes() for file in output.iterdir()}
        error = self.capture("--assembly", assembly, output=output, target=target, expected=1)
        self.assertIn(f"交接目标已存在 {output}", error)
        self.assertEqual({file.name: file.read_bytes() for file in output.iterdir()}, output_before)

    def test_capture_preserves_existing_output_and_rejects_paths_inside_publish(self):
        self.fixture()
        publish_before = {file.name: file.read_bytes() for file in self.directory.iterdir()}
        prior = self.root / "prior"
        prior.mkdir()
        marker = prior / "marker.txt"
        marker.write_bytes(b"old handoff")
        alias = self.root / "publish-alias"
        alias.symlink_to(self.directory, target_is_directory=True)
        dangling = self.root / "dangling"
        dangling.symlink_to(self.root / "missing")
        for label, output, message in (
            ("directory", prior, "交接目标已存在"), ("file", self.assets, "交接目标已存在"),
            ("dangling", dangling, "交接目标已存在"), ("inside", self.directory / "extra", "发布目录之外"),
            ("alias", alias / "extra", "发布目录之外"),
        ):
            with self.subTest(case=label):
                error = self.capture(output=output, expected=1)
                self.assertIn(message, error)
                self.assertIn(str(output), error)
        self.assertEqual(list(prior.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"old handoff")
        self.assertEqual(dangling.readlink(), self.root / "missing")
        self.assertEqual({file.name: file.read_bytes() for file in self.directory.iterdir()}, publish_before)

    def test_capture_preserves_output_created_during_preparation(self):
        self.fixture()
        output = self.root / "handoff"
        marker = output / "other-capture.txt"

        def create_other_handoff(source, destination):
            copyfile(source, destination)
            if destination.name == self.deps_path.name:
                output.mkdir()
                marker.write_bytes(b"created by another capture")

        with patch.object(preflight, "copyfile", side_effect=create_other_handoff):
            error = self.capture(expected=1)
        self.assertIn(f"交接目标已存在 {output}", error)
        self.assertEqual(list(output.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"created by another capture")

    def test_capture_fails_before_writing_for_wrong_target_missing_dll_and_no_maintained_runtime(self):
        assets, deps = self.fixture()
        output = self.root / "handoff"
        report = json.loads(self.capture(target="net9.0", expected=1))
        self.assertEqual((report["graphStatus"], report["target"]), ("unverified", "net9.0"))
        self.assertIn("net10.0", report["errors"][0])
        self.assertFalse(output.exists())

        dll = self.directory / "AutoMapper.dll"
        payload = dll.read_bytes()
        dll.unlink()
        report = json.loads(self.capture(expected=1))
        source = report["publishSources"]["directory"]
        self.assertIn("缺少发布文件 'AutoMapper.dll'", self.member(source, ENGINE)["errors"])
        self.assertEqual(source["verifiedMemberCount"], 1)
        self.assertFalse(output.exists())

        dll.write_bytes(payload)
        self.assert_capture(output, self.capture(), PROJECT, ["AutoMapper.dll", "AutoMapper.Collection.dll"])
        for key in (ENGINE, COLLECTION):
            for node in (assets["targets"][TFM][key], deps["targets"][deps["runtimeTarget"]["name"]][key]):
                node["runtime"] = {"lib/net8.0/_._": {}}
        save(self.assets, assets)
        save(self.deps_path, deps)
        output = self.root / "no-runtime"
        source = json.loads(self.capture(output=output, expected=1))["publishSources"]["directory"]
        self.assertEqual(source["verifiedMemberCount"], 0)
        self.assertIn("缺少可核对", source["pending"][0])
        self.assertFalse(output.exists())

    def test_capture_rejects_copy_with_only_json_whitespace_changed(self):
        self.fixture()
        output = self.root / "handoff"
        for source in (self.assets, self.deps_path):
            with self.subTest(file=source.name):
                original = source.read_bytes()
                modified = original + b"\n"

                def copy_with_whitespace(src, dest):
                    copyfile(src, dest)
                    if dest.name == source.name:
                        dest.write_bytes(modified)

                self.assertEqual(json.loads(original), json.loads(modified))
                with patch.object(preflight, "copyfile", side_effect=copy_with_whitespace):
                    error = self.capture(expected=1)
                self.assertIn(f"副本 {source.name} SHA-256 不符", error)
                self.assertIn(f"预期 {sha256(original).hexdigest()}，实际 {sha256(modified).hexdigest()}", error)
                self.assertEqual(source.read_bytes(), original)
                self.assertFalse(output.exists())

    def test_capture_io_failures_remove_only_new_materials_and_allow_retry(self):
        self.fixture()
        output = self.root / "handoff"
        original = {path: path.read_bytes() for path in
                    (self.assets, self.retained_deps, self.manifest, *self.directory.iterdir())}
        write_text, rename = Path.write_text, Path.rename

        def fail_deps_copy(source, destination):
            if destination.name == self.deps_path.name:
                destination.write_bytes(b"partial copy")
                raise OSError("injected deps copy failure")
            return copyfile(source, destination)

        def fail_manifest_write(path, *args, **kwargs):
            if path.name == self.manifest.name:
                path.write_bytes(b"partial manifest")
                raise OSError("injected manifest write failure")
            return write_text(path, *args, **kwargs)

        def fail_manifest_move(path, destination):
            if destination == output.resolve() / self.manifest.name:
                raise OSError("injected manifest move failure")
            return rename(path, destination)

        for operation, failure, diagnostic in (
            (patch.object(preflight, "copyfile", side_effect=fail_deps_copy), "copy", "injected deps copy failure"),
            (patch.object(Path, "write_text", fail_manifest_write), "write", "injected manifest write failure"),
            (patch.object(Path, "rename", fail_manifest_move), "move", "injected manifest move failure"),
        ):
            with self.subTest(case=failure), operation:
                self.assertIn(diagnostic, self.capture(expected=1))
                self.assertFalse(output.exists())
                self.assertEqual({path: path.read_bytes() for path in original}, original)
        self.assert_capture(output, self.capture(), PROJECT, ["AutoMapper.dll", "AutoMapper.Collection.dll"])

    def test_capture_invalid_usage_requires_output_and_directory_and_rejects_unsafe_assembly(self):
        for args, diagnostic in (
            (tuple(self.directory_args()), "--output"),
            (("--output", str(self.root / "handoff")), "--publish-dir"),
            ((*self.directory_args(), "--output", str(self.root / "handoff"), "--assembly", "../escape"), "程序集名"),
        ):
            with self.subTest(case=diagnostic):
                _, stderr = self.cli("capture", *args, expected=2)
                self.assertIn(diagnostic, stderr)
        self.assertFalse((self.root / "handoff").exists())


if __name__ == "__main__":
    unittest.main()
