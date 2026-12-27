"""脱敏的格式样本。只验跨模块交接，不作制备、核准或正式接续凭据。"""

from hashlib import sha256
from pathlib import Path
import sys
from types import ModuleType
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_contract as contract
finally:
    sys.path.pop(0)


REQUEST = b"""{
  "baselineId": "stable",
  "product": "Du.Abp",
  "releaseLine": "1.2",
  "scenarios": [
    "log"
  ],
  "schemaVersion": 1,
  "target": "isolated",
  "versions": {
    "Du.Sample.Leaf": "1.2.1"
  }
}
"""
POLICY = b"""{
  "policyId": "isolated",
  "requiredScenarios": [
    "log"
  ],
  "schemaVersion": 1,
  "symbols": "independent"
}
"""
INPUTS = {"request": REQUEST, "policy": POLICY}
PINS = {
    "request": "b52ab778060b0bea43d43049c3adaa653a842be76b5f9bb66cced190346ac6cf",
    "policy": "cfc1037b0c17cf0a2c55167048792c9dbfd7e345c243ccf68c1e626d2d9e8e2c",
}


class ReleaseContractTests(unittest.TestCase):
    def test_independent_documents_and_encoding(self):
        check = contract.require_entry(contract, "checked_inputs")
        docs = check(INPUTS, PINS, required={"request"}, optional={"policy"})
        self.assertEqual({"Du.Sample.Leaf": "1.2.1"}, docs["request"]["versions"])
        self.assertEqual(["log"], docs["policy"]["requiredScenarios"])
        self.assertEqual(INPUTS, {role: contract.encode(doc) for role, doc in docs.items()})
        self.assertEqual('{\n  "a": "中",\n  "b": 1\n}\n'.encode(), contract.encode({"b": 1, "a": "中"}))

    def test_missing_capability_or_wrong_version(self):
        module = ModuleType("sample")
        module.API_VERSION = 1
        for candidate in (None, module):
            with self.assertRaises(contract.Blocked):
                contract.require_entry(candidate, "publish")
        module.publish = self.fail
        for version in (True, 2, "1"):
            module.API_VERSION = version
            with self.assertRaises(contract.Blocked):
                contract.require_entry(module, "publish")

    def test_missing_proof_wrong_role_and_byte_drift(self):
        for docs, pins in (
            ({"request": REQUEST}, {"request": PINS["request"]}),
            (INPUTS, {"request": PINS["request"]}),
            (INPUTS, PINS | {"policy": PINS["request"]}),
            (INPUTS | {"policy": POLICY.rstrip()}, PINS),
        ):
            with self.assertRaises(contract.Blocked):
                contract.checked_inputs(docs, pins, required={"request", "policy"})

    def test_reject_extra_role_and_malformed_pin_without_echo(self):
        for docs, pins in (
            (INPUTS | {"authorization": REQUEST}, PINS),
            (INPUTS, PINS | {"authorization": "sensitive"}),
            (INPUTS, PINS | {"policy": "sensitive"}),
        ):
            with self.assertRaises(contract.InvalidInput) as caught:
                contract.checked_inputs(docs, pins, required={"request", "policy"})
            self.assertNotIn("sensitive", str(caught.exception))

    def test_reject_invalid_document_even_when_digest_matches(self):
        for raw in (b'[]', b'{"schemaVersion":true}', b'{"schemaVersion":2}',
                    b'{"schemaVersion":1,"versions":{"a":0,"a":1}}',
                    b'{"schemaVersion":1,"n":NaN}', b'{"schemaVersion":1,"n":1e999}',
                    b'{"schemaVersion":1,"n":"\xff"}', b'{"schemaVersion":1,"sensitive":}'):
            with self.subTest(raw=raw), self.assertRaises(contract.InvalidInput) as caught:
                contract.checked_inputs({"request": raw}, {"request": sha256(raw).hexdigest()},
                                        required={"request"})
            self.assertNotIn("sensitive", str(caught.exception))

    def test_manifest_version_is_separate(self):
        for version in (1, 2):
            raw = contract.encode({"schemaVersion": version})
            docs, pins = {"manifest": raw}, {"manifest": sha256(raw).hexdigest()}
            if version == 1:
                with self.assertRaises(contract.InvalidInput):
                    contract.checked_inputs(docs, pins, required={"manifest"})
            else:
                parsed = contract.checked_inputs(docs, pins, required={"manifest"})
                self.assertEqual(2, parsed["manifest"]["schemaVersion"])

    def test_wait_is_an_independent_capability(self):
        module = ModuleType("sample")
        module.API_VERSION = contract.API_VERSION
        module.verify = module.publish = self.fail
        with self.assertRaises(contract.Blocked):
            contract.require_entry(module, "wait_for_index")
        module.wait_for_index = self.fail
        self.assertIs(contract.require_entry(module, "wait_for_index"), module.wait_for_index)
        module.API_VERSION = True
        with self.assertRaises(contract.Blocked):
            contract.require_entry(module, "wait_for_index")
