"""下一主版本公开读回的批次、文件成员和来源边界。"""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import verify_preview_handoff as handoff
import next_major_public as public
import next_major_public_consumer as consumer
from next_major_public_consumer import assert_public_config, restore_origin
from verify import VerificationError, sha256


class PublicSymbolTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        archive = self.enterContext(patch.object(public, "ZipFile"))
        archive.return_value.__enter__.return_value.read.return_value = b"dll"
        self.debug = {"name": "Abp.pdb", "guid": "Ab12", "checksum": "SHA256:test"}
        self.dotnet = Mock()
        self.dotnet.symbol.return_value = self.debug
        self.record = {}

    def verify(self, *statuses, data=b"pdb"):
        replies = iter(statuses)
        client = Mock()

        def get(url, headers):
            self.assertEqual(headers, {"SymbolChecksum": "SHA256:test", "SymbolChecksumValidationSupported": "1"})
            return {"url": url, "httpStatus": next(replies)}, data

        client.get.side_effect = get
        return public.verify_symbols(client, self.dotnet, self.work, None, self.debug["name"][:-4] + ".dll",
                                     hashlib.sha256(b"pdb").hexdigest(), self.record)

    def test_original_codeview_case_after_two_misses(self):
        dll, pdb = self.verify(404, 404, 200)
        self.dotnet.symbol.assert_called_with(self.work, dll, pdb)
        self.assertEqual(self.record["observations"], [
            {"url": f"{public.SYMBOLS}/{name}/{guid}FFFFFFFF/{name}", "httpStatus": status}
            for name, guid, status in (("abp.pdb", "ab12", 404), ("abp.pdb", "AB12", 404), ("Abp.pdb", "AB12", 200))
        ])

    def test_all_missing_and_no_duplicate_paths(self):
        for name, guid, count in (("Abp.pdb", "Ab12", 3), ("abp.pdb", "1234", 1)):
            self.debug.update(name=name, guid=guid)
            with self.assertRaisesRegex(public.Pending, "404"):
                self.verify(*[404] * count)
            self.assertEqual(len(self.record["observations"]), count)

    def test_only_404_can_advance(self):
        for status, error in ((403, VerificationError), (429, public.Pending), (503, public.Pending)):
            with self.subTest(status=status), self.assertRaisesRegex(error, str(status)):
                self.verify(404, status)
            self.assertEqual([r["httpStatus"] for r in self.record["observations"]], [404, status])

    def test_bad_bytes_or_debug_identity_are_terminal(self):
        with self.assertRaisesRegex(VerificationError, "SHA-256"):
            self.verify(200, data=b"wrong")
        self.dotnet.symbol.side_effect = [self.debug, self.debug | {"guid": "bad"}]
        with self.assertRaisesRegex(VerificationError, "调试标识"):
            self.verify(404, 404, 200)


