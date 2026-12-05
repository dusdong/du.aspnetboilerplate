# Proposal

## Why

12 月 5 日核对 NuGet 官方数据页发现，自上次完整检查以来新增一条 `ajaxpro.2` 公告记录。上轮六入口审查清单中没有这个包。维护者需要知道同一窗口的其他上游变化、服务公告及消费者反馈是否会改变公开 `v10.5.4` 的补丁决定。

## What Changes

- 三组并行续查上游发行与源码、包与运行环境、主仓消费者反馈。每组从 12 月 3 日对应来源的最后完整位置开始。
- 在现有补丁审查页交付一份六入口决定，分别说明维护包、模板、部署环境和消费者应采取的动作，并留下下次可用的检查点。
- 细化同版续查场景，使读者可以复算 NuGet 重发基础页后真正变化的公告，并能区分单一来源的结果和整轮决定。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 的“后续审查可从上一轮查询截止点接续”增加公告基础页替换时的对照及验收场景。

## Impact

本批交付在主仓。发行输入为签后 `v10.5.4` 包组合，消费范围为固定模板两代 Web.Host、Migrator 和 SimpleTaskSystem 的 .NET 10 Web.Host、Migrator。经典 ABP、AutoMapper、AutoMapper.Collection 提供上游对照。发现需要改包或修改业务兼容行为的事项，交给对应仓库单独立项。固定输入、来源和独立待办见[本批审查入口](../../../../docs/maintenance/r5-maintenance-window-2026-12-05.md)。
