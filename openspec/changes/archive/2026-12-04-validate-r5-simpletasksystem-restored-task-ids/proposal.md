# Proposal

## Why

现有 SQL 演练按唯一任务标记分别查回两库新 ID，两次实际取值均为 2。将恢复侧 ID 单独改为 37 的离线副本能正确对账；还需从真实原版 Host 创建任务并取得两个不同的数据库生成值，证明维护者能据此接续业务。

## What Changes

- 在隔离恢复库为新任务制造可解释的自增 ID 空档，复用更新后中断、重新登录并仅补一笔创建的业务路径。
- 用新会话、独立 SQL 和三次只读清单证明旧任务保留备份 ID，新任务按唯一标记关联两侧各自的 ID。
- 将同一候选的一次现场结果同时作为文件核验变更的正例，保留本项独立的 HTTP、SQL 及映射回执。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 补充 SimpleTaskSystem 在两个库产生不同新任务 ID 时的恢复补录验收。

## Impact

基线为主仓 `1253939`、Samples `0c20b1f7`。涉及 Samples 的 SimpleTaskSystem 恢复演练、主仓指南和验收记录。实测组合为原版 .NET 8 / ABP 9.1.0、.NET 10 / 公开 R5 v10.5.4 及隔离 SQL Server 2022。
