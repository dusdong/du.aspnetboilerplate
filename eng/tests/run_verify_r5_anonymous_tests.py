#!/usr/bin/env python3
from collections import Counter
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
import sys
import traceback
import unittest


TESTS = Path(__file__).resolve().parent
GROUPS = (
    ("BOOT-01", "test_r5_angular_anonymous_bootstrap"),
    ("TENANT-01", "test_r5_angular_anonymous_tenant_switch"),
    ("LANG-01", "test_r5_angular_anonymous_language_switch"),
)
FIELDS = (
    "discovered", "executed", "failures", "errors", "skipped",
    "load_errors", "fixture_errors", "fixture_skips",
)


class GroupResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.executed = 0

    def startTest(self, test):
        super().startTest(test)
        self.case_has_outcome = False
        self.recorded_outcomes_before = self._recorded_non_skip_count()

    def stopTest(self, test):
        # 同一用例可能报告多次跳过或多个子测试结果，只在有非跳过结果时计一次。
        if self.case_has_outcome or self._recorded_non_skip_count() > self.recorded_outcomes_before:
            self.executed += 1
        super().stopTest(test)

    def addSuccess(self, test):
        self.case_has_outcome = True
        super().addSuccess(test)

    def addSubTest(self, test, subtest, err):
        self.case_has_outcome = True
        super().addSubTest(test, subtest, err)

    def _recorded_non_skip_count(self):
        return sum(map(len, (self.failures, self.errors, self.expectedFailures, self.unexpectedSuccesses)))


def run_group(module_name):
    counts = Counter()
    expected = TESTS / f"{module_name}.py"
    if not expected.is_file():
        return counts, "模块缺失"

    loader = unittest.TestLoader()
    try:
        spec = find_spec(module_name)
        if spec is None or spec.origin is None or Path(spec.origin).resolve() != expected:
            raise ImportError(f"测试模块未解析到预期路径 {expected}")
        suite = loader.loadTestsFromModule(import_module(module_name))
        if loader.errors:
            # unittest 为 load_tests 失败构造的占位对象无需执行。
            for error in loader.errors:
                print(error, file=sys.stderr)
            counts.update(errors=len(loader.errors), load_errors=len(loader.errors))
            return counts, "加载失败"
        counts["discovered"] = suite.countTestCases()
    except (Exception, SystemExit):
        traceback.print_exc()
        counts.update(errors=1, load_errors=1)
        return counts, "加载失败"

    if not counts["discovered"]:
        return counts, "未发现用例"

    try:
        result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, resultclass=GroupResult).run(suite)
    except (Exception, SystemExit):
        traceback.print_exc()
        counts.update(errors=1)
        return counts, "执行异常"

    counts.update(
        executed=result.executed,
        failures=len(result.failures) + len(result.unexpectedSuccesses),
        errors=len(result.errors),
        skipped=len(result.skipped),
        fixture_errors=sum(not isinstance(test, unittest.TestCase) for test, _ in result.errors),
        fixture_skips=sum(not isinstance(test, unittest.TestCase) for test, _ in result.skipped),
    )
    if not result.wasSuccessful():
        return counts, "执行失败"
    if counts["executed"] <= 0:
        return counts, "全部跳过" if counts["skipped"] else "没有实际执行有效用例"
    return counts, "通过"


def print_summary(group, counts, status):
    details = " ".join(f"{field}={counts[field]}" for field in FIELDS)
    print(f"R5 {group} {details} status={status}", flush=True)


def main():
    sys.dont_write_bytecode = True
    totals = Counter()
    passed = True
    for group, module_name in GROUPS:
        print(f"运行 {group}（{module_name}.py）", flush=True)
        counts, status = run_group(module_name)
        print_summary(group, counts, status)
        totals.update(counts)
        passed = passed and status == "通过"
    print_summary("TOTAL", totals, "通过" if passed else "失败")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
