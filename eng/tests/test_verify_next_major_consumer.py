"""独立最小后端的新主版本包图与目标负例。"""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ENG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENG))

from r2_assets import check_reachable
from r2_packages import nuspec_metadata
from verify import VerificationError
import verify_next_major_consumer as consumer
from verify_next_major_consumer import (
    ASPNET, CORE, EDGES, ENTRIES, NEW_TARGET, OLD_TARGET, PRODUCTION_VERSION, VERSION, WEB_COMMON, check_candidate_graph,
    check_incompatibility, filename, internal_edges, read_candidate_hashes, remove_core_dependency,
)


def candidate_graph(version=VERSION):
    packages = {f"{name}/{version}": {"dependencies": {dep: f"[{version}]" for dep in deps}}
                for name, deps in EDGES.items()}
    roots = {name: {"version": f"[{version}, {version}]"} for name in ENTRIES}
    return {"targets": {NEW_TARGET: packages}, "project": {"frameworks": {NEW_TARGET: {"dependencies": roots}}}}


def compatibility_error():
    return {
        "targets": {OLD_TARGET: {}},
        "project": {"restore": {"originalTargetFrameworks": [OLD_TARGET]},
                    "frameworks": {OLD_TARGET: {"dependencies": {
                        name: {"version": f"[{VERSION}, {VERSION}]"} for name in ENTRIES
                    }}}},
        "logs": [{"code": "NU1202", "level": "Error", "libraryId": name,
                  "message": f"{name} {VERSION} incompatible with {OLD_TARGET}; supports {NEW_TARGET}."}
                 for name in ENTRIES],
    }


