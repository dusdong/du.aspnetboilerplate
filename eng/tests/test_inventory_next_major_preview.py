"""验证逐件清单保留实际 nuspec 约束及发布前序。"""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from test_verify_preview_handoff import COMMIT, dump, handoff, package, sha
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

    def test_production_inventory_rebuilds_hosted_digests_and_checks_integration_baseline(self):
        version = handoff.FRAMEWORK_10_6
        self.enterContext(patch.object(handoff, "PACKAGES", {self.base}))
        self.enterContext(patch.object(handoff, "CORE", {self.base}))
        self.enterContext(patch.object(handoff, "verify", return_value=COMMIT))
        before = {"aspnetboilerplate": "b" * 40, "AutoMapper": "c" * 40}
        after = before | {"aspnetboilerplate": COMMIT}
        links = self.enterContext(patch.object(inventory, "links_at", side_effect=[before, after]))
        counts = {"verified": 1}
        proof = {"schema": 1, "version": version, "commit": COMMIT, "counts": counts}
        row = {"counts": counts, "dll": {}, "pdb": {}}
        receipt = dump(proof | {"packages": {self.base: row}})
        manifest = {"mainCommit": "d" * 40, "frameworkCommit": COMMIT, "frameworkTree": "e" * 40,
                    "mapping": {}, "archives": {}, "version": version,
                    "receipts": {"source-link": {"sha256": sha(receipt)}}}
        outer = self.root / "sealed.zip"
        prefix = f"preview-{COMMIT[:8]}/"
        with ZipFile(outer, "w") as archive:
            for kind in handoff.KINDS:
                relative = handoff.archive_path(self.base, kind, version)
                path = self.root / relative
                package(path, self.base, kind, COMMIT, {})
                descriptor = handoff.descriptor(path)
                manifest["archives"][relative] = descriptor
                archive.write(path, prefix + relative)
                line = f"{descriptor['sha256']}  {path.name}"
                archive.writestr(f"checksums/{kind}.sha256", line)
                if kind == "nupkg":
                    archive.writestr("checksums/core-nupkg.sha256", line)
                    with ZipFile(path) as main:
                        members = {relative: {"sha256": descriptor["sha256"],
                                              "members": {k: sha(main.read(k)) for k in main.namelist()}}}
            archive.writestr(prefix + "evidence/source-link.json", receipt)
            archive.writestr(prefix + "mapping.json", dump({"independentReuse": {}}))
            archive.writestr(prefix + "manifest.json", dump(manifest))
        (self.root / "manifest.json").write_bytes(dump(manifest))
        result = inventory.inventory(self.root, outer, version=version, manifest_path="manifest.json",
                                     zip_sha256=sha(outer.read_bytes()), manifest_sha256=sha(dump(manifest)))
        self.assertEqual(result["coordinationBaseline"], "a2d5d547c0893a36a3905e3b081a037aeece9816")
        self.assertEqual(links.call_args_list[0].args[1], result["coordinationBaseline"])
        summary = proof | {"packages": {self.base: counts}, "proofSha256": sha(receipt)}
        for key, data in (("membersSha256", members), ("sourceLinkSummarySha256", summary)):
            self.assertEqual(result[key], sha((json.dumps(data, sort_keys=True, indent=2) + "\n").encode()))

    def test_outer_archive_digest_is_checked_before_extraction(self):
        invalid = self.root / "candidate.zip"
        with ZipFile(invalid, "w") as archive:
            archive.writestr("manifest.json", "{}")
        with self.assertRaisesRegex(handoff.HandoffError, "冻结 ZIP SHA-256 不符"):
            inventory.inventory(self.root, invalid)
