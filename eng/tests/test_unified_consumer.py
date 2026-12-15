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
        self.direct = {ADAPTER: {"version": f"[{VERSION}, {VERSION}]"}}
        self.graph = {name + "/" + row["version"]: {"type": "package", "dependencies": row["dependencies"].copy()}
                      for name, row in self.rows.items()}
        self.edges = self.graph[ADAPTER + "/" + VERSION]["dependencies"]

    def verify(self):
        data = {"targets": {"net10.0": self.graph},
                "project": {"frameworks": {"net10.0": {"dependencies": self.direct}}}}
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
        for name in ("Abp", "AutoMapper", "AutoMapper.Collection", "Du.Abp.Plastic.AutoMapper"):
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
