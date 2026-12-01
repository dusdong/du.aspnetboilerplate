# Proposal

## Why

`MultipleDbContextEfCoreDemo` 有两套 SQL Server 迁移和上下文注册，但现有样例证据只核对了源码。需要用 R5 公开包实测普通仓储的选库、已有连接的生命周期，以及实际 Migrator 重跑后的数据库状态。

## What Changes

- 固定 Samples 原样例的 `net8.0`、ABP `9.3.0` 基线，记录既有运行行为和选库结果。在独立空缓存中用公开包还原 `net10.0` 消费入口，核对解析图和运行时程序集来源。
- 通过样例的 ABP 模块和仓储验证 `Person` 写入并读回 `Default`，`Course` 写入并读回 `Second`。用 SQL 确认两库的数据归属，并实测两个上下文的连接字符串与已有 `DbConnection` 分支。
- 用样例 Migrator 在专用 SQL Server 库执行两套历史迁移。比较首跑、业务写入和重跑后的迁移历史、初始化数据与业务行。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加公开 R5 多 DbContext 样例的包消费、路由、连接和迁移验收要求。

## Impact

源码与定向验证位于 Samples 子仓的 `MultipleDbContextEfCoreDemo/aspnet-core`。主仓登记实际输入、命令、证据和兼容结论。运行目标为 `net10.0`、EF Core SQL Server `10.0.15` 和一个 SQL Server 实例。包输入来自 [R5 v10.5.2 公开发行](../../../../docs/maintenance/r5-public-release.md)的混合版本组合。首轮范围限定为这一个目标组合及原版对照，跨库原子性、多租户矩阵、其他 Provider、UI、拦截器与 AUTH-02 均在范围外。
