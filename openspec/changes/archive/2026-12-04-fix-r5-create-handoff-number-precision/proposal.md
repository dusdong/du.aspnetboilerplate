# Proposal

## Why

在主仓 `828c08e` 上，将现场汇总或公开回执中的新任务 ID 从 `2` 改为 `2.0000000000000001`，正式重放仍成功。两次都在 JSON 读取时丢失了小数差异，维护者会收到与原件相符的结论。

## What Changes

- 在既有逐字段核验中按精确数值对照两份汇总，接受等值的整数、小数与指数写法，并在值不同时报告文件、字段及双方数值。
- 为现场汇总和公开回执分别增加一个具名精度反例。普通克隆、推送和手动作业沿用第六项检查，分别验收十个反例。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 的创建后中断回执核验明确 JSON 数值相等的判据、差异诊断和第六项的反例覆盖。

## Impact

交付位于主仓的 SimpleTaskSystem 离线重放入口、反例入口、样例指南及托管验收记录。基线为主仓 `828c08e`、Samples `ca9eb2e9`。所需业务输入已冻结，使用现有 Samples 和工作流即可复验。
