"""统一批次的版本占用、入口和实际依赖图回归。"""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import VerificationError
from verify_preview_handoff import PACKAGES
from verify_unified_consumer import (
    COMMON, NO_DRIVE, SQL_EDGES, SQL_PROVIDERS, SUGAR, SUGAR_DLL, check_sql_role,
    COLLECTION, COMPONENTS, EXTENSIONS, INTEGRATIONS, SIGNED_ENGINE, checked, check_graph,
    OPTIONS, OPTIONS_CONTENT, OPTIONS_DLL, OPTIONS_KEY, check_mit_index, check_mit_versions, check_overlay, closure, preflight,
)


CORE = "Du.Abp"
ADAPTER = "Du.Abp.AutoMapper"
ENGINE = "Du.AutoMapper"
VERSION = "10.6.0-preview.1.unified.20261215.1"
MAPPING = "16.2.0-unified.20261215.2"


class PreflightTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.ledger = self.root / "ledger.json"
        self.ledger.write_text(json.dumps({ADAPTER: [VERSION]}))
        self.source = self.root / "input.cs"
        self.source.write_text("class Input {}")
        self.plan = {"versions": {CORE: VERSION}, "inputs": {"input.cs": sha256(self.source.read_bytes()).hexdigest()}}

    def run_plan(self):
        return preflight(self.plan, self.root, self.ledger, [self.root])

    def test_other_id_same_version_allowed(self):
        self.assertEqual(self.run_plan(), {"packages": 1, "inputs": 1})

    def test_ledger_blocks_reserved_version_without_archive(self):
        self.plan["versions"] = {ADAPTER: VERSION}
        with self.assertRaisesRegex(VerificationError, "版本已占用"):
            self.run_plan()

    def test_archive_identity_not_file_name(self):
        for suffix in ("nupkg", "snupkg"):
            with self.subTest(suffix=suffix), TemporaryDirectory() as feed:
                with ZipFile(Path(feed) / ("other." + suffix), "w") as archive:
                    version = VERSION.replace("10.6.0-", "10.6.0.0-").upper()
                    archive.writestr("Other.nuspec", "<package><metadata><id>du.abp</id>"
                                     f"<version>{version}+old</version></metadata></package>")
                with self.assertRaisesRegex(VerificationError, "版本已占用"):
                    preflight(self.plan, self.root, self.ledger, [Path(feed)])

    def test_untrusted_plan(self):
        with self.assertRaisesRegex(VerificationError, "SHA-256"):
            checked(self.ledger, "0" * 64)

    def test_source_drift(self):
        self.source.write_text("class Changed {}")
        with self.assertRaisesRegex(VerificationError, "input.cs"):
            self.run_plan()

    def test_missing_inventory_is_not_empty(self):
        with self.assertRaisesRegex(VerificationError, "本地源不存在"):
            preflight(self.plan, self.root, self.ledger, [self.root / "missing"])

    def test_mit_reuse_is_separate_from_occupied_local_versions(self):
        collection = "11.0.2-preview.local.20261215.2"
        self.plan["versions"][COLLECTION] = collection
        with self.assertRaisesRegex(VerificationError, "不接受"):
            self.run_plan()
        self.plan.update(mapperLine="Mit14", reused={ENGINE: {"version": "14.0.2", "sha256": SIGNED_ENGINE}})
        self.ledger.write_text(json.dumps({ENGINE: ["14.0.2"]}))
        with self.assertRaisesRegex(VerificationError, "缺少签后"):
            self.run_plan()
        self.ledger.write_text(json.dumps({COLLECTION: [collection.upper() + "+metadata"]}))
        with self.assertRaisesRegex(VerificationError, "版本已占用"):
            self.run_plan()

    def test_mit_blocks_drift_and_rebuilt_engine(self):
        collection = "11.0.2-preview.local.20261215.2"
        check_mit_versions({CORE: VERSION, COLLECTION: collection})
        for name, value in ((ADAPTER, VERSION + "1"), (COLLECTION, "11.0.2-preview.local.20261214.1"),
                            (COLLECTION, "11.0.2-preview.local.20261215.0"), (ENGINE, "14.0.2"),
                            (ENGINE, MAPPING)):
            with self.subTest(value=value), self.assertRaises(VerificationError):
                check_mit_versions({CORE: VERSION, name: value})


