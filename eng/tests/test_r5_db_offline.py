import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


RUNNER = Path(__file__).resolve().parents[1] / "r5_db_offline.py"
DB05_TARGET = "test_duplicate_course_rollback_observation_is_rejected"
SUITES = {
    "DB-05": ("test_db05_verifier.py", (
        "test_valid_receipt_returns_four_commit_and_rollback_scenarios",
        "test_missing_course_rollback_observation_is_rejected",
        DB05_TARGET,
        "test_course_rollback_observation_in_wrong_database_is_rejected",
    )),
    "DB-07": ("test_db07_verifier.py", (
        "test_complete_receipt_preserves_role_isolation_results",
        "test_missing_tenant_b_list_is_rejected",
        "test_missing_tenant_b_role_in_final_sql_is_rejected",
    )),
    "AUDIT-PARAMETERS": ("test_audit_parameters.py", (
        "test_complete_receipt", "test_missing_sql_row", "test_wrong_truncation_with_same_length",
        "test_wrong_user_with_correct_parameters",
        "test_chinese_sql_receipt",
        "test_chinese_wrong_prefix_same_length",
    )),
    "AUDIT-ROLLBACK": ("test_audit_rollback.py", (
        "test_commit_read_after_return", "test_rollback_read_after_exception",
        "test_complete_receipt", "test_missing_failure_audit", "test_commit_with_exception", "test_rollback_with_return",
    )),
}


def write_suite(path, methods):
    lines = ["import unittest", "", "class VerifierTests(unittest.TestCase):"]
    for name, body in methods.items():
        lines.extend([f"    def {name}(self):", f"        {body}"])
    lines.extend(["", "unittest.main()", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


class DbOfflineFailureTests(unittest.TestCase):
    def check_failure(self, group, target, body, child_exit, observed_results):
        with tempfile.TemporaryDirectory() as work:
            validation = Path(work) / "aspnet-core" / "validation"
            validation.mkdir(parents=True)
            for label, (script, cases) in SUITES.items():
                methods = dict.fromkeys(cases, "pass")
                if label == group:
                    if body is None:
                        del methods[target]
                    else:
                        methods[target] = body
                write_suite(validation / script, methods)
            result = subprocess.run(
                [sys.executable, "-B", str(RUNNER)], cwd=work, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(f"{group} {target} 期望一次 ok，实际 {observed_results}", result.stdout)
        for label, (_, cases) in SUITES.items():
            expected_status = f"exit={child_exit} result=FAIL" if label == group else "exit=0 result=PASS"
            self.assertIn(f"{label} {expected_status}", result.stdout)
            output = result.stdout.split(f"{label} $ ", 1)[1].split(f"{label} exit=", 1)[0]
            passed = re.findall(r"^(test_\w+) \([^)]+\) \.\.\. ok$", output, re.MULTILINE)
            self.assertCountEqual(passed, [case for case in cases if label != group or case != target])

    def test_db05_assertion_failure_still_runs_db07(self):
        self.check_failure("DB-05", DB05_TARGET, 'self.fail("断言反例")', 1, ["FAIL"])

    def test_db05_skip_with_zero_child_exit_still_runs_db07(self):
        self.check_failure("DB-05", DB05_TARGET, 'self.skipTest("跳过反例")', 0, ["skipped '跳过反例'"])

    def test_db05_missing_with_zero_child_exit_still_runs_db07(self):
        self.check_failure("DB-05", DB05_TARGET, None, 0, [])

    def test_audit_parameters_failure_still_runs_other_groups(self):
        self.check_failure("AUDIT-PARAMETERS", "test_complete_receipt", 'self.fail("断言反例")', 1, ["FAIL"])

    def test_audit_rollback_skip_still_runs_other_groups(self):
        self.check_failure("AUDIT-ROLLBACK", "test_commit_with_exception", 'self.skipTest("跳过反例")', 0,
                           ["skipped '跳过反例'"])

    def test_audit_rollback_missing_still_runs_other_groups(self):
        self.check_failure("AUDIT-ROLLBACK", "test_complete_receipt", None, 0, [])


if __name__ == "__main__":
    unittest.main()
