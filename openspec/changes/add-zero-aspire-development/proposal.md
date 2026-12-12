# Proposal

## Why

[现有验收](../archive/2026-12-12-integrate-private-zero-workspace/receipt.md)已经从源码和 Du 包启动真实后端，但每次验证后会关停进程。开发者需要在 Rider 中一次启动可持续调试的环境，让登录和授权查询命中当前模板源码，并能在隔离环境复现同一条请求链。

## What Changes

- 在私有 `abpzero.template` 增加后端专用 `AbpZeroTemplate.slnx` 和 `AbpZeroTemplate.AppHost`。Rider 与 CLI 共用一份资源定义。首轮支持范围以 macOS ARM64 上实测的 .NET 10、Aspire、Rider、Docker 组合为准。
- 让 AppHost 管理本机 SQL Server、Redis、一次性建库准备、原有 Migrator 和 Web.Host。先确认连接归属，迁移成功后才开放 API。保留独立启动和现有脚本的行为。
- 默认开发环境跨重启保留专用库，显式隔离运行每轮创建独立资源。用真实登录和授权查询验收源码断点，另用干净发布的 Du 双入口复验包消费及恢复。
- 在主仓登记通过验收的模板提交、准入条件和脱敏证据。现行固定版本继续可用，实施前不提前更新锁定值。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `zero-template-runtime` — 增加可选的 Aspire 本地编排、配置与资源隔离、Rider 调试以及对编排实例的消费验收。保留已有独立发布、授权和恢复要求。

## Impact

- **私仓**负责启动工程、开发配置、测试与操作指南。源码仍取同级 AbpCore 的五个项目。Du 使用现有经典框架集成包、扩展及六层模板包，单独记录候选批次。工具依赖只属于开发入口。
- **主仓**维护 [工作区指南](../../../docs/maintenance/zero-workspace.md)、本变更与组合版本。六个公开子模块、公开构建、CI、NuGet 身份和原厂授权保持原状。无需新增仓库、私有 gitlink、Utilities 或业务产品。
- **范围**限经典 ASP.NET Boilerplate 后端本机开发。不涉及前端、MVC、MAUI、生产部署、远端发布或仓库可见性。Aspire 17 与 `net10.0`、SQL Server/Redis 集成及 Rider 联调能力需通过 P0 和 P5 实测。

[技术设计](design.md) · [验收场景](specs/zero-template-runtime/spec.md) · [分阶段实施清单](tasks.md)
