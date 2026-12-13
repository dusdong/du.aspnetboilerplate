"""下一主版本公开读回的批次、文件成员和来源边界。"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import next_major_public as public
from next_major_public_consumer import assert_public_config, restore_origin
from verify import VerificationError


class PublicPreviewTests(unittest.TestCase):
    def test_symbol_inspector_is_read_from_selected_production_commit(self):
        inventory, _, _ = public.framework_10_6_inputs()
        for version, expected in ((public.FRAMEWORK_10_6, inventory["frameworkCommit"]),
                                  (public.VERSION, public.FRAMEWORK)):
            with self.subTest(version=version), patch.object(public.subprocess, "check_output",
                                                             side_effect=FileNotFoundError) as git:
                with self.assertRaises(FileNotFoundError):
                    public.verify_source_link(None, None, None, None, "Du.Abp", version=version, inventory=inventory)
                self.assertEqual(git.call_args.args[0][-1], f"{expected}:nupkg/inspect-next-major.cs")

    def test_rejects_verified_old_release_receipt(self):
        old = {"schema": 1, "packageId": "Du.AutoMapper", "version": "14.0.2", "status": "verified"}
        with self.assertRaisesRegex(VerificationError, "批次、包、版本"):
            public.receipt_identity(old, "Du.Abp")

    def test_rejects_frozen_main_as_signed_download(self):
        _, items, _ = public.preview_inputs()
        digest = items["Du.Abp", "nupkg"]["sha256"]
        receipt = public.preview_identity("Du.Abp") | {"status": "verified",
                  "main": {"uploadSha256": digest, "downloadSha256": digest}}
        with self.assertRaisesRegex(VerificationError, "已验主包摘要不符"):
            public.receipt_identity(receipt, "Du.Abp")

    def test_rejects_changed_member_with_signature_entry_present(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        archive = root / "package.nupkg"
        with ZipFile(archive, "w") as package:
            package.writestr("Du.Abp.nuspec", "different")
            package.writestr(".signature.p7s", "unparsed fixture")
        with self.assertRaisesRegex(VerificationError, "冻结成员集合或摘要不符.*Du.Abp.nuspec"):
            public.check_members(archive, {"Du.Abp.nuspec": "1" * 64})

    def test_rejects_local_source_in_configuration(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        config = root / "NuGet.Config"
        config.write_text(f'<configuration><packageSources><clear/><add key="nuget.org" value="{public.NUGET_SOURCE}"/>'
                          '<add key="local" value="/feed"/></packageSources></configuration>', encoding="utf-8")
        with self.assertRaisesRegex(VerificationError, "仅含 nuget.org 单一来源"):
            assert_public_config(config)

    def test_rejects_local_cache_metadata_even_with_official_source_in_graph(self):
        cache = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        config = cache / "NuGet.Config"
        directory = cache / "du.abp" / public.VERSION
        directory.mkdir(parents=True)
        public.write_json(directory / ".nupkg.metadata", {"source": "/local/feed"})
        assets = {"project": {"restore": {"sources": {public.NUGET_SOURCE: {}}, "packagesPath": str(cache),
                  "configFilePaths": [str(config)], "frameworks": {"net10.0": {"projectReferences": {}}}}},
                  "packageFolders": {str(cache): {}}, "libraries": {"Du.Abp": {
                      "path": f"du.abp/{public.VERSION}", "type": "package"}}}
        with self.assertRaisesRegex(VerificationError, "并非从 nuget.org 下载"):
            restore_origin(assets, cache, config)
