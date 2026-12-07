import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


MAINTENANCE = Path(__file__).resolve().parents[2] / "docs/maintenance"
EVIDENCE = "r5-site-runtime-evidence"
SIGNED = Path("r5-webhook-public-evidence/verified-downloads.json")
PROVIDER = "Microsoft.EntityFrameworkCore.SqlServer/10.0.15"
SEMANTIC_REPLAY = """
from pathlib import Path
import runpy
import sys

verify = runpy.run_path(sys.argv[1])
receipt = verify["read"](Path("receipt-variant.json"))
try:
    verify["verify_receipt"](receipt, verify["read"](verify["SUPPLEMENT"]))
except ValueError as error:
    raise SystemExit(str(error))
"""


class R5SiteRuntimeReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.checkout = Path(temporary.name)
        self.evidence = self.checkout / EVIDENCE
        shutil.copytree(MAINTENANCE / EVIDENCE, self.evidence)
        (self.checkout / SIGNED.parent).mkdir()
        shutil.copyfile(MAINTENANCE / SIGNED, self.checkout / SIGNED)
        self.receipt = json.loads((self.evidence / "receipt.json").read_text())

    def run_python(self, *args):
        return subprocess.run(
            [sys.executable, "-E", "-S", "-B", *args], cwd=self.checkout, text=True, capture_output=True,
        )

    def replay_semantics(self):
        # 语义入口直接核对独立副本中的变更。
        (self.checkout / "receipt-variant.json").write_text(json.dumps(self.receipt, ensure_ascii=False))
        return self.run_python("-c", SEMANTIC_REPLAY, str(self.evidence / "verify.py"))

    def assert_semantic_rejection(self, diagnostic):
        result = self.replay_semantics()
        self.assertEqual(result.returncode, 1, (result.stdout, result.stderr))
        self.assertEqual(result.stderr.strip(), diagnostic)

    def test_original_receipt_passes_offline_verifier(self):
        result = self.run_python(str(self.evidence / "verify.py"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("六进程各三项实载、29 条历史、两代 HTTP/SQL 和恢复写入已对账", result.stdout)

    def test_target_host_rejects_missing_provider_object(self):
        del self.receipt["processes"]["target-host"]["provider"]
        self.assert_semantic_rejection("processes.target-host.provider 缺失或不是实载对象")

    def test_target_host_rejects_missing_sql_server_provider(self):
        del self.receipt["processes"]["target-host"]["provider"][PROVIDER]
        self.assert_semantic_rejection(f"processes.target-host.provider 缺少实载 {PROVIDER}")

    def test_target_migrator_rejects_guid_from_post_restore_database(self):
        sql = self.receipt["sql"]
        sql["targetMigrator"]["identity"]["databaseGuid"] = sql["retained"]["postRestore"]["identity"]["databaseGuid"]
        self.assert_semantic_rejection("target-migrator sql.targetMigrator.identity.databaseGuid 与已对账身份不符")

    def test_unix_sqlclient_accepts_same_bytes_in_generic_asset(self):
        package = "Microsoft.Data.SqlClient/6.1.7"
        selected = self.receipt["builds"]["net10.0-Web.Host"]["selected"][package]
        unix_digest = self.receipt["processes"]["target-host"]["provider"][package]["sha256"]
        selected["runtime"]["lib/net9.0/Microsoft.Data.SqlClient.dll"] = unix_digest
        result = self.replay_semantics()
        self.assertEqual(result.returncode, 0, result.stderr)
