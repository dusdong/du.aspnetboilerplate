# Proposal

## Why

DB-05 已证明两个库各自的提交与回滚。双库样例也启用了多租户，Default 库已有宿主和租户角色种子。消费者仍缺少公开 R5 包上通过角色服务读写时，默认租户过滤实际生效的业务与 SQL 对照。

## What Changes

- 在 Samples 的双库验收入口增加可单独运行的 DB-07 场景。固定宿主和两个共享 Default 库的测试租户，通过现有角色应用服务创建、查询、更新各自的角色。
- 用独立 SQL 对照角色归属、跨租户更新结果与最终值。在样例指南记录运行方法，在主仓按实测结果登记支持范围。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加公开 R5 双库样例在 Default 库验证角色租户隔离的要求。

## Impact

起点为主仓 `afc0004` 固定的 Samples `d291e7af`，沿用公开 `v10.5.4`、`net10.0`、EF Core SQL Server `10.0.15` 与专用 SQL Server。样例 Probe、验证脚本、README 和主仓验收页承载本次改动。结论限定于共享库中的 `Role` 及实际调用的服务入口。
