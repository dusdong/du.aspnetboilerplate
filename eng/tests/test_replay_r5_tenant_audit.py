import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class TenantAuditReplayTests(unittest.TestCase):
    def test_changed_byte_is_rejected_before_business_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            clone = Path(temp)
            script = clone / "eng/replay_r5_tenant_audit.py"
            script.parent.mkdir()
            shutil.copyfile(ROOT / "eng" / script.name, script)
            archive = Path("docs/validation/tenant-audit")
            receipts = clone / archive / "receipts"
            shutil.copytree(ROOT / archive / "receipts", receipts)
            shutil.copyfile(ROOT / archive / "sql.json", receipts.parent / "sql.json")
            target = receipts / "tenant-audit-probe-a-commit.log"
            with target.open("r+b") as stream:
                stream.write(b"[")

            result = subprocess.run([sys.executable, "-B", str(script)], cwd=clone, text=True, capture_output=True)

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"原件校验 result=FAIL {target.name} 摘要不符", result.stdout)
        self.assertIn("正常重放 未执行", result.stdout)
        self.assertIn("错归属重放 未执行", result.stdout)
        self.assertNotIn("核验 exit=", result.stdout)


if __name__ == "__main__":
    unittest.main()
