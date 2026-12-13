"""Samples 候选包、进程实载和同库回切的边界。"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "next-major-samples"
REPLAY_SPEC = spec_from_file_location("next_major_samples_replay", TOOLS / "replay.py")
replay = module_from_spec(REPLAY_SPEC)
REPLAY_SPEC.loader.exec_module(replay)
BUILD_SPEC = spec_from_file_location("next_major_samples_build", TOOLS / "build.py")
build = module_from_spec(BUILD_SPEC)
with patch.dict("sys.modules", {"replay": replay}):
    BUILD_SPEC.loader.exec_module(build)


class SamplesCandidateFeedTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / "source"
        self.source.mkdir()
        self.checksum = self.root / "nupkg.sha256"
        self.mapping = build.read(build.MAPPING_PATH)
        self.commit = "a" * 40

    def create_feed(self, *, wrong_commit=None):
        rows = []
        version = self.mapping["plannedVersion"]
        for package in self.mapping["candidatePackages"]:
            source = self.source / f"{package}.{version}.nupkg"
            commit = "b" * 40 if package == wrong_commit else self.commit
            with ZipFile(source, "w") as content:
                content.writestr(f"{package}.nuspec", f"""
<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">
  <metadata>
    <id>{package}</id>
    <version>{version}</version>
    <repository type="git" url="https://example.invalid/framework" commit="{commit}" />
  </metadata>