class RoleTests(unittest.TestCase):
    def setUp(self):
        self.rows = {
            CORE: {"version": VERSION, "dependencies": {}},
            ENGINE: {"version": MAPPING, "dependencies": {}},
            ADAPTER: {"version": VERSION, "dependencies": {CORE: f"[{VERSION}]", ENGINE: f"[{MAPPING}]"}},
        }
        for name, row in self.rows.items():
            row["dll"] = {"path": f"lib/net10.0/{name[3:]}.dll"}
        self.direct = {ADAPTER: {"version": f"[{VERSION}, {VERSION}]"}}
        self.graph = {name + "/" + row["version"]: {"type": "package", "dependencies": row["dependencies"].copy(),
                                                    "runtime": {row["dll"]["path"]: {}}}
                      for name, row in self.rows.items()}
        self.libraries = {key: {"type": "package", "path": key.lower()} for key in self.graph}
        self.restore = {"projectPath": str(Path.cwd() / "App.csproj"),
                        "frameworks": {"net10.0": {"projectReferences": {}}}}
        self.edges = self.graph[ADAPTER + "/" + VERSION]["dependencies"]

    def verify(self):
        data = {"libraries": self.libraries, "targets": {"net10.0": self.graph},
                "project": {"restore": self.restore, "frameworks": {"net10.0": {"dependencies": self.direct}}}}
        return check_graph(data, self.rows, [ADAPTER])

    def test_mit_index_requires_exact_mapping_edges_and_asset_targets(self):
        collection = "11.0.2-preview.local.20261215.2"
        self.rows[ENGINE].update(version="14.0.2", nupkg={"sha256": SIGNED_ENGINE})
        self.rows[COLLECTION] = {"version": collection, "dependencies": {ENGINE: "[14.0.2]"}}
        self.rows[ADAPTER]["dependencies"].update({ENGINE: "[14.0.2]", COLLECTION: f"[{collection}]"})
        for name in (ENGINE, COLLECTION):
            self.rows[name]["dll"] = {"path": f"lib/net8.0/{name[3:]}.dll"}
        data = {"targets": {"net10.0": {}}}
        check_mit_index(self.rows, data)
        self.rows[COLLECTION]["dependencies"][ENGINE] = "14.0.2"
        with self.assertRaisesRegex(VerificationError, "精确边"):
            check_mit_index(self.rows, data)
        self.rows[COLLECTION]["dependencies"][ENGINE] = "[14.0.2]"
        self.rows[ENGINE]["dll"]["path"] = "lib/net10.0/AutoMapper.dll"
        with self.assertRaisesRegex(VerificationError, "资产目标"):
            check_mit_index(self.rows, data)

    def test_exact(self):
        self.assertEqual(self.verify(), sorted(self.rows))

    def test_missing_edge_even_if_package_present(self):
        self.edges.pop(ENGINE)
        with self.assertRaisesRegex(VerificationError, ENGINE):
            self.verify()

    def test_range_even_if_resolved_version_matches(self):
        self.edges[ENGINE] = MAPPING
        with self.assertRaisesRegex(VerificationError, "未|非核准"):
            self.verify()

    def test_old_or_duplicate_provider(self):
        for name in ("Abp", "AutoMapper", "AutoMapper.Collection", "Du.Abp.Legacy.AutoMapper"):
            with self.subTest(name=name):
                key = name + "/1.0.0"
                self.graph[key] = {"type": "package"}
                with self.assertRaisesRegex(VerificationError, name):
                    self.verify()
                self.graph.pop(key)

    def test_project_cannot_substitute_for_package(self):
        self.graph[CORE + "/" + VERSION]["type"] = "project"
        with self.assertRaisesRegex(VerificationError, CORE):
            self.verify()

    def test_unexpected_direct_reference(self):
        self.direct[ENGINE] = {"version": f"[{MAPPING}]"}
        with self.assertRaisesRegex(VerificationError, ENGINE):
            self.verify()

    def add_external(self, name):
        key = name + "/1.0.0"
        self.libraries[key] = {"type": "package", "path": key.lower()}
        self.graph[key] = {"type": "package"}
        return self.graph[key]

    def test_application_dependency_can_use_third_party_packages(self):
        self.direct["External.Client"] = {"version": "1.0.0"}
        self.add_external("External.Client")["dependencies"] = {"External.Support": "1.0.0"}
        self.add_external("External.Support")["runtime"] = {"lib/net10.0/Support.dll": {}}
        self.assertEqual(self.verify(), sorted(self.rows))

    def test_reject_unreachable_package(self):
        self.add_external("Other.Provider")
        with self.assertRaisesRegex(VerificationError, "Other.Provider"):
            self.verify()

    def test_reject_external_edge_absent_from_index(self):
        self.add_external("Other.Provider")
        self.edges["Other.Provider"] = "1.0.0"
        with self.assertRaisesRegex(VerificationError, "Other.Provider"):
            self.verify()

    def test_reject_framework_dependency_of_third_party(self):
        self.direct["External.Client"] = {"version": "1.0.0"}
        self.add_external("External.Client")["dependencies"] = {CORE: f"[{VERSION}]"}
        with self.assertRaisesRegex(VerificationError, CORE):
            self.verify()

    def test_reject_unapproved_assets_even_under_unrelated_name(self):
        self.direct["External.Client"] = {"version": "1.0.0"}
        for group in ("compile", "runtime", "runtimeTargets"):
            for dll in ("ABP.AutoMapper.dll", "AutoMapper.dll", "AutoMapper.Collection.dll", "Abp.dll"):
                with self.subTest(group=group, dll=dll):
                    self.add_external("External.Client")[group] = {f"lib/net10.0/{dll}": {}}
                    with self.assertRaisesRegex(VerificationError, dll):
                        self.verify()

    def test_reject_wrong_owner_even_if_listed_in_index(self):
        self.rows["Du.Legacy"] = self.rows[ADAPTER].copy()
        with self.assertRaisesRegex(VerificationError, "Du.Legacy"):
            self.verify()

    def test_reject_extra_asset_in_approved_package(self):
        self.graph[ADAPTER + "/" + VERSION]["runtime"]["lib/legacy/Abp.AutoMapper.dll"] = {}
        with self.assertRaisesRegex(VerificationError, "lib/legacy/Abp.AutoMapper.dll"):
            self.verify()

    def test_only_referenced_project_can_supply_roots(self):
        self.direct.clear()
        key = "Application/1.0.0"
        self.graph[key] = {"type": "project", "dependencies": {ADAPTER: f"[{VERSION}]"}}
        self.libraries[key] = {"type": "project", "msbuildProject": "Service.csproj"}
        with self.assertRaisesRegex(VerificationError, key):
            self.verify()
        self.restore["frameworks"]["net10.0"]["projectReferences"][str(Path.cwd() / "Service.csproj")] = {}
        self.assertEqual(self.verify(), sorted(self.rows))

    def test_unlisted_direct_reference_must_resolve(self):
        self.direct["Orphan.Package"] = {"version": "1.0.0"}
        with self.assertRaisesRegex(VerificationError, "orphan.package"):
            self.verify()

    def test_library_without_target_is_rejected(self):
        self.libraries["Other.Provider/1.0.0"] = {"type": "package"}
        with self.assertRaisesRegex(VerificationError, "Other.Provider"):
            self.verify()

    def test_unused_data_package_needs_no_dll(self):
        self.rows["Du.Schema"] = {"version": VERSION, "dependencies": {}, "sql": {"path": "schema.sql"}}
        self.assertEqual(self.verify(), sorted([ADAPTER, CORE, ENGINE]))

    def test_selected_package_needs_dll_even_if_it_has_data(self):
        for name in (ADAPTER, CORE):
            with self.subTest(name=name):
                row = self.rows[name]
                dll = row.pop("dll")
                row["sql"] = {"path": "schema.sql"}
                with self.assertRaisesRegex(VerificationError, name):
                    self.verify()
                row["dll"] = dll

    def test_selected_dll_cannot_be_replaced_by_an_unrelated_asset(self):
        self.graph[CORE + "/" + VERSION]["runtime"] = {"lib/net10.0/Other.dll": {}}
        with self.assertRaisesRegex(VerificationError, "Abp.dll"):
            self.verify()

    def test_adapter_must_retain_its_assembly_name(self):
        wrong = "lib/net10.0/Other.dll"
        self.rows[ADAPTER]["dll"]["path"] = wrong
        self.graph[ADAPTER + "/" + VERSION]["runtime"] = {wrong: {}}
        with self.assertRaisesRegex(VerificationError, ADAPTER):
            self.verify()

    def test_original_package_cannot_be_authorized_by_index(self):
        self.rows["Abp"] = {"version": VERSION, "dependencies": {}, "dll": {"path": "lib/net10.0/Other.dll"}}
        self.rows[ADAPTER]["dependencies"]["Abp"] = f"[{VERSION}]"
        self.edges["Abp"] = f"[{VERSION}]"
        key = "Abp/" + VERSION
        self.graph[key] = {"type": "package", "runtime": {"lib/net10.0/Other.dll": {}}}
        self.libraries[key] = {"type": "package", "path": key.lower()}
        with self.assertRaisesRegex(VerificationError, "Abp"):
            self.verify()


