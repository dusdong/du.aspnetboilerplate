# 本地六项总命令漏跑与重复调用复现

2026-12-04，归档主仓 `b8eb9dc` 固定 Samples `ca9eb2e9`。在此组合运行正式总命令，仅在 Python 进程内替换第六项的调度行，观察总命令直接启动的业务子进程。三轮中所有被调用的业务命令都成功返回。[总命令与八条分项命令](../r5-db-offline.md) · [归档正常输出](local-summary.txt)

| 调度 | 启动的业务命令 | 等值正例入口 | `handoff` | 报告成功的组 | 总退出码 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原始调度 | 8 | 1 | 1 | 6 | 0 |
| 移除等值正例 | 7 | 0 | 1 | 6 | 0 |
| 保留等值正例标签，改调 `handoff` | 8 | 0 | 2 | 6 | 0 |

第三轮仍有八次启动，但没有一轮等值正例输出。按标签汇总时，第二次原件重放的退出码被记在“等值正例”名下。修复验收要求后两轮点名缺失入口，第六项失败且总命令退出 1。第三轮还须给出 `handoff` 的实际次数与期望次数。[本批排期](../../maintenance/du-abp-maintenance-plan.md#本地总命令的漏跑与重复替代)

## 复跑归档行为

在检出 `b8eb9dc`、已初始化其固定 Samples 的普通克隆根目录执行。脚本记录顶层总命令的 Python 子进程参数，使用正式的 `main()` 返回值作为总退出码。每轮结束即还原进程内的调度。

```bash
python3 -B - <<'PY'
import contextlib
import importlib.util
import io
import sys
from unittest.mock import patch

loader = importlib.util.spec_from_file_location("suite", "eng/run_r5_offline_suite.py")
suite = importlib.util.module_from_spec(loader)
loader.loader.exec_module(suite)
groups = suite.GROUPS
group, commands = groups[-1]
handoff, positive, negative = commands
same_label = (positive[0], handoff[1], handoff[2])
calls = []

def observe(event, args):
    if event == "subprocess.Popen" and args[0] == sys.executable:
        calls.append(tuple(args[1][1:]))

sys.addaudithook(observe)
variants = (("原始", commands), ("漏跑", (handoff, negative)),
            ("重复替代", (handoff, same_label, negative)))
for name, selected in variants:
    calls.clear()
    output = io.StringIO()
    with patch.object(suite, "GROUPS", (*groups[:-1], (group, selected))):
        with contextlib.redirect_stdout(output):
            code = suite.main()
    positives = sum("eng/check_r5_restore_equivalent_numbers.py" in args for args in calls)
    replays = sum(args[-2:] == ("eng/replay_r5_restore.py", "handoff") for args in calls)
    passed = sum(row.endswith("步骤=success") for row in output.getvalue().splitlines())
    print(name, len(calls), positives, replays, passed, code)
PY
```

每行依次为调度、启动数、等值正例次数、`handoff` 次数、成功组数和总退出码。本页记录归档版的实测行为。修复与托管回归按各自的受验提交登记。
