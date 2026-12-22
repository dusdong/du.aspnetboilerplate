"""以本地冻结清单和虚构运行核对账本，无需真实账本或服务。"""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import next_major_hosted as hosted
import next_major_public as public
from release_ledger import inspect_ledger


STAMP = "2026-12-22T01:02:03+00:00"
MAIN = f"Du.Abp.{public.MIT14}.nupkg"
SYMBOL = MAIN.replace(".nupkg", ".snupkg")
COLLECTION = "Du.AutoMapper.Collection.11.0.2-preview.1.nupkg"


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release = hosted.Release(public.MIT14)

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "sensitive-ledger.json"
        self.draft = {"tagCommit": "1" * 40, "tagObject": "2" * 40, "draftId": "101",
                      "assetIds": {name: str(i) for i, name in enumerate(self.release.items, 200)}}
        self.entries = {}
        self.state = deepcopy(self.release.identity) | {"draft": self.draft, "attempts": self.entries}
        self.serial = 0

    def add(self, name=MAIN, *, status="verified", outcome="accepted", intent=None, special=False,
            commit="1" * 40, login="100"):
        self.serial += 1
        history = self.entries.setdefault(name, [])
        selected = {"workflowCommit": commit, "tagCommit": self.draft["tagCommit"],
                    "tagObject": self.draft["tagObject"], "draftId": self.draft["draftId"],
                    "assetId": self.draft["assetIds"][name], "loginRun": login}
        fixed = self.release.fixed_fields(self.release.items[name], selected)
        retry = history[-1]["binding"]["intent"] if history else None
        approval = hosted.approval_fields(fixed, retry, None)
        intent = intent or f"{self.serial:032x}"
        binding = fixed | {"intent": intent, "runAttempt": 1}
        entry = {"binding": binding, "createdAt": STAMP, "retryOf": retry, "receipt": f"receipt-{intent}.json"}
        if special:
            evidence = {"receiptSha256": hosted.COLLECTION_RECEIPT, "evidenceSha256": dict(hosted.COLLECTION_EVIDENCE)}
            entry["collection403"] = evidence
            approval["collection403"] = {"runId": "50986642216", "maxAttempts": 1, **evidence}
        raw = json.dumps(approval, ensure_ascii=False, indent=2) + "\n"
        entry["approvalSha256"] = sha256(raw.encode()).hexdigest()
        if status:
            binding["runId"] = str(1000 + self.serial)
            entry.update(status=status, outcome=outcome, runCompleted=True, proofReferenceSha256=None)
            if outcome != "not-accepted":
                entry["permitAttempted"] = True
            if status == "verified":
                entry["verifiedPublicReceipt"] = f"/sensitive-dir/public-{intent}-{'f' * 32}/receipt.json"
        history.append(entry)
        return entry

    def inspect(self, raw=None):
        data = raw if raw is not None else json.dumps(self.state).encode()
        self.path.write_bytes(data)
        return inspect_ledger(self.path, sha256(data).hexdigest())

    def test_complete_and_read_only(self):
        for name in self.release.items:
            self.add(name)
        data = json.dumps(self.state).encode()
        self.path.write_bytes(data)
        with (patch("subprocess.Popen", side_effect=AssertionError),
              patch("socket.socket", side_effect=AssertionError),
              patch("fcntl.flock", side_effect=AssertionError),
              patch.object(hosted, "Ledger", side_effect=AssertionError)):
            result = inspect_ledger(self.path, sha256(data).hexdigest())
        self.assertFalse(result["blocked"])
        self.assertEqual((result["latest"], result["attempts"], result["recorded"]), ({"verified": 52}, 52, 52))
        self.assertEqual(list(result["archives"]), sorted(self.release.items))
        self.assertIn("免重发", result["archives"][MAIN]["next"])
        self.assertNotIn("sensitive", json.dumps(result))
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_final_unresolved_archive_blocks_even_with_old_receipt(self):
        for name in self.release.items:
            self.add(name)
        entry = self.entries[SYMBOL][0]
        for status in ("pending", "conflict", "retryable", "missing"):
            if status == "missing":
                del self.entries[SYMBOL]
            else:
                entry["status"] = status
                if status == "retryable":
                    entry.pop("verifiedPublicReceipt")
                    entry["outcome"] = "not-accepted"
            result = self.inspect()
            self.assertTrue(result["blocked"])
            self.assertEqual(result["latest"], {"verified": 51, status: 1})

    def test_workflow_advance_needs_its_own_login(self):
        self.add()
        self.add(SYMBOL, commit="4" * 40)
        with self.assertRaisesRegex(ValueError, "仅登录"):
            self.inspect()
        self.entries.pop(SYMBOL)
        self.add(SYMBOL, commit="4" * 40, login="999")
        self.assertEqual(self.inspect()["latest"]["verified"], 2)

    def test_partial_and_interrupted(self):
        self.add()
        item = self.add(SYMBOL, status=None)
        for change in ("intent", "bound", "permit"):
            if change == "bound":
                item["binding"]["runId"] = "3000"
            if change == "permit":
                item["permitAttempted"] = True
            result = self.inspect()
            self.assertTrue(result["blocked"])
            self.assertEqual(result["latest"], {"verified": 1, "intent": 1, "missing": 50})
            self.assertIn("原意向", result["archives"][SYMBOL]["next"])
            attempt = result["archives"][SYMBOL]["history"][0]
            self.assertEqual(attempt["hasRun"], change != "intent")
            self.assertEqual(attempt["permitAttempted"], change == "permit")
        item.update(runCompleted=True, status="pending", outcome="uncertain", proofReferenceSha256=None)
        self.assertEqual(self.inspect()["archives"][SYMBOL]["latest"], "pending")
        item["outcome"] = "accepted"
        self.assertIn("只续验", self.inspect()["archives"][SYMBOL]["next"])
        item["status"] = "conflict"
        self.assertIn("冲突", self.inspect()["archives"][SYMBOL]["next"])

    def test_dispatch_rejection_and_retry(self):
        entry = self.add(status=None)
        entry["dispatchRejection"] = {"method": "POST", "endpoint": hosted.DISPATCH_PATH, "httpStatus": 403, "at": STAMP}
        self.assertEqual(self.inspect()["latest"]["dispatch-rejected"], 1)
        entry.update(runCompleted=False, status="retryable", outcome="not-accepted", proofReferenceSha256=None)
        self.assertIn("另行审批", self.inspect()["archives"][MAIN]["next"])
        retry = self.add()
        result = self.inspect()
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["latest"], {"verified": 1, "missing": 51})
        self.assertEqual(result["archives"][MAIN]["history"][1]["retryOf"], 1)
        retry["retryOf"] = None
        with self.assertRaisesRegex(ValueError, "断链"):
            self.inspect()

    def test_historical_exception_is_single_use(self):
        original = self.add(COLLECTION, status="pending", outcome="uncertain", intent=hosted.COLLECTION_INTENT)
        original["binding"]["runId"] = "50986642216"
        retry = self.add(COLLECTION, special=True)
        with patch.object(hosted, "COLLECTION_APPROVAL", original["approvalSha256"]):
            self.assertTrue(self.inspect()["archives"][COLLECTION]["history"][1]["collection403"])
            with patch.dict(retry["collection403"], receiptSha256="0" * 64):
                with self.assertRaisesRegex(ValueError, "集合主包"):
                    self.inspect()
            retry.pop("verifiedPublicReceipt")
            retry.update(status="retryable", outcome="not-accepted")
            self.assertIn("已用", self.inspect()["archives"][COLLECTION]["next"])
            self.add(COLLECTION)
            with self.assertRaisesRegex(ValueError, "已耗尽"):
                self.inspect()

    def test_unconfirmed_or_verified_cannot_be_retried(self):
        entry = self.add()
        second = self.add()
        with self.assertRaisesRegex(ValueError, "不允许"):
            self.inspect()
        entry.pop("verifiedPublicReceipt")
        entry.update(status="pending", outcome="uncertain")
        with self.assertRaisesRegex(ValueError, "不允许"):
            self.inspect()
        second["collection403"] = {}
        with self.assertRaisesRegex(ValueError, "不允许"):
            self.inspect()

    def test_invalid_or_sensitive_input(self):
        with self.assertRaisesRegex(ValueError, "无法读取"):
            inspect_ledger(self.path, "0" * 64)
        self.path.write_bytes(b"not json")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            inspect_ledger(self.path, "0" * 64)
        for raw in (b'{"a":{"k":1,"k":2}}', b'{"sensitive":', b'["sensitive"]', b'{}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError) as caught:
                self.inspect(raw)
            self.assertNotIn("sensitive", str(caught.exception))

    def test_invalid_identities_and_states(self):
        entry = self.add()
        other = self.add(SYMBOL)
        first, second = entry["binding"], other["binding"]
        for record, fields in (
            (self.state, {"schemaVersion": True}), (self.state, {"version": "old"}),
            (self.entries, {"sensitive": []}), (self.entries, {MAIN: []}),
            (self.draft["assetIds"], {MAIN: self.draft["assetIds"][SYMBOL]}),
            (first, {"runAttempt": True}), (first, {"bytes": float(first["bytes"])}),
            (first, {"assetId": "9000"}), (first, {"uploadSha256": "f" * 64}), (first, {"packageVersion": "old"}),
            (first, {"productionCommit": "4" * 40}), (first, {"workflowCommit": "5" * 40}),
            (entry, {"approvalSha256": "a" * 64}), (entry, {"receipt": "sensitive"}),
            (entry, {"permitAttempted": 1}), (entry, {"dispatchRejection": {}}), (entry, {"runCompleted": 1}),
            (entry, {"status": "failed"}), (entry, {"outcome": "uncertain"}), (entry, {"status": "retryable"}),
            (entry, {"verifiedPublicReceipt": other["verifiedPublicReceipt"]}),
            (second, {"runId": first["runId"]}), (second, {"runId": first["loginRun"]}),
        ):
            with self.subTest(fields=fields), patch.dict(record, fields), self.assertRaises(ValueError) as caught:
                self.inspect()
            self.assertNotIn("sensitive", str(caught.exception))
        for field in ("runCompleted", "receipt", "verifiedPublicReceipt", "proofReferenceSha256"):
            with self.subTest(field=field), patch.dict(entry), self.assertRaises(ValueError):
                del entry[field]
                self.inspect()

    def test_duplicate_intent_and_proof(self):
        entry = self.add()
        other = self.add(SYMBOL, intent=entry["binding"]["intent"])
        with self.assertRaisesRegex(ValueError, "重复意向"):
            self.inspect()
        self.entries.pop(SYMBOL)
        other = self.add(SYMBOL)
        entry["proofReferenceSha256"] = other["proofReferenceSha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "凭证重复"):
            self.inspect()