</package>
""")
            rows.append(f"{build.sha(source)}  {source.name}")
        self.checksum.write_text("\n".join(rows) + "\n", encoding="ascii")

    def test_accepts_all_eleven_packages_with_matching_repository_commit(self):
        self.create_feed()
        snapshot, packages = build.candidate_feed(self.source, self.checksum, self.root, self.mapping, self.commit)
        self.assertEqual({row["package"] for row in packages.values()}, set(self.mapping["candidatePackages"]))
        self.assertEqual({row["repository"]["commit"] for row in packages.values()}, {self.commit})
        self.assertEqual({item.name for item in snapshot.iterdir()}, {item.name for item in self.source.iterdir()})

    def test_rejects_wrong_repository_commit_even_with_matching_package_digest(self):
        package = "Du.Abp"
        self.create_feed(wrong_commit=package)
        with self.assertRaisesRegex(ValueError, r"Du\.Abp\.11.*repository\.commit"):
            build.candidate_feed(self.source, self.checksum, self.root, self.mapping, self.commit)

    def test_candidate_feed_uses_mapping_version_for_archive_names_and_nuspec(self):
        self.mapping["plannedVersion"] = "10.6.0-preview.1"
        self.create_feed()
        _, packages = build.candidate_feed(self.source, self.checksum, self.root, self.mapping, self.commit)
        self.assertEqual({row["version"] for row in packages.values()}, {"10.6.0-preview.1"})
        self.assertEqual(len(packages), 11)

    def test_missing_archive_mapping_is_rejected_even_with_old_location_present(self):
        archive = self.root / "openspec/changes/archive" / replay.ARCHIVE.name
        archive.mkdir(parents=True)
        original = archive.parent.parent / "target-next-major-core-net10-only"
        original.mkdir()
        (original / build.MAPPING_PATH.name).write_bytes(build.MAPPING_PATH.read_bytes())
        with patch.object(build, "MAPPING_PATH", archive / build.MAPPING_PATH.name):
            with self.assertRaisesRegex(ValueError, r"归档输入缺失：.*archive/.*/candidate-mapping\.json"):
                build.build_candidates(None, self.source, self.checksum, self.commit, self.root / "build")

    def test_production_install_rejects_missing_manifest_before_export(self):
        command = [sys.executable, "-B", str(TOOLS / "replay.py"), "install",
                   "--run", str(self.root), "--production-candidate", str(self.source)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("modules/manifest.json", result.stderr)
        self.assertFalse((self.root / "install/build").exists())
        self.assertFalse((self.root / "work").exists())

    def test_upgrade_rejects_production_directory_with_other_sources(self):
        command = [sys.executable, "-B", str(TOOLS / "replay.py"), "upgrade",
                   "--run", str(self.root), "--production-candidate", str(self.source)]
        options = {"public": ["--public"], "legacy": ["--feed", str(self.source), "--checksums",
                   str(self.checksum), "--candidate-commit", self.commit]}
        for label, extra in options.items():
            with self.subTest(mode=label):
                result = subprocess.run([*command, *extra], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("只能择一使用", result.stderr)
                self.assertFalse((self.root / "upgrade-1").exists())

    def test_public_build_uses_selected_mapping_and_original_samples_topology(self):
        for version in (replay.FRAMEWORK_10_6, replay.VERSION):
            directory = self.root / version
            directory.mkdir()
            run = replay.Upgrade(directory, "install-public")
            output = run.evidence / "build"
            inventory, _, _ = build.release_inputs(version)
            names = set(self.mapping["candidatePackages"]) | set(self.mapping["independentReuse"])
            receipts = {name: {"main": {"downloadSha256": "a" * 64}} for name in names}
            with self.subTest(version=version), patch.object(build, "verify_set", return_value=receipts) as verify, \
                    patch.object(build, "export_samples", side_effect=InterruptedError) as export:
                with self.assertRaises(InterruptedError):
                    build.build_candidates(run, None, None, None, output, public=True, release_version=version)
                verify.assert_called_once_with(output / "verified-public", sorted(names), version=version)
                mapping = export.call_args.args[2]
                self.assertEqual(mapping["samples"], self.mapping["samples"])
                self.assertEqual({row["version"] for row in mapping["candidatePackages"].values()}, {version})
                record = build.read(output / "candidate.json")
                self.assertEqual(record["frameworkCommit"], inventory["frameworkCommit"])
                self.assertEqual(record["candidateMappingSha256"], build.sha(output / "candidate-mapping.json"))
                self.assertEqual(record["samplesTopologySha256"], build.MAPPING_SHA256)
                self.assertEqual(set(record["signedDownloadSha256"]),
                                 {f"{name.lower()}.{version}.nupkg" for name in mapping["candidatePackages"]})

    def test_public_build_rechecks_archived_mapping_before_export(self):
        version = replay.FRAMEWORK_10_6
        run = replay.Upgrade(self.root, "install-public")
        old = self.root / "openspec/changes/align-framework-runtime-version-lines/candidate-mapping.json"
        old.parent.mkdir(parents=True)
        old.write_bytes((build.ROOT / build.FRAMEWORK_10_6_ARCHIVE_MAPPING).read_bytes())
        archive = self.root / build.FRAMEWORK_10_6_ARCHIVE_MAPPING
        archive.parent.mkdir(parents=True)
        # 公开清单从真实仓库核准，单独验证 Samples 复制映射时的取件边界。
        with patch.object(build, "ROOT", self.root), patch.object(build, "verify_set") as verify:
            for content, reason in ((None, "归档输入缺失"), (b"{}", "归档输入 SHA-256 不符")):
                if content is not None:
                    archive.write_bytes(content)
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    build.build_candidates(run, None, None, None, run.evidence / "build",
                                           public=True, release_version=version)
            verify.assert_not_called()

    def test_public_upgrade_passes_cli_version_to_candidate_build_before_migration(self):
        run = replay.Upgrade(self.root, "baseline")
        (self.root / "restored").mkdir()
        (self.root / "restored/backup.json").write_text("{}")
        args = ["replay.py", "upgrade", "--public", "--run", str(self.root),
                "--release-version", replay.FRAMEWORK_10_6]
        with patch.object(os, "umask"), patch.object(sys, "argv", args), patch.object(replay, "Upgrade", return_value=run), \
                patch.object(replay, "read", return_value={}), patch.object(replay.r5, "published_files", return_value={}), \
                patch.dict("sys.modules", {"build": build}), \
                patch.object(build, "build_candidates", side_effect=ValueError("取件待查")) as prepare:
            self.assertEqual(replay.main(), 1)
            self.assertTrue(prepare.call_args.kwargs["public"])
            self.assertEqual(prepare.call_args.kwargs["release_version"], replay.FRAMEWORK_10_6)

    def test_upgrade_rejects_public_version_for_local_input(self):
        result = subprocess.run([sys.executable, "-B", str(TOOLS / "replay.py"), "upgrade",
                                 "--run", str(self.root), "--production-candidate", str(self.source),
                                 "--release-version", replay.FRAMEWORK_10_6], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("只能用于 --public", result.stderr)
        self.assertFalse((self.root / "upgrade-1").exists())

    def test_replaced_archive_mapping_is_rejected_before_reading_feed(self):
        mapping = self.root / build.MAPPING_PATH.name
        mapping.write_bytes(b"{}")
        with patch.object(build, "MAPPING_PATH", mapping):
            with self.assertRaisesRegex(ValueError, r"SHA-256 不符：.*candidate-mapping\.json"):
                build.build_candidates(None, self.source, self.checksum, self.commit, self.root / "build")


class SamplesLoadReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.replay = replay.Upgrade(self.root, "baseline")
        self.role = "Migrator"
        self.report = self.replay.evidence / self.role
        self.report.mkdir()
        self.publish = self.root / "publish"
        self.digest = "a" * 64
        self.pid = 3719
        self.selected = {name: {"path": name + ".dll", "sha256": self.digest}
                         for name in ("Abp", "Abp.AutoMapper", "AutoMapper", "AutoMapper.Collection")}
        shared = Path(self.replay.dotnet).parent / "shared"
        self.runtime = [
            self.loaded("System.Private.CoreLib",
                        shared / "Microsoft.NETCore.App" / replay.RUNTIME / "System.Private.CoreLib.dll"),
            self.loaded("System.Text.Json",
                        shared / "Microsoft.NETCore.App" / replay.RUNTIME / "System.Text.Json.dll"),
            self.loaded("Microsoft.AspNetCore.Identity",
                        shared / "Microsoft.AspNetCore.App" / replay.RUNTIME / "Microsoft.AspNetCore.Identity.dll"),
        ]

    def loaded(self, name, path, digest=None):
        return {"name": name, "path": str(path), "sha256": digest or self.digest, "isDefaultContext": True,
                "fullName": name, "diskFullName": name}

    def reconcile(self, *observed):
        replay.write(self.report / "loaded.json", {"pid": self.pid, "assemblies": [*self.runtime, *observed]})
        self.replay.match_candidate(self.role, self.publish, self.selected, self.pid)
        return replay.read(self.report / "load-reconciliation.json")["assemblies"]

    def test_reports_lazily_unused_mapping_assets_as_published_only(self):
        abp = self.loaded("Abp", self.publish / "Abp.dll")
        outcome = self.reconcile(abp)
        self.assertEqual(outcome["Abp"]["observed"], abp)
        self.assertEqual(outcome["Abp"]["status"], "loaded")
        self.assertEqual({name for name, row in outcome.items() if row["status"] == "published-only"},
                         {"Abp.AutoMapper", "AutoMapper", "AutoMapper.Collection"})

    def test_rejects_missing_required_framework_assembly(self):
        with self.assertRaisesRegex(ValueError, "唯一实载 Abp"):
            self.reconcile()

    def test_rejects_digest_mismatch_even_for_optional_runtime_asset(self):
        abp = self.loaded("Abp", self.publish / "Abp.dll")
        mapping = self.loaded("AutoMapper", self.publish / "AutoMapper.dll", "b" * 64)
        with self.assertRaisesRegex(ValueError, "实载 AutoMapper 与发布文件不符"):
            self.reconcile(abp, mapping)

    def test_rejects_old_shared_runtime_observation(self):
        self.runtime[1]["path"] = self.runtime[1]["path"].replace(replay.RUNTIME, replay.r5.RUNTIME)
        with self.assertRaisesRegex(replay.VerificationError, "System.Text.Json 实载共享框架"):
            self.reconcile(self.loaded("Abp", self.publish / "Abp.dll"))


class SamplesRollbackStateTests(unittest.TestCase):
    def test_rejects_missing_candidate_write_after_rollback(self):
        original = {
            "database": {
                "serverName": "isolated", "database": "candidate", "databaseId": 5,
                "databaseGuid": "327fa8bd-e136-4ce0-8cc3-63d4aab613ba",
            },
            "migrations": [{"migrationId": "one", "productVersion": "10.0.15"}],
            "catalogSha256": {"columns": "a" * 64},
            "business": [["3", "1", "k1"], ["4", "1", "k2"]],
        }
        fields = ("migrations", "catalogSha256", "business")
        self.assertTrue(replay.same_state(original, original, fields))
        self.assertFalse(replay.same_state(original | {"business": original["business"][:1]}, original, fields))

    def test_rejects_same_data_from_a_different_database(self):
        identity = {"serverName": "isolated", "database": "candidate", "databaseId": 5,
                    "databaseGuid": "327fa8bd-e136-4ce0-8cc3-63d4aab613ba"}
        original = {"database": identity, "business": [["3", "1", "k1"], ["4", "1", "k2"]]}
        restored = original | {"database": identity | {"databaseId": 6}}
        self.assertFalse(replay.same_state(restored, original, ("business",)))
