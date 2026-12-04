# Proposal

## Why

现有中断演练证明旧任务更新后重启只会创建剩余任务。若新任务已经提交，而操作者尚未确认结果，此时沿用旧清单可能再次创建。需要验证操作者重启后根据库内实际数据结束补录。[既有演练](../../../../docs/validation/samples.md#恢复文件与不同任务-id-的验收结果)

## What Changes

- 为 SimpleTaskSystem 增加可选的创建后中断场景。先用终态快照验证零待办时实际发起零笔任务写入。
- 在隔离 SQL Server 2022 中，经原版 Host 创建并取得独立提交读数，在操作者确认前结束本段。重新登录并读取两库，按新清单接续。
- 登记中断和接续两个阶段的原始回执，从普通克隆复核新任务唯一、整轮写入次数和升级侧停写状态。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption`：扩展独立恢复库补录要求，覆盖新任务已提交而创建结果尚未确认的中断点。

## Impact

Samples 负责演练入口、定向回归和复跑说明，主仓负责固定版本、归档证据和消费者指南。沿用 .NET 8 / ABP 9.1.0 原版 Host 与 .NET 10 / 公开 R5 `v10.5.4` 组合。本次仅验证隔离样例的操作流程。
