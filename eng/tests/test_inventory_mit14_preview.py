"""Mit14 冻结入口与历史预览边界，不访问发行服务。"""

from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import inventory_mit14_preview as preview
from verify_preview_handoff import HandoffError


class Mit14PreviewTests(unittest.TestCase):
    def test_symbols_require_their_main_package_from_its_actual_source(self):
        for name, version in preview.VERSIONS.items():
            with self.subTest(name=name):
                edges = preview.prerequisites({"packageId": name, "kind": "snupkg"})
                self.assertEqual(edges, [{
                    "packageId": name, "kind": "nupkg", "version": version,
                    "source": "reuse" if name == "Du.AutoMapper" else "batch",
                }])

    def test_extensions_reject_superseded_version(self):
        links = preview.gitlinks()
        commit = "88f14c4f86dc326eb7b19cef32e0821c925ec9e5"
        record = {"group": "ext", "repository": preview.handoff.REPOSITORY, "commit": commit}
        for name in sorted(preview.EXTENSIONS):
            with self.subTest(name=name):
                with self.assertRaisesRegex(HandoffError, "版本"):
                    preview.check_identity(name, record | {"version": "0.2.0-preview.1"}, links, commit)
                preview.check_identity(name, record | {"version": "0.2.0-preview.2"}, links, commit)
        self.assertEqual({preview.VERSIONS[name] for name in preview.INTEGRATIONS}, {"0.2.0-preview.1"})
        main = {"kind": "nupkg", "packageId": "Du.Abp.Infrastructure",
                "dependencies": [{"id": "Du.Abp.Extension", "version": "[0.2.0-preview.1]"}]}
        with self.assertRaisesRegex(HandoffError, "非本批精确边"):
            preview.prerequisites(main)

    def test_only_symbols_may_omit_license(self):
        metadata = ElementTree.Element("metadata")
        preview.check_license(metadata, "snupkg", "MIT", "symbols")
        with self.assertRaisesRegex(HandoffError, "license"):
            preview.check_license(metadata, "nupkg", "MIT", "main")
        license_node = ElementTree.SubElement(metadata, "license", type="expression")
        license_node.text = "MIT"
        for kind in ("nupkg", "snupkg"):
            preview.check_license(metadata, kind, "MIT", kind)
        for declared_type, value in (("file", "MIT"), ("expression", "Apache-2.0"), ("expression", None)):
            license_node.set("type", declared_type)
            license_node.text = value
            with self.subTest(value=value), self.assertRaisesRegex(HandoffError, "license"):
                preview.check_license(metadata, "snupkg", "MIT", "symbols")
        license_node.text = "MIT"
        ElementTree.SubElement(metadata, "license", type="expression").text = "MIT"
        with self.assertRaisesRegex(HandoffError, "license"):
            preview.check_license(metadata, "snupkg", "MIT", "symbols")

    def test_old_release_cannot_supply_new_files(self):
        inventory, _, _ = preview.public.framework_10_6_inputs()
        old = {item["fileName"] for item in inventory["items"]}
        new = {f"{name}.{version}.{kind}" for name, version in preview.VERSIONS.items()
               if name != preview.ENGINE for kind in preview.handoff.KINDS}
        self.assertEqual((len(old), len(new)), (22, 52))
        self.assertFalse(old & new)
        self.assertEqual(set(preview.gitlinks()) - set(inventory["gitlinks"]), {"abp-web-resources"})

    def test_adapter_requires_same_batch_collection_and_reused_engine(self):
        name = "Du.Abp.AutoMapper"
        deps = [{"id": key, "version": f"[{preview.VERSIONS[key]}]"}
                for key in ("Du.Abp", preview.ENGINE, preview.COLLECTION)]
        main = {"kind": "nupkg", "packageId": name, "dependencies": deps}
        self.assertEqual([p["source"] for p in preview.prerequisites(main)], ["batch", "reuse", "batch"])
        self.assertEqual([p["packageId"] for p in preview.prerequisites(main | {"kind": "snupkg"})], [name])
        for bad in ("[11.0.1]", preview.VERSIONS[preview.COLLECTION]):
            with self.subTest(collection=bad), self.assertRaisesRegex(HandoffError, "非本批精确边"):
                preview.prerequisites(main | {"dependencies": [deps[2] | {"version": bad}]})

    def test_old_commit_rejected_for_extension(self):
        links = preview.gitlinks()
        commit = links["aspnetboilerplate"]
        name = "Du.Abp.Extension"
        record = {"group": "ext", "version": preview.VERSIONS[name],
                  "repository": preview.handoff.REPOSITORY, "commit": commit}
        with self.assertRaisesRegex(HandoffError, "提交不符"):
            preview.check_identity(name, record, links, preview.BASELINE)


if __name__ == "__main__":
    unittest.main()
