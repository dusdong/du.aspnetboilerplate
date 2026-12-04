"""在固定 Samples 的 MultipleDbContextEfCoreDemo 目录核对四组 unittest 回执。"""

import re
import subprocess


GROUPS = {
    "DB-05": ("test_db05_verifier.py", (
        "test_valid_receipt_returns_four_commit_and_rollback_scenarios",
        "test_missing_course_rollback_observation_is_rejected",
        "test_duplicate_course_rollback_observation_is_rejected",
        "test_course_rollback_observation_in_wrong_database_is_rejected",
    )),
    "DB-07": ("test_db07_verifier.py", (
        "test_complete_receipt_preserves_role_isolation_results",
        "test_missing_tenant_b_list_is_rejected",
        "test_missing_tenant_b_role_in_final_sql_is_rejected",
    )),
    "AUDIT-PARAMETERS": ("test_audit_parameters.py", (
        "test_complete_receipt",
        "test_missing_sql_row",
        "test_wrong_truncation_with_same_length",
        "test_wrong_user_with_correct_parameters",
        "test_chinese_sql_receipt",
        "test_chinese_wrong_prefix_same_length",
    )),
    "AUDIT-ROLLBACK": ("test_audit_rollback.py", (
        "test_complete_receipt",
        "test_missing_failure_audit",
        "test_commit_with_exception",
        "test_rollback_with_return",
        "test_commit_read_after_return",
        "test_rollback_read_after_exception",
    )),
}


def run_group(group, script, expected):
    command = ["python3", "-B", f"aspnet-core/validation/{script}", "-v"]
    print(f"{group} $ {' '.join(command)}")
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(completed.stdout, end="")
    rows = re.findall(r"^(test_\w+) \([^\n]+\) \.\.\. (.+)$", completed.stdout, re.MULTILINE)
    passed = completed.returncode == 0
    for name in expected:
        results = [result for case, result in rows if case == name]
        if results != ["ok"]:
            print(f"{group} {name} 期望一次 ok，实际 {results}")
            passed = False
    unexpected = sorted({name for name, _ in rows} - set(expected))
    if unexpected:
        print(f"{group} 清单外用例 {unexpected}")
        passed = False
    print(f"{group} exit={completed.returncode} result={'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    results = [run_group(group, script, cases) for group, (script, cases) in GROUPS.items()]
    exit_code = 0 if all(results) else 1
    print(f"总入口 exit={exit_code}")
    raise SystemExit(exit_code)
