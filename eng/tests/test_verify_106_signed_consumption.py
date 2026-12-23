"""纯判定专测和按环境显式启用的本机离线验签。"""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify_106_signed_consumption as checks
from verify import VerificationError


class SignedTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_historical_batch_is_read_only(self):
        from prepare_106_stable_packages import LEGACY_SHA
        with self.assertRaisesRegex(VerificationError, "禁止重签"):
            checks.sign_batch(SimpleNamespace(source=self.work, sha256=LEGACY_SHA, work=self.work / "new"))

    def test_signed_payload_cannot_replace_original(self):
        before, after = self.work / "before", self.work / "after"
        with ZipFile(before, "x") as z:
            z.writestr("x.dll", b"original")
        for path in ("x.dll", "y.dll", "X.dll"):
            with self.subTest(path=path), ZipFile(after, "w") as z:
                z.writestr(path, b"changed")
                z.writestr(checks.SIGNATURE, b"signature")
            with self.assertRaises(VerificationError):
                checks.compare_packages(before, after)

    def test_author_verification_rejects_unknown_and_wrong_signer(self):
        fingerprint = "A" * 64
        log = (f"Signature type: Author\n  SHA256 hash: {fingerprint}\n"
               "warn : NU3027: no timestamp\nSuccessfully verified package 'test'.\n")
        self.assertEqual("test-author", checks.verify_log(log, fingerprint)["kind"])
        for bad in (log.replace("Author", "Repository"), log.replace(fingerprint, "B" * 64),
                    log + "RevocationStatusUnknown", log + "warn : NU3018: untrusted", log + "error: invalid"):
            with self.assertRaises(VerificationError):
                checks.verify_log(bad, fingerprint)

    def test_untouched_config_and_pinned_driver(self):
        dest = self.work / "project"
        rows = {"Du.Abp": {"version": "10.6.0", "dll": {"path": "lib/net10.0/Abp.dll"}}}
        checks.portable(dest, rows)
        self.assertFalse(list(dest.glob("*.csproj")))
        root = ET.parse(dest / "Probe.csproj.in")
        self.assertIsNone(root.find(".//ProjectReference"))
        self.assertEqual("[10.6.0]", root.find(".//PackageReference[@Include='Du.Abp']").get("Version"))
        self.assertIn("MSBuildThisFileDirectory", root.findtext(".//RestorePackagesPath"))
        with self.assertRaises(FileExistsError):
            checks.portable(dest, rows)

    def test_duplicate_context_and_wrong_output(self):
        loaded = {"name": "Abp", "context": "Default", "path": "/out/Abp.dll", "sha256": "a"}
        receipt = {"Id": 2, "mapped": 3, "job": True, "cleaned": ["<b>ok</b>child", "<b>ok</b>"],
                   "loaded": [loaded]}
        checks.check_runtime(receipt, {"Abp.dll": "a"}, Path("/out"))
        for rows in ([], [loaded, loaded], [loaded | {"context": "other"}],
                     [loaded | {"sha256": "b"}], [loaded | {"path": "/old/Abp.dll"}]):
            with self.assertRaises(VerificationError):
                checks.check_runtime(receipt | {"loaded": rows}, {"Abp.dll": "a"}, Path("/out"))

    def test_unexpected_source_or_fallback(self):
        obj = self.work / "probe/obj"
        obj.mkdir(parents=True)
        out = self.work / "probe/bin/Release/net10.0"
        out.mkdir(parents=True)
        checks.write_json(out / "Probe.deps.json", {"targets": {"t": {}}, "runtimeTarget": {"name": "t"}})
        checks.write_json(obj / "project.assets.json", {
            "project": {"restore": {"sources": {"/feed": {}, "/wrong": {}}}}, "targets": {"net10.0": {}}})
        with self.assertRaisesRegex(VerificationError, "还原源"):
            checks.check_consumption({}, self.work, Path("/external"))

    @unittest.skipUnless(os.environ.get("SIGNED106_IMAGE"), "需本机 Linux 镜像和已核 SDK")
    def test_real_sign_and_reject(self):
        work = Path(os.environ["SIGNED106_TRIAL"])
        work.mkdir()
        sdk, image = Path(os.environ["SIGNED106_SDK"]), os.environ["SIGNED106_IMAGE"]
        (work / "unsigned").mkdir()
        name = "Example.Local.1.0.0.nupkg"
        with ZipFile(work / "unsigned" / name, "x") as z:
            z.writestr("Example.Local.nuspec", "<package><metadata><id>Example.Local</id><version>1.0.0</version>"
                       "<authors>Example</authors><description>test</description></metadata></package>")
            z.writestr("content/readme.txt", b"test-content")
        identity = checks.sign_copies(work, sdk, image)[name]
        fp = identity["certificateSha256"]
        signed = work / "signed" / name
        (work / "invalid.nupkg").write_bytes(signed.read_bytes().replace(b"test-content", b"bad--content"))
        for code, trust, fingerprint, package in [
            ("NU3018", "", fp, "signed/*.nupkg"), ("NU3034", checks.TRUST, checks.ENGINE_CERT, "signed/*.nupkg"),
            ("NU3004", checks.TRUST, fp, "unsigned/*.nupkg"), ("NU3008", checks.TRUST, fp, "invalid.nupkg")
        ]:
            with self.subTest(code=code):
                output = checks.sandbox(work, sdk, image, trust +
                    f"dotnet nuget verify --all --verbosity detailed --certificate-fingerprint {fingerprint} {package}",
                    code + ".log", success=False)
                self.assertIn("error: " + code, output)
        with ZipFile(work / "different.nupkg", "x") as z:
            z.writestr("content/readme.txt", b"different")
        with self.assertRaises(VerificationError):
            checks.compare_packages(work / "different.nupkg", signed)
        self.assertFalse(list(work.rglob("*.pfx")))


if __name__ == "__main__":
    unittest.main()
