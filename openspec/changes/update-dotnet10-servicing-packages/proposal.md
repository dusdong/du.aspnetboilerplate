# Proposal

## Why

**.NET 10 全体系 NuGet 服务补丁升级** 要交付一批能从干净环境安装、验证和整批回退的本地候选。生产沿用 `v10.5.4`。已授权本地实施、选版、制包与验收。分仓 Git 交付已获授权，正式发行仍须另行决定。

[上轮 4.2](../archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定)选择下一预发布验收。试用只证实两项 MVC 相关补丁变化。升级前经典仓有 SQL Server Provider `10.0.7`、Plastic 覆盖 `10.0.10`、EF Core `10.0.15` 和 MVC `10.0.16`。自研接入又改变了认证依赖。必须从实际入口核实改动及回退能力。

## What Changes

- [独立检出验收](../archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md)已满足当期源码前提。修改输入前接收开发仓保留清单，核两层 gitlink、原锁及实际可恢复性。仅 `aspire1` 和 `obs1` 的两项已裁定缺证按[原边界](specs/maintenance-release-review/spec.md)保留未验证。
- 从维护基线 `independent.2` 重算直接声明、条件覆盖、生成、测试与传递依赖。按入口选择冻结时适用的稳定 `10.0.x` 补丁，核对声明、还原、发布和进程实载。SDK、共享运行时及 Aspire 只记录实测版本。
- 为 Samples 和 Zero 增加显式本地候选选择。制备、发布、独立运行和 Aspire 按角色核同批来源与摘要，保留默认与历史选批行为。
- 新 Source 和新 Du 分别验证真实 OIDC、租户、权限、套餐及功能判断。同一 Du 候选分别从 `independent.2` 和 `z106.1` 升级，原路整批回切。两条路径独立验收，同库保留写入且各自两个备份可恢复。
- 综合验收在本变更内完成。下游真实项目试用、公开预发布、签后实物复验、稳定版晋级和生产采用分别决策。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 规定冻结依据、四个环节的核对、两层交付和验收范围。
- `zero-binary-consumption` 规定未公开框架候选的隔离制备、选批与历史组合恢复。
- `zero-template-runtime` 规定新候选的身份与业务回归，以及两条独立升级和回退路径。

## Impact

涉及发行仓验证器、经典框架十一包与扩展、Samples 维护模式及真实包消费者。授权开发环境还涉及 AbpCore、Zero 自研两件、模板六层、Web.Host、Migrator、Aspire 和 Utilities 选装。公开模板、独立映射库、Angular 和旧产品按实际依赖复核。保留 `10.5.x` 目标、公开 API 和历史回放。按入口验证 `net10.0` 的 SQLite 与 SQL Server 路径。平台支持按实测登记，见[设计](design.md)和[实施任务](tasks.md)。