class NextMajorConsumerTests(unittest.TestCase):
    def test_next_major_requires_all_five_edges_even_when_all_packages_are_reachable(self):
        data = candidate_graph()
        check_candidate_graph(data)
        del data["targets"][NEW_TARGET][f"{ASPNET}/{VERSION}"]["dependencies"][CORE]
        self.assertEqual(len(data["targets"][NEW_TARGET]), 5)
        check_reachable(data["targets"][NEW_TARGET], ENTRIES, NEW_TARGET)
        with self.assertRaisesRegex(VerificationError, rf"{ASPNET}.*缺少 \['Du.Abp'\]"):
            check_candidate_graph(data)

    def test_higher_version_range_is_not_an_exact_candidate_edge(self):
        data = candidate_graph()
        data["targets"][NEW_TARGET][f"{ASPNET}/{VERSION}"]["dependencies"][CORE] = VERSION
        with self.assertRaisesRegex(VerificationError, rf"{ASPNET}.*范围不精确"):
            check_candidate_graph(data)

    def test_production_graph_accepts_its_version_and_rejects_historical_package(self):
        data = candidate_graph(PRODUCTION_VERSION)
        check_candidate_graph(data, PRODUCTION_VERSION)
        graph = data["targets"][NEW_TARGET]
        graph[f"{CORE}/{VERSION}"] = graph.pop(f"{CORE}/{PRODUCTION_VERSION}")
        with self.assertRaisesRegex(VerificationError, rf"{CORE}/{VERSION}"):
            check_candidate_graph(data, PRODUCTION_VERSION)

    def test_production_graph_rejects_historical_dependency_range(self):
        data = candidate_graph(PRODUCTION_VERSION)
        data["targets"][NEW_TARGET][f"{ASPNET}/{PRODUCTION_VERSION}"]["dependencies"][CORE] = f"[{VERSION}]"
        with self.assertRaisesRegex(VerificationError, rf"{ASPNET}/{PRODUCTION_VERSION}.*范围不精确"):
            check_candidate_graph(data, PRODUCTION_VERSION)

    def test_graph_command_exits_nonzero_and_identifies_declarer_when_edge_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "project.assets.json"
            data = candidate_graph()
            del data["targets"][NEW_TARGET][f"{ASPNET}/{VERSION}"]["dependencies"][CORE]
            asset.write_text(json.dumps(data))
            result = subprocess.run([sys.executable, "-B", ENG / "verify_next_major_consumer.py",
                                     "--check-candidate-graph", asset], capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"{ASPNET}/{VERSION}", result.stderr)
            self.assertIn(f"缺少 ['{CORE}']", result.stderr)

    def test_nu1202_requires_both_fixed_package_diagnostics_and_no_download_error(self):
        data = compatibility_error()
        log = "x.csproj : error NU1202: incompatible"
        self.assertEqual(check_incompatibility(data, log), data["logs"])
        single = deepcopy(data)
        single["logs"].pop()
        with self.assertRaisesRegex(VerificationError, "两个精确候选包"):
            check_incompatibility(single, log)
        with self.assertRaisesRegex(VerificationError, "原始还原日志"):
            check_incompatibility(data, log + "\nx.csproj : error NU1101: missing")

    def test_duplicate_approved_checksum_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "approved.sha256"
            rows = [f"{n:064x}  {filename(name, VERSION)}\n" for n, name in enumerate(EDGES, start=1)]
            path.write_text("".join(rows))
            self.assertEqual(set(read_candidate_hashes(path)), set(EDGES))
            path.write_text("".join(rows + rows[:1]))
            with self.assertRaisesRegex(VerificationError, "重复候选摘要"):
                read_candidate_hashes(path)

    def test_archive_negative_edits_only_the_target_dependency(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = (Path(folder) / path for path in ("source.nupkg", "negative.nupkg"))
            names = "".join(f'<dependency id="{name}" version="[{VERSION}]" />' for name in EDGES[ASPNET])
            with ZipFile(source, "w") as archive:
                archive.writestr("asset.txt", "DLL bytes unchanged")
                archive.writestr(f"{ASPNET}.nuspec",
                                 f'<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">'
                                 f'<metadata><dependencies><group targetFramework="{NEW_TARGET}">'
                                 f"{names}</group></dependencies></metadata></package>")
            remove_core_dependency(source, target)
            with ZipFile(source) as before, ZipFile(target) as after:
                self.assertEqual(set(internal_edges(nuspec_metadata(before), ASPNET, ASPNET)), {CORE, WEB_COMMON})
                self.assertEqual(after.read("asset.txt"), before.read("asset.txt"))
                self.assertIn(b'<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">',
                              after.read(f"{ASPNET}.nuspec"))
                with self.assertRaisesRegex(VerificationError, rf"{ASPNET}.*缺少 \['Du.Abp'\]"):
                    internal_edges(nuspec_metadata(after), ASPNET, ASPNET)


class NextMajorArchiveInputTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.archive = self.root / "openspec/changes/archive" / consumer.ARCHIVE.name
        self.archive.mkdir(parents=True)
        shutil.copytree(consumer.ARCHIVE / "api-net10", self.archive / "api-net10")
        self.baseline = self.archive / consumer.API_BASELINE.name
        shutil.copyfile(consumer.API_BASELINE, self.baseline)
        self.enterContext(patch.object(consumer, "API_BASELINE", self.baseline))
        self.input = SimpleNamespace(report={"inputs": {}})
        self.feed = self.root / "feed"
        self.feed.mkdir()
        self.checksums = self.root / "candidate.sha256"
        rows = []
        for name in EDGES:
            package = self.feed / filename(name, VERSION)
            package.write_bytes(name.encode("ascii"))
            rows.append(f"{consumer.sha256(package)}  {package.name}\n")
        self.checksums.write_text("".join(rows), encoding="ascii")

    def load_candidate(self):
        return consumer.NextMajorRun.candidate_input(self.input, self.feed, self.checksums, "a" * 40)

    def test_missing_archive_baseline_is_rejected_even_with_old_location_present(self):
        old_dir = self.archive.parent.parent / "target-next-major-core-net10-only"
        old_dir.mkdir()
        self.baseline.rename(old_dir / self.baseline.name)
        with self.assertRaisesRegex(ValueError, r"归档输入缺失：.*archive/.*/core-baseline\.json"):
            self.load_candidate()

    def test_replaced_archive_baseline_is_rejected_before_parsing(self):
        self.baseline.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, r"SHA-256 不符：.*core-baseline\.json"):
            self.load_candidate()

    def test_tampered_referenced_api_file_is_rejected_then_original_baseline_passes(self):
        api = self.archive / "api-net10/Abp.json"
        original = api.read_bytes()
        api.write_bytes(original + b"\n")
        with self.assertRaisesRegex(ValueError, r"SHA-256 不符：.*api-net10/Abp\.json"):
            self.load_candidate()
        api.write_bytes(original)
        packages, baseline = self.load_candidate()
        self.assertEqual(packages.keys(), EDGES.keys())
        self.assertEqual(baseline[CORE]["assembly"]["name"], "Abp")
        self.assertEqual(self.input.report["inputs"]["apiBaselineSha256"],
                         "712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498")


class ProductionCandidateInputTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        modules = self.root / "modules"
        modules.mkdir()
        mapping = modules / "candidate-mapping.json"
        mapping.write_text(json.dumps({"candidatePackages": {CORE: {}}}))
        mapping_sha = consumer.sha256(mapping)
        self.enterContext(patch.object(consumer, "PRODUCTION_MAPPING_SHA256", mapping_sha))
        self.manifest = modules / "manifest.json"
        self.source = {"mode": "production", "toolCommit": "a" * 40, "commit": "a" * 40,
                       "version": PRODUCTION_VERSION, "tfm": NEW_TARGET, "repository": consumer.FRAMEWORK_REPO,
                       "sdk": consumer.SDK, "coreBaselineSha256": consumer.API_BASELINE_SHA256,
                       "mappingSha256": mapping_sha}
        self.items = {}
        for folder, kind in (("feed", "nupkg"), ("symbols", "snupkg")):
            directory = self.root / folder
            directory.mkdir()
            artifact = directory / f"{CORE}.{PRODUCTION_VERSION}.{kind}"
            artifact.write_bytes(kind.encode("ascii"))
            digest = consumer.sha256(artifact)
            self.items[kind] = {"name": artifact.name, "sha256": digest}
            (self.root / f"{kind}.sha256").write_text(f"{digest}  {artifact.name}\n")
        self.write_manifest()
        self.enterContext(patch.object(consumer, "PRODUCTION_MANIFEST_SHA256", consumer.sha256(self.manifest)))

    def write_manifest(self):
        self.manifest.write_text(json.dumps({"source": self.source, "packages": {CORE: self.items}}))

    def test_production_input_rejects_preflight_source(self):
        self.source["mode"] = "local-preflight"
        self.write_manifest()
        with self.assertRaisesRegex(VerificationError, "要求生产制包"):
            consumer.read_production_candidate(self.root)

    def test_production_input_binds_both_archives_and_rejects_old_extra_package(self):
        data = consumer.read_production_candidate(self.root)
        for kind, row in self.items.items():
            self.assertEqual(data[kind]["files"], {row["name"]: row["sha256"]})
        (self.root / "feed" / filename(CORE, VERSION)).write_bytes(b"historical")
        with self.assertRaisesRegex(VerificationError, "nupkg 目录须恰含"):
            consumer.read_production_candidate(self.root)

    def test_same_version_consistent_batch_fails_approved_manifest_digest(self):
        row = self.items["nupkg"]
        artifact = self.root / "feed" / row["name"]
        artifact.write_bytes(b"same version from a different build")
        row["sha256"] = consumer.sha256(artifact)
        (self.root / "nupkg.sha256").write_text(f"{row['sha256']}  {row['name']}\n")
        self.write_manifest()

        with self.assertRaisesRegex(VerificationError, "制包清单 SHA-256 与已核准的 10.6 正式批次不符"):
            consumer.read_production_candidate(self.root)
