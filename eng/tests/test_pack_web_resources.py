"""Web Resources 的来源、文件清单与字节校验。"""
from io import BytesIO
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import pack_web_resources as resources
finally:
    sys.path.pop(0)


class ResourceTests(unittest.TestCase):
    def test_reject_other_checkout_and_dirty_inputs(self):
        name = resources.PACKAGE
        url = b"https://github.com/dusdong/bower-abp-resources.git"
        revision = b"a" * 40
        row = b"160000 " + revision + b" 0\t" + name.encode()
        for values, reason in [
            ([url, b"other"], "来源"),
            ([url, url, revision, row.replace(revision, b"b" * 40)], "gitlink"),
            ([url, url, revision, row, b" M package.json"], "本地变更"),
        ]:
            with self.subTest(reason=reason), patch.object(resources, "git", side_effect=values):
                with self.assertRaisesRegex(ValueError, reason):
                    resources.revision(name)

    def test_require_declarations(self):
        pins = {resources.PACKAGE: "pkg", resources.CLASSIC: "src"}
        entry = resources.SOURCE + resources.ENTRY
        blobs = [b'{"name":"abp-web-resources","main":"Abp/Framework/scripts/abp.js"}',
                 b"license", f"100644 blob hash\t{entry}\0".encode(), b"script"]
        with patch.object(resources, "git", side_effect=blobs):
            with self.assertRaisesRegex(ValueError, "abp.d.ts"):
                resources.inputs(pins)

    def test_reject_missing_added_or_changed_contents(self):
        expected = {resources.ENTRY: b"original"}
        with tempfile.TemporaryDirectory() as directory:
            for i, actual in enumerate([expected, {}, {**expected, "extra": b""}, {resources.ENTRY: b"edited"}]):
                archive = Path(directory) / f"{i}.tgz"
                with tarfile.open(archive, "w:gz") as pack:
                    for name, data in actual.items():
                        item = tarfile.TarInfo("package/" + name)
                        item.size = len(data)
                        pack.addfile(item, BytesIO(data))
                if actual == expected:
                    resources.verify(archive, expected)
                else:
                    with self.assertRaisesRegex(ValueError, "归档"):
                        resources.verify(archive, expected)


if __name__ == "__main__":
    unittest.main()
