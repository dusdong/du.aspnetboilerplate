# Proposal

## Why

SimpleTaskSystem 已用 14 份固定原件在普通克隆验收七例查询回执，托管工作流目前运行双库十九例和双租户原件重放。在 Samples `22fdffe9` 的临时副本中，漏掉“错误方法”仍退出 0；用第二次“HTTP 500”替代它，总数仍为七条且退出 0。[上一轮七例回执](../../../../docs/validation/simpletasksystem-audit-query/replay.json)

## What Changes

- 让现有离线入口按名称核对实际执行的七例，具体报告漏跑或重复的用例。
- 在现有双库与审计离线工作流独立执行七例，扩充路径触发和作业摘要，使三项结果共同决定作业状态。
- 用同一候选在普通克隆及真实推送中验收，并在隔离副本验证覆盖不全和原件损坏时的失败结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加 SimpleTaskSystem 七例的完整性要求，扩展既有双库工作流的触发范围、独立步骤和成功条件。

## Impact

以主仓 `af8f6f6`、Samples `22fdffe9` 为起点。子仓维护 SimpleTaskSystem 的 Python 标准库重放入口，主仓维护工作流、原件和复跑说明。验收对象为公开 R5 v10.5.4 的既有归档查询回执；恢复库的 SQL 演练继续按需执行。
