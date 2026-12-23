"""定稿只改冻结批指定的随包说明，原批校验和交接边界保持独立。"""

from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import prepare_106_stable_packages as stable
    from verify_preview_handoff import HandoffError
finally:
    sys.path.pop(0)


class FinalMaterialsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def archive(self, files):
        raw = BytesIO()
        with ZipFile(raw, "w", compression=ZIP_DEFLATED) as z:
            for member, data in files.items():
                z.writestr(member, data)
        return raw.getvalue()

    def test_members_and_material_digests(self):
        for name in ("Du.Abp.Extension", "Du.Abp.SqlSugar", "Du.Abp.Infrastructure", "Du.Abp.Web.Extension"):
            for kind in ("nupkg", "snupkg"):
                with self.subTest(name=name, kind=kind):
                    spec = name + ".nuspec"
                    files = {spec: f"<releaseNotes>{stable.NOTES}</releaseNotes>\r\n".encode(),
                             "lib/asset": bytes(range(256)), "other": stable.CANDIDATE_GUIDE.encode()}
                    expected = files | {spec: "<releaseNotes>安装方法、源码和许可见随包说明。</releaseNotes>\r\n".encode()}
                    if kind == "nupkg":
                        files["README.md"] = ("\ufeff# 说明\r\n" + stable.CANDIDATE_GUIDE + "\r\n").encode()
                        expected["README.md"] = "\ufeff# 说明\r\n请按兼容版本清单整组升级相关依赖。\r\n".encode()
                        files["COMPONENT.md"] = "本候选使用\n".encode()
                        expected["COMPONENT.md"] = ("本候选使用\n" if name == "Du.Abp.Web.Extension" else
                                                     "本组件使用\n").encode()
                    materials = {k: stable.sha(v) for k, v in files.items() if k.endswith(".md")}
                    raw = self.archive(files)
                    target = self.root / f"{name}.{kind}"
                    stable.finalize_archive(raw, target, name, kind, materials)
                    with ZipFile(BytesIO(raw)) as src, ZipFile(target) as result:
                        self.assertEqual(result.namelist(), list(files))
                        self.assertEqual({k: result.read(k) for k in files}, expected)
                        for before, after in zip(src.infolist(), result.infolist()):
                            self.assertEqual((before.date_time, before.compress_type),
                                             (after.date_time, after.compress_type))
                    self.assertEqual(materials, {k: stable.sha(expected[k]) for k in materials})

    def test_missing_duplicate_and_misplaced_text(self):
        name = "Du.Abp.Extension"
        spec = name + ".nuspec"
        files = {spec: f"<releaseNotes>{stable.NOTES}</releaseNotes>",
                 "README.md": stable.CANDIDATE_GUIDE, "COMPONENT.md": "本候选"}
        cases = [{spec: f"<description>{stable.NOTES}</description>"}]
        cases.extend({key: value * count} for key, value in files.items() for count in (0, 2))
        for i, bad in enumerate(cases):
            with self.subTest(i=i), self.assertRaisesRegex(HandoffError, "原文不符"):
                stable.finalize_archive(self.archive(files | bad), self.root / str(i), name, "nupkg", {})
        del files["COMPONENT.md"]
        with self.assertRaisesRegex(HandoffError, "缺少待定稿成员"):
            stable.finalize_archive(self.archive(files), self.root / "missing", name, "nupkg", {})

    def test_original_and_final_text_are_not_interchangeable(self):
        for final in (False, True):
            notes = stable.FINAL_NOTES if final else stable.NOTES
            meta = ET.fromstring(f"<metadata><releaseNotes>{notes}</releaseNotes></metadata>")
            with self.subTest(final=final), self.assertRaisesRegex(HandoffError, "发行说明"):
                stable.check_candidate_text(None, "Du.Abp", "snupkg", meta, final=not final)
            with ZipFile(BytesIO(), "w") as z:
                z.writestr("README.md", stable.FINAL_GUIDE if final else stable.CANDIDATE_GUIDE)
                z.writestr("COMPONENT.md", "本组件")
                with self.assertRaisesRegex(HandoffError, "工作者来源"):
                    stable.check_candidate_text(z, "Du.Abp.Extension", "nupkg", meta, final=final)

    def test_fixed_source_and_no_overwrite(self):
        table, output = self.root / "versions.json", self.root / "output"
        source = self.root / "source"
        source.mkdir()
        table.write_bytes(b"{}")
        for invalid in (source, source / "nested", table):
            with self.subTest(path=invalid), self.assertRaisesRegex(HandoffError, "覆盖|之外"):
                stable.finalize(source, table, invalid)
        with self.assertRaisesRegex(HandoffError, "versions.json"):
            stable.finalize(source, table, output)
        with patch.object(stable, "VERSIONS_SHA", stable.digest(table)):
            with self.assertRaisesRegex(HandoffError, "manifest.json"):
                stable.finalize(source, table, output)
        self.assertFalse(output.exists())
        self.assertEqual(list(source.iterdir()), [])
