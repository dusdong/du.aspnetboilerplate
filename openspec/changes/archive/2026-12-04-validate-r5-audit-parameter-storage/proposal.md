# Proposal

## Why

双库样例曾因 R5 模型默认长度 4096 与历史列 `AbpAuditLogs.Parameters nvarchar(1024)` 不一致而首迁失败。样例已沿用 1024 并通过迁移。消费者还需要知道满长和超长参数经过真实审计存储后在旧列中留下什么。

## What Changes

- 在 `MultipleDbContextEfCoreDemo` 用公开 R5 和隔离 SQL Server 运行两次可关联的异步应用服务调用。
- 按序列化后的参数长度构造输入，用独立 SQL 连接逐行核对实际内容、长度和归属。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加 R5 审计参数在历史列边界的持久化要求。

## Impact

起点为主仓 `85c74c5` 固定的 Samples `d4e6c6c0`。涉及 Samples 验证入口和主仓样例页。结论限于 `net10.0`、现有公开 `v10.5.4` 组合及 Default SQL Server 历史表结构。
