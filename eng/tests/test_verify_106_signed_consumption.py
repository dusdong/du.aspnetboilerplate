"""纯判定专测和按环境显式启用的本机离线验签。"""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from zlib import crc32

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
        fingerprint, tsa = "A" * 64, "B" * 64
        log = (f"Signature type: Author\n  SHA256 hash: {fingerprint}\n"
               f"Timestamp: 12/23/2026 01:02:03\n  SHA256 hash: {tsa}\nSuccessfully verified package 'test'.\n")
        self.assertEqual(datetime(2026, 12, 23, 1, 2, 3, tzinfo=UTC), checks.verify_log(log, fingerprint, tsa=tsa))
        for bad in (log.replace("Author", "Repository"), log.replace(fingerprint, tsa), log.replace(tsa, fingerprint),
                    log.replace("Timestamp:", "Missing:"), log + "Timestamp: 12/23/2026 01:02:03\n",
                    log + "warn : NU3027: no timestamp", log + "warn : NU3028: untrusted",
                    log + "RevocationStatusUnknown", log + "warn : NU3018: untrusted", log + "error: invalid"):
            with self.assertRaises(VerificationError):
                checks.verify_log(bad, fingerprint, tsa=tsa)

    def test_timestamp_evidence_requires_two_certificates_and_current_batch(self):
        now = datetime.now(UTC)
        start = now - timedelta(minutes=1)
        row = dict(certificateSha256="a" * 64, timestampCertificateSha256="b" * 64,
                   timestampUtc=now.isoformat(), timestampTokenSha256="c" * 64,
                   validUntilUtc=(now + timedelta(days=2)).isoformat())
        for change in (dict(certificateSha256="b" * 64), dict(timestampCertificateSha256="a" * 64),
                       dict(timestampTokenSha256=""), dict(validUntilUtc=now.isoformat()),
                       dict(timestampUtc=(start - timedelta(seconds=1)).isoformat()),
                       dict(timestampUtc=(now + timedelta(seconds=1)).isoformat())):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                checks.check_timestamp(row | change, "a" * 64, "b" * 64, start, now)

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

    def test_instrumented_job_requires_one_span(self):
        name = "OpenTelemetry.Instrumentation.Hangfire"
        loaded = {"name": name, "context": "Default", "sha256": "a", "path": "/out/" + name + ".dll"}
        receipt = {"Id": 2, "mapped": 3, "job": True, "cleaned": ["<b>ok</b>child", "<b>ok</b>"],
                   "loaded": [loaded]}
        dlls = {name + ".dll": "a"}
        checks.check_runtime(receipt | {"jobSpans": 1}, dlls, Path("/out"))
        for invalid in (None, True, 0, 2):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(VerificationError, "唯一的作业跨度"):
                checks.check_runtime(receipt | {"jobSpans": invalid}, dlls, Path("/out"))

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
        self.assertNotEqual(fp, identity["timestampCertificateSha256"])
        self.assertEqual(checks.sha256(signed), identity["verifiedSha256"])
        mount = [(work / "timestampctl.pem", Path("/isolated/sdk") / checks.SDK / "trustedroots/timestampctl.pem")]
        (work / "invalid.nupkg").write_bytes(signed.read_bytes().replace(b"test-content", b"bad--content"))
        for code, trust, fingerprint, package in [
            ("NU3018", "", fp, "signed/*.nupkg"), ("NU3028", checks.TRUST, fp, "signed/*.nupkg"),
            ("NU3034", checks.TRUST, checks.ENGINE_CERT, "signed/*.nupkg"),
            ("NU3004", checks.TRUST, fp, "unsigned/*.nupkg"), ("NU3008", checks.TRUST, fp, "invalid.nupkg")
        ]:
            with self.subTest(code=code):
                output = checks.sandbox(work, sdk, image, trust +
                    f"dotnet nuget verify --all --verbosity detailed --certificate-fingerprint {fingerprint} {package}",
                    code + ".log", success=False, mounts=[] if code == "NU3028" else mount)
                self.assertIn("error: " + code, output)
                if code in ("NU3018", "NU3028"):
                    self.assertNotIn("NU3028" if code == "NU3018" else "NU3018", output)

        # 固定 SDK 的样例将时间戳作为末尾唯一未签名属性。只改该属性并同步 ZIP 的两处 CRC。
        with ZipFile(signed) as archive:
            original = archive.read(checks.SIGNATURE)
        oid = bytes.fromhex("060b2a864886f70d010910020e")
        self.assertEqual(original.count(oid), 1)
        for code, replacement in (("NU3027", original.replace(oid, oid[:-1] + b"\x6e")),
                                  ("NU3021", original[:-1] + bytes([original[-1] ^ 1]))):
            with self.subTest(code=code):
                folder = work / code
                folder.mkdir()
                data = signed.read_bytes().replace(original, replacement)
                (folder / name).write_bytes(data.replace(crc32(original).to_bytes(4, "little"),
                                                         crc32(replacement).to_bytes(4, "little")))
                output = checks.sandbox(work, sdk, image, checks.TRUST +
                    f"dotnet nuget verify --all --verbosity detailed --certificate-fingerprint {fp} {code}/*.nupkg",
                    code + ".log", success=code == "NU3027", mounts=mount)
                self.assertIn(code + ":", output)
                with self.assertRaises(VerificationError):
                    checks.verify_log(output, fp.upper(), tsa=identity["timestampCertificateSha256"].upper())
                inspected = checks.sandbox(work, sdk, image,
                    f"dotnet Signer/bin/Release/net10.0/Signer.dll inspect {code}", code + ".inspect", success=False)
                self.assertIn("时间戳签名或绑定不符" if code == "NU3021" else "缺少或重复时间戳", inspected)

        output = checks.sandbox(work, sdk, image, checks.TRUST + """
cd /tmp
echo '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
<ItemGroup><PackageReference Include="Example.Local" Version="[1.0.0]" /></ItemGroup></Project>' > Example.csproj
dotnet restore Example.csproj --source /work/signed --packages /work/cache --configfile /work/NuGet.Config --no-http-cache -nr:false -p:NuGetAudit=false
""", "restore.log", mounts=mount)
        self.assertNotRegex(output, r"NU3\d{3}")
        self.assertEqual(checks.sha256(signed), checks.sha256(work / "cache/example.local/1.0.0" / name.lower()))
        with ZipFile(work / "different.nupkg", "x") as z:
            z.writestr("content/readme.txt", b"different")
        with self.assertRaises(VerificationError):
            checks.compare_packages(work / "different.nupkg", signed)
        self.assertFalse(list(work.rglob("*.pfx")))


if __name__ == "__main__":
    unittest.main()
