"""通过实际冻结校验入口验证小型归档与收据。"""

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import r5_webhook_consumer as consumer
import r5_webhook_release_batch as release
from r5_webhook_candidate import package_record
from verify import read_json, sha256 as file_sha


CORE = "Du.Abp"
HOST = "Du.Abp.AspNetCore"
CARRY = "Du.Abp.Web.Common"
TFMS = ("net9.0", "net10.0")
CERTIFICATE = "a" * 64
COMMIT = "b" * 40


def hash_bytes(value):
    return sha256(value).hexdigest()


def write_archive(path, name, version, groups, *, signed=False, extension="dll", payload=b"fixture"):
    path.parent.mkdir(parents=True, exist_ok=True)
    dependencies = []
    for tfm, edges in groups.items():
        entries = "".join(f'<dependency id="{dep}" version="{value}" />' for dep, value in edges.items())
        dependencies.append(f'<group targetFramework="{tfm}">{entries}</group>')
    repository = f'<repository type="git" url="{release.REPOSITORY}" commit="{COMMIT}" />'
    nuspec = (f"<package><metadata><id>{name}</id><version>{version}</version>{repository}"
              f"<projectUrl>{release.PROJECT_URL}</projectUrl><readme>README.md</readme>"
              f"<dependencies>{''.join(dependencies)}</dependencies></metadata></package>")
    if name in (CORE, HOST):
        instructions = release.readme(name).replace(release.VERSION, version)
    else:
        instructions = (f"dotnet add package {name} --version {version}\n"
                        f"Install-Package {name} -Version {version}\n"
                        f"https://www.nuget.org/packages/{name}/\n{release.PROJECT_URL}/issues\n"
                        "Volosoft 版权，见 `LICENSE.md` 中的 MIT 许可。\n"
                        "https://github.com/aspnetboilerplate/aspnetboilerplate\n")
    with ZipFile(path, "w") as archive:
        archive.writestr(f"{name}.nuspec", nuspec)
        archive.writestr(release.CORE_PROPERTIES, f"<version>{version}</version>")
        archive.writestr("README.md", instructions)
        archive.writestr("LICENSE.md", b"fixture license")
        for tfm in groups:
            archive.writestr(f"lib/{tfm}/{name.removeprefix('Du.')}.{extension}", payload)
        if signed:
            archive.writestr(release.SIGNATURE, b"fixture repository signature")


