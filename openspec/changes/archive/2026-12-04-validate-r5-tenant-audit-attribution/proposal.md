# Proposal

## Why

现有回滚审计在 Default 种子管理员名下取得成功与失败两条记录。DB-07 已能在共享 Default 库创建另一真实租户并取得两位管理员，可以据此验证审计行是否记在实际发起调用的租户和用户下。

## What Changes

- 在 MultipleDbContextEfCoreDemo 增加独立验收入口，两个租户的管理员各经同一受审方法成功写入一次、写入后抛错一次。
- 以每次调用的身份、标记、事务内读数与独立 SQL 结果核对四笔业务。用单行归属错误的快照副本检验诊断。
- 单独登记公开 R5 包、运行环境、Samples 输入和 SQL 回执，供维护者复跑。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption`：增加共享 Default 库两租户受审调用归属的消费要求。

## Impact

涉及 Samples 的双库探针、SQL 快照、核验入口和 README，以及主仓样例验收页。预定组合为 .NET 10、公开 R5 v10.5.4 和隔离 SQL Server 2022。结论限于该组合的审计写入归属。C 独立排期。
