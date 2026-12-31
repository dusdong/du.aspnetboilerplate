"""仅用受控索引与合成公开结果核对 Release 收尾，无外查。"""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
try:
    import consume_106_ready as ready
    import release_delivery as delivery
    from release_contract import Blocked
    from test_release_scope import sample
finally:
    del sys.path[:2]


def target():
    frozen = delivery.stable.Release()
    assets = [dict(name=name, id=i, size=row["bytes"], digest="sha256:" + row["sha256"], state="uploaded")
              for i, (name, row) in enumerate(frozen.items.items(), 1)]
    ids = {a["name"]: str(a["id"]) for a in assets}

    def draft(i, files):
        url = f"https://api.github.com/repos/{delivery.stable.oidc.REPO}/releases/{i}"
        return dict(id=i, url=url, tag_name=delivery.TAG, target_commitish=delivery.COMMIT,
                    draft=True, prerelease=False, assets=files, body="")

    return dict(tagObject=delivery.OBJECT, tagCommit=delivery.COMMIT, draftId="100",
                assetsSha256=delivery.digest(delivery.stable.encoded(ids)),
                original=draft(100, assets), public=draft(101, []))


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.audit = sample()
        self.items = self.audit["items"]
        self.items[0].update(sha256=delivery.stable.public.OLD_SIGNED, path="feed/Du.AutoMapper.14.0.2.nupkg")
        self.rows = []
        for i, item in enumerate(self.items):
            if item["kind"] == "main":
                signed = delivery.digest(item["packageId"].encode()) if i else item["sha256"]
            row = dict(key=delivery.scope.identity(item), sequence=item["referenceSequence"], role=item["sourceRole"],
                       state="verified" if i else "reuse", missing=[], sha256=item["sha256"], signedMainSha256=signed)
            if item["kind"] == "symbols":
                item["asset"] = dict(sha256=delivery.digest(item["path"].encode()))
                row.update(archiveSha256=item["sha256"], pdbSha256=item["asset"]["sha256"])
            self.rows.append(row)
        self.report = dict(isolated=False, items=self.rows)
        self.target = target()
        self.acceptance = {k: delivery.digest(k.encode()) for k in delivery.ACCEPTANCE}

    def prepare(self):
        return delivery.prepare(self.audit, self.report, target=self.target, acceptance=self.acceptance)

    def test_public_consumer_needs_verified_pairs_before_restore(self):
        downloads = ready.public_downloads(self.audit, self.report)
        self.assertEqual(len(downloads), 27)
        name = self.items[13]["packageId"]
        self.assertEqual(downloads[name], self.rows[13]["signedMainSha256"])
        self.assertNotEqual(downloads[name], self.items[13]["sha256"])
        for change in (dict(isolated=True), dict(items=self.rows[:14] + self.rows[15:]),
                       dict(items=self.rows[:-1] + [self.rows[-1] | dict(state="unknown")])):
            with self.subTest(change=list(change)), self.assertRaisesRegex(Blocked, "公开实物"):
                ready.public_downloads(self.audit, self.report | change)

    def test_only_frozen_otel_symbol_can_be_waived(self):
        for n in (13, 14):
            self.rows[n]["sha256"] = self.items[n]["sha256"] = delivery.REVISION[n][1]
        row = self.rows[14]
        for key in ("signedMainSha256", "archiveSha256", "pdbSha256"):
            del row[key]
        row["state"] = "unknown"
        self.assertEqual(self.prepare()["status"], "draft")
        self.report["waivedSymbol14"] = row["sha256"]
        result = self.prepare()
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(len(result["verified"]), 52)
        self.assertEqual(len(ready.public_downloads(self.audit, self.report)), 27)
        self.assertEqual(len(result["checksums"].splitlines()), 52)
        self.assertIn("Du.Abp.OpenTelemetry.0.2.0.nupkg", result["checksums"])
        self.assertNotIn("Du.Abp.OpenTelemetry.0.2.0.snupkg", result["checksums"])
        self.assertIn("公开调试符号", result["notes"])
        self.assertEqual(row["state"], "unknown")
        for change in (dict(waivedSymbol14="0" * 64), dict(isolated=True),
                       dict(items=self.rows[:14] + self.rows[15:])):
            with self.subTest(change=list(change)), self.assertRaises(Blocked):
                ready.public_downloads(self.audit, self.report | change)
        for n in (13, 14, 52):
            rows = self.rows.copy()
            rows[n] = rows[n] | dict(state="accepted")
            with self.subTest(n=n), self.assertRaises(Blocked):
                ready.public_downloads(self.audit, self.report | dict(items=rows))

    def test_exact_keys_and_public_checksums(self):
        self.report.update(items=self.rows[::-1], directory="private-path")
        self.items[1]["path"] = "private-path/untrusted-file"
        result = self.prepare()
        self.assertEqual(result["status"], "candidate")
        self.assertFalse(result["releaseReady"])
        self.assertEqual(len(result["verified"]), 53)
        self.assertEqual(len(result["checksums"].splitlines()), 53)
        self.assertEqual(result["notes"].count("https://www.nuget.org/packages/"), 27)
        for part in ("[10.6.0]", "v10.5.4", "10.6.0-preview.2", "1.22.0-beta.1", "回退", "未覆盖部分 DDL",
                     "https://github.com/dusdong/du.aspnetboilerplate/blob/a1219678d4e918ada243eeb725522484e92544f2/"
                     "docs/maintenance/106-stable-guide.md#最小安装复核"):
            self.assertIn(part, result["notes"])
        self.assertNotIn("private-path", json.dumps(result))
        self.assertNotIn("untrusted-file", result["checksums"])
        self.assertIn("  Du.Abp.10.6.0.nupkg", result["checksums"])
        for item in self.items[13:15]:
            self.assertNotIn(item["parentSha256"], json.dumps(result))
        self.assertIn(self.rows[13]["signedMainSha256"], result["checksums"])
        self.assertIn(self.rows[14]["archiveSha256"], result["checksums"])
        self.assertNotIn(self.rows[13]["sha256"], result["checksums"])

    def test_missing_or_unfinished_evidence_keeps_draft(self):
        for changes in (dict(signedMainSha256=None), dict(state="accepted"), dict(state="verified-open"),
                        dict(missing=["Du.Abp"]), dict(archiveSha256=None), dict(pdbSha256=None)):
            original = self.rows[14]
            self.rows[14] = original | changes
            with self.subTest(changes=changes):
                result = self.prepare()
                self.assertEqual(result["status"], "draft")
                self.assertEqual(result["missing"][0]["sequence"], 14)
                self.assertEqual(result["attachments"], [])
                self.assertEqual(result["checksums"], "")
            self.rows[14] = original
        self.rows.pop(14)
        self.assertEqual(self.prepare()["missing"][0]["sequence"], 14)

    def test_originals_conflicts_and_duplicates(self):
        for changes in (dict(key=self.rows[13]["key"]), dict(sequence=13), dict(role="final"),
                        dict(sha256=self.items[14]["parentSha256"]), dict(archiveSha256=self.items[14]["parentSha256"]),
                        dict(signedMainSha256=self.rows[1]["signedMainSha256"]), dict(pdbSha256="0" * 64)):
            original = self.rows[14]
            self.rows[14] = original | changes
            with self.subTest(changes=changes), self.assertRaises(Blocked):
                self.prepare()
            self.rows[14] = original
        for bad in (self.items[13]["sha256"], self.items[13]["parentSha256"]):
            self.rows[13]["signedMainSha256"] = bad
            with self.assertRaises(Blocked):
                self.prepare()

    def test_isolation_and_release_evidence(self):
        result = delivery.prepare(self.audit, self.report)
        self.assertEqual(len(result["verified"]), 53)
        self.assertEqual({m["need"] for m in result["missing"]}, {*delivery.ACCEPTANCE, "independentTarget"})
        self.assertEqual(result["attachments"], [])
        self.report["isolated"] = True
        self.assertEqual(self.prepare()["verified"], [])
        self.assertEqual(self.prepare()["status"], "draft")

    def test_target_and_readback_must_match(self):
        original = self.target
        for changes in (dict(tagObject="0" * 40), dict(public=original["original"]),
                        dict(public=original["public"] | dict(assets=original["original"]["assets"])),
                        dict(assetsSha256="0" * 64), dict(public=original["public"] | dict(body="foreign"))):
            self.target = original | changes
            with self.assertRaises(Blocked):
                self.prepare()
        self.target = original
        prepared = self.prepare()
        public = copy.deepcopy(original)
        raw = prepared["checksums"].encode()
        asset = dict(name=delivery.CHECKSUMS, state="uploaded", size=len(raw), digest="sha256:" + delivery.digest(raw))
        public["public"].update(draft=False, body=prepared["notes"], assets=[asset], published_at="2026-12-31T00:00:00Z")
        self.assertEqual(delivery.readback(prepared, public, raw)["status"], "verified")
        with self.assertRaises(Blocked):
            delivery.readback(prepared, public, raw + b"extra")
        public["public"]["body"] += "\n[obsolete](https://example.invalid/old)"
        with self.assertRaises(Blocked):
            delivery.readback(prepared, public, raw)
        public["public"]["body"] = prepared["notes"]
        public["original"]["assets"][0]["label"] = "changed"
        with self.assertRaises(Blocked):
            delivery.readback(prepared, public, raw)


if __name__ == "__main__":
    unittest.main()
