"""旧读者回归只用原有隔离场景。联合核验的实物与模拟下载明确分开。"""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import test_existing_106 as fixture
    import release_history as history
    from release_contract import Blocked, InvalidInput
    from release_mapping import digest
finally:
    sys.path.pop(0)


class History(unittest.TestCase):
    setUp = fixture.ExistingTests.setUp
    ledger = fixture.ExistingTests.ledger
    seed = fixture.ExistingTests.seed
    prefix = fixture.ExistingTests.prefix

    def view(self, *, revision=True, wrong=False):
        raw = {"legacyLedger": self.path.read_bytes()}
        path = history.existing.revision_root(self.work) / "ledger.json"
        if revision and path.exists():
            raw["revisionLedger"] = path.read_bytes()
        pins = {k: digest(v) for k, v in raw.items()}
        if wrong:
            pins["legacyLedger"] = "0" * 64
        with (patch.object(history, "_payload"), patch("os.open", side_effect=AssertionError),
              patch.object(history.existing, "locked", side_effect=AssertionError),
              patch.object(history.stable.Ledger, "save", side_effect=AssertionError),
              patch.object(history.stable.Ledger, "reconcile", side_effect=AssertionError)):
            result = history.status(raw, pins, roots={"ledger": self.work})
        self.assertIsNone(result["verifiedPrefix"])
        self.assertFalse(result["actionsAllowed"] or result["writeOperations"])
        return result

    def test_no_missing_row_inference(self):
        self.prefix(2)
        report = self.view()
        self.assertEqual(report["simulatedPrefix"], 2)
        self.assertEqual(report["firstBlock"]["reason"], "EXISTING_EVIDENCE_REQUIRED")
        self.assertEqual(report["firstBlock"]["sequence"], 3)
        with self.assertRaises(Blocked):
            self.view(wrong=True)
        with self.assertRaises(InvalidInput):
            history.status({"ledger": b"{}"}, {}, roots={"ledger": self.work})
        row = self.ledger().records[-1]
        (self.work / row["receipt"] / row["observation"] / "result.json").write_bytes(b"{}")
        with self.assertRaises(Blocked):
            self.view()

    def test_pending_accepted_only_verify(self):
        book = self.ledger()
        row = book.records[0]
        folder = self.work / row["receipt"] / row["observation"]
        path = folder / "result.json"
        record = history.stable.load(path)
        record["public"]["status"] = record["status"] = row["status"] = "pending"
        (folder / "receipt.json").write_bytes(history.stable.encoded(record["public"]))
        path.write_bytes(history.stable.encoded(record))
        row["receiptSha256"] = digest(path.read_bytes())
        book.save()
        report = self.view()
        self.assertEqual((report["simulatedPrefix"], report["nextAction"]), (0, "verify"))
        self.assertEqual(report["firstBlock"]["reason"], "PENDING_PUBLIC_INDEX")

    def test_existing_does_not_create_attempt(self):
        self.prefix(2)
        for n in (3, 4):
            fixture.Session(self, n).complete()
        report = self.view()
        self.assertEqual(report["simulatedPrefix"], 4)
        self.assertEqual(len(report["attempts"]), 2)
        self.assertEqual(report["firstBlock"]["sequence"], 5)
        last = report["records"][-1]
        self.assertEqual(last["recordType"], "existingEvidence")
        self.assertNotIn("accepted", last)
        (self.work.parent / last["evidenceRef"] / "input/before-official").write_bytes(b"drift")
        with self.assertRaises(Blocked):
            self.view()

    def test_seal_and_interrupted_link(self):
        self.prefix(12)
        fixture.Session(self, 13, "seal").complete()
        with self.assertRaises(Blocked):
            self.view(revision=False)
        initial = self.view()
        self.assertEqual(initial["firstBlock"]["reason"], "SEALED_NOT_LINKED")
        self.assertIsNone(initial["revisions"][0]["linkIndexSha256"])
        session = fixture.Session(self, 13, "link")
        self.assertEqual(session.prepare(), 0)
        with patch.object(history.stable.Ledger, "save", side_effect=OSError), redirect_stderr(StringIO()):
            self.assertEqual(session.record(), 1)
        orphan = self.view()
        self.assertEqual(orphan["simulatedPrefix"], 12)
        self.assertFalse(orphan["revisions"][0]["linked"])
        previous = orphan["revisions"][0]["linkIndexSha256"]
        self.assertIsNotNone(previous)
        fixture.Session(self, 13, "link").complete()
        fixture.Session(self, 14, "seal").complete()
        fixture.Session(self, 14, "link").complete()
        report = self.view()
        self.assertEqual(report["simulatedPrefix"], 14)
        self.assertEqual(report["firstBlock"]["sequence"], 15)
        self.assertNotEqual(previous, report["revisions"][0]["linkIndexSha256"])
        for n in (13, 14):
            ref = report["revisions"][n-13]["reference"]
            self.assertEqual(ref, self.ledger().records[n-1])
            item = report["records"][n-1]
            self.assertEqual(item["sha256"], history.existing.REVISION[n][1])
            self.assertNotEqual(item["sha256"], item["originalSha256"])
        path = history.existing.link_path(self.work, report["revisions"][0]["reference"])
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(Blocked):
            self.view()

    def test_original_observation_cannot_replace_revision(self):
        self.prefix(14)
        report = self.view()
        self.assertEqual(report["simulatedPrefix"], 12)
        self.assertEqual(report["firstBlock"]["reason"], "ORIGINAL_REVISION_FORBIDDEN")
