#!/usr/bin/env python3
from collections import Counter
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
import sys
import traceback
import unittest
from unittest.loader import _FailedTest

from run_verify_r5_anonymous_tests import GroupResult


TESTS = Path(__file__).resolve().parent
CONF_MODULE = "test_r5_angular_anonymous_user_configuration"
FIELDS = ("discovered", "executed", "failures", "errors", "skipped", "load_errors")


class MaintenanceLoader(unittest.TestLoader):
    def __init__(self):
        super().__init__()
        self.load_placeholders = {}

    def suiteClass(self, tests):
        suite = super().suiteClass(tests)
        # Python 3.12 的加载器用自己的 suiteClass 包装合成用例。
        self.load_placeholders.update((id(test), test) for test in suite if isinstance(test, _FailedTest))
        return suite


def count_load_placeholders(suite):
    return sum(count_load_placeholders(test) if isinstance(test, unittest.BaseTestSuite)
               else isinstance(test, _FailedTest) for test in suite)


def run_suite(suite, loader):
    suite_size = suite.countTestCases()
    load_errors = len(loader.errors)
    counts = Counter(discovered=suite_size - count_load_placeholders(suite), errors=load_errors,
                     load_errors=load_errors)
    for error in loader.errors:
        print(error, file=sys.stderr)
    if not suite_size:
        return counts, "加载失败" if load_errors else "未发现用例"

    try:
        result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2, resultclass=GroupResult).run(suite)
    except (Exception, SystemExit):
        traceback.print_exc()
        counts["errors"] += 1
        return counts, "执行异常"

    placeholder_errors = [test for test, _ in result.errors if isinstance(test, _FailedTest)]
    # 已登记的加载错误只计一次，即使占位用例也进入运行结果。
    registered_errors = sum(id(test) in loader.load_placeholders for test in placeholder_errors)
    counts.update(
        executed=result.executed - len(placeholder_errors),
        failures=len(result.failures) + len(result.unexpectedSuccesses),
        errors=len(result.errors) - registered_errors,
        skipped=len(result.skipped),
        load_errors=len(placeholder_errors) - registered_errors,
    )
    if counts["errors"] or not result.wasSuccessful():
        return counts, "执行失败"
    if not counts["executed"]:
        return counts, "全部跳过" if counts["skipped"] else "没有实际执行有效用例"
    return counts, "通过"


def run_conf():
    expected = TESTS / f"{CONF_MODULE}.py"
    if not expected.is_file():
        return Counter(), "模块缺失"

    loader = MaintenanceLoader()
    try:
        spec = find_spec(CONF_MODULE)
        if spec is None or spec.origin is None or Path(spec.origin).resolve() != expected:
            raise ImportError(f"测试模块未解析到预期路径 {expected}")
        suite = loader.loadTestsFromModule(import_module(CONF_MODULE))
    except unittest.SkipTest as exc:
        print(f"跳过 CONF-01（{exc}）", flush=True)
        return Counter(skipped=1), "全部跳过"
    except (Exception, SystemExit):
        traceback.print_exc()
        return Counter(errors=1, load_errors=1), "加载失败"
    return run_suite(suite, loader)


def run_full_suite():
    loader = MaintenanceLoader()
    try:
        suite = loader.discover(str(TESTS), pattern="test_*.py")
    except (Exception, SystemExit):
        traceback.print_exc()
        return Counter(errors=1, load_errors=1), "加载失败"
    return run_suite(suite, loader)


def print_summary(scope, counts, status):
    details = " ".join(f"{field}={counts[field]}" for field in FIELDS)
    exit_status = int(status != "通过")
    print(f"Maintenance Python {scope} {details} status={status} exit_status={exit_status}", flush=True)
    return exit_status


def main():
    print(f"运行 CONF-01（{CONF_MODULE}.py）", flush=True)
    conf_status = print_summary("CONF-01", *run_conf())
    print("运行主仓 Python 全套（eng/tests/test_*.py）", flush=True)
    full_status = print_summary("FULL", *run_full_suite())
    exit_status = conf_status or full_status
    print(f"Maintenance Python TOTAL exit_status={exit_status}", flush=True)
    return exit_status


if __name__ == "__main__":
    raise SystemExit(main())
