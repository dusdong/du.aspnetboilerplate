"""归档的公开映射仍使用原 Samples 拓扑，不能当成本地维护批。"""

import json
from pathlib import Path
import sys
import unittest

from build import (FRAMEWORK_10_6, FRAMEWORK_10_6_ARCHIVE_MAPPING, MAPPING_PATH, MAPPING_SHA256,
                   PRODUCTION_MAPPING_SHA256, ROOT, VERSION, checked_archive_bytes, r5, release_inputs)


class ArchivedInputTests(unittest.TestCase):
    def test_local_helpers_do_not_require_db05(self):
        original = set(sys.path)
        import servicing_replay

        shared = ROOT / "aspnetboilerplate-samples/samples_validation"
        for helper in (servicing_replay.build, servicing_replay.instance):
            module = sys.modules[helper.__module__]
            self.assertEqual(Path(module.__file__).resolve().parent, shared)
        self.assertFalse(any("MultipleDbContextEfCoreDemo" in path for path in set(sys.path) - original))

    def test_public_mapping_and_samples(self):
        topology = json.loads(checked_archive_bytes(MAPPING_PATH, MAPPING_SHA256))
        self.assertEqual(topology["baseSamplesCommit"], r5.INPUT["samplesCommit"])
        self.assertEqual(set(topology["samples"]), {"Migrator", "Web.Host"})
        for role in topology["samples"]:
            self.assertIn("SimpleTaskSystem." + role, topology["samples"][role]["projectPinChanges"])
        production = json.loads(checked_archive_bytes(ROOT / FRAMEWORK_10_6_ARCHIVE_MAPPING, PRODUCTION_MAPPING_SHA256))
        for version, mapping in ((VERSION, topology), (FRAMEWORK_10_6, production)):
            inventory, items, _ = release_inputs(version)
            self.assertEqual(mapping["plannedVersion"], version)
            self.assertEqual(len(items), 22)
            self.assertEqual(inventory["version"], version)
            self.assertEqual(set(mapping["candidatePackages"]), {name for name, _ in items})