class SqlRoleTests(unittest.TestCase):
    target = ".NETCoreApp,Version=v10.0"

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "out"
        self.root.mkdir()
        self.deps = self.root / "App.deps.json"
        self.row = {"version": "0.2.0-preview.unified.20261221.3", "dependencies": dict(SQL_EDGES)}
        self.parent = f"{SUGAR}/{self.row['version']}"
        graph = {f"{name}/{version}": {} for name, version in SQL_EDGES.items()}
        graph[self.parent] = {"dependencies": dict(SQL_EDGES)}
        for dll, owner in SQL_PROVIDERS.items():
            asset = SUGAR_DLL if owner == NO_DRIVE else "lib/net10.0/" + dll
            graph[owner] = {"runtime": {asset: {}}, "compile": {asset: {}}}
            (self.root / dll).write_bytes(b"new")
        graph[NO_DRIVE]["dependencies"] = {"Newtonsoft.Json": "13.0.2", "SystemCommon": "8.5.0"}
        graph[COMMON] = {"dependencies": {
            "Microsoft.Data.SqlClient": "5.2.2", "System.IdentityModel.Tokens.Jwt": "7.6.3"},
            "compile": {SUGAR_DLL: {}}, "runtime": {SUGAR_DLL: {}}}
        libraries = {key: {"type": "package", "files": list(item.get("runtime", {}))}
                     for key, item in graph.items()}
        self.graph = graph
        self.data = {"targets": {"net10.0": graph}, "libraries": libraries}
        self.runtime = deepcopy(graph)
        self.runtime[COMMON] = {"dependencies": graph[COMMON]["dependencies"]}
        self.runtime[NO_DRIVE]["runtime"][SUGAR_DLL]["assemblyVersion"] = "5.1.4.222"
        self.manifest = {"runtimeTarget": {"name": self.target}, "targets": {self.target: self.runtime},
                         "libraries": deepcopy(libraries)}
        self.pins = {}
        for key, content in ((NO_DRIVE, b"new"), (COMMON, b"old")):
            folder = self.root.parent / "cache" / key.lower()
            (folder / SUGAR_DLL).parent.mkdir(parents=True)
            (folder / SUGAR_DLL).write_bytes(content)
            archive = folder / (key.lower().replace("/", ".") + ".nupkg")
            with ZipFile(archive, "w") as package:
                package.writestr(SUGAR_DLL, content)
            self.pins[key] = sha256(archive.read_bytes()).hexdigest()

    def verify(self):
        self.deps.write_text(json.dumps(self.manifest))
        with patch.dict("verify_unified_consumer.SUGAR_ARCHIVES", self.pins):
            check_sql_role(self.row, self.data, self.root.parent / "cache", self.root)

    def test_candidates_and_effective_owner(self):
        self.verify()
        self.graph[COMMON]["compile"] = self.graph[COMMON]["runtime"] = {"lib/netstandard2.1/_._": {}}
        self.verify()
        self.runtime[COMMON]["runtime"] = {SUGAR_DLL: {}}
        with self.assertRaisesRegex(VerificationError, "提供方"):
            self.verify()

    def test_old_or_missing_selection(self):
        for name in SQL_EDGES:
            with self.subTest(name=name), self.assertRaisesRegex(VerificationError, "显式锁定"):
                self.row["dependencies"] = SQL_EDGES | {name: "1.0.0"}
                self.verify()
        self.row["dependencies"] = dict(SQL_EDGES)
        self.row["version"] = "0.2.0-preview.unified.20261221.2"
        with self.assertRaisesRegex(VerificationError, "换号"):
            self.verify()

    def test_reject_other_drivers(self):
        for graph in (self.graph, self.runtime):
            for name in ("Oscar.Data.SqlClient", "SqlSugarCore", "DuckDB.NET.Data", "MySqlConnector",
                         "Oracle.ManagedDataAccess.Core", "Kdbndp", "DM.DmProvider"):
                with self.subTest(name=name), patch.dict(graph, {name + "/1": {}}), self.assertRaisesRegex(
                        VerificationError, "三库之外"):
                    self.verify()
        self.data["libraries"][COMMON]["files"].append("lib/Oscar.dll")
        with self.assertRaisesRegex(VerificationError, "Oscar"):
            self.verify()

    def test_bad_output_and_missing_evidence(self):
        with self.assertRaisesRegex(VerificationError, "deps.json"):
            check_sql_role(self.row, self.data, self.root.parent / "cache", self.root)
        (self.root / "SqlSugar.dll").write_bytes(b"old")
        with self.assertRaisesRegex(VerificationError, "输出摘要"):
            self.verify()
        (self.root / "SqlSugar.dll").write_bytes(b"new")
        (self.root / "Oscar.Data.SqlClient.dll").touch()
        with self.assertRaisesRegex(VerificationError, "Oscar"):
            self.verify()

    def test_manifest_without_nodrive_is_rejected(self):
        with patch.dict(self.runtime[NO_DRIVE], {"runtime": {}}), self.assertRaisesRegex(
                VerificationError, "生效资产"):
            self.verify()
        with patch.dict(self.runtime[NO_DRIVE], {"compile": {"other/SqlSugar.dll": {}}}), self.assertRaisesRegex(
                VerificationError, "路径不符"):
            self.verify()

    def test_driver_and_candidate_drift(self):
        with patch.dict(self.runtime["Npgsql/11.0.0"], {"runtime": {}}), self.assertRaisesRegex(
                VerificationError, "运行驱动"):
            self.verify()
        with patch.dict(self.graph[NO_DRIVE], {"runtimeTargets": {"x/SqlSugar.dll": {}}}), self.assertRaises(
                VerificationError):
            self.verify()
        (self.root.parent / "cache" / NO_DRIVE.lower() / SUGAR_DLL).write_bytes(b"old")
        with self.assertRaisesRegex(VerificationError, "候选 DLL"):
            self.verify()


