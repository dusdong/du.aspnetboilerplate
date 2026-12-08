# 从双目标核心迁到 .NET 10 单目标核心

## Context

维护者在 2026-12-08 确认所维护的应用已无 .NET 9 部署。公开下载者的宿主分布未知。基线为框架 `4ee958b9`，普通源码项目保持 `Abp.*` 身份，发行包使用 `Du.*`。公开 `v10.5.4` 组合的五个核心包均有双目标，六个框架模块只有 `net9.0` 资产，另两个独立映射包只有 `net8.0` 资产。[签后包成员与依赖](../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json) · [两代 API 差异](../../../docs/maintenance/r1-dotnet10-runtime-migration.md#还原与程序集)

下表来自该框架提交下已跟踪的 `src/`、`test/` 项目文件，按显式 `TargetFramework=net9.0` 及直接指向五个核心之一的 `ProjectReference` 筛选，每个项目计一次。这 23 个直接调用方用于开始盘点。条件引用在打包时可能切换为包引用，传递调用方、测试基座和导入的属性须按实际构建模式补齐。

| 范围 | 直接调用方 |
| --- | --- |
| Web 集成（3） | `Abp.AspNetCore.OData`、`Abp.AspNetCore.OpenIddict`、`Abp.AspNetCore.SignalR` |
| 持久化、缓存与查询（8） | `Abp.BlobStoring`、`Abp.Dapper`、`Abp.EntityFramework`、`Abp.FluentMigrator`、`Abp.MemoryDb`、`Abp.MongoDB`、`Abp.NHibernate`、`Abp.RedisCache` |
| 模块与扩展（9） | `Abp.AutoMapper`、`Abp.Castle.Log4Net`、`Abp.HangFire`、`Abp.HangFire.AspNetCore`、`Abp.HtmlSanitizer`、`Abp.MailKit`、`Abp.Quartz`、`Abp.Zero.Common`、`Abp.ZeroCore.EntityFrameworkCore` |
| 测试与示例（3） | `Abp.EntityFrameworkCore.Dapper.Tests`、`AbpAspNetCoreDemo.PlugIn`、`AbpAspNetCoreDemo` |

## Goals / Non-Goals

主仓负责组合、消费验证与迁移说明，框架子仓负责源码和制包。结束条件为新主版本候选可从干净环境构建和消费，旧线可从自己的固定输入复现。独立引擎、Collection、Angular 和固定模板的默认源码目标各按原有发行线处理。此次验收止于候选包和本地交付记录，公开发布、现场部署与 R6 架构演进另行安排。

## Decisions

1. **按依赖图迁移。** 在候选副本求值五个核心、默认 `Abp.sln`、制包模式及代表应用。沿新核心的反向引用链迁移模块和测试，再收敛核心 TFM 与专属条件编译。例如 `Abp.ZeroCore.EntityFrameworkCore` 直接引用 EF Core 核心，`Abp.ZeroCore` 通过 `Abp.Zero.Common` 间接依赖核心。只改五个项目会留下无法还原的中间节点。默认解中的项目须通过原构建入口，区分“需要重建”和“需要发包”。
2. **以已交付的 .NET 10 行为作为 API 对照。** 对照程序集身份、公共和受保护 API、资源和代表性调用。EF Core 保留 .NET 10 已采用的查询编译签名和 `Action<UpdateSettersBuilder<TEntity>>` 批量更新签名。移除旧目标及其专属分支后，复核 SQLite 查询过滤、租户隔离和旧式调用迁移说明。[R1 兼容与业务回归](../../../docs/maintenance/r1-dotnet10-runtime-migration.md)
3. **独立维护发行线。** 在新主版本候选上制包。历史候选脚本、公开包和 R0/R1 复跑按原提交取件。对现行六个单目标框架模块分别检查内部精确依赖；Samples 需要的适配器、Module Zero、Log4Net 等若锁在旧核心，须以匹配新核心的候选组合重建。独立映射包是否沿用由包约束和映射消费结果决定。发行版号、来源与各内部边在制包前登记。
4. **将新候选验收与 R5 历史交接分开。** A、B、C 验的是已发布的 `10.5.x` 材料。新主版本从自己的空缓存对照五包及符号包，并分别构建代表应用两入口。用精确版本和来源约束防止缓存、包回退或旧版 DLL 使检查假通过。

## Risks / Trade-offs

- 默认解、显式制包属性和 Samples 的还原图可能选择不同依赖。实施时分别记录每条受影响的直接或传递边、预期版本和选中的文件，保留普通源码构建及 Windows 默认解回归。
- 旧目标的负向还原可能因缺包而失败。用同一工具链先证明候选可供 .NET 10 项目还原，再在 .NET 9 精确引用同一候选，核对失败确由 TFM 不兼容造成，同时以旧包还原成功作为对照。

## Migration Plan

对正在使用 `10.5.x` 的 .NET 10 应用，封存当前 Host、Migrator、包清单、配置和经验证的数据库恢复点。用独立副本升级所有受影响的框架引用并发布，在隔离库先运行候选 Migrator，再用 Host 读回原业务键，核对租户、用户和实载程序集。回切演练使用上一套已验的 `10.5.x` **.NET 10** 发布物；先确认候选迁移后的库可被旧入口读取。如果需要从恢复点恢复，验证可读性并记录将失去的后续写入。保留实例、宿主、Provider 和实际运行结果后再声明适用范围。[既有同库接续与恢复方法](../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执)
