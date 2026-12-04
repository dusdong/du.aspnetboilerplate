# Proposal

## Why

现有 SimpleTaskSystem 指南已经验证恢复库能读回备份时的任务。消费者还需要知道，升级期间改变了哪些任务，以及如何在独立恢复库补齐这些写入并验证结果。

## What Changes

- 在隔离 SQL Server 2022 上，从一条原版进行中任务建立恢复点。在 R5 升级库完成该任务，另建一条有独立标记的新任务。
- 先只读对账，再经原版业务入口补录。交付两次差异清单、两侧任务 ID 对应关系和可复跑说明，分别登记任务和两侧登录活动。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `template-maintenance-package-consumption` 增加恢复点后任务变更的识别、补录及新会话读回场景。

## Impact

涉及 Samples 的 SimpleTaskSystem 原版 .NET 8 / ABP 9.1.0、公开 R5 v10.5.4 的 .NET 10 入口，以及主仓跨版本验收文档。演练使用本轮新建的升级库、备份和独立恢复库。
