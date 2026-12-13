"""正式 Samples 交接必须来自唯一成功且可与原件对账的升级。"""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from make_preview_handoff import handoff, production_minimal, production_samples


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return handoff.descriptor(path)["sha256"]


class ProductionSamplesTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = root / "reconciled.json"
        self.stage = stage = root / "upgrade/upgrade-3"
        baseline = stage.parent / "baseline"
        source = {"commit": "a" * 40, "version": handoff.FRAMEWORK_10_6}
        self.production = {"manifestSha256": "b" * 64, "source": source}
        run = {"runId": "r", "database": {"databaseGuid": "g"}}
        save(baseline / "registration.json", run)
        save(stage / "result.json", run | {"candidateCommit": source["commit"]})
        save(stage / "build/production-input.json", self.production)
        save(stage / "build/candidate.json", {"frameworkCommit": source["commit"],
                                              "samplesCommit": handoff.SAMPLES, "version": source["version"]})
        save(stage.parent / "upgrade-1/exit", 1)
        save(stage / "exit", 0)
        save(stage / "cleanup/resources.json", {"removed": True})
        for folder in (baseline, stage.parent / "restored", stage / "rollback"):
            save(folder / "Web.Host/result.json", {})
        roles = {}
        for role in ("Web.Host", "Migrator"):
            roles[f"upgrade-{role}"] = {
                "assetsSha256": save(stage / "build" / role / "project.assets.json", {}),
                "loadedSha256": save(stage / role / "loaded.json", {}),
                "resultSha256": save(stage / role / "result.json", {"pid": 42}), "packages": {},
            }
        save(self.path, {"manifestSha256": self.production["manifestSha256"], "framework": source["commit"],
                         "version": source["version"], "backupSha256": save(baseline / "pre-upgrade.bak", {}),
                         "upgrade": run | {"catalogSha256": {}, "migrations": []}, "roles": roles})

    def test_uses_only_success_after_failure(self):
        self.assertEqual(production_samples(self.path, self.production)["hosts"]["candidate"]["pid"], 42)

    def test_no_success_or_ambiguous_success(self):
        for value in (1, 0):
            save(self.stage / "exit", value)
            save(self.stage.parent / "upgrade-1/exit", value)
            with self.assertRaisesRegex(handoff.HandoffError, "有且仅有"):
                production_samples(self.path, self.production)

    def test_other_batch(self):
        self.production["manifestSha256"] = "c" * 64
        with self.assertRaisesRegex(handoff.HandoffError, "批次"):
            production_samples(self.path, self.production)

    def test_other_run(self):
        save(self.stage.parent / "baseline/registration.json", {"runId": "other"})
        with self.assertRaisesRegex(handoff.HandoffError, "基线"):
            production_samples(self.path, self.production)

    def test_other_loaded_dlls(self):
        save(self.stage / "Migrator/loaded.json", {"pid": 99})
        with self.assertRaisesRegex(handoff.HandoffError, "Migrator 升级原件"):
            production_samples(self.path, self.production)


class ProductionMinimalTests(unittest.TestCase):
    def test_rejects_http_or_sqlite_from_another_run(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        report = root / "report.json"
        http = root / "http.json"
        receipt = root / "reconciled.json"
        save(report, {"exitCode": 0, "targets": {"candidate-net10": {"pid": 42}}})
        save(root / "candidate-consumer-input.json", {})
        save(receipt, {"sqlite": {"sha256": save(root / "candidate-net10/consumer.sqlite", {})}})
        assemblies = [{"fullName": name[3:], "sha256": "a" * 64} for name in handoff.CORE]
        for pid in (41, 42):
            if pid == 42:
                save(root / "candidate-net10/consumer.sqlite", {"changed": True})
            body = {"frameworkAssemblies": assemblies, "runtime": {"pid": pid}}
            save(http, {"get": {"rawBody": json.dumps(body)}})
            with self.assertRaisesRegex(handoff.HandoffError, "HTTP 或 SQLite"):
                production_minimal(report, receipt, http)
