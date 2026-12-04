# Proposal

## Why

两次 SimpleTaskSystem 恢复演练的原件已归档。复审时同时移除 `task-ids.json` 和它的摘要行，现有文件入口仍退出 0。跨库 ID、停写快照和接续写入次数仍需人工对照。[复审记录](../../../../docs/validation/samples.md#恢复文件与不同任务-id-的验收结果)

## What Changes

- 在普通克隆中核对两批冻结清单，复算两组三阶段清单及十个既有文件反例。
- 从不同 ID 演练的 HTTP、SQL、自增与备份记录重建业务结论，与归档映射及摘要报告对照。
- 将两项检查接入现有离线工作流。逐项记录结果，普通克隆、推送及手动作业使用相同入口。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline`：扩展主仓双库离线回归的触发和成功条件，增加恢复原件与业务证据的可复跑要求。

## Impact

主仓负责 Python 入口、工作流、回归及证据索引。复用事件提交固定的 Samples 对账器。历史输入以主仓 `772bbd4` 和 Samples `8740b09d` 为基线。验收使用 Python 标准库和 Git，范围限于已归档的两次 SQL Server 演练。
