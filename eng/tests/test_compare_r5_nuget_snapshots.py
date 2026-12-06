from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "eng/compare_r5_nuget_snapshots.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures/r5_nuget_snapshots"
INDEX_DIGESTS = {
    "before": "26b3a03b7ed2a3cf8bda4941baa03d1eeb276018cecbd92cc26c3a684c460ca8",
    "after": "8a1450abd6875e1fa750632d69ce9766234077110178053e0753e0fcc658c87f",
    "reordered": "fb713c1941ba26d65891b8b8af8f49d606a2997934c5eb80311eb7bd9f49d797",
}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class NuGetSnapshotComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="nuget snapshots ")
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.inputs = self.workspace / "relocated snapshots"
        shutil.copytree(FIXTURES, self.inputs)

    def read_manifest(self, name):
        path = self.inputs / name / "manifest.json"
        return path, json.loads(path.read_bytes())

    def compare(self, before="before", after="after"):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT),
             "--before", str(self.inputs / before / "manifest.json"),
             "--after", str(self.inputs / after / "manifest.json")],
            cwd=self.workspace, capture_output=True, text=True, timeout=10,
        )

    def report(self, before="before", after="after"):
        result = self.compare(before, after)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def assert_failed(self, result, *details):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        for detail in details:
            self.assertIn(detail, result.stderr)

    def test_reports_third_page_addition_multirange_revision_and_removal(self):
        report = self.report()
        for role, date in (("before", "01"), ("after", "02")):
            snapshot = report[role]
            self.assertEqual(snapshot["round"], role)
            self.assertEqual(snapshot["collectedUtc"], f"2026-01-{date}T02:00:00Z")
            self.assertEqual(snapshot["index"]["sha256"], INDEX_DIGESTS[role])
            self.assertEqual((snapshot["packageIds"], snapshot["records"]), (2, 3))
        self.assertEqual(report["counts"], {"added": 1, "revised": 1, "removed": 1})
        self.assertEqual(report["added"], [{
            "packageId": "fixture.new", "url": "https://advisories.example.invalid/new",
            "before": [], "after": [["[4.0.0, 4.1.0)", 2]],
        }])
        self.assertEqual(report["revised"], [{
            "packageId": "fixture.multirange", "url": "https://advisories.example.invalid/multi",
            "before": [["[1.0.0, 2.0.0)", 1], ["[3.0.0, 3.5.0)", 2]],
            "after": [["[1.0.0, 2.0.0)", 3], ["[3.0.0, 3.5.0)", 2]],
        }])
        self.assertEqual(report["removed"], [{
            "packageId": "fixture.gone", "url": "https://advisories.example.invalid/gone",
            "before": [["(, 2.0.0]", 0]], "after": [],
        }])
        before_pages = {page["name"]: page for page in report["before"]["pages"]}
        after_pages = {page["name"]: page for page in report["after"]["pages"]}
        self.assertEqual(set(before_pages), {"base", "update"})
        self.assertEqual(set(after_pages), {"base", "extra", "update"})
        self.assertEqual((self.inputs / "before" / before_pages["update"]["path"]).read_bytes(), b"{}\n")
        self.assertEqual((self.inputs / "after" / after_pages["update"]["path"]).read_bytes(), b"[]\n")
        extra = after_pages["extra"]
        source = "/v3-vulnerabilities/2026.01.02.01.00.00/vulnerability.extra.json"
        self.assertEqual(extra["url"], f"https://api.nuget.org{source}")
        self.assertEqual(extra["fetchedUrl"], f"https://apiprod-mscdn.azureedge.net{source}")
        self.assertEqual(extra["status"], 200)

    def test_reordering_splitting_and_cross_page_duplicates_leave_no_difference(self):
        report = self.report("after", "reordered")
        self.assertEqual(report["counts"], {"added": 0, "revised": 0, "removed": 0})
        self.assertEqual([report[k] for k in ("added", "revised", "removed")], [[], [], []])
        self.assertEqual(report["after"]["round"], "reordered")
        self.assertEqual([page["name"] for page in report["after"]["pages"]], ["base", "extra", "update"])
        self.assertEqual(report["after"]["index"]["sha256"], INDEX_DIGESTS["reordered"])
        for role in ("before", "after"):
            self.assertEqual((report[role]["packageIds"], report[role]["records"]), (2, 3))

    def test_later_collection_can_reuse_unchanged_index_and_page_files(self):
        path, manifest = self.read_manifest("after")
        shared_root = self.inputs / "shared collection"
        shared_root.mkdir()
        manifest["round"] = "same-source-new-collection"
        manifest["collectedUtc"] = "2026-01-04T02:00:00Z"
        for entry in [manifest["index"], *manifest["pages"]]:
            entry["path"] = f"../{path.parent.name}/{entry['path']}"
        write_json(shared_root / "manifest.json", manifest)

        report = self.report("after", shared_root.name)

        self.assertEqual(report["counts"], {"added": 0, "revised": 0, "removed": 0})
        self.assertEqual(report["before"]["index"]["sha256"], report["after"]["index"]["sha256"])
        self.assertEqual(report["after"]["collectedUtc"], "2026-01-04T02:00:00Z")

    def test_case_folded_package_keeps_two_severities_for_the_same_range(self):
        path, manifest = self.read_manifest("after")
        update = next(page for page in manifest["pages"] if page["name"] == "update")
        page_path = path.parent / update["path"]
        write_json(page_path, {"Fixture.MultiRange": [{"url": "https://advisories.example.invalid/multi",
                                                       "versions": "[1.0.0, 2.0.0)", "severity": 0}]})
        update["sha256"] = sha256(page_path.read_bytes()).hexdigest()
        write_json(path, manifest)

        report = self.report()

        self.assertEqual(report["counts"], {"added": 1, "revised": 1, "removed": 1})
        self.assertEqual((report["after"]["packageIds"], report["after"]["records"]), (2, 4))
        self.assertEqual(report["revised"][0]["after"], [["[1.0.0, 2.0.0)", 0], ["[1.0.0, 2.0.0)", 3],
                                                         ["[3.0.0, 3.5.0)", 2]])

    def test_missing_after_page_file_is_reported(self):
        (self.inputs / "after/extra.json").unlink()
        self.assert_failed(self.compare(), "后轮 'after'", "页 'extra'", "缺少文件", "extra.json")

    def test_omitted_manifest_entry_is_reported_from_the_index(self):
        path, manifest = self.read_manifest("after")
        manifest["pages"] = [page for page in manifest["pages"] if page["name"] != "extra"]
        write_json(path, manifest)
        self.assert_failed(self.compare(), "后轮 'after' 索引", "缺页 ['extra']")

    def test_changed_valid_json_is_rejected_by_page_digest(self):
        (self.inputs / "after/base.json").write_bytes(b"[]\n")
        self.assert_failed(self.compare(), "后轮 'after'", "页 'base'", "SHA-256 不符", "base.json")

    def test_same_named_page_with_matching_digest_from_wrong_round_is_rejected(self):
        _, earlier = self.read_manifest("before")
        path, later = self.read_manifest("after")
        earlier_base = next(page for page in earlier["pages"] if page["name"] == "base")
        later["pages"] = [earlier_base if page["name"] == "base" else page for page in later["pages"]]
        shutil.copyfile(self.inputs / "before/base.json", self.inputs / "after/base.json")
        write_json(path, later)
        self.assert_failed(self.compare(), "后轮 'after'", "页 'base'", "与本轮索引不符")

    def test_invalid_reported_fetch_is_rejected_for_the_specific_page(self):
        path, manifest = self.read_manifest("after")
        extra = next(page for page in manifest["pages"] if page["name"] == "extra")
        fetched = extra["fetchedUrl"]
        cases = {
            "foreign-host": (fetched.replace("apiprod-mscdn.azureedge.net", "example.invalid"), 200, "官方 HTTPS"),
            "wrong-path": (fetched.replace("extra.json", "base.json"), 200, "官方路径不符"),
            "failed-request": (fetched, 404, "实际 404"),
        }
        for name, (url, status, diagnostic) in cases.items():
            with self.subTest(case=name):
                extra.update(fetchedUrl=url, status=status)
                write_json(path, manifest)
                self.assert_failed(self.compare(), "后轮 'after'", "页 'extra'", diagnostic)

    def test_corrupt_before_index_fails_without_a_report(self):
        (self.inputs / "before/index.json").write_bytes(b"[]\n")
        self.assert_failed(self.compare(), "前轮 'before' 索引", "SHA-256 不符", "index.json")

    def test_newer_collection_time_does_not_hide_older_index_content(self):
        path, manifest = self.read_manifest("before")
        manifest.update(round="stale", collectedUtc="2026-01-04T02:00:00Z")
        write_json(path, manifest)
        self.assert_failed(self.compare("after", "before"), "后轮 'stale' 索引内容水位倒退", "最新页 'base'",
                           "2026-01-01T01:00:00.1234567Z", "2026-01-02T01:00:00.1234567Z")

    def test_reversed_collection_order_fails_with_both_rounds(self):
        self.assert_failed(self.compare("after", "before"), "后轮 'before'", "2026-01-01T02:00:00Z",
                           "须晚于前轮 'after'", "2026-01-02T02:00:00Z")

    def test_index_page_time_cannot_follow_its_reported_collection(self):
        path, manifest = self.read_manifest("after")
        index_path = path.parent / manifest["index"]["path"]
        index = json.loads(index_path.read_bytes())
        next(page for page in index if page["@name"] == "extra")["@updated"] = "2026-01-02T02:00:00.0000001Z"
        write_json(index_path, index)
        manifest["index"]["sha256"] = sha256(index_path.read_bytes()).hexdigest()
        next(page for page in manifest["pages"] if page["name"] == "extra")["updated"] = "2026-01-02T02:00:00.0000001Z"
        write_json(path, manifest)

        self.assert_failed(self.compare(), "后轮 'after'", "页 'extra'", "晚于本轮采集时间")


if __name__ == "__main__":
    unittest.main()
