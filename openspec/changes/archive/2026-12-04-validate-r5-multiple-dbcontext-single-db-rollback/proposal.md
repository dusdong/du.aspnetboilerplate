# Proposal

## Why

MultipleDbContextEfCoreDemo 已在公开 R5 包上验证 Person 和 Course 分别提交到各自的数据库。DB-05 还缺一段消费者可核验的证据：SQL Server 在事务内已经读到写入，业务随后抛错，工作单元释放后这条记录是否消失。[双库既有实测](../../../../docs/validation/samples.md#45-r5-公开包双库实测)

## What Changes

- 在 Samples 的现有 Probe 和 SQL 验收入口增加单库回滚验证。以各库的成功提交为对照，分别观察写入、事务内可见、预期异常和独立连接终读。
- 样例指南提供复跑步骤，主仓登记固定输入、四个场景的实际结果以及 Samples 交付提交。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加在公开 R5 双库样例中按库复验单个工作单元正常提交和异常回滚的要求。

## Impact

主仓规划基线 `b6a8b7e48bb6c397339c22a2bc89bf9a8ca6cca1` 固定 Samples `d501429f0552440ffd12f50c6fb3a4db77097119`。沿用 `R5Sample=true`、公开 `v10.5.4` 包组合、`net10.0`、EF Core SQL Server `10.0.15` 和已有 macOS ARM64／隔离 SQL Server 验收路径。实施涉及 Samples 的验收代码和说明、主仓规范与跨仓回执。DB-06 的跨库原子性及 DB-07 的多租户隔离各有独立条件。
