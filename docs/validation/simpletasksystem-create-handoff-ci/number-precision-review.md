# 第三批恢复汇总的数值精度复核

2026-12-04，在归档主仓 `828c08e`、Samples `ca9eb2e9` 上，冻结原件重算出的 `committedNewId` 为 `2`。把其中一份汇总的这个数字改为 `2.0000000000000001`，`handoff` 仍退出 0。现场汇总和公开回执各复现一次。两份文件的默认 JSON 解析都先将该数舍入为 `2.0`。[现场汇总](../simpletasksystem-after-create/acceptance.json) · [公开回执](../simpletasksystem-after-create/offline-acceptance.json)

| 写入临时副本的数字 | 现场汇总退出码 | 公开回执退出码 | 修复验收预期 |
| --- | --- | --- | --- |
| `2` | 0 | 0 | 两侧通过 |
| `2.0` | 0 | 0 | 两侧通过 |
| `2e0` | 0 | 0 | 两侧通过 |
| `2.0000000000000001` | 0 | 0 | 两侧各退出 1，点名错值 |

本表八次运行的标准输出均与归档基线一致，共 1,357 字节。上一批 `491871b` 已验收两份汇总的字段核对、布尔值替代数值及等价排版，归档保留了当时的十组输入和六项 CI 结果。[基线输出摘要](offline-report/fields.json) · [上一批验收](../samples.md#创建后中断公开回执的完整比对)

## 复跑归档版本

在 `828c08e` 的普通主仓克隆中初始化其固定 Samples，从克隆根目录执行。每轮直接替换临时文件里的数字文本，轮换文件前还原上一份副本。

```bash
python3 -B - <<'PY'
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

evidence = Path("docs/validation")
created = "simpletasksystem-after-create"
fields = evidence / "simpletasksystem-create-handoff-ci/offline-report/fields.json"
baseline = json.loads(fields.read_bytes())["baselineStdoutSha256"]
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    for batch in (created, "simpletasksystem-restored-task-ids"):
        shutil.copytree(evidence / batch, root / batch)
    for name in ("acceptance.json", "offline-acceptance.json"):
        path = root / created / name
        original = path.read_bytes()
        prefix = b'"committedNewId": '
        assert original.count(prefix) == 1 and prefix + b"2\n" in original
        for literal in (b"2", b"2.0", b"2e0", b"2.0000000000000001"):
            path.write_bytes(original.replace(prefix + b"2\n", prefix + literal + b"\n"))
            run = subprocess.run([sys.executable, "-E", "-S", "-B",
                                  "eng/replay_r5_restore.py", "handoff", "--evidence", str(root)],
                                 capture_output=True)
            print(name, literal.decode(), run.returncode, len(run.stdout),
                  hashlib.sha256(run.stdout).hexdigest() == baseline)
            if run.stderr:
                print(run.stderr.decode().strip())
        path.write_bytes(original)
PY
```

输出依次为文件名、数字文本、退出码、标准输出字节数、与基线摘要是否一致。主仓 `abc156e` 已用同一批原件复验两份汇总。跨实例 SQL 恢复独立排期。[修复后的逐例结果与托管作业](../samples.md#创建后中断两份汇总的数值精度)
