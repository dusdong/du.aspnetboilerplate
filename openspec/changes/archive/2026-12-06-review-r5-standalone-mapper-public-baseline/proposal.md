# Proposal

## Why

`v10.5.5` 已将 #4604 修复交给直接引用 `Du.AutoMapper 14.0.2` 的消费者，完整框架仍以 `v10.5.4` 为公开基线。维护者需要在同一轮公告与反馈下判断不同入口各应采取什么行动。

## What Changes

- 从发行归档和 12 月 5 日各来源的最后完整位置启动首轮审查，新增直接引擎的公开消费图，将其与仍使用旧引擎的入口逐项对照。
- 以公开说明做一次普通克隆复核，分清标签目标、生产提交、归档提交以及用于验签的公开主包。将真实采用反馈关联到直接引用、Collection 或具体适配器版本。
- 给出本轮按入口的补丁决定、承接方和下轮检查点。新的联动发行或现场迁移沿各自条件立项或接续。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 增加独立组件与完整框架并存时的维护判定，以及从消费证据转交下游采用需求的条件。

## Impact

主仓维护记录涉及 AutoMapper、Collection、经典 ABP 的上游信息，直接消费者及固定模板、SimpleTaskSystem 的历史包图。两版适配器的依赖约束、严格还原结果和旧业务回执分别登记。本变更交付审查证据，实际发布仍以已归档的 8/8 为准。[公开发行记录](../../../../docs/maintenance/r5-public-release.md) · [上轮分来源检查点](../../../../docs/maintenance/r5-public-patch-review.md#签后映射事件各来源的下轮检查点)
