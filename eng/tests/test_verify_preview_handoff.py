"""用合成归档与普通克隆核对交接，并验证不同批次混用的拒绝路径。"""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ENG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENG))

import verify_preview_handoff as handoff


MAIN_MAPPING = ("openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/"
                "candidate-mapping.json")
ALTERNATE_MAPPINGS = (
    "openspec/changes/target-next-major-core-net10-only/candidate-mapping.json",
    "openspec/changes/archive/2026-12-10-target-next-major-core-net10-only/candidate-mapping.json",
)
COMMIT, OTHER, TREE = "a" * 40, "b" * 40, "c" * 40
NAMES = handoff.PACKAGES
VERSION = handoff.VERSION
ORDINARY = "Du.Abp"


def dump(data):
    return json.dumps(data, sort_keys=True).encode()


def sha(content):
    return hashlib.sha256(content).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, check=True).stdout.strip().decode()


def package(path, package_id, kind, commit, dependencies):
    group = "".join(f'<dependency id="{name}" version="{version}" />' for name, version in dependencies.items())
    with ZipFile(path, "w") as archive:
        archive.writestr(f"{package_id}.nuspec", f"""<package><metadata><id>{package_id}</id><version>{VERSION}</version>
            <repository type="git" url="{handoff.REPOSITORY}" commit="{commit}" />
            <dependencies><group targetFramework="net10.0">{group}</group></dependencies>
            </metadata></package>""")
        member_type = "dll" if kind == "nupkg" else "pdb"
        archive.writestr(f"lib/net10.0/{package_id.removeprefix('Du.')}.{member_type}", package_id + kind)


class AdvisoryBindingTests(unittest.TestCase):
    def setUp(self):
        self.digest = "d" * 64
        self.engine = {"Du.AutoMapper": "e" * 64}
        shared = {name: {"version": "10.0.16", "sha256": "f" * 64}
                  for name in ("Microsoft.NETCore.App", "Microsoft.AspNetCore.App")}
        entries = {role: {"assetsSha256": str(i) * 64, "shared": shared, "actualMatches": []}
                   for i, role in enumerate(sorted(handoff.AUDIT_ENTRIES))}
        self.audit = {
            "productionManifestSha256": self.digest, "version": handoff.FRAMEWORK_10_6,
            "target": "net10.0", "entries": entries, "unresolved": [], "engineDllSha256": self.engine["Du.AutoMapper"],
        }
        self.reports = {"advisories": self.audit, "samples": {"entries": {}}}
        for role, entry in entries.items():
            target = self.reports if role in ("minimal-backend", "mapping") else self.reports["samples"]["entries"]
            target[role] = {"assetsSha256": entry["assetsSha256"]}

    def check(self):
        handoff.check_advisories(self.reports, handoff.FRAMEWORK_10_6, self.engine, self.digest)

    def test_missing_or_other_production_manifest(self):
        del self.audit["productionManifestSha256"]
        with self.assertRaisesRegex(handoff.HandoffError, "制包清单"):
            self.check()
        self.audit["productionManifestSha256"] = "a" * 64
        with self.assertRaisesRegex(handoff.HandoffError, "制包清单"):
            self.check()

    def test_each_graph_bound_to_consumption(self):
        self.check()
        for role, entry in self.audit["entries"].items():
            with self.subTest(role=role):
                original = entry["assetsSha256"]
                entry["assetsSha256"] = "b" * 64
                with self.assertRaisesRegex(handoff.HandoffError, role + " 公告回执与消费图摘要不符"):
                    self.check()
                entry["assetsSha256"] = original


class PreviewHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name).resolve()
        source = cls.root / "main-source"
        source.mkdir()
        git(source, "init", "-q")
        git(source, "config", "user.email", "fixture@example.invalid")
        git(source, "config", "user.name", "Fixture")
        git(source, "config", "commit.gpgsign", "false")
        cls.mapping = {
            "plannedVersion": VERSION,
            "baseSamplesCommit": handoff.SAMPLES,
            "candidatePackages": {
                name: {"version": VERSION, "target": "net10.0",
                       "dependencies": {ORDINARY: f"[{VERSION}]"} if name != ORDINARY else {}}
                for name in NAMES
            },
            "independentReuse": {name: {"version": version, "archiveSha256": sha(name.encode())}
                                 for name, version in handoff.REUSE.items()}
        }
        path = source / MAIN_MAPPING
        path.parent.mkdir(parents=True)
        path.write_bytes(dump(cls.mapping))
        git(source, "add", MAIN_MAPPING)
        git(source, "update-index", "--add", "--cacheinfo", f"160000,{COMMIT},aspnetboilerplate")
        git(source, "update-index", "--add", "--cacheinfo", f"160000,{handoff.SAMPLES},aspnetboilerplate-samples")
        git(source, "commit", "-qm", "Synthetic inputs")
        cls.main = git(source, "rev-parse", "HEAD")
        for relative in ALTERNATE_MAPPINGS:
            alternate = source / relative
            alternate.parent.mkdir(parents=True)
            alternate.write_bytes(path.read_bytes())
        git(source, "add", *ALTERNATE_MAPPINGS)
        git(source, "commit", "-qm", "Identical mapping blobs outside the archive")
        cls.alternative_main = git(source, "rev-parse", "HEAD")
        git(source, "update-index", "--cacheinfo", f"160000,{OTHER},aspnetboilerplate")
        git(source, "commit", "-qm", "Other gitlink")
        cls.other_main = git(source, "rev-parse", "HEAD")
        git(source, "update-index", "--cacheinfo", f"160000,{COMMIT},aspnetboilerplate")
        git(source, "rm", "-q", MAIN_MAPPING)
        git(source, "commit", "-qm", "Alternate mappings alone")
        cls.no_archive_main = git(source, "rev-parse", "HEAD")
        cls.repo = cls.root / "receiver"
        git(cls.root, "clone", "-q", "--no-local", str(source), str(cls.repo))

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(temp.cleanup)
        self.bundle = Path(temp.name)
        for folder in ("feed", "symbols", "evidence"):
            (self.bundle / folder).mkdir()
        (self.bundle / "mapping.json").write_bytes(dump(self.mapping))
        self.manifest = {
            "schema": 1, "version": VERSION, "mainCommit": self.main, "frameworkCommit": COMMIT,
            "frameworkTree": TREE, "archives": {}, "receipts": {},
            "mapping": {"gitPath": MAIN_MAPPING, "file": handoff.descriptor(self.bundle / "mapping.json")}
        }
        link_packages, main_bytes, dlls = {}, {}, {}
        for name in sorted(NAMES):
            link_packages[name] = {
                "issues": [], "documents": [{
                    "row": 1, "source": "sourceLink", "status": "verified", "verifiedBy": "https",
                    "algorithm": "sha256", "hash": "e" * 64, "name": "/_/src/File.cs",
                    "url": f"https://raw.githubusercontent.com/dusdong/aspnetboilerplate/{COMMIT}/src/File.cs"
                }],
                "counts": {"documents": 1, "verified": 1, "failed": 0, "pending": 0,
                           "sourceLink": 1, "embedded": 0, "generated": 0},
            }
            for kind, (_, asset) in handoff.KINDS.items():
                relative = handoff.archive_path(name, kind)
                path = self.bundle / relative
                package(path, name, kind, COMMIT, self.mapping["candidatePackages"][name]["dependencies"])
                record = handoff.descriptor(path)
                self.manifest["archives"][relative] = record
                link_packages[name][kind] = {"name": path.name, "sha256": record["sha256"]}
                link_packages[name][asset] = {
                    "path": f"lib/net10.0/{name.removeprefix('Du.')}.{asset}",
                    "sha256": sha((name + kind).encode()),
                }
            main_bytes[name] = link_packages[name]["nupkg"]["sha256"]
            dlls[name] = link_packages[name]["dll"]["sha256"]
        self.write_receipt("source-link", {
            "schema": 1, "commit": COMMIT, "version": VERSION, "packages": link_packages,
            "counts": {key: value * len(NAMES) for key, value in link_packages[ORDINARY]["counts"].items()}
        })
        self.write_receipt("minimal-backend", {
            "commit": COMMIT, "tree": TREE, "postStatus": 201, "getStatus": 200,
            "directDatabaseRow": ["KEY", "value"], "record": {"id": "key", "value": "value"},
            "httpObservation": backend_observation(),
            "negativeCases": {
                "net9": {"restoreExitCode": 1, "reasons": [
                    {"code": "NU1202", "libraryId": name}
                    for name in ("Du.Abp.AspNetCore", "Du.Abp.EntityFrameworkCore")
                ]},
                "missingEdge": {"restoreExitCode": 0, "restoreGraph": {"exitCode": 1}},
            },
            "frameworkAssemblies": {
                name: {"archiveSha256": main_bytes[name], "dllSha256": dlls[name]} for name in handoff.CORE
            }
        })
        dlls.update({name: sha((name + ".dll").encode()) for name in handoff.REUSE})
        main_bytes.update({name: row["archiveSha256"] for name, row in self.mapping["independentReuse"].items()})
        self.write_receipt("mapping", {
            "source": {"commit": COMMIT, "tree": TREE, "mappingSha256": self.manifest["mapping"]["file"]["sha256"]},
            "business": {
                "scenarios": dict.fromkeys(("user", "collection", "projection"), "passed"),
                "configuration": {"bootstrapped": True},
                "user": dict.fromkeys(("targetRetained", "rolesRetained", "roleMemberRetained"), True),
                "collection": dict.fromkeys(
                    ("targetRetained", "matchingItemRetained", "newItemCreated", "oldItemRemoved"), True),
                "projection": {"rowCount": 3, "sqlSha256": "f" * 64, "provider": "Microsoft.EntityFrameworkCore.Sqlite"},
                "assemblies": [{"Name": name.removeprefix("Du."), "Sha256": digest} for name, digest in dlls.items()],
            },
            "consumed": {name: {"version": handoff.REUSE.get(name, VERSION), "sha256": main_bytes[name]}
                         for name in handoff.MAPPING_PROBE | handoff.REUSE.keys()},
        })
        self.write_receipt("samples", samples_report(main_bytes, dlls))

    def write_receipt(self, role, data):
        path = self.bundle / "evidence" / f"{role}.json"
        path.write_bytes(dump(data))
        self.manifest["receipts"][role] = handoff.descriptor(path)

    def read_receipt(self, role):
        return json.loads((self.bundle / "evidence" / f"{role}.json").read_bytes())

    def seal(self):
        manifest = dump(self.manifest)
        (self.bundle / "manifest.json").write_bytes(manifest)
        return sha(manifest)

    def check(self):
        return handoff.verify(self.repo, self.bundle, self.seal())

    def test_ordinary_clone_without_submodules_passes(self):
        self.assertFalse((self.repo / "aspnetboilerplate" / ".git").exists())
        self.assertEqual(self.check(), COMMIT)

    def test_external_manifest_digest_rejects_modified_manifest(self):
        approved = self.seal()
        (self.bundle / "manifest.json").write_bytes(dump(self.manifest) + b"\n")
        with self.assertRaisesRegex(handoff.HandoffError, "manifest.json 独立 SHA-256"):
            handoff.verify(self.repo, self.bundle, approved)

    def test_actual_gitlink_must_match_production_commit(self):
        self.manifest["mainCommit"] = self.other_main
        with self.assertRaisesRegex(handoff.HandoffError, "aspnetboilerplate 实际 gitlink"):
            self.check()

    def test_mapping_must_match_committed_bytes_even_when_rehashed(self):
        path = self.bundle / "mapping.json"
        path.write_bytes(path.read_bytes() + b"\n")
        self.manifest["mapping"]["file"] = handoff.descriptor(path)
        with self.assertRaisesRegex(handoff.HandoffError, "映射与主仓提交实际内容"):
            self.check()

    def test_identical_mapping_blob_at_alternative_path_is_rejected(self):
        self.manifest["mainCommit"] = self.alternative_main
        canonical_blob = git(self.repo, "rev-parse", f"{self.alternative_main}:{MAIN_MAPPING}")
        for label, relative in zip(("active", "other_archive"), ALTERNATE_MAPPINGS):
            with self.subTest(case=label):
                self.assertEqual(git(self.repo, "rev-parse", f"{self.alternative_main}:{relative}"), canonical_blob)
                self.assertEqual(sha(git(self.repo, "show", f"{self.alternative_main}:{relative}").encode()),
                                 self.manifest["mapping"]["file"]["sha256"])
                self.manifest["mapping"]["gitPath"] = relative
                with self.assertRaisesRegex(handoff.HandoffError, "清单映射 Git 路径"):
                    self.check()

    def test_missing_fixed_archive_does_not_fall_back_to_identical_blob(self):
        self.manifest["mainCommit"] = self.no_archive_main
        for relative in ALTERNATE_MAPPINGS:
            self.assertEqual(sha(git(self.repo, "show", f"{self.no_archive_main}:{relative}").encode()),
                             self.manifest["mapping"]["file"]["sha256"])
        with self.assertRaisesRegex(handoff.HandoffError, "归档映射"):
            self.check()

    def test_missing_archive_names_exact_file(self):
        relative = handoff.archive_path(ORDINARY, "snupkg")
        (self.bundle / relative).unlink()
        with self.assertRaisesRegex(handoff.HandoffError, rf"{relative} 文件缺失"):
            self.check()

    def test_symlink_archive_rejected_even_with_correct_bytes(self):
        relative = handoff.archive_path(ORDINARY, "snupkg")
        path = self.bundle / relative
        copy_location = self.bundle / "symbol.zip"
        path.rename(copy_location)
        path.symlink_to(copy_location)
        with self.assertRaisesRegex(handoff.HandoffError, rf"{relative} .*符号链接"):
            self.check()

    def test_misplaced_archive_rejected(self):
        relative = handoff.archive_path(ORDINARY, "snupkg")
        path = self.bundle / relative
        path.rename(self.bundle / "feed" / path.name)
        with self.assertRaisesRegex(handoff.HandoffError, r"feed 多出归档.*Du.Abp"):
            self.check()

    def test_archive_length_mismatch_is_reported(self):
        relative = handoff.archive_path(ORDINARY, "nupkg")
        path = self.bundle / relative
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(handoff.HandoffError, rf"{relative} 长度不符"):
            self.check()

    def test_same_version_old_archive_rejected_and_restoration_passes(self):
        relative = handoff.archive_path(ORDINARY, "nupkg")
        path = self.bundle / relative
        original = path.read_bytes()
        package(path, ORDINARY, "nupkg", OTHER, {})
        self.assertEqual(len(original), path.stat().st_size)
        with self.assertRaisesRegex(handoff.HandoffError, rf"{relative} SHA-256 不符"):
            self.check()
        path.write_bytes(original)
        self.assertEqual(self.check(), COMMIT)

    def test_rehashed_archive_with_wrong_nuspec_commit_fails(self):
        relative = handoff.archive_path(ORDINARY, "nupkg")
        path = self.bundle / relative
        package(path, ORDINARY, "nupkg", OTHER, {})
        self.manifest["archives"][relative] = handoff.descriptor(path)
        with self.assertRaisesRegex(handoff.HandoffError, r"Du.Abp.*nuspec 生产仓库或提交"):
            self.check()

    def test_missing_receipt_fails(self):
        del self.manifest["receipts"]["samples"]
        with self.assertRaisesRegex(handoff.HandoffError, r"交接回执.*samples"):
            self.check()

    def test_receipt_from_other_batch_rejected_even_with_authentic_digest(self):
        report = self.read_receipt("samples")
        correct = copy.deepcopy(report)
        report["entries"]["Web.Host"]["packages"][ORDINARY]["nupkgSha256"] = "0" * 64
        self.write_receipt("samples", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Samples Web.Host Du.Abp 实耗包"):
            self.check()
        self.write_receipt("samples", correct)
        self.assertEqual(self.check(), COMMIT)

    def test_other_batch_load_rejected(self):
        report = self.read_receipt("minimal-backend")
        report["frameworkAssemblies"][ORDINARY]["dllSha256"] = "0" * 64
        self.write_receipt("minimal-backend", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"最小后端 Du.Abp 实耗包或实载"):
            self.check()

    def test_source_link_requires_every_document_in_the_same_commit(self):
        report = self.read_receipt("source-link")
        report["packages"][ORDINARY]["documents"][0]["url"] = (
            f"https://raw.githubusercontent.com/dusdong/aspnetboilerplate/{OTHER}/src/File.cs"
        )
        self.write_receipt("source-link", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 URL"):
            self.check()


    def test_source_link_url_cannot_name_another_document_in_same_commit(self):
        report = self.read_receipt("source-link")
        document = report["packages"][ORDINARY]["documents"][0]
        document["url"] = document["url"].replace("File.cs", "Other.cs")
        self.write_receipt("source-link", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 URL"):
            self.check()

    def test_source_link_requires_canonical_document_name(self):
        report = self.read_receipt("source-link")
        document = report["packages"][ORDINARY]["documents"][0]
        invalid_names = {
            "empty": "",
            "outside_src": "/_/test/File.cs",
            "empty_suffix": "/_/src/",
            "empty_component": "/_/src/Folder//File.cs",
            "parent_component": "/_/src/Folder/../File.cs",
            "current_component": "/_/src/./File.cs",
            "backslash": r"/_/src/Folder\File.cs",
            "encoded_parent": "/_/src/%2e%2e/File.cs",
            "control": "/_/src/File\n.cs",
        }
        for case, value in invalid_names.items():
            with self.subTest(case=case):
                document["name"] = value
                self.write_receipt("source-link", report)
                with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 逻辑路径"):
                    self.check()

    def test_source_link_requires_exact_quoted_url(self):
        report = self.read_receipt("source-link")
        document = report["packages"][ORDINARY]["documents"][0]
        document["name"] = "/_/src/Folder Name/File.cs"
        correct = document["url"].replace("File.cs", "Folder%20Name/File.cs")
        document["url"] = correct
        self.write_receipt("source-link", report)
        self.assertEqual(self.check(), COMMIT)
        invalid_urls = {
            "raw_space": correct.replace("%20", " "),
            "fragment": correct + "#",
            "query": correct + "?",
            "prefix_whitespace": " " + correct,
            "path_tab": correct.replace("Folder", "Fol\tder"),
            "relative_components": correct.replace("Folder%20Name/", "Other/../Folder%20Name/"),
            "escaped_segment_separator": correct.replace("Name/", "Name%2f"),
            "empty": "",
            "missing": None,
        }
        for case, value in invalid_urls.items():
            with self.subTest(case=case):
                if value is None:
                    del document["url"]
                else:
                    document["url"] = value
                self.write_receipt("source-link", report)
                with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 URL"):
                    self.check()

    def test_embedded_document_cannot_carry_remote_receipt_fields(self):
        report = self.read_receipt("source-link")
        proof = report["packages"][ORDINARY]
        proof["documents"][0]["source"] = "embedded"
        for counts in (proof["counts"], report["counts"]):
            counts["sourceLink"] -= 1
            counts["embedded"] += 1
        self.write_receipt("source-link", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 非远端"):
            self.check()
        for field in ("url", "verifiedBy"):
            del proof["documents"][0][field]
        self.write_receipt("source-link", report)
        self.assertEqual(self.check(), COMMIT)

    def test_source_link_asset_path_must_match_the_archive_member(self):
        report = self.read_receipt("source-link")
        report["packages"][ORDINARY]["pdb"]["path"] = "lib/net10.0/Other.pdb"
        self.write_receipt("source-link", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp pdb 成员"):
            self.check()

    def test_source_link_pending_document_cannot_count_as_success(self):
        report = self.read_receipt("source-link")
        report["packages"][ORDINARY]["documents"][0]["status"] = "pending"
        self.write_receipt("source-link", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"Source Link Du.Abp 文档行 1 无有效"):
            self.check()

    def test_mapping_probe_loaded_binary_is_bound_to_its_package(self):
        report = self.read_receipt("mapping")
        next(row for row in report["business"]["assemblies"] if row["Name"] == "Abp")["Sha256"] = "0" * 64
        self.write_receipt("mapping", report)
        with self.assertRaisesRegex(handoff.HandoffError, r"映射 Du.Abp 实载"):
            self.check()

    def test_real_cli_reports_wrong_manifest_digest_with_nonzero_exit(self):
        self.seal()
        run = subprocess.run([sys.executable, "-B", ENG / "verify_preview_handoff.py",
                              "--repo", self.repo, "--bundle", self.bundle,
                              "--manifest-sha256", "0" * 64], capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 1)
        self.assertIn("manifest.json 独立 SHA-256", run.stderr)

    def test_release_cli_rejects_other_batch_even_with_its_own_manifest_digest(self):
        self.seal()
        self.check()
        approved = sha((self.bundle / "manifest.json").read_bytes())
        run = subprocess.run([sys.executable, "-B", ENG / "verify_preview_handoff.py",
                              "--repo", self.repo, "--bundle", self.bundle,
                              "--manifest-sha256", approved], capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 1)
        self.assertIn("与历史批次不符", run.stderr)


def backend_observation():
    keys = ("request", "scope", "unitId", "contextId")
    posted = dict.fromkeys(keys, "post")
    read_back = dict.fromkeys(keys, "get")
    identity = {"request": "post", "unitId": "post", "transactionId": "transaction"}
    posted["active"] = dict(identity, transactional=True, connectionOpen=True)
    posted["committed"] = dict(identity, transactionCleared=True, eventName="Completed")
    read_back.update(records=[{"id": "key", "value": "value"}], moduleInitialized=True)
    return {"post": posted, "get": read_back}


def samples_report(main_bytes, dlls):
    k1 = {"action": "read", "key": "k1", "status": 200, "id": 3, "tenantId": 1}
    k2 = dict(k1, key="k2", id=4)
    actions = {
        "old": [dict(k1, action="create"), k1],
        "restored": [k1],
        "candidate": [{"action": "anonymous", "status": 401}, k1, dict(k2, action="create"), k2],
        "rollback": [k1, k2],
    }
    entries = {}
    for role, names in (("Web.Host", NAMES), ("Migrator", NAMES - {
            "Du.Abp.AspNetCore", "Du.Abp.AspNetCore.SignalR", "Du.Abp.Web.Common"})):
        published_only = {"Du.AutoMapper.Collection"}
        if role == "Migrator":
            published_only.update(("Du.AutoMapper", "Du.Abp.AutoMapper"))
        scopes = {
            name: {"version": handoff.REUSE.get(name, VERSION), "nupkgSha256": main_bytes[name],
                   "dllSha256": dlls[name], "status": "published-only" if name in published_only else "loaded"}
            for name in names | handoff.REUSE.keys()
        }
        scopes["Microsoft.Data.SqlClient"] = {"version": "6.1.7", "dllSha256": "a" * 64, "status": "loaded"}
        if role == "Web.Host":
            scopes["Microsoft.AspNetCore.Authentication.JwtBearer"] = {
                "version": "10.0.15", "dllSha256": "b" * 64, "status": "loaded"
            }
        entries[role] = {"packages": scopes}
    return {
        "framework": COMMIT, "samples": handoff.SAMPLES, "version": VERSION,
        "backupSha256": "a" * 64, "entries": entries,
        "schema": dict.fromkeys(("columns", "keys", "indexes", "foreignKeys"), "d" * 64),
        "migrationHistory": [{"migrationId": str(number), "productVersion": "10.0.15"} for number in range(29)],
        "hosts": {role: {"actions": values, "database": {"databaseGuid": "clone" if role == "restored" else "source"}}
                  for role, values in actions.items()},
        "resources": dict.fromkeys(("hostExited", "migratorExited", "containerRemoved", "volumeRemoved",
                                    "privateWorkRemoved"), True),
    }


if __name__ == "__main__":
    unittest.main()
