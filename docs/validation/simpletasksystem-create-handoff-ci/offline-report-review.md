# 第三批恢复证据的公开离线回执复核

2026-12-04 在主仓 `56ff102`、Samples `ca9eb2e9` 复核。原始公开回执的 `result` 与正式命令输出一致。只把临时副本的第三段写尝试从 0 改为 1 后，正式命令仍退出 0，输出中重算出的次数仍为 0。

| 输入 | 这次复核验证了什么 |
| --- | --- |
| [现场汇总](../simpletasksystem-after-create/acceptance.json) | `handoff` 用冻结原件核对 `verifiedFiles`、`branchChecks` 和 `ordinaryClone`。既有第七个反例改动的是这份文件。 |
| [公开离线回执](../simpletasksystem-after-create/offline-acceptance.json) | `result` 保存采集时 `handoff` 的完整输出，还含 `manifestSha256` 和 `branchInput`。回执记录的采集主仓为 `70226ad`，文件在 `5553479` 入库。 |

## 复现归档版本的行为

在主仓 `56ff102` 且已初始化其固定 Samples 的克隆根目录执行。命令在临时目录复制两批证据。第二次调用前，只改公开离线回执中的一个字段。

```bash
python3 -B - <<'PY'
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

evidence = Path("docs/validation")
created = "simpletasksystem-after-create"
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    for batch in (created, "simpletasksystem-restored-task-ids"):
        shutil.copytree(evidence / batch, root / batch)
    path = root / created / "offline-acceptance.json"
    command = [sys.executable, "-E", "-S", "-B", "eng/replay_r5_restore.py",
               "handoff", "--evidence", str(root)]
    for label in ("原件", "只改公开回执"):
        if label == "只改公开回执":
            data = path.read_bytes()
            field = b'"resumeAttempts": 0'
            assert data.count(field) == 1
            path.write_bytes(data.replace(field, b'"resumeAttempts": 1'))
        report = json.loads(path.read_bytes())
        run = subprocess.run(command, capture_output=True, text=True)
        print(label, "退出", run.returncode)
        if run.returncode:
            sys.exit(run.stderr)
        actual = json.loads(run.stdout)
        print("完整结果相同", actual == report["result"],
              "重算", actual["ordinaryClone"]["resumeAttempts"],
              "回执", report["result"]["ordinaryClone"]["resumeAttempts"])
PY
```

在上述归档版本读到的输出如下。

```text
原件 退出 0
完整结果相同 True 重算 0 回执 0
只改公开回执 退出 0
完整结果相同 False 重算 0 回执 1
```

两轮均使用原有 SQL 与 Host 记录进行离线重放。第三批现场结果、原始托管回执及六项工作流的复跑入口见[样例指南](../samples.md#第三批创建后中断原件的离线验收)。

主仓 `491871b` 已加入公开回执的完整字段核对，使用上例的错值会退出 1。归档提交 `828c08e` 上另有两份汇总读取长小数时的精度差异。[字段修复与托管验收](../samples.md#创建后中断公开回执的完整比对) · [数值精度复现](number-precision-review.md)
