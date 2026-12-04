import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class TenantAuditReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.clone = Path(temp.name)
        self.script = self.clone / "eng/replay_r5_tenant_audit.py"
        self.script.parent.mkdir()
        shutil.copyfile(ROOT / "eng" / self.script.name, self.script)
        archive = Path("docs/validation/tenant-audit")
        self.receipts = self.clone / archive / "receipts"
        shutil.copytree(ROOT / archive / "receipts", self.receipts)
        shutil.copyfile(ROOT / archive / "sql.json", self.receipts.parent / "sql.json")

    def replay(self):
        return subprocess.run([sys.executable, "-B", str(self.script)], cwd=self.clone, text=True, capture_output=True)

    def test_wrong_samples_head_is_rejected_before_business_replay(self):
        def git(repo, *args):
            return subprocess.check_output(["git", "-C", str(repo), "-c", "user.name=Test",
                                            "-c", "user.email=test@example.invalid", *args], text=True).strip()

        sample = self.clone / "aspnetboilerplate-samples"
        sample.mkdir()
        git(sample, "init", "-q")
        git(sample, "commit", "-q", "--allow-empty", "-m", "基线")
        expected = git(sample, "rev-parse", "HEAD")
        git(self.clone, "init", "-q")
        git(self.clone, "update-index", "--add", "--cacheinfo", f"160000,{expected},{sample.name}")
        git(self.clone, "commit", "-q", "-m", "固定样例")
        git(sample, "commit", "-q", "--allow-empty", "-m", "错版本")
        actual = git(sample, "rev-parse", "HEAD")
        result = self.replay()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"期望 {expected}，实际 {actual}", result.stdout)
        self.assertIn("正常重放 未执行", result.stdout)
        self.assertIn("错归属重放 未执行", result.stdout)
        self.assertNotIn("核验 exit=", result.stdout)

    def test_changed_byte_is_rejected_before_business_replay(self):
        target = self.receipts / "tenant-audit-probe-a-commit.log"
        with target.open("r+b") as stream:
            stream.write(b"[")
        result = self.replay()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"原件校验 result=FAIL {target.name} 摘要不符", result.stdout)
        self.assertIn("正常重放 未执行", result.stdout)
        self.assertIn("错归属重放 未执行", result.stdout)
        self.assertNotIn("核验 exit=", result.stdout)


if __name__ == "__main__":
    unittest.main()
