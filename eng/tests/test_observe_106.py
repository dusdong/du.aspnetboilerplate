"""用合成回执测试判断与证据绑定，不连接网络、不运行 .NET、不修改输入。"""

from base64 import b64encode
from datetime import UTC, datetime
from hashlib import sha512
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import UUID
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import observe_106 as check
import observe_106_fetch as fetch
from verify import VerificationError, sha256

NOW = "2026-12-25T00:00:00+00:00"
NAME, VERSION = "Example", "1.0.0"
KEY = f"{NAME}.{VERSION}"
ROW = {"version": VERSION, "repository": "https://github.com/example/source.git", "baseCommit": "1" * 40}
LINKS = fetch.urls(NAME, VERSION)


class Observation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / KEY
        self.folder.mkdir()
        self.original = self.root / (KEY + ".nupkg")
        self.package(self.original, signed=False)

    def package(self, path, *, signed=True, data=b"original", name=NAME, row=ROW):
        xml = (f'<package><metadata><id>{name}</id><version>{row["version"]}</version>'
               f'<repository type="git" url="{row["repository"]}" commit="{row["baseCommit"]}" />'
               '</metadata></package>')
        with ZipFile(path, "w") as z:
            z.writestr(NAME + ".nuspec", xml)
            z.writestr("lib/net10.0/Example.dll", data)
            if signed:
                z.writestr(check.SIGNATURE, b"simulated")

    def test_targets_and_get_only(self):
        scope = fetch.targets()
        self.assertEqual(len(scope), 26)
        self.assertNotIn("Du.AutoMapper", scope)
        self.assertEqual(scope[check.prepare.TELEMETRY], "0.2.0")
        self.assertEqual(len(set(u for n, v in scope.items() for u in fetch.urls(n, v).values())), 78)
        client = Mock()
        client.get.side_effect = TimeoutError()
        event = fetch.observe(client, LINKS["registration.json"], self.folder / "registration.json")
        self.assertEqual(event["method"], "GET")
        self.assertEqual(check.observation(self.folder, "registration.json", LINKS["registration.json"],
                                           event)["state"], "timeout")

    def test_404_not_unlisted_or_unknown(self):
        for status, state in [(404, "notFound"), (408, "timeout"), (429, "unknown"), (503, "unknown")]:
            with self.subTest(status=status):
                url = LINKS["registration.json"]
                endpoint = fetch.endpoint(url)
                event = {"method": "GET", "url": endpoint, "source": url, "effectiveUrl": endpoint,
                         "startedAt": NOW, "observedAt": NOW, "httpStatus": status}
                (self.folder / "registration.json.get.json").write_text(json.dumps(event))
                result = check.observation(self.folder, "registration.json", url, event)
                self.assertEqual(result["state"], state)
                self.assertIsNone(check.registration(None, result, LINKS)["listed"])

    def test_wrong_source_or_changed_receipt(self):
        filename = "registration.json"
        url = LINKS[filename]
        client = Mock()
        client.get.return_value = ({"httpStatus": 200, "effectiveUrl": fetch.endpoint(url)}, b"data")
        path = self.folder / filename
        item = fetch.observe(client, url, path)
        with self.assertRaisesRegex(VerificationError, "来源"):
            check.observation(self.folder, filename, url + ".wrong", item)
        with self.assertRaisesRegex(VerificationError, "逐项"):
            check.observation(self.folder, filename, url, item | {"httpStatus": 404})
        path.write_bytes(b"other")
        with self.assertRaisesRegex(VerificationError, "SHA-256"):
            check.observation(self.folder, filename, url, item)

    def test_registration_identity_and_unlisted(self):
        path = self.folder / "registration.json"
        row = {"@id": LINKS[path.name], "packageContent": LINKS[self.original.name], "listed": False}
        path.write_text(json.dumps(row))
        self.assertEqual(check.registration(path, {"httpStatus": 200}, LINKS)["state"], "unlisted")
        for change in ({"@id": "https://example.org"}, {"listed": "true"}, {"packageContent": "other"}):
            path.write_text(json.dumps(row | change))
            with self.assertRaises(VerificationError):
                check.registration(path, {"httpStatus": 200}, LINKS)

    def test_metadata_and_payload(self):
        path = self.folder / self.original.name
        self.package(path)
        self.assertEqual(check.main_payload(self.original, path, NAME, ROW)["nonSignatureMembers"], 2)
        for change in ({"signed": False}, {"data": b"foreign"}, {"name": "other"}, {"name": ""}):
            self.package(path, **change)
            with self.subTest(change=change), self.assertRaises(VerificationError):
                check.main_payload(self.original, path, NAME, ROW)
        for field in ROW:
            empty = ROW | {field: ""}
            self.package(path, row=empty)
            with self.subTest(field=field), self.assertRaises(VerificationError):
                check.metadata(path, NAME, empty)

    def test_account_policy_is_separate(self):
        self.assertEqual(check.account_policy()["unsignedInput"], "pending")
        self.assertEqual(check.account_policy("required")["unsignedInput"], "stop")
        self.assertEqual(check.account_policy("unsignedAllowed")["unsignedInput"], "noAuthorRequirement")
        with self.assertRaises(VerificationError):
            check.account_policy("verified")

    def test_signature_must_bind_real_log_and_exact_content(self):
        cert = check.ENGINE_CERT
        digest = b64encode(sha512(self.original.read_bytes()).digest()).decode()
        log = (f"Verifying {KEY}\nContent hash: {digest}\nSignature type: Repository\n"
               "Service index: https://api.nuget.org/v3/index.json\nOwners: dusdong\n"
               "Verifying the repository primary signature with certificate: \n"
               f"  SHA256 hash: {cert}\ntrace:  SHA256 hash: {'1'*64}\n"
               f"Timestamp: 12/24/2026 00:08:46\n  SHA256 hash: {'2'*64}\ntrace:  SHA256 hash: {'3'*64}\n"
               f"Successfully verified package '{KEY}'.\n")
        args = (KEY, self.original, {cert}, datetime(2026, 12, 25, tzinfo=UTC))
        self.assertEqual(check.signature(log, *args)["owners"], ["dusdong"])
        for bad in (log + "NU3027", log + "OfflineRevocation", log.replace("dusdong", "other"),
                    log.replace(digest, "other"), log.replace("Timestamp:", ""), log.replace(cert, "4" * 64),
                    log.replace("api.nuget.org", "other.org"), log.replace("Repository", "Author"),
                    log.replace(KEY, "Other.1.0.0"), '{"success": true}', ""):
            with self.assertRaises(VerificationError):
                check.signature(bad, *args)
        with self.assertRaises(VerificationError):
            check.signature(log, KEY, self.original, set(), datetime.now(UTC))

    def test_raw_receipt_cannot_be_replaced_by_claim(self):
        path = self.root / "signature.log"
        path.write_text("NU3027")
        receipt = {"exitCode": 0, "command": ["dotnet", "verify"], "startedAt": NOW,
                   "finishedAt": NOW, "logSha256": sha256(path), "verified": True}
        with self.assertRaises(VerificationError):
            check.tool_log(path, receipt, ["verify", "other.nupkg"])
        with self.assertRaises(VerificationError):
            check.tool_log(path, receipt | {"logSha256": None}, ["verify"])
        path.write_text("other")
        with self.assertRaises(VerificationError):
            check.tool_log(path, receipt, ["verify"])
        with self.assertRaises(VerificationError):
            check.tool_log(path, {"verified": True}, ["verify"])

    def test_pdb_rejects_foreign_symbols_and_debug_fields(self):
        guid = UUID("12345678-0000-1111-2222-123456789abc")
        expected = {"Path": "Example.pdb", "Guid": str(guid), "Stamp": 7}
        payload = guid.bytes_le + (7).to_bytes(4, "little") + b"content"
        debug = {"name": "Example.pdb", "guid": guid.hex.upper(), "stamp": 7, "age": 1,
                 "checksum": "SHA256:" + check.prepare.sha(bytes(20) + b"content").upper()}
        check.check_debug(debug, payload, expected)
        check.check_debug(debug, payload, expected | {"Path": "/_generated/Example/Example.pdb"})
        for path in ("/_generated/Other/Example.pdb", "/tmp/Example.pdb"):
            with self.assertRaises(VerificationError):
                check.check_debug(debug, payload, expected | {"Path": path})
        for bad in ({"name": ""}, {"guid": "1" * 32}, {"stamp": 1}, {"age": 2}, {"checksum": ""}):
            with self.assertRaises(VerificationError):
                check.check_debug(debug | bad, payload, expected)
        with self.assertRaises(VerificationError):
            check.check_debug(debug, payload + b"other", expected)

    def test_offline_registration_without_package_never_generates_authorization(self):
        reg = {"@id": LINKS["registration.json"], "packageContent": LINKS[self.original.name], "listed": True}
        events = {}
        for filename, url in LINKS.items():
            code = 200 if filename == "registration.json" else 404
            response = {"url": fetch.endpoint(url), "effectiveUrl": fetch.endpoint(url), "httpStatus": code}
            client = Mock()
            client.get.return_value = (response, json.dumps(reg).encode() if code == 200 else None)
            events[filename] = fetch.observe(client, url, self.folder / filename)
        raw = {"indexSha256": fetch.INDEX_SHA, "resources": dict.fromkeys(fetch.RESOURCES),
               "packages": {NAME: events}}
        root = self.root
        (root / "capture.json").write_text(json.dumps(raw))
        receipt = {"captureSha256": sha256(root / "capture.json"), "packages": {}, "verified": True}
        (root / "evidence.json").write_text(json.dumps(receipt))
        row = ROW | {"nupkg": {"path": self.original.name, "sha256": sha256(self.original)},
                     "snupkg": {"sha256": "0" * 64}}
        with patch.object(check, "targets", return_value={NAME: VERSION}), \
                patch.object(check, "selected", return_value=[(NAME, VERSION, root, row, {})]), \
                patch("socket.socket", side_effect=AssertionError), patch("subprocess.run", side_effect=AssertionError), \
                patch.object(Path, "write_bytes", side_effect=AssertionError), \
                patch.object(Path, "write_text", side_effect=AssertionError):
            report = check.review(root, sha256(root / "evidence.json"), root, root)
            with self.assertRaises(VerificationError):
                check.review(root, "0" * 64, root, root)
        result, = report["packages"]
        self.assertTrue(result["main"]["visible"])
        self.assertEqual(result["main"]["state"], "notFound")
        self.assertEqual(result["main"]["signature"]["state"], "unchecked")
        self.assertEqual(result["symbols"]["pairing"]["state"], "unchecked")
        self.assertNotIn("authorized", result)


if __name__ == "__main__":
    unittest.main()
