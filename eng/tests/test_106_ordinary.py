"""恢复后从普通入口逐件登记。每次落盘由新进程读同一账，旧决定和前缀均保持原样。"""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import ordinary_106_fixture as flow
    from test_106_successor import snapshot
finally:
    del sys.path[0]


class OrdinaryTests(unittest.TestCase):
    def restart(self, root, trust, pin, *, reject=False):
        before = snapshot(root)
        result = subprocess.run([sys.executable, "-ESB", flow.__file__, root, trust, pin], capture_output=True)
        self.assertEqual(snapshot(root), before)
        self.assertEqual(result.returncode, int(reject), result.stderr.decode())
        if reject:
            self.assertFalse(result.stdout)
            self.assertIn("普通复核停止", result.stderr.decode())
        else:
            return json.loads(result.stdout)

    def test_ordinary_pair(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        stages = []
        previous = {}
        for label, pin, trust in flow.stages(root):
            stages.append(label)
            n, phase = int(label[-2:]), label[:-2]
            with self.subTest(label=label):
                view = self.restart(root, trust, pin)
                self.assertFalse(view["actionsAllowed"] or view["externalReads"] or view["externalWrites"])
                self.assertIsNone(view["reviewCandidate"])
                self.assertEqual(view["exception"]["status"], "closed-by-exception")
                self.assertEqual(view["items"]["9"]["credentials"]["login"]["disposition"], "missing")
                prefix = n if phase in ("verified", "closed") else n - 1
                self.assertEqual((view["verifiedPrefix"], view["firstBlock"]), (prefix, prefix + 1))
                row = view["items"][str(n)]
                self.assertEqual(row["stage"], "unknown" if phase in ("dispatched", "permit") else phase)
                ledger = flow.stable.load(root / "ledger/ledger.json", view["ledgerSha256"])
                self.assertEqual(len(ledger["records"]), n)
                self.assertEqual(ledger["records"][9]["recovery"]["prior"],
                                 flow.stable.load(root / "failure.json")["records"][9])
                if previous:
                    self.assertEqual(ledger["records"][:n - 1], previous["records"][:n - 1])
                previous = ledger
                if phase == "closed":
                    self.assertIsNone(view["firstUnclosed"])
                    self.assertEqual(row["historicalClose"], "verified")
                    self.assertEqual(row["close"]["status"], "unchecked")
                    self.assertTrue(view["complete"])
                    if n > 10:
                        self.assertEqual(flow.stable.load(root / ("actions-" + str(n) + ".json")),
                            dict(exchange=2, POST=1, PATCH=1, cli=1, PUT=1, register=1))
                else:
                    self.assertEqual(view["firstUnclosed"]["sequence"], n)
                    self.assertIs(row["accepted"], True if phase in ("accepted", "verified") else None)
                if phase in ("intent", "dispatched", "permit"):
                    record = ledger["records"][-1]
                    self.assertEqual(record["permitAttempted"], phase == "permit")
                    self.assertEqual("runId" in record["binding"], phase != "intent")
                    self.assertEqual(record["acceptance"]["acceptanceSha256"],
                                     flow.sha256(root / ("closed" + str(n - 1) + ".json")))
                    self.restart(root, trust, record["acceptance"]["acceptanceSha256"], reject=True)
                if label == "closed12":
                    self.assertEqual(row["reusedConsumption"], view["items"]["11"]["consumption"]["receiptSha256"])
                    for seq in (13, 14):
                        with self.assertRaises(flow.VerificationError):
                            flow.stable.Release().permit_new(seq)
                    self.reject_changes(root, pin, trust)
        self.assertEqual(stages, ["closed10"] + [phase + n for n in ("11", "12")
            for phase in ("intent", "dispatched", "permit", "accepted", "verified", "closed")])
        parts = flow.stable.load(root / "cost.json")
        for n in ("11", "12"):
            period = [p for p in parts if p["phase"] in ("dispatch" + n, "after-dispatched" + n, "after-permit" + n)]
            checks = [c for p in period for c in p["checks"]]
            self.assertEqual(len({c["line"] for c in checks}), 4)
            self.assertEqual(len({c["pin"] for c in checks}), 1)
            self.assertTrue(all(c["reads"] > 0 and c["counts"]["logs"] >= 2 for c in checks))

    def reject_changes(self, root, pin, trust):
        for name in ("failure.json", "10/issuer.json", "11/approval.json", "retry-11/receipt.json",
                     "12/sources/document-00.cs", "check-11.json", "release-pair/ledger.json"):
            path = root / name
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.restart(root, trust, pin, reject=True)
            path.write_bytes(original)
        for name in ("revoked", "diagnosis/stop", "11/conflict", "ledger/unknown"):
            marker = root / name
            marker.touch()
            self.restart(root, trust, pin, reject=True)
            marker.unlink()
        path = root / "ordinary.json"
        index = flow.stable.load(path, pin)
        for change in (dict(schemaVersion=3), dict(readerSha256="0" * 64), dict(closures={}),
                       dict(items=index["items"] | {"12": index["items"]["10"]})):
            changed = flow.put(path, index | change)
            self.restart(root, trust, changed, reject=True)
        self.assertEqual(flow.put(path, index), pin)
