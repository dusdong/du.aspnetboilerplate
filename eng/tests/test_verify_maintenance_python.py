from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest


CONF = "test_r5_angular_anonymous_user_configuration.py"
OTHER = "test_z_other.py"
ENTRY = "run_verify_maintenance_python_tests.py"
PASSING = """
    import unittest

    class Case(unittest.TestCase):
        def test_passes(self):
            print("fixture case executed")
"""


class MaintenancePythonExecutionTests(unittest.TestCase):
    def run_fixture(self, sources):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            tests = root / "eng/tests"
            tests.mkdir(parents=True)
            for name in (ENTRY, "run_verify_r5_anonymous_tests.py"):
                shutil.copyfile(Path(__file__).with_name(name), tests / name)
            for name, source in sources.items():
                (tests / name).write_text(dedent(source), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-E", "-S", "-B", f"eng/tests/{ENTRY}"], cwd=root,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", check=False,
            )

        summaries = {}
        for line in result.stdout.splitlines():
            if line.startswith("Maintenance Python "):
                _, _, scope, *fields = line.split()
                self.assertNotIn(scope, summaries, result.stdout)
                summaries[scope] = dict(field.split("=", 1) for field in fields)
        self.assertEqual(list(summaries), ["CONF-01", "FULL", "TOTAL"], result.stdout)
        return result, summaries

    def check_summary(self, actual, *, discovered, executed, status="通过", failures=0, errors=0,
                      skipped=0, load_errors=0, exit_status=0):
        expected = dict(discovered=discovered, executed=executed, failures=failures, errors=errors,
                        skipped=skipped, load_errors=load_errors, status=status, exit_status=exit_status)
        self.assertEqual(actual, {key: str(value) for key, value in expected.items()})

    def check_exit(self, result, summaries, expected):
        self.assertEqual(result.returncode, expected, result.stdout)
        self.assertEqual(summaries["TOTAL"], {"exit_status": str(expected)}, result.stdout)

    def test_conf_is_included_and_additional_module_is_discovered(self):
        result, summaries = self.run_fixture({CONF: PASSING, OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=1, executed=1)
        self.check_summary(summaries["FULL"], discovered=2, executed=2)
        self.assertEqual(result.stdout.count("fixture case executed"), 3, result.stdout)
        self.check_exit(result, summaries, 0)

    def test_missing_conf_still_executes_full_suite(self):
        result, summaries = self.run_fixture({OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=0, executed=0, status="模块缺失", exit_status=1)
        self.check_summary(summaries["FULL"], discovered=1, executed=1)
        self.check_exit(result, summaries, 1)

    def test_empty_conf_still_executes_full_suite(self):
        result, summaries = self.run_fixture({CONF: "import unittest\n", OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=0, executed=0, status="未发现用例", exit_status=1)
        self.check_summary(summaries["FULL"], discovered=1, executed=1)
        self.check_exit(result, summaries, 1)

    def test_skipped_conf_is_excluded_from_execution(self):
        skipped = PASSING.replace('print("fixture case executed")', 'self.skipTest("fixture skip")')
        result, summaries = self.run_fixture({CONF: skipped, OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=1, executed=0, skipped=1, status="全部跳过", exit_status=1)
        self.check_summary(summaries["FULL"], discovered=2, executed=1, skipped=1)
        self.check_exit(result, summaries, 1)

    def test_module_level_conf_skip_is_not_a_loading_error(self):
        skipped = 'import unittest\nraise unittest.SkipTest("fixture unavailable")\n'
        result, summaries = self.run_fixture({CONF: skipped, OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=0, executed=0, skipped=1, status="全部跳过", exit_status=1)
        self.check_summary(summaries["FULL"], discovered=2, executed=1, skipped=1)
        self.assertIn("fixture unavailable", result.stdout)
        self.assertEqual(result.stdout.count("fixture case executed"), 1, result.stdout)
        self.check_exit(result, summaries, 1)

    def test_failure_outside_conf_retains_successful_conf_result(self):
        failed = PASSING.replace('print("fixture case executed")', 'self.fail("outside CONF-01")')
        result, summaries = self.run_fixture({CONF: PASSING, OTHER: failed})
        self.check_summary(summaries["CONF-01"], discovered=1, executed=1)
        self.check_summary(summaries["FULL"], discovered=2, executed=2, failures=1, status="执行失败", exit_status=1)
        self.assertIn("AssertionError: outside CONF-01", result.stdout)
        self.check_exit(result, summaries, 1)

    def test_conf_import_error_retains_real_case_and_excludes_placeholder(self):
        broken = 'raise ImportError("broken CONF fixture")\n'
        result, summaries = self.run_fixture({CONF: broken, OTHER: PASSING})
        self.check_summary(summaries["CONF-01"], discovered=0, executed=0, errors=1,
                           load_errors=1, status="加载失败", exit_status=1)
        self.check_summary(summaries["FULL"], discovered=1, executed=1, errors=1,
                           load_errors=1, status="执行失败", exit_status=1)
        self.assertEqual(result.stdout.count("fixture case executed"), 1, result.stdout)
        self.assertIn("ImportError: broken CONF fixture", result.stdout)
        self.check_exit(result, summaries, 1)

    def test_loader_errors_with_and_without_returned_placeholders(self):
        hook = """
            def load_tests(loader, tests, pattern):
                loader.loadTestsFromName("test_missing_fixture_module")
                {additional_case}
                return tests
        """
        for returns_placeholder in (False, True):
            with self.subTest(returns_placeholder=returns_placeholder):
                additional = 'tests.addTests(loader.loadTestsFromName("test_other_missing_fixture_module"))'
                other = dedent(PASSING) + dedent(hook).format(
                    additional_case=additional if returns_placeholder else "",
                )
                result, summaries = self.run_fixture({CONF: PASSING, OTHER: other})
                self.check_summary(summaries["CONF-01"], discovered=1, executed=1)
                errors = 2 if returns_placeholder else 1
                self.check_summary(summaries["FULL"], discovered=2, executed=2, errors=errors,
                                   load_errors=errors, status="执行失败", exit_status=1)
                self.assertIn("No module named 'test_missing_fixture_module'", result.stdout)
                if returns_placeholder:
                    self.assertIn("No module named 'test_other_missing_fixture_module'", result.stdout)
                self.assertEqual(result.stdout.count("fixture case executed"), 3, result.stdout)
                self.check_exit(result, summaries, 1)

    def test_full_suite_with_only_nonmatching_cases_fails(self):
        result, summaries = self.run_fixture({CONF: "import unittest\n", "verify_unmatched.py": PASSING})
        for scope in ("CONF-01", "FULL"):
            self.check_summary(summaries[scope], discovered=0, executed=0, status="未发现用例", exit_status=1)
        self.assertNotIn("fixture case executed", result.stdout)
        self.check_exit(result, summaries, 1)
