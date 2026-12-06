from hashlib import sha256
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
TARGET_RECEIPTS = RECEIPTS / "target-host"
TARGET_SUCCESS = "四份指定目标宿主回执离线核验通过。离线核验退出 0。"
# 预期值来自两版原轮取证和无参数基线，与仓内索引独立。
TARGET_RUNS = (
    ("10.5.4", "10.5.4", "consumer", "Consumer.csproj", "03b934b9876041d6ba1632913461c5f93fce4fd3",
     "r5-sample-observed-host-20261206/adapter-target/consumer-official", "macos-arm64",
     11, 14, 14, 0, "85bea8c5c78ebbe5d843757374f44908dfc66d96b4bfa605908aba885cd89e01"),
    ("10.5.4", "10.5.4", "host", "SimpleTaskSystem.Web.Host.csproj", "ca9eb2e994be69e8c059b85204e5412cf28227be",
     "r5-sample-observed-host-20261206/adapter-target/host-official", "macos-arm64",
     32, 128, 47, 4, "ceb0f2214a45a694eeba432f30842063febb5b5fa0f2cb06341f29f1db7d8cce"),
    ("10.5.2", "10.5.1", "consumer", "Consumer.csproj", "03b934b9876041d6ba1632913461c5f93fce4fd3",
     "r5-adapter-chain-followthrough-20261206/history/target/official/consumer", "macos-arm64-interceptiondemo-r5-history",
     11, 14, 14, 0, "d86558f291d74c04645d191ad08d0c3e8681b21f2234a88ba09b215773b6b647"),
    ("10.5.2", "10.5.1", "sample", "InterceptionProbe.csproj", "3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f",
     "r5-adapter-chain-followthrough-20261206/history/target/official/sample", "macos-arm64-interceptiondemo-r5-history",
     11, 42, 14, 0, "87790d27cfa68853e0d38a8b83e60dd5e9a2616151779e9efa7125cca7be7489"),
)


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


class TargetHostReceiptReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name)
        self.checkout = self.parent / "checkout"
        (self.checkout / SCRIPT.parent).mkdir(parents=True)
        shutil.copyfile(ROOT / SCRIPT, self.checkout / SCRIPT)
        shutil.copytree(ROOT / RECEIPTS, self.checkout / RECEIPTS)

    def replay(self, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(self.checkout / SCRIPT), *args],
            cwd=self.parent,
            capture_output=True,
        )

    def assert_rejected(self, reason, *args):
        result = self.replay(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout, b"")
        self.assertIn(reason, result.stderr.decode("utf-8"))
        self.assertNotIn(EXIT_ZERO, result.stderr.decode("utf-8"))

    def test_target_mode_reports_four_bound_failures_and_follow_up(self):
        result = self.replay("--target-host")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        report = result.stdout.decode("utf-8")
        sections = re.split(r"(?m)^Du\.Abp\.AutoMapper ", report.split("\n10.5.4 版本内集合，")[0])[1:]
        self.assertEqual(len(sections), len(TARGET_RUNS))
        for section, expected in zip(sections, TARGET_RUNS):
            adapter, kernel, entry, project, commit, run, host, packages, raw, dedup, g2, log_digest = expected
            with self.subTest(adapter=adapter, entry=entry):
                lines = section.splitlines()
                self.assertEqual(lines[0], f"{adapter} → Du.Abp [{kernel}]，入口 {entry}（{project}）")
                self.assertTrue(lines[1].startswith(f"  源码提交 {commit}，原轮 {run}，"), lines[1])
                self.assertIn(f"  指定宿主 {host}，macOS 27.2.1 (26B131) arm64／net10.0，SDK 10.0.404", lines)
                self.assertIn(f"  原件 {run}/restore.log，SHA-256 {log_digest}", lines)
                self.assertIn("  原还原退出 1，失败阶段为包签名校验。", lines)
                self.assertIn("  后续阶段 四维护包逐件验签 未运行，Release 构建 未运行，DLL 实载 未运行，业务 未运行。", lines)
                self.assertIn(f"  {packages} 个第三方报错包版本。", lines)
                for code in ("NU3028", "NU3037"):
                    self.assertIn(f"  {code} 原始 {raw} 条，末尾重印 {raw} 条，去重 {dedup} 条。", lines)
                self.assertIn(f"  NU3028 时间戳角色 G2 {g2}、G3 {dedup - g2}。", lines)
        for adapter, packages, diagnostics in (("10.5.4", 21, 66), ("10.5.2", 0, 0)):
            self.assertIn(
                f"{adapter} 版本内集合，交集 11 个包版本、28 项去重诊断，仅单根 0 个包版本、0 项去重诊断，"
                f"仅样例 {packages} 个包版本、{diagnostics} 项去重诊断。",
                report.splitlines(),
            )
        self.assertIn("四次正式失败轮缺少这三件归档的原轮整包 SHA-256，原轮全字节身份未知。", report)
        self.assertIn("10.5.4 与 10.5.2 包侧决定均为暂不能判定。", report)
        self.assertEqual(report.splitlines()[-1], TARGET_SUCCESS)

    def test_default_report_retains_baseline_bytes(self):
        result = self.replay()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(sha256(result.stdout).hexdigest(),
                         "25804ea84601c19fa7cc2e9665532db8de7f2a7cc4dde17bd3caa343a0b3b7e8")

    def test_missing_target_receipt_identifies_file(self):
        relative = TARGET_RECEIPTS / "10.5.4-host.json"
        (self.checkout / relative).unlink()
        self.assert_rejected(f"{relative.as_posix()}：[Errno 2]", "--target-host")

    def test_modified_target_receipt_identifies_file(self):
        relative = TARGET_RECEIPTS / "10.5.4-consumer.json"
        with (self.checkout / relative).open("ab") as receipt:
            receipt.write(b" ")
        self.assert_rejected(f"{relative.as_posix()}：SHA-256 不符", "--target-host")

    def test_historical_entry_replacements_reject_both_directions(self):
        for replaced, substitute in (("consumer", "sample"), ("sample", "consumer")):
            with self.subTest(replaced=replaced):
                relative = TARGET_RECEIPTS / f"10.5.2-{replaced}.json"
                substitute_path = TARGET_RECEIPTS / f"10.5.2-{substitute}.json"
                shutil.copyfile(ROOT / substitute_path, self.checkout / relative)
                try:
                    self.assert_rejected(f"{relative.as_posix()}：SHA-256 不符", "--target-host")
                finally:
                    shutil.copyfile(ROOT / relative, self.checkout / relative)

    def test_cross_version_consumer_identifies_overwritten_file(self):
        relative = TARGET_RECEIPTS / "10.5.4-consumer.json"
        shutil.copyfile(ROOT / TARGET_RECEIPTS / "10.5.2-consumer.json", self.checkout / relative)
        self.assert_rejected(f"{relative.as_posix()}：SHA-256 不符", "--target-host")

    def test_earlier_maintenance_receipt_cannot_replace_target(self):
        relative = TARGET_RECEIPTS / "10.5.2-consumer.json"
        shutil.copyfile(ROOT / RECEIPTS / "inputs-10.5.2.json", self.checkout / relative)
        self.assert_rejected(f"{relative.as_posix()}：SHA-256 不符", "--target-host")

    def test_unknown_parameter_or_combination_cannot_fall_back_to_default(self):
        for args in (("--target-hots",), ("--target-host", "extra")):
            with self.subTest(args=args):
                self.assert_rejected(f"未知参数或参数组合 {' '.join(args)}", *args)


if __name__ == "__main__":
    unittest.main()
