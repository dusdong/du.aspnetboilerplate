"""统一批次的版本占用、入口和实际依赖图回归。"""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import VerificationError
from verify_unified_consumer import checked, check_graph, preflight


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
