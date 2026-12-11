"""验证逐件清单保留实际 nuspec 约束及发布前序。"""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from test_verify_preview_handoff import COMMIT, dump, handoff, package
import inventory_next_major_preview as inventory


class PreviewInventoryTests(unittest.TestCase):
    base = "Du.Abp"
    adapter = "Du.Abp.AutoMapper"
    next_version = f"[{handoff.VERSION}]"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("feed", "symbols", "evidence"):
            (self.root / folder).mkdir()
        self.manifest = {"archives": {}}
        proof = {}
        for name in (self.base, self.adapter):
            proof[name] = {asset: {"path": handoff.archive_member_path(name, kind)}
                           for kind, (_, asset) in handoff.KINDS.items()}
        (self.root / "evidence/source-link.json").write_bytes(dump({"packages": proof}))
        self.enterContext(patch.object(handoff, "PACKAGES", {self.base, self.adapter}))
        self.add_pair(self.base, {"Castle.Core": "5.2.1"})
        self.add_pair(self.adapter, {self.base: self.next_version, "Du.AutoMapper": "[14.0.1]"})

    def add_item(self, name, kind, dependencies):
        relative = handoff.archive_path(name, kind)
        path = self.root / relative
        package(path, name, kind, COMMIT, dependencies)
        self.manifest["archives"][relative] = handoff.descriptor(path)

    def add_pair(self, name, dependencies):
        for kind in handoff.KINDS:
            self.add_item(name, kind, dependencies)

    def test_waves_use_batch_edges_and_symbols_wait_for_their_own_main_package(self):
        items, waves = inventory.release_items(self.root, self.manifest)
        self.assertEqual(waves, [[self.base], [self.adapter]])
        by_identity = {(row["packageId"], row["kind"]): row for row in items}
        main = by_identity[(self.adapter, "nupkg")]
        self.assertEqual(main["prerequisites"], [
            {"packageId": self.base, "version": handoff.VERSION, "kind": "nupkg", "source": "batch"},
            {"packageId": "Du.AutoMapper", "version": "14.0.1", "kind": "nupkg", "source": "reuse"},
        ])
        symbol = by_identity[(self.adapter, "snupkg")]
        self.assertEqual(symbol["dependencies"], main["dependencies"])
        self.assertEqual(symbol["prerequisites"], [
            {"packageId": self.adapter, "version": handoff.VERSION, "kind": "nupkg", "source": "batch"},
        ])
        self.assertNotIn("releaseWave", symbol)
        self.assertEqual(main["releaseWave"], 2)
        base = by_identity[(self.base, "nupkg")]
        self.assertEqual(base["dependencies"], [{"id": "Castle.Core", "version": "5.2.1"}])
        self.assertEqual(base["prerequisites"], [])

    def test_same_batch_dependency_requires_an_exact_version_range(self):
        self.add_pair(self.adapter, {self.base: handoff.VERSION})
        with self.assertRaisesRegex(handoff.HandoffError, "缺少核准的精确版本"):
            inventory.release_items(self.root, self.manifest)

    def test_symbol_dependencies_must_match_the_main_package(self):
        self.add_item(self.adapter, "snupkg", {self.base: self.next_version})
        with self.assertRaisesRegex(handoff.HandoffError, "主包和符号包依赖不一致"):
            inventory.release_items(self.root, self.manifest)

    def test_cyclic_batch_cannot_produce_a_release_order(self):
        self.add_pair(self.base, {self.adapter: self.next_version})
        with self.assertRaisesRegex(handoff.HandoffError, "批内依赖含环"):
            inventory.release_items(self.root, self.manifest)

    def test_outer_archive_digest_is_checked_before_extraction(self):
        invalid = self.root / "candidate.zip"
        with ZipFile(invalid, "w") as archive:
            archive.writestr("manifest.json", "{}")
        with self.assertRaisesRegex(handoff.HandoffError, "冻结 ZIP SHA-256 不符"):
            inventory.inventory(self.root, invalid)