class PublicPreviewTests(unittest.TestCase):
    def test_archived_mapping_matches_frozen_manifest_with_original_git_path(self):
        inventory, _, _ = public.release_inputs(public.FRAMEWORK_10_6)
        manifest = public.read_json(public.FRAMEWORK_10_6_ROOT / "manifest.json")
        self.assertEqual(manifest["mainCommit"], "bd0fea6cd4ec4724dc45858b3192003f613a4986")
        self.assertEqual(manifest["mapping"]["gitPath"], handoff.FRAMEWORK_10_6_MAPPING)
        self.assertEqual(manifest["mapping"], inventory["mapping"])
        archive = public.ROOT / public.FRAMEWORK_10_6_ARCHIVE_MAPPING
        self.assertEqual(sha256(archive), manifest["mapping"]["file"]["sha256"])

    def test_public_mapping_requires_archive_even_with_correct_old_copy(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        relative = ("openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/"
                    "candidate-mapping.json")
        content = (public.ROOT / relative).read_bytes()
        old = root / handoff.FRAMEWORK_10_6_MAPPING
        old.parent.mkdir(parents=True)
        old.write_bytes(content)
        archive = root / relative
        archive.parent.mkdir(parents=True)
        with patch.object(public, "ROOT", root):
            with self.assertRaises(FileNotFoundError) as error:
                public.release_inputs(public.FRAMEWORK_10_6)
            self.assertEqual(Path(error.exception.filename), archive)
            archive.write_bytes(content + b"\n")
            with self.assertRaisesRegex(VerificationError, "candidate-mapping.json SHA-256"):
                public.release_inputs(public.FRAMEWORK_10_6)
            archive.write_bytes(content)
            self.assertEqual(public.release_inputs(public.FRAMEWORK_10_6)[0]["version"], public.FRAMEWORK_10_6)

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


class PublicConsumerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.version = public.FRAMEWORK_10_6
        self.inputs = public.framework_10_6_inputs()

    def test_consumes_selected_signed_archive_and_rejects_wrong_commit_or_bytes(self):
        name = "Du.Abp"
        inventory, items, _ = self.inputs
        upload = items[name, "nupkg"]["sha256"]
        folder = self.root / name
        folder.mkdir()
        path = folder / f"{name}.{self.version}.nupkg"
        path.write_bytes(b"test archive")
        receipt = public.framework_10_6_identity(name, inventory) | {
            "status": "verified", "main": {"uploadSha256": upload, "downloadSha256": public.sha256(path)}}
        with patch.object(public, "run", return_value=0) as verifier:
            public.write_json(folder / "receipt.json", receipt)
            self.assertEqual(consumer.verify_set(self.root, [name], version=self.version)[name], receipt)
            self.assertEqual(verifier.call_args.args[0].release_version, self.version)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(VerificationError, "签后摘要"):
                consumer.verify_set(self.root, [name], version=self.version)
            public.write_json(folder / "receipt.json", receipt | {"frameworkCommit": public.FRAMEWORK})
            with self.assertRaisesRegex(VerificationError, "批次"):
                consumer.verify_set(self.root, [name], version=self.version)

    def test_reused_package_with_same_digest_still_requires_selected_release(self):
        name = "Du.AutoMapper"
        item = self.inputs[0]["independentReuse"][name]
        folder = self.root / name
        folder.mkdir()
        receipt = public.preview_identity(name, item["version"]) | {
            "status": "verified", "main": {"downloadSha256": item["archiveSha256"]}}
        public.write_json(folder / "receipt.json", receipt)
        with patch.object(public, "run", return_value=0), self.assertRaisesRegex(VerificationError, "沿用签后回执"):
            consumer.verify_set(self.root, [name], version=self.version)

    def test_all_four_production_documents_are_pinned(self):
        for name in ("inventory.json", "manifest.json", "members.json", "source-link-summary.json"):
            path = public.FRAMEWORK_10_6_ROOT / name
            with self.subTest(path=path.name), patch.object(public, "sha256",
                    side_effect=lambda file: "0" * 64 if file == path else sha256(file)):
                with self.assertRaisesRegex(VerificationError, path.name):
                    public.release_inputs(self.version)

    def test_backend_and_mapping_use_selected_version_for_restore_and_build(self):
        for version in (self.version, public.VERSION):
            with self.subTest(version=version):
                root = self.root / version
                root.mkdir()
                mapping = consumer.Mapping(root, Path(sys.executable), version)
                for prop, package in (("Adapter", "Du.Abp.AutoMapper"), ("Zero", "Du.Abp.ZeroCore")):
                    self.assertEqual(mapping.direct[package], version)
                    self.assertIn(f"-p:{prop}Version={version}", mapping.properties)
                backend = consumer.Backend(root, Path(sys.executable))
                backend.version = version
                for target in ("net9.0", "net10.0"):
                    _, _, restore, build = backend.isolated_consumer(
                        target, None, dict.fromkeys(consumer.EDGES, version), target)
                    for cmd in (restore, build):
                        for entry in ("AspNetCore", "EntityFrameworkCore"):
                            self.assertIn(f"-p:{entry}PackageVersion={version}", cmd)

    def test_restore_rejects_mirror_even_after_official_request(self):
        log = self.root / "restore.log"
        log.write_text("GET https://api.nuget.org/test.nupkg\nOK https://nuget.org.invalid/test.nupkg\n")
        with self.assertRaisesRegex(VerificationError, "非官方来源"):
            consumer.restore_log(log)