class FrozenFixture:
    def __init__(self, root):
        self.root = root / "frozen"
        self.evidence = self.root / "evidence"
        self.evidence.mkdir(parents=True)
        self.matrix_path = root / "matrix.json"
        self.matrix = read_json(release.MATRIX_PATH)
        self.baseline = self.matrix["baseline"]
        self.source_inspection = {}
        self.symbol_decisions = {}
        self.attachment_rows = {}
        self.evidence.joinpath("NuGet.Config").write_text("<configuration />", encoding="utf-8")
        self.contract_rows = {}
        self.prep_rows = {}
        self.order = []
        for name, row in self.matrix["packages"].items():
            self.add_package(name, row)

    def receipt(self, name, version, record, *, carry):
        folder = self.evidence / "signatures"
        folder.mkdir(exist_ok=True)
        stem = folder / f"{name.lower()}.{version}"
        log = stem.with_name(stem.name + ".log")
        log.write_text(
            f"Successfully verified package '{name}.{version}'.\n"
            f"Service index: {release.NUGET}\nSignature type: Repository\n"
            f"  SHA256 hash: {CERTIFICATE}\n  SHA256 hash: {'c' * 64}\n"
            "Owners: Fixture\nTimestamp: 2026-12-03T00:00:00Z\n", encoding="utf-8",
        )
        stem.with_name(stem.name + ".exit").write_text("0\n", encoding="utf-8")
        result = {"logSha256": file_sha(log), "certificateSha256": CERTIFICATE}
        if carry:
            release.write_json(stem.with_name(stem.name + ".json"), {
                "id": name, "version": version, "archiveSha256": record["sha256"],
                "archiveLength": Path(record["file"]).stat().st_size, "exitCode": 0,
                "configSha256": file_sha(self.evidence / "NuGet.Config"), "logSha256": file_sha(log),
            })
        return result

    def add_package(self, name, row):
        kind = row["kind"]
        old_version = row["publicBaseline"]["version"]
        version = old_version if kind == release.CARRY else release.VERSION
        public = self.root / ("carry" if kind == release.CARRY else "public") / release.public_filename(name, old_version)
        old_groups = {tfm: {CORE: "10.5.1"} if name == CARRY else {} for tfm in TFMS}
        new_edges = {CORE: f"[{release.VERSION}]", CARRY: "10.5.1"} if name == HOST else old_groups[TFMS[0]]
        groups = {tfm: new_edges for tfm in TFMS}
        write_archive(public, name, old_version, old_groups, signed=True)
        public_record = package_record(public, name, old_version, old_groups)
        public_sha = public_record["sha256"]
        signature_sha = public_record["members"][release.SIGNATURE]
        row["publicNuspecDependencyGroups"] = old_groups
        row["publicBaseline"] |= {
            "sha256": public_sha, "signatureMemberSha256": signature_sha,
            "nuspecSha256": public_record["members"][public_record["nuspec"]], "assetSha256": {},
            "sourceCommit": COMMIT, "sourceRepository": release.REPOSITORY,
        }
        self.attachment_rows[name] = {"version": old_version, "downloadSha256": public_sha,
                                      "signatureMemberSha256": signature_sha}
        agreed = {"dependencyGroups": groups, "internalDependencyGroups": groups, "kind": kind,
                  "frameworkReferences": [], "candidateVersion": version,
                  "publicBaseline": {"version": old_version, "sha256": public_sha}, "versionAvailability": {}}
        prepared = {"version": version, "kind": kind, "dependencyGroups": groups, "internalDependencyGroups": groups}
        self.contract_rows[name], self.prep_rows[name] = agreed, prepared
        if kind != release.SOURCE:
            signature = self.receipt(name, old_version, public_record, carry=kind == release.CARRY)
        if kind == release.CARRY:
            return

        self.order.append(name)
        main = self.root / "candidates" / f"{name}.{version}.nupkg"
        write_archive(main, name, version, groups)
        pdb_name = f"{name.removeprefix('Du.')}.pdb"
        if kind == release.SOURCE:
            symbols = self.root / "symbols" / f"{name}.{version}.snupkg"
            write_archive(symbols, name, version, groups, extension="pdb")
            archives = {"main": release.file_record(self.root, main), "symbols": release.file_record(self.root, symbols)}
            prepared["archives"] = {role: record | {"path": record["file"]} for role, record in archives.items()}
            targets = {tfm: {"binding": {"name": pdb_name}, "dllSha256": hash_bytes(b"fixture"),
                             "pdbSha256": hash_bytes(b"fixture"), "identity": {}, "sources": []} for tfm in TFMS}
            self.source_inspection[name] = {"archives": archives, "targets": targets}
        else:
            prepared.update(reference={"sha256": public_sha}, producer={"commit": COMMIT},
                            symbolDecision=release.REUSE_SYMBOLS)
            targets = {}
            for tfm in TFMS:
                asset = f"lib/{tfm}/{pdb_name.removesuffix('.pdb')}.dll"
                pdb = Path("pdb") / tfm / pdb_name
                file = self.evidence / pdb
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"fixture public symbol")
                pdb_sha = file_sha(file)
                targets[tfm] = {
                    "asset": asset, "pdb": pdb.as_posix(), "dllSha256": public_record["members"][asset],
                    "pdbSha256": pdb_sha, "debug": {}, "sources": [],
                    "dereferencedFrom": {"url": "https://symbols.nuget.org/fixture", "sha256": pdb_sha,
                                         "httpStatus": 200, "headers": {}, "observedUtc": "2026-12-03T00:00:00Z"},
                }
            self.symbol_decisions[name] = {
                "targets": targets, "signature": signature, "status": release.REUSE_SYMBOLS,
                "production": {"commit": COMMIT, "tree": "d" * 40}, "licenseSha256": hash_bytes(b"fixture license"),
            }

    def write_evidence(self, name, value):
        path = self.evidence / name
        release.write_json(path, value)
        return file_sha(path)

    def write_manifest(self, manifest):
        path = self.root / release.MANIFEST
        release.write_json(path, manifest)
        return file_sha(path)

    def pins(self):
        self.baseline["publicChecksumAttachment"]["sha256"] = self.write_evidence(release.PUBLIC_CHECKSUMS, {
            "tag": self.baseline["tag"], "commit": self.baseline["tagCommit"], "tagObject": self.baseline["tagObject"],
            "nugetSource": self.baseline["packageSource"], "packages": self.attachment_rows, "carriedPackages": {},
        })
        contract = self.write_evidence("contract.json", {
            "candidateVersion": release.VERSION, "publicBaseline": self.baseline,
            "packages": self.contract_rows, "mainPackageTopologicalOrder": self.order,
        })
        preparation = self.write_evidence("formal-preparation.json", {
            "contract": {"sha256": contract}, "coordinatorCommit": "e" * 40,
            "framework": {"commit": COMMIT, "repository": release.REPOSITORY}, "packages": self.prep_rows,
            "sourceBuild": {"reportSha256": self.write_evidence("source-build.json", {}),
                            "inspectionSha256": self.write_evidence("source-inspection.json",
                                                                    {"packages": self.source_inspection})},
        })
        package2 = {
            "symbol-decisions.json": self.write_evidence("symbol-decisions.json", self.symbol_decisions),
            "source-and-trial-comparison.json": self.write_evidence("source-and-trial-comparison.json", {}),
            "repository-signatures.json": self.write_evidence("repository-signatures.json", {
                "signingCertificates": [{"fingerprints": {"2.16.840.1.101.3.4.2.1": CERTIFICATE}}],
            }),
        }
        release.write_json(self.matrix_path, self.matrix)
        return {"CONTRACT_SHA": contract, "PREPARATION_SHA": preparation, "PACKAGE_2_PINS": package2,
                "MATRIX_PATH": self.matrix_path}


class WebhookReleaseBatchTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.legacy = root / "prerelease"
        self.frozen = FrozenFixture(root)
        # 只替换正式生产的固定证据入口与摘要，归档、清单和校验流程使用实际实现。
        self.enterContext(patch.multiple(release, **self.frozen.pins()))
        self.manifest = release.inspect_batch(self.frozen.root)
        self.manifest_sha = self.frozen.write_manifest(self.manifest)

    def run_verify(self, expected, manifest_sha, diagnostic):
        args = ["r5_webhook_release_batch.py", "verify", str(self.frozen.root),
                "--expected-manifest-sha256", manifest_sha]
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys, "argv", args))
            stdout = stack.enter_context(redirect_stdout(StringIO()))
            stderr = stack.enter_context(redirect_stderr(StringIO()))
            status = release.main()
        self.assertEqual(status, expected, stdout.getvalue() + stderr.getvalue())
        if expected:
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn(diagnostic, stderr.getvalue())
        else:
            self.assertEqual(stderr.getvalue(), "")
            self.assertIn(diagnostic, stdout.getvalue())

    def test_valid_frozen_batch_is_accepted(self):
        self.run_verify(0, self.manifest_sha, "已核验 8 个待发主包、2 个符号归档、5 个沿用主包")
        self.assertEqual(self.manifest["packages"][HOST]["internalDependencies"]["net10.0"][CORE]["declared"],
                         f"[{release.VERSION}]")

    def test_wrong_archive_sha_is_rejected_even_at_original_length(self):
        row = self.manifest["packages"][CORE]["main"]
        path = self.frozen.root / row["file"]
        write_archive(path, CORE, row["version"], row["dependencies"], payload=b"changed")
        self.assertEqual(path.stat().st_size, row["length"])
        self.assertNotEqual(file_sha(path), row["sha256"])
        self.run_verify(1, self.manifest_sha, f"{row['file']} 长度、位置或 SHA-256 不符")

    def test_prerelease_works_on_old_entry_and_fails_inside_formal_batch(self):
        matrix = read_json(consumer.MATRIX_PATH)
        packages = {}
        for name, row in matrix["packages"].items():
            kind, version, groups = row["kind"], row["expectedVersion"], row["expectedNuspecDependencyGroups"]
            folder = "carry" if kind == release.CARRY else "candidates"
            path = self.legacy / folder / f"{name}.{version}.nupkg"
            write_archive(path, name, version, groups)
            packages[name] = package_record(path, name, version, groups) | {"kind": kind}
        manifest = self.legacy / "manifest.json"
        release.write_json(manifest, {"matrixSha256": file_sha(consumer.MATRIX_PATH),
                                     "version": matrix["localCandidateVersion"], "packages": packages})
        _, accepted = consumer.consumption_inputs(self.legacy, file_sha(manifest))
        self.assertEqual(accepted["version"], "10.5.3-webhook.20261202.1")
        self.assertEqual(len(accepted["packages"]), 13)

        # 更新外层清单及独立摘要，确保拒绝发生在正式归档的 nuspec 核对。
        relative = self.manifest["packages"][CORE]["main"]["file"]
        path = self.frozen.root / relative
        shutil.copyfile(packages[CORE]["file"], path)
        self.manifest["files"][relative] = release.file_record(self.frozen.root, path)
        digest = self.frozen.write_manifest(self.manifest)
        self.run_verify(1, digest, f"{CORE} 版本或 nuspec 依赖不符")

    def test_carry_with_same_id_and_version_from_wrong_public_baseline_is_rejected(self):
        row = self.manifest["packages"][CARRY]["main"]
        path = self.frozen.root / row["file"]
        write_archive(path, CARRY, row["version"], row["dependencies"], signed=True, payload=b"changed")
        self.manifest["files"][row["file"]] = release.file_record(self.frozen.root, path)
        digest = self.frozen.write_manifest(self.manifest)
        self.run_verify(1, digest, f"{CARRY} 公开签后归档摘要不符")
