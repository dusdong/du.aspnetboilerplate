# 从两代还原图追到 Samples 的数据库连接与认证查询

## Why

同角色包图比较显示，`Microsoft.Data.SqlClient` 在四个入口从 `5.1.6` 升至 `6.1.7`，`Microsoft.AspNetCore.Authentication.JwtBearer` 只在两个 Web.Host 从 `9.0.10` 升至 `10.0.15`。采用方需要知道如何从这样的差异选出复验对象，并判断运行的是哪个 DLL、请求是否到达预期数据库。12 月 7 日现场回执已证明当时的 SQL、同库迁移和备份恢复，12 月 8 日另有四份留存发布物，可直接核验这批发布物的 SQL 连接与 Bearer 认证行为。[包图比较回执](../archive/2026-12-08-compare-r5-consumer-restore-graphs/receipt.md#两组实测) · [前次现场回执](../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执)

## What Changes

- 新生产部署和常规维护以 .NET 10 LTS 为最低运行时。本轮优先完成 B 的 .NET 10 业务基线。A 对固定 .NET 9 源端一次取证，C 在两代原件齐备后复核。现行包线的 TFM 兼容和独立组件发行分别判断。[运行时支持政策](../../../docs/maintenance/r5-runtime-support-policy.md)
- 分代运行已归档交接的 Migrator 和 Web.Host。每代使用本轮专用隔离库，核对 SqlClient 的实际加载文件、迁移连接和 Host 授权查询的业务结果。
- 两个 Host 各用有效 Bearer 会话查询同租户业务键，再验证无凭据请求访问同一受保护接口时的拒绝结果。将当前进程实载的 JwtBearer 对上相应包成员。
- 在主仓交付采用方可复制的定向复验步骤、脱敏回执和离线对账方法，使接手人取得保管材料后能逐入口复核六项实载及其业务证据。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加生产宿主与维护包兼容范围的登记要求，并规定如何按实际包差异复核四个 Samples 入口的数据库连接及两个 Host 的认证查询。[稳定规范](../../specs/maintenance-release-review/spec.md)

## Impact

主仓基线 `8dcf0518`，消费项目为 Samples `19de4d9f` 的 SimpleTaskSystem。复用 SDK `10.0.404` 已发布的两代框架依赖产物、公开 R5 `v10.5.4` 组合、仓内观察器和既有隔离 SQL Server 流程。实测结论限本批发布物及实际登记的宿主。框架制包、Samples 源码改动、外部应用迁移和跨实例恢复均有各自的启动条件。[发布物来源](../archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [隔离实例与入口](../../../docs/maintenance/r5-site-runtime-replay.md#新建隔离实例并启动指定入口)
