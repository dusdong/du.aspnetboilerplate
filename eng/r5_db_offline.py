"""在固定 Samples 的 MultipleDbContextEfCoreDemo 目录核对两组 unittest 回执。"""

import re
import subprocess


GROUPS = {
    "05": (
        "test_valid_receipt_returns_four_commit_and_rollback_scenarios",
        "test_missing_course_rollback_observation_is_rejected",
        "test_duplicate_course_rollback_observation_is_rejected",
        "test_course_rollback_observation_in_wrong_database_is_rejected",
    ),
    "07": (
        "test_complete_receipt_preserves_role_isolation_results",
        "test_missing_tenant_b_list_is_rejected",
        "test_missing_tenant_b_role_in_final_sql_is_rejected",
    ),
}


def run_group(number, expected):
    command = ["python3", "-B", f"aspnet-core/validation/test_db{number}_verifier.py", "-v"]
    print(f"DB-{number} $ {' '.join(command)}")
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(completed.stdout, end="")
    rows = re.findall(r"^(test_\w+) \([^\n]+\) \.\.\. (.+)$", completed.stdout, re.MULTILINE)
    passed = completed.returncode == 0
    for name in expected:
        results = [result for case, result in rows if case == name]
        if results != ["ok"]:
            print(f"DB-{number} {name} 期望一次 ok，实际 {results}")
            passed = False
    unexpected = sorted({name for name, _ in rows} - set(expected))
    if unexpected:
        print(f"DB-{number} 清单外用例 {unexpected}")
        passed = False
    print(f"DB-{number} exit={completed.returncode} result={'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    results = [run_group(number, expected) for number, expected in GROUPS.items()]
    raise SystemExit(0 if all(results) else 1)
