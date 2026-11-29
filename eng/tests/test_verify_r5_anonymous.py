from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent, indent
import unittest


class AnonymousExecutionTests(unittest.TestCase):
    def run_with_language_case(self, body):
        with TemporaryDirectory() as directory:
            tests = Path(directory)
            entry = tests / "run_verify_r5_anonymous_tests.py"
            shutil.copyfile(Path(__file__).with_name(entry.name), entry)
            for scenario in ("bootstrap", "tenant_switch"):
                (tests / f"test_r5_angular_anonymous_{scenario}.py").write_text(
                    "import unittest\n\nclass Case(unittest.TestCase):\n"
                    "    def test_succeeds(self):\n        pass\n",
                    encoding="utf-8",
                )
            (tests / "test_r5_angular_anonymous_language_switch.py").write_text(
                "import unittest\n\nclass Language(unittest.TestCase):\n    def test_choices(self):\n"
                + indent(dedent(body).strip(), "        ") + "\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "-E", "-S", "-B", entry.name], cwd=tests,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", check=False,
            )
        summaries = {}
        for line in result.stdout.splitlines():
            if line.startswith("R5 "):
                _, group, *fields = line.split()
                summaries[group] = dict(field.split("=", 1) for field in fields)
        self.assertEqual(set(summaries), {"BOOT-01", "TENANT-01", "LANG-01", "TOTAL"}, result.stdout)
        for group in ("BOOT-01", "TENANT-01"):
            self.assertEqual(summaries[group]["executed"], "1", result.stdout)
            self.assertEqual(summaries[group]["status"], "通过", result.stdout)
        return result, summaries

    def check_language(self, body, *, executed, skipped, failures, status, exit_code):
        result, summaries = self.run_with_language_case(body)
        self.assertEqual(summaries["LANG-01"], {
            "discovered": "1", "executed": str(executed), "skipped": str(skipped),
            "failures": str(failures), "errors": "0", "load_errors": "0", "fixture_errors": "0",
            "fixture_skips": "0", "status": status,
        }, result.stdout)
        self.assertEqual(summaries["TOTAL"]["executed"], str(2 + executed), result.stdout)
        self.assertEqual(summaries["TOTAL"]["status"], "失败" if exit_code else "通过", result.stdout)
        self.assertEqual(result.returncode, exit_code, result.stdout)

    def test_only_skipped_subtests_do_not_count_as_execution(self):
        self.check_language("""
            for choice in (1, 2):
                with self.subTest(choice=choice):
                    self.skipTest("selection unavailable")
        """, executed=0, skipped=2, failures=0, status="全部跳过", exit_code=1)

    def test_case_and_cleanup_skip_twice_but_do_not_double_count_execution(self):
        self.check_language("""
            self.addCleanup(self.skipTest, "cleanup skipped")
            self.skipTest("case skipped")
        """, executed=0, skipped=2, failures=0, status="全部跳过", exit_code=1)

    def test_passed_and_skipped_subtests_count_as_one_case(self):
        self.check_language("""
            with self.subTest(choice="skipped"):
                self.skipTest("selection unavailable")
            for choice in (1, 2):
                with self.subTest(choice=choice):
                    self.assertGreater(choice, 0)
        """, executed=1, skipped=1, failures=0, status="通过", exit_code=0)

    def test_failed_subtest_counts_as_execution_and_fails_the_group(self):
        self.check_language("""
            with self.subTest(choice="skipped"):
                self.skipTest("selection unavailable")
            with self.subTest(choice="failed"):
                self.fail("selection did not match")
        """, executed=1, skipped=1, failures=1, status="执行失败", exit_code=1)
