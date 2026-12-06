from os import SEEK_END
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path("eng/replay_r5_adapter_receipts.py")
RECEIPTS = Path("validation/automapper/adapter-receipts")
RECEIPT_FILES = (
    "index.json",
    "inputs-10.5.4.json",
    "diagnostics-10.5.4.sanitized.json",
    "inputs-10.5.2.json",
    "diagnostics-10.5.2.sanitized.json",
)
SUCCESS = "两版离线核验通过"
EXIT_ZERO = "离线核验退出 0"

# 轮次和判定预期取自离线交接归档，与待测命令及输入 JSON 分开。
EXPECTED_RUNS = {
    "10.5.4": ("10.5.4", "10.5.4/maintenance-host-01", "C", 14, "adapter-current"),
    "10.5.2": ("10.5.1", "10.5.2/maintenance-20261206T030431Z", "D", 1, "adapter-historical"),
}
MAINTENANCE_HOST = "macos-arm64-maintenance"
DIAGNOSTIC_COUNTS = "  11 个第三方包版本，NU3028 14 条，NU3037 14 条"


class AdapterReceiptReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.clone = Path(temp.name)
        (self.clone / SCRIPT.parent).mkdir(parents=True)
        (self.clone / RECEIPTS).mkdir(parents=True)
        shutil.copyfile(ROOT / SCRIPT, self.clone / SCRIPT)
        for name in RECEIPT_FILES:
            shutil.copyfile(ROOT / RECEIPTS / name, self.clone / RECEIPTS / name)

    def replay(self, checkout):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(checkout / SCRIPT)],
            cwd=checkout,
            text=True,
            capture_output=True,
        )

    def assert_replay_succeeds(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{SUCCESS}，10 项判据符合预期。{EXIT_ZERO}。", result.stdout.splitlines())

    def assert_run(self, report, assets, count, signature_mode, exits):
        self.assertRegex(
            report,
            rf"(?m)^    原图 {re.escape(assets)}，SHA-256 [0-9a-f]{{64}}，重算 {count} 包$",
        )
        self.assertIn(
            f"    DOTNET_NUGET_SIGNATURE_VERIFICATION={signature_mode}，原还原/构建/映射退出 {exits}",
            report.splitlines(),
        )

    def assert_criteria(self, report, observed, history, other_history, other_kernel, failure):
        expected = {
            "模拟正例": (history, ()),
            "模拟错内核": (other_history, ("kernel",)),
            "模拟错宿主": (observed, ("host",)),
            "历史非严格业务": (history, ("signature-mode",)),
            "真实维护机失败": (observed, failure),
        }
        criteria = re.findall(
            r"^  ([^ ，\n][^，\n]*)，([^。\n]+)。来源 (.+?)。内核边 ([^，\n]+)，",
            report,
            flags=re.MULTILINE,
        )
        self.assertCountEqual([name for name, _, _, _ in criteria], expected.keys())
        for name, verdict, source, edge in criteria:
            with self.subTest(criterion=name):
                source_run, reasons = expected[name]
                self.assertRegex(source, rf"(?<![A-Za-z0-9./_-]){re.escape(source_run)}(?![A-Za-z0-9./_-])")
                if reasons:
                    rejection = re.fullmatch(r"拒绝（(.+)）", verdict)
                    self.assertIsNotNone(rejection, verdict)
                    self.assertCountEqual([reason.strip() for reason in rejection[1].split(",")], reasons)
                else:
                    self.assertEqual(verdict, "模拟字段通过判据")
                if name == "模拟错内核":
                    self.assertEqual(edge, f"[{other_kernel}]")

    def test_complete_receipts_report_each_version_and_its_five_criteria(self):
        result = self.replay(self.clone)
        self.assert_replay_succeeds(result)
        sections = [
            section.split("\n", 1)
            for section in re.split(r"(?m)^Du\.Abp\.AutoMapper ", result.stdout)[1:]
        ]
        self.assertCountEqual(
            [title for title, _ in sections],
            [f"{version} → Du.Abp [{run[0]}]" for version, run in EXPECTED_RUNS.items()],
        )
        for title, report in sections:
            version = title.partition(" ")[0]
            kernel, observed, batch, residual_count, historical_role = EXPECTED_RUNS[version]
            other_kernel, _, _, _, other_role = next(
                run for adapter, run in EXPECTED_RUNS.items() if adapter != version
            )
            history_path = "r5-4604-local-candidate/C/final"
            history = f"{history_path}/{historical_role}"
            failure = ("host", "restore-exit", "build-exit", "map-exit")
            if version == "10.5.2":
                failure = ("root", "kernel", *failure)
            with self.subTest(version=version, kernel=kernel):
                history_start = f"  历史非严格业务轮次 {history}，{MAINTENANCE_HOST} (historical-business)，"
                strict_report, separator, historical_report = report.partition(history_start)
                self.assertTrue(separator, f"缺少历史业务轮次 {history}")
                self.assertIn(
                    f"  严格维护机轮次 {observed}，{MAINTENANCE_HOST} (maintenance-comparison)，",
                    strict_report,
                )
                self.assert_run(
                    strict_report,
                    f"r5-adapter-strict-20261206/{batch}/{observed}/consumer/obj/project.assets.json",
                    residual_count,
                    "true",
                    "1/未运行/未运行",
                )
                self.assertIn(
                    "    原还原退出 1，后续构建与映射业务未运行，目标宿主待指定",
                    strict_report.splitlines(),
                )
                self.assert_run(historical_report, f"{history}/project.assets.json", 30, "false", "0/0/0")
                self.assertIn(DIAGNOSTIC_COUNTS, report.splitlines())
                self.assert_criteria(report, observed, history, f"{history_path}/{other_role}", other_kernel, failure)

    def assert_rejected(self, version, name, reason):
        result = self.replay(self.clone)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        # 错误前缀列出两份材料，冒号后的路径才是实际失败的文件。
        path = (RECEIPTS / name).as_posix()
        self.assertRegex(
            result.stderr,
            rf"(?m)^离线核验失败，{re.escape(version)}（[^）]+）：{re.escape(path)}：{re.escape(reason)}",
        )
        output = result.stdout + result.stderr
        self.assertNotIn(SUCCESS, output)
        self.assertNotIn(EXIT_ZERO, output)
        self.assert_replay_succeeds(self.replay(ROOT))

    def test_missing_historical_input_identifies_the_missing_file(self):
        name = "inputs-10.5.2.json"
        (self.clone / RECEIPTS / name).unlink()
        self.assert_rejected("10.5.2", name, "[Errno 2]")

    def test_changed_current_diagnostic_identifies_the_corrupted_file(self):
        name = "diagnostics-10.5.4.sanitized.json"
        with (self.clone / RECEIPTS / name).open("r+b") as receipt:
            receipt.seek(-1, SEEK_END)
            self.assertEqual(receipt.read(1), b"\n")
            receipt.seek(-1, SEEK_END)
            receipt.write(b" ")
        self.assert_rejected("10.5.4", name, "SHA-256 不符")

    def test_cross_version_input_identifies_the_overwritten_file(self):
        name = "inputs-10.5.4.json"
        shutil.copyfile(self.clone / RECEIPTS / "inputs-10.5.2.json", self.clone / RECEIPTS / name)
        self.assert_rejected("10.5.4", name, "SHA-256 不符")


if __name__ == "__main__":
    unittest.main()
