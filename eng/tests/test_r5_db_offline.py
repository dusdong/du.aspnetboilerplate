import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


RUNNER = Path(__file__).resolve().parents[1] / "r5_db_offline.py"
TARGET = "test_duplicate_course_rollback_observation_is_rejected"
DB05_OTHER_CASES = (
    "test_valid_receipt_returns_four_commit_and_rollback_scenarios",
    "test_missing_course_rollback_observation_is_rejected",
    "test_course_rollback_observation_in_wrong_database_is_rejected",
)
DB07_CASES = (
    "test_complete_receipt_preserves_role_isolation_results",
    "test_missing_tenant_b_list_is_rejected",
    "test_missing_tenant_b_role_in_final_sql_is_rejected",
)


def write_suite(path, methods):
    lines = ["import unittest", "", "class VerifierTests(unittest.TestCase):"]
    for name, body in methods:
        lines.extend([f"    def {name}(self):", f"        {body}"])
    lines.extend(["", "unittest.main()", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


class DbOfflineFailureTests(unittest.TestCase):
    def check_failure(self, name, body, child_exit, observed_results):
        with tempfile.TemporaryDirectory() as work:
            validation = Path(work) / "aspnet-core" / "validation"
            validation.mkdir(parents=True)
            methods = [(case, "pass") for case in DB05_OTHER_CASES]
            write_suite(validation / "test_db05_verifier.py", [*methods, (name, body)])
            write_suite(validation / "test_db07_verifier.py", [(case, "pass") for case in DB07_CASES])
            result = subprocess.run(
                [sys.executable, "-B", str(RUNNER)], cwd=work, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f"DB-05 {TARGET} 期望一次 ok，实际 {observed_results}", result.stdout)
        self.assertIn(f"DB-05 exit={child_exit} result=FAIL", result.stdout)
        self.assertIn("DB-07 exit=0 result=PASS", result.stdout)
        db07_output = result.stdout.split("DB-07 $ ", 1)[1]
        passed = re.findall(r"^(test_\w+) \([^)]+\) \.\.\. ok$", db07_output, re.MULTILINE)
        self.assertCountEqual(passed, DB07_CASES)

    def test_db05_assertion_failure_still_runs_db07(self):
        self.check_failure(TARGET, 'self.fail("断言反例")', 1, ["FAIL"])

    def test_db05_skip_with_zero_child_exit_still_runs_db07(self):
        self.check_failure(TARGET, 'self.skipTest("跳过反例")', 0, ["skipped '跳过反例'"])

    def test_db05_missing_with_zero_child_exit_still_runs_db07(self):
        self.check_failure("omitted_" + TARGET, "pass", 0, [])


if __name__ == "__main__":
    unittest.main()
