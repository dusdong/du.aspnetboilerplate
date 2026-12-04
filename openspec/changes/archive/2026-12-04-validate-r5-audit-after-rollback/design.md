# Design

## Context

主仓 `221f375` 固定 Samples `948320f5`。DB-05 的 `Probe/Program.cs` 已能借仓储当前连接和事务读取 `dbo.Persons`。`Probe/AuditParameterProbe.cs` 已能以 Default 租户的种子管理员调用 Castle 代理并解析仓储型 `Abp.Auditing.AuditingStore`。框架异步审计拦截器在 `finally` 中调用 `SaveAsync`，审计助手以 `TransactionScopeOption.Suppress` 开工作单元保存。最终是否留下记录取决于真实代理、事务和数据库的组合。

## Goals / Non-Goals

本轮只验证 Default 单库上正常提交与目标异常两种业务结局。Second 仅随现有 Migrator 初始化。沿用 `R5Sample=true` 的 `net10.0`、两个 Core 直接引用和 Migrator 的 Log4Net 引用 `[10.5.4]`，以及 EF Core SQL Server `10.0.15`。依赖闭包及实载程序集依现有签后证据核对。

## Decisions

1. 使用样例验证项目中的受审计异步方法。每次调用由正常代理管理自己的事务工作单元。调用方以相同的已知租户和用户发起两次调用，每次标记不同。探针记录实际库、目标方法、工作单元和审计存储。保留已有参数边界和 DB-05 模式各自的复跑入口。
2. 方法内经普通仓储写入 Person，使写入在当前事务中实际发往 SQL Server，记录 ID。异常组用该事务的连接按 ID 和标记读到一行后再抛出带标记的预期异常。异常穿过代理后由调用方捕获，核对类型和标记。成功组正常返回写入的 ID。
3. 调用前核对两个新标记均为零行。调用结束后以独立连接查询 `dbo.Persons` 和 `dbo.AbpAuditLogs`，保留库名、查询行数及实际行值。业务行核对 ID 与标记，审计行核对参数中的标记、服务、方法、用户、租户和异常字段。成功记录无异常，失败记录的异常消息须能关联到该次调用。一个标记对应多条审计也记为失败。
4. A 可与 B 并行开发。正式 SQL 实测取含 B 下载修正的同一 Samples 候选，记录候选身份、包输入、各阶段退出码和结果。B 引用其中的公开输入回执。

## Risks / Trade-offs

仅凭调用结束后业务表零行，无法分辨回滚与从未写入。必须保留抛错前事务内的一行读数。若失败审计缺失或调用方异常被覆盖，保留事务内外 SQL、代理异常和存储类型，报告具体偏差。审计行须来自框架实际的审计写入。
