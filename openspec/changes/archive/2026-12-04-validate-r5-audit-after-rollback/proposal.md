# Proposal

## Why

管理员需要在业务回滚后查到失败原因。DB-05 证明了单库事务能够回滚，旧审计列实测证明了成功调用能写入审计。两者还缺少一次对同一失败调用的独立 SQL 对账。

## What Changes

- 在双库样例的 Default 库，经同一受审计的代理方法分别执行成功和目标异常两次写入。
- 对照事务内读数、调用方结果与新连接读到的业务行和审计行。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加业务提交或回滚后审计可追溯的消费要求。

## Impact

起点为主仓 `221f375`、Samples `948320f5`。涉及 `MultipleDbContextEfCoreDemo` 的 Probe、复跑入口、样例指南和主仓证据。验收范围为现有公开 R5 `v10.5.4`、`net10.0`、EF Core SQL Server `10.0.15` 和 Default 单库。