class CombinationTests(unittest.TestCase):
    component = "0.2.0-preview.unified.20261221.4"
    addon = "Du.Example.Module"

    def setUp(self):
        versions = dict.fromkeys(PACKAGES, "10.6.0-preview.1.unified.20261221.3")
        versions.update({ENGINE: "14.0.2", COLLECTION: "11.0.2-preview.local.20261221.2"})
        versions.update(dict.fromkeys(INTEGRATIONS, self.component))
        versions.update(dict.fromkeys(EXTENSIONS, self.component + "1"))
        edges = COMPONENTS | {ADAPTER: {ENGINE, COLLECTION, CORE}, COLLECTION: {ENGINE}}
        self.rows = {}
        for name, version in versions.items():
            tfm = "net8.0" if name in (ENGINE, COLLECTION) else "net10.0"
            self.rows[name] = {
                "version": version, "source": {"mode": "sample"}, "manifestSha256": "a" * 64, "target": tfm,
                "dependencies": {dep: f"[{versions[dep]}]" for dep in edges.get(name, ())},
                "dll": {"path": f"lib/{tfm}/{name[3:]}.dll", "sha256": "b" * 64},
                "pdb": {"path": f"lib/{tfm}/{name[3:]}.pdb", "sha256": "c" * 64}, "snupkg": {"sha256": "d" * 64},
                "nupkg": {"sha256": SIGNED_ENGINE if name == ENGINE else "e" * 64},
            }
        self.foundation = deepcopy({k: v for k, v in self.rows.items() if k not in COMPONENTS})
        self.overlay = {"indexSha256": "f" * 64, "roles": {"sample": [self.addon]}, "packages": {
            self.addon: {"assembly": "ExampleModule", "version": self.component,
                         "dll": {"path": "lib/net10.0/ExampleModule.dll", "sha256": "b" * 64},
                         "nupkg": {"sha256": "a" * 64},
                         "dependencies": {"Du.Abp.MailKit": f"[{self.component}]"}}}}

    def verify(self, roots, overlay=None):
        extra = check_overlay(self.rows, overlay, "f" * 64, "sample", roots) if overlay else {}
        rows = self.rows | extra
        graph = {}
        direct = {n: {"version": f"[{rows[n]['version']}]"} for n in roots}
        for name in closure(rows, roots):
            row = rows[name]
            asset = {row["dll"]["path"]: {}}
            graph[name + "/" + row["version"]] = {
                "type": "package", "dependencies": row["dependencies"], "compile": asset, "runtime": asset}
        data = {"targets": {"net10.0": graph}, "project": {"frameworks": {"net10.0": {"dependencies": direct}}},
                "libraries": {k: {"type": "package", "path": k.lower()} for k in graph}}
        check_mit_index(self.rows, data, self.foundation, extra)
        return check_graph(data, rows, roots)

    def test_groups_and_roles(self):
        for group in (INTEGRATIONS, EXTENSIONS):
            check_mit_versions({k: self.rows[k]["version"] for k in group})
        self.assertEqual(len(self.verify(list(self.rows))), 27)
        self.assertEqual(self.verify(["Du.Abp.MailKit"]), [CORE, "Du.Abp.MailKit"])
        self.assertEqual(self.verify([self.addon], self.overlay), [CORE, "Du.Abp.MailKit", self.addon])

    def test_requires_complete_frozen_input(self):
        with self.assertRaisesRegex(VerificationError, "冻结"):
            check_mit_index(self.rows, {})
        self.rows[CORE]["nupkg"]["path"] = "other/feed.nupkg"
        self.assertEqual(self.verify([CORE]), [CORE])
        self.rows[CORE]["nupkg"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(VerificationError, "冻结归档"):
            self.verify([CORE])

    def test_unused_component_is_still_bound(self):
        original = self.rows["Du.Abp.MailKit"]
        for change in ({"version": self.component + "2"}, {"dependencies": {}},
                       {"dependencies": {CORE: self.rows[CORE]["version"]}}):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                self.rows["Du.Abp.MailKit"] = original | change
                self.verify([CORE])
        self.rows.pop("Du.Abp.MailKit")
        with self.assertRaisesRegex(VerificationError, "缺少"):
            self.verify([CORE])

    def test_preflight_rejects_partial_groups_unknown_id_and_old_date(self):
        for group, version in (([self.addon], self.component), (["Du.Abp.MailKit"], self.component),
                               (EXTENSIONS, "0.2.0-preview.unified.20261215.1")):
            with self.subTest(group=group), self.assertRaises(VerificationError):
                check_mit_versions(dict.fromkeys(group, version))

    def test_overlay_must_match_role_digest_and_assembly(self):
        with self.assertRaisesRegex(VerificationError, "入口"):
            self.verify([CORE], self.overlay)
        with self.assertRaisesRegex(VerificationError, "组合摘要"):
            self.verify([self.addon], self.overlay | {"indexSha256": "0" * 64})
        row = self.overlay["packages"][self.addon]
        row["assembly"] = "Abp"
        with self.assertRaisesRegex(VerificationError, "资产目标"):
            self.verify([self.addon], self.overlay)
        row["dll"]["path"] = "lib/net10.0/Abp.dll"
        with self.assertRaisesRegex(VerificationError, "提供"):
            self.verify([self.addon], self.overlay)
        self.overlay["packages"][CORE.lower()] = row
        with self.assertRaisesRegex(VerificationError, "重复"):
            self.verify([self.addon], self.overlay)

    def test_overlay_mixed_batches(self):
        row = self.overlay["packages"][self.addon]
        self.overlay["packages"]["Du.Example.Support"] = row | {"version": self.component + "1"}
        with self.assertRaisesRegex(VerificationError, "混批"):
            self.verify([self.addon], self.overlay)

    def test_combination_rejects_project(self):
        with self.assertRaisesRegex(VerificationError, "禁止工程"):
            check_mit_index(self.rows, {"targets": {"net10.0": {"Other/1": {"type": "project"}}}},
                            self.foundation)

    def test_web_pruning_requires_platform_parent_and_verified_assets(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            cache, output = directory / "cache", directory / "bin"
            folder = cache / OPTIONS_KEY.lower()
            dll = folder / OPTIONS_DLL
            dll.parent.mkdir(parents=True)
            output.mkdir()
            published = output / dll.name
            dll.write_bytes(b"options")
            published.write_bytes(dll.read_bytes())
            archive = folder / f"{OPTIONS.lower()}.11.0.1.nupkg"
            with ZipFile(archive, "w") as package:
                package.writestr(OPTIONS_DLL, dll.read_bytes())
            meta = folder / ".nupkg.metadata"
            meta.write_text(json.dumps({"source": "feed", "contentHash": OPTIONS_CONTENT}))
            for rows in (self.rows, self.foundation):
                rows[ENGINE]["dependencies"] = {OPTIONS: "8.0.0"}
                rows[CORE]["dependencies"] = {OPTIONS: "11.0.1", "Other": "1.0.0"}
            project = {"restore": {"projectPath": "Sample.csproj", "sources": {"feed": {}}},
                       "frameworks": {"net10.0": {
                           "frameworkReferences": {"Microsoft.AspNetCore.App": {"privateAssets": "none"}},
                           "packagesToPrune": {OPTIONS: "(,10.0.32767]"}}}}
            spec = directory / "Sample.csproj.nuget.dgspec.json"
            spec.write_text(json.dumps({"projects": {"Sample.csproj": project}}))

            def node(asset, deps):
                return {"type": "package", "compile": {asset: {}}, "runtime": {asset: {}}, "dependencies": deps}

            engine = ENGINE + "/14.0.2"
            parent = CORE + "/" + self.rows[CORE]["version"]
            graph = {engine: node(self.rows[ENGINE]["dll"]["path"], {}),
                     parent: node(self.rows[CORE]["dll"]["path"], self.rows[CORE]["dependencies"].copy()),
                     OPTIONS_KEY: node(OPTIONS_DLL, {})}
            data = {"project": project, "targets": {"net10.0": graph},
                    "libraries": {OPTIONS_KEY: {"files": [OPTIONS_DLL], "sha512": OPTIONS_CONTENT}}}

            def verify():
                check_mit_index(self.rows, data, self.foundation, assets=directory / "project.assets.json",
                                cache=cache, output=output)

            with patch("verify_unified_consumer.OPTIONS_ARCHIVE", sha256(archive.read_bytes()).hexdigest()):
                verify()
                fw = project["frameworks"]["net10.0"]
                for target, key, value in (
                    (fw, "frameworkReferences", {}), (fw, "packagesToPrune", {OPTIONS: "(,11.0.1]"}),
                    (project["restore"], "sources", {}), (graph[parent], "dependencies", {"Other": "1.0.0"}),
                    (graph[parent], "dependencies", {OPTIONS: "11.0.1"}),
                    (graph[engine], "dependencies", {OPTIONS: "9.0.0"}),
                    (graph[OPTIONS_KEY], "runtime", {}), (graph[OPTIONS_KEY], "compile", {}),
                    (graph[OPTIONS_KEY], "runtimeTargets", {OPTIONS_DLL: {}}),
                    (data["libraries"][OPTIONS_KEY], "sha512", "wrong"),
                ):
                    with self.subTest(key=key, value=value), patch.dict(target, {key: value}):
                        with self.assertRaises(VerificationError):
                            verify()
                with patch.dict(graph, {"Other/1.0.0": node(OPTIONS_DLL, {})}):
                    with self.assertRaisesRegex(VerificationError, "重复提供"):
                        verify()
                for file in (archive, dll, published, spec, meta):
                    with self.subTest(file=file):
                        original = file.read_bytes()
                        file.write_bytes(b'{"projects": {}, "source": "wrong"}')
                        with self.assertRaises(VerificationError):
                            verify()
                        file.write_bytes(original)
                        verify()
