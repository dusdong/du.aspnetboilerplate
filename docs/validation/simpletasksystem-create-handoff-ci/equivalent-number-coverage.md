# 创建后中断回执的六个等值正例

2026-12-04，在归档主仓 `a72dfd0`、Samples `ca9eb2e9` 的普通克隆中复核了第六项的现有入口。现场汇总与公开回执都接受三种等值写法。在隔离克隆中让比较器误拒等值小数后，原件重放与十个反例仍通过，但同样的六种输入有四种失败。[此前的逐例精度验收](number-precision/fields.json) · [本轮工作计划](../../maintenance/du-abp-maintenance-plan.md#第六项-ci-的六个等值数值正例)

| 输入或命令 | 归档版 `a72dfd0` | 隔离克隆中的比较器误拒小数 |
| --- | --- | --- |
| 未改动的两份汇总，执行 `handoff` | 退出 0 | 退出 0 |
| 既有十个具名反例 | 十例命中预期诊断，入口退出 0 | 十例命中预期诊断，入口退出 0 |
| 分别写入 `2` | 两例退出 0，输出均与基线一致 | 两例退出 0，输出均与基线一致 |
| 分别写入 `2.0` | 两例退出 0，输出均与基线一致 | 两例退出 1，标准输出均为空 |
| 分别写入 `2e0` | 两例退出 0，输出均与基线一致 | 两例退出 1，标准输出均为空 |

每一对都分别修改 `acceptance.json` 的 `ordinaryClone.committedNewId` 和 `offline-acceptance.json` 的 `result.ordinaryClone.committedNewId`。字节基线取自归档普通克隆摘要中独立行 `第三批重放=success` 之后、`恢复反例=success` 之前的标准输出，包含最后一个换行。共 1,357 字节，SHA-256 为 `0cfdf774392212f4db3423173097cbf065259020ba9a62727ebfd2b881975952`。[普通克隆的原始输出](number-precision/local-summary.txt)

## 复核方法

在检出 `a72dfd0` 并初始化其固定 Samples 的普通克隆中，先运行第六项已有的两个入口。

```bash
python3 -E -S -B eng/replay_r5_restore.py handoff
python3 -E -S -B eng/check_r5_restore_counterexamples.py
```

随后在同一克隆运行已有的临时副本命令，分别读取两份文件中 `2`、`2.0` 和 `2e0` 的六行结果。命令同时报告的 `2.0000000000000001` 属于既有精度反例。[按原始数字文本替换并调用正式入口的命令](number-precision-review.md#复跑归档版本)

在另一个可丢弃的同版本克隆中，将 `eng/replay_r5_restore.py` 的 `compare_field` 标量差异条件从 `elif actual != archived or isinstance(actual, bool) != isinstance(archived, bool):` 改为 `elif isinstance(archived, Decimal) or actual != archived or isinstance(actual, bool) != isinstance(archived, bool):`，再重复上述核验。第二列和第三列记录的是本地实际退出状态。主仓 `9cf74c0` 接入六个正例后，已复验此故障使最终检查退出 1。[实施任务](../../../openspec/changes/archive/2026-12-04-verify-r5-create-handoff-equivalent-numbers-in-ci/tasks.md)
