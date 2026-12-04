"""以轻量子脚本独立观察本地六项总命令的实际调用。"""
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch


ENTRY = Path(__file__).resolve().parents[1] / "run_r5_offline_suite.py"
# 子进程按实际工作目录、脚本和业务参数记录自身身份。同一恢复脚本有三个入口。
DB = "aspnetboilerplate-samples/MultipleDbContextEfCoreDemo"
HANDOFF = (".", "eng/replay_r5_restore.py", "handoff")
EQUIVALENT = (".", "eng/check_r5_restore_equivalent_numbers.py")
EXPECTED = (
    (DB, "../../eng/r5_db_offline.py"),
    (".", "eng/replay_r5_tenant_audit.py"),
    (".", "aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py",
     "docs/validation/simpletasksystem-upgraded-audit"),
    (".", "eng/replay_r5_restore.py", "files"),
    (".", "eng/replay_r5_restore.py", "business"),
    HANDOFF, EQUIVALENT, (".", "eng/check_r5_restore_counterexamples.py"),
)
RECORDER = """import json, os, sys
from pathlib import Path
log = Path(os.environ["DISPATCH_TRACE"])
with log.open("a", encoding="utf-8") as stream:
    print(json.dumps([Path.cwd().relative_to(log.parent).as_posix(), *sys.argv]), file=stream)
"""


class OfflineSuiteDispatchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.trace = root / "calls.jsonl"
        (root / DB).mkdir(parents=True)
        for cwd, script, *_ in EXPECTED:
            path = (root / cwd / script).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(RECORDER, encoding="utf-8")
        entry = root / "eng" / ENTRY.name
        shutil.copyfile(ENTRY, entry)
        spec = spec_from_file_location("suite", entry)
        self.suite = module_from_spec(spec)
        spec.loader.exec_module(self.suite)

    def check_dispatch(self, commands, calls, status):
        group, _ = self.suite.GROUPS[-1]
        groups = (*self.suite.GROUPS[:-1], (group, commands))
        output = StringIO()
        # 这三例聚焦输入就绪后的调度，子脚本实际启动且均返回 0。
        with patch.object(self.suite, "GROUPS", groups), patch.object(self.suite, "check_inputs"), \
                patch.dict(os.environ, DISPATCH_TRACE=str(self.trace)), redirect_stdout(output):
            result = self.suite.main()
        actual = [tuple(json.loads(line)) for line in self.trace.read_text(encoding="utf-8").splitlines()]
        self.assertCountEqual(calls, actual)
        self.assertEqual(status, result)
        report = output.getvalue()
        self.assertIn(f"总命令 exit={status}\n", report)
        for name in ("十九例", "双租户原件重放", "SimpleTaskSystem 查询七例", "恢复文件", "恢复业务"):
            self.assertIn(f"{name}步骤=success\n", report)
        self.assertIn(f"创建后接续步骤={'failure' if status else 'success'}\n", report)
        return report

    def test_all_eight_calls_run_once(self):
        report = self.check_dispatch(self.suite.GROUPS[-1][1], EXPECTED, 0)
        self.assertEqual(8, report.count("期望 1 次，实际 1 次"))

    def test_missing_equivalent_call_fails(self):
        handoff, _, negative = self.suite.GROUPS[-1][1]
        expected = [call for call in EXPECTED if call != EQUIVALENT]
        report = self.check_dispatch((handoff, negative), expected, 1)
        self.assertRegex(report, r"缺失 .*等值正例 .*check_r5_restore_equivalent_numbers\.py 期望 1 次，实际 0 次")

    def test_same_label_repeated_handoff_fails(self):
        handoff, positive, negative = self.suite.GROUPS[-1][1]
        replacement = (positive[0], handoff[1], handoff[2])
        expected = [HANDOFF if call == EQUIVALENT else call for call in EXPECTED]
        report = self.check_dispatch((handoff, replacement, negative), expected, 1)
        self.assertRegex(report, r"缺失 .*等值正例 .*check_r5_restore_equivalent_numbers\.py 期望 1 次，实际 0 次")
        self.assertRegex(report, r"重复 .*replay_r5_restore\.py handoff 期望 1 次，实际 2 次")
