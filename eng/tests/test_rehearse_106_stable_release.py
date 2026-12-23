"""用真实冻结依赖图和合成的制备复验结果，离线检查逐件演练边界。"""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import rehearse_106_stable_release as tool
finally:
    sys.path.pop(0)


class RehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, _ = tool.baseline()
        cls.versions = {p["id"]: p["version"].split("-")[0] for p in cls.graph["packages"]}
        _, items = tool.stable.plan(cls.versions)
        cls.packages = {}
        for name, version in cls.versions.items():
            deps = tool.stable.expected_deps(items[name, "nupkg"], cls.versions)
            pair = {"dependencies": deps}
            for kind, folder in (("nupkg", "feed"), ("snupkg", "symbols")):
                path = f"{folder}/{name}.{version}.{kind}"
                pair[kind] = {"path": path, "bytes": len(path), "sha256": tool.stable.sha(path.encode())}
            cls.packages[name] = pair

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.selected, self.records, self.table = root / "selected", root / "records", root / "versions.json"
        self.selected.mkdir()
        self.records.mkdir()
        self.table.write_text(json.dumps(self.versions), encoding="utf-8")
        self.enterContext(patch.object(tool, "VERSIONS_SHA", tool.stable.digest(self.table)))
        self.verify = self.enterContext(patch.object(tool.stable, "verify", return_value={"packages": self.packages}))
        self.first = self.packages["Du.Abp"]["nupkg"]

    def invoke(self, *extra, records=None, code=0):
        args = ["--selected", str(self.selected), "--versions", str(self.table),
                "--records", str(records or self.records), *extra]
        output = StringIO()
        with redirect_stdout(output):
            result = tool.main(args)
        raw = output.getvalue()
        self.assertEqual(result, code, raw[:200])
        self.assertNotIn(str(self.selected.parent), raw)
        report = json.loads(raw)
        self.assertIs(report["actionsAllowed"], False)
        self.assertEqual(report["scope"], "offline-rehearsal")
        self.assertEqual("error" in report, code != 0)
        return report

    def step(self, item, *extra, **kwargs):
        return self.invoke("--archive", item["path"], "--sha256", item["sha256"], *extra, **kwargs)

    def test_read_only_inventory(self):
        report = self.invoke()
        self.verify.assert_called_once_with(self.selected, tool.MANIFEST_SHA, self.versions)
        self.assertEqual(list(self.records.iterdir()), [])
        self.assertEqual((report["completed"], report["edges"], len(report["archives"])), (0, 40, 52))
        self.assertEqual(report["reuse"], {"Du.AutoMapper": "14.0.2"})
        self.assertEqual(report["next"]["path"], self.first["path"])
        seen = set(report["reuse"])
        edges = 0
        for main, symbols in zip(report["archives"][::2], report["archives"][1::2]):
            name = main["id"]
            self.assertNotIn(name, seen)
            self.assertEqual((main["kind"], symbols["kind"], symbols["id"]), ("nupkg", "snupkg", name))
            self.assertEqual(symbols["dependencies"], {name: f"[{main['version']}]"})
            self.assertLessEqual(main["dependencies"].keys(), seen)
            edges += len(main["dependencies"])
            seen.add(name)
        self.assertEqual((seen, edges), (set(self.versions), 40))

    def test_all_52_with_restart_and_replay(self):
        report = self.invoke()
        for index, item in enumerate(report["archives"], 1):
            self.assertEqual(report["next"], item)
            report = self.step(item)
            self.assertEqual(report["completed"], index)
            if index == 1:
                self.step(item, code=2)
                self.assertEqual(self.invoke(), report)
        self.assertIsNone(report["next"])
        self.step(item, code=2)
        self.assertEqual(len(list(self.records.iterdir())), 52)
        self.assertEqual(self.verify.call_count, 56)

    def test_final_requires_explicit_batch_and_separate_records(self):
        final = ("--batch", "final")
        sha = "40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41"
        initial = self.invoke(*final)
        self.verify.assert_called_once_with(self.selected, sha, self.versions)
        self.assertEqual(initial["manifestSha256"], sha)
        choice = ("--archive", self.first["path"], "--sha256", self.first["sha256"])
        after = self.invoke(*final, *choice)
        self.assertEqual(self.invoke(*final), after)
        self.assertEqual(after["completed"], 1)
        record = self.records / "01.json"
        data = record.read_bytes()
        self.assertEqual(json.loads(data)["manifestSha256"], sha)
        self.invoke(code=2)
        self.assertEqual(record.read_bytes(), data)
        original = self.records.parent / "original"
        original.mkdir()
        self.invoke(*choice, records=original)
        self.invoke(*final, records=original, code=2)
        self.assertEqual((original / "01.json").read_bytes(), data.replace(sha.encode(), tool.MANIFEST_SHA.encode()))
        for raw in (data[:-1], b'{"verified":52}'):
            record.write_bytes(raw)
            self.invoke(*final, code=2)
            self.assertEqual(record.read_bytes(), raw)

    def test_revised_restart_rejects_final_receipts_and_duplicates(self):
        batch = ("--batch", "revised")
        report = self.invoke(*batch)
        for item in report["archives"][:14]:
            report = self.step(item, *batch)
        self.assertEqual(self.invoke(*batch)["next"]["sequence"], 15)
        self.step(item, *batch, code=2)
        self.invoke("--batch", "final", code=2)
        self.assertEqual(self.invoke(*batch), report)

    def test_batch_cannot_be_overridden_or_repeated(self):
        for extra in (("--batch", "other"), ("--batch", "final", "--batch", "original"),
                      ("--batch", "final", "--manifest-sha256", tool.MANIFEST_SHA)):
            self.invoke(*extra, code=2)
        self.verify.assert_not_called()
        self.assertEqual(list(self.records.iterdir()), [])

    def test_unselectable_archives(self):
        for item in (self.packages["Du.Abp"]["snupkg"], self.packages["Du.Abp.MailKit"]["nupkg"],
                     self.packages["Du.AutoMapper"]["nupkg"], self.packages["Du.AutoMapper"]["snupkg"],
                     self.first | {"sha256": "0" * 64}, self.first | {"path": "feed/Du.Abp.10.6.0-preview.2.nupkg"},
                     self.first | {"path": "test-signed/Du.Abp.10.6.0.nupkg"}, self.first | {"path": "../other"}):
            with self.subTest(item=item):
                self.step(item, code=2)
        self.assertEqual(list(self.records.iterdir()), [])

    def test_no_partial_repeated_or_upload_arguments(self):
        args = ["--archive", self.first["path"], "--sha256", self.first["sha256"]]
        for extra in (args[:2], args[2:], args + args, args + ["--selected", "other"],
                      args + ["--upload"], args + ["--sha", "short"]):
            self.invoke(*extra, code=2)
        self.verify.assert_not_called()
        self.assertEqual(list(self.records.iterdir()), [])

    def test_wrong_batch_or_source_stops_before_record(self):
        for error in (tool.HandoffError(str(self.selected)), subprocess.CalledProcessError(128, "git")):
            self.verify.side_effect = error
            self.step(self.first, code=2)
        self.table.write_bytes(b"{}")
        self.step(self.first, code=2)
        self.assertEqual(self.verify.call_count, 2)
        self.assertEqual(list(self.records.iterdir()), [])

    def test_wrong_edge_even_with_same_count(self):
        deps = self.packages["Du.Abp.AutoMapper"]["dependencies"]
        with patch.dict(deps, {"Du.Abp": "[10.6.0-preview.2]"}):
            self.step(self.first, code=2)
        self.assertEqual(list(self.records.iterdir()), [])

    def test_corrupt_record_gap_duplicate_and_old_receipt(self):
        second = self.step(self.first)["next"]
        path = self.records / "01.json"
        original = path.read_bytes()
        for data in (original[:-1], b'{"verified":52}', original.replace(tool.MANIFEST_SHA.encode(), b"0" * 64),
                     original.replace(b"false", b"true")):
            path.write_bytes(data)
            self.step(second, code=2)
            self.assertEqual(path.read_bytes(), data)
        path.write_bytes(original)
        path.rename(self.records / "02.json")
        self.step(second, code=2)
        path.write_bytes(original)
        self.step(second, code=2)

    def test_reject_candidate_and_linked_directories_or_records(self):
        nested = self.selected / "records"
        nested.mkdir()
        link = self.records.parent / "link"
        link.symlink_to(self.records, target_is_directory=True)
        for folder in (self.selected, nested, link):
            self.step(self.first, records=folder, code=2)
        self.verify.assert_not_called()
        second = self.step(self.first)["next"]
        path = self.records / "01.json"
        path.symlink_to(path.rename(self.records.parent / "external"))
        self.step(second, code=2)

    def test_exclusive_create_does_not_retry(self):
        with patch.object(Path, "open", side_effect=FileExistsError) as create:
            with patch.object(tool, "inventory", return_value={"archives": [self.first]}):
                self.step(self.first, code=2)
        create.assert_called_once_with("xb")
