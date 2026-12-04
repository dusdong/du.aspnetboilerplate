# Proposal

## Why

SimpleTaskSystem 已实测恢复库连续补录一笔更新和一笔创建。若第一笔已落库、第二笔尚未提交就结束了补录，操作者需要确认重新登录后能辨认剩余工作，并避免重复执行第一笔。

## What Changes

- 在独立恢复库演练中，完成旧任务更新后结束第一段执行，保留现场。用新会话和重新读取的两库数据生成中间差异清单。
- 只执行中间清单中仍待创建的任务，保存三份只读清单及对应的 HTTP、SQL 读数，核对恢复侧整轮的实际写入次数和升级侧的停写快照。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `template-maintenance-package-consumption` 扩展 SimpleTaskSystem 从升级前备份补录任务的既有要求，加入更新已提交后的中断接续。

## Impact

范围为 Samples 的 SimpleTaskSystem 恢复演练、指南和主仓验收记录。复用原版 .NET 8 / ABP 9.1.0、公开 R5 v10.5.4 / .NET 10 和隔离 SQL Server 2022。
