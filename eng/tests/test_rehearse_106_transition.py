"""使用原公开索引和合成修订检查离线接续，绝不打开正式账本。"""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import rehearse_106_transition as transition
    from verify import VerificationError
finally:
    sys.path.pop(0)


class TransitionTests(unittest.TestCase):
    def setUp(self):
        hosted = transition.hosted
        self.old = hosted.load(hosted.INDEX, hosted.INDEX_SHA)
        self.new = deepcopy(self.old)
        self.new["revision"] = {"parentManifestSha256": self.old["manifestSha256"]}
        self.new["manifestSha256"] = transition.BATCHES["revised"]
        for row in self.new["archives"][12:14]:
            row["sha256"] = "a" * 64
        self.prefix = [
            {"binding": {"manifestSha256": self.old["manifestSha256"], "sequence": item["sequence"],
                         "fileName": Path(item["path"]).name, "uploadSha256": item["sha256"]},
             "status": "verified"} for item in self.old["archives"][:13]
        ]

    def test_unresolved_never_advances(self):
        for status in ("pending", "intent", "conflict", "matched"):
            record = self.prefix[0] | {"status": status}
            report = transition.checkpoint(self.old, self.new, [record])
            self.assertIsNone(report["next"])
            self.assertFalse(report["actionsAllowed"])
            self.assertEqual((report["blocked"], report["verified"]), (1, 0))
            with self.assertRaises(VerificationError):
                transition.checkpoint(self.old, self.new, [record, self.prefix[1]])

    def test_only_verified_identical_prefix_is_usable(self):
        for length in (1, 2, 12):
            report = transition.checkpoint(self.old, self.new, self.prefix[:length])
            self.assertEqual(report["next"], self.new["archives"][length])
            self.assertFalse(report["actionsAllowed"])
        for records in ([], self.prefix, self.prefix[1:2], self.prefix[:1] * 2):
            with self.assertRaises(VerificationError):
                transition.checkpoint(self.old, self.new, records)

    def test_mixed_identity_wrong_pair_and_changed_reuse(self):
        for field in ("manifestSha256", "uploadSha256", "fileName"):
            records = deepcopy(self.prefix[:1])
            records[0]["binding"][field] = "bad"
            with self.assertRaises(VerificationError):
                transition.checkpoint(self.old, self.new, records)
        for index, field in ((0, "sha256"), (12, "kind"), (13, "dependencies"), (51, "sequence")):
            new = deepcopy(self.new)
            new["archives"][index][field] = "bad"
            with self.assertRaises(VerificationError):
                transition.checkpoint(self.old, new, self.prefix[:1])
        self.new["packages"]["Du.AutoMapper"]["signedSha256"] = "bad"
        with self.assertRaises(VerificationError):
            transition.checkpoint(self.old, self.new, self.prefix[:1])
