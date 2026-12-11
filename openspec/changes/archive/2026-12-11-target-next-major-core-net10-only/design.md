# 从双目标核心迁到 .NET 10 单目标核心

## Context

维护者在 2026-12-08 确认所维护的应用已无 .NET 9 部署。公开下载者的宿主分布未知。基线为框架 `4ee958b9`，普通源码项目保持 `Abp.*` 身份，发行包使用 `Du.*`。公开 `v10.5.4` 组合的五个核心包均有双目标，六个框架模块只有 `net9.0` 资产，另两个独立映射包只有 `net8.0` 资产。[签后包成员与依赖](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json) · [两代 API 差异](../../../../docs/maintenance/r1-dotnet10-runtime-migration.md#还原与程序集)

下表来自该框架提交下已跟踪的 `src/`、`test/` 项目文件，按显式 `TargetFramework=net9.0` 及直接指向五个核心之一的 `ProjectReference` 筛选，每个项目计一次。这 23 个直接调用方用于开始盘点。条件引用在打包时可能切换为包引用，传递调用方、测试基座和导入的属性须按实际构建模式补齐。

| 范围 | 直接调用方 |
| --- | --- |
| Web 集成（3） | `Abp.AspNetCore.OData`、`Abp.AspNetCore.OpenIddict`、`Abp.AspNetCore.SignalR` |
| 持久化、缓存与查询（8） | `Abp.BlobStoring`、`Abp.Dapper`、`Abp.EntityFramework`、`Abp.FluentMigrator`、`Abp.MemoryDb`、`Abp.MongoDB`、`Abp.NHibernate`、`Abp.RedisCache` |
| 模块与扩展（9） | `Abp.AutoMapper`、`Abp.Castle.Log4Net`、`Abp.HangFire`、`Abp.HangFire.AspNetCore`、`Abp.HtmlSanitizer`、`Abp.MailKit`、`Abp.Quartz`、`Abp.Zero.Common`、`Abp.ZeroCore.EntityFrameworkCore` |
| 测试与示例（3） | `Abp.EntityFrameworkCore.Dapper.Tests`、`AbpAspNetCoreDemo.PlugIn`、`AbpAspNetCoreDemo` |

### 实施采用的项目范围

1.2 已从实际求值图补齐上表。默认解 61 个项目中有五个核心、29 个直接调用方、26 个间接调用方和独立的 `Abp.Web.Resources`。解外的 `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 经 `Abp.ZeroCore.EntityFrameworkCore` 引用核心，须单独还原和构建。解外独立的 `Abp.EntityFrameworkCore.EFPlus.Tests` 沿用原范围。[逐项目盘点](inventory.md#源码反向闭包) · [各目标的引用路径](reference-graphs.json)

五个核心以外的 56 个受影响项目中，50 个只有 `net9.0`，四个需收敛双目标，两个已有 `net10.0`。以图中每个项目的实际目标决定修改或重建。独立资源项目仍随默认解构建，其 `net9.0` 引用包需求和新主版本五个核心的产物分别核对。

## Goals / Non-Goals

主仓负责组合、消费验证与迁移说明，框架子仓负责源码和制包。结束条件为新主版本候选可从干净环境构建和消费，旧线可从自己的固定输入复现。独立引擎、Collection、Angular 和固定模板的默认源码目标各按原有发行线处理。此次验收止于候选包和本地交付记录，公开发布、现场部署与 R6 架构演进另行安排。

## Decisions

1. **按依赖图迁移。** 在候选副本求值五个核心、默认 `Abp.sln`、制包模式及代表应用。沿新核心的反向引用链迁移模块和测试，再收敛核心 TFM 与专属条件编译。例如 `Abp.ZeroCore.EntityFrameworkCore` 直接引用 EF Core 核心，`Abp.ZeroCore` 通过 `Abp.Zero.Common` 间接依赖核心。只改五个项目会留下无法还原的中间节点。默认解中的项目须通过原构建入口，区分“需要重建”和“需要发包”。
2. **以已交付的 .NET 10 行为作为 API 对照。** 对照程序集身份、公共和受保护 API、资源和代表性调用。EF Core 保留 .NET 10 已采用的查询编译签名和 `Action<UpdateSettersBuilder<TEntity>>` 批量更新签名。移除旧目标及其专属分支后，复核 SQLite 查询过滤、租户隔离和旧式调用迁移说明。[R1 兼容与业务回归](../../../../docs/maintenance/r1-dotnet10-runtime-migration.md)
3. **独立维护发行线。** 在新主版本候选上制包。历史候选脚本、公开包和 R0/R1 复跑按原提交取件。对现行六个单目标框架模块分别检查内部精确依赖；Samples 需要的适配器、Module Zero、Log4Net 等若锁在旧核心，须以匹配新核心的候选组合重建。独立映射包是否沿用由包约束和映射消费结果决定。发行版号、来源与各内部边在制包前登记。
4. **将新候选验收与 R5 历史交接分开。** A、B、C 验的是已发布的 `10.5.x` 材料。新主版本从自己的空缓存对照五包及符号包，并分别构建代表应用两入口。用精确版本和来源约束防止缓存、包回退或旧版 DLL 使检查假通过。

### 既有入口如何接续

| 入口 | 已登记的约束 | 本次候选的处理 |
| --- | --- | --- |
| 框架默认解与 Windows | 框架 `.github/workflows/build-and-test.yml` 由 PR 触发，当前检查两代共享运行时和五个核心的双目标输出。 | 在候选副本调整工作流与构建说明。核对实际目标集、五份 Release DLL 和默认解 TRX，保留所需的构建引用包。可用同树的获准 Windows 节点取证。记录实际检出树与候选树，PR 合并树有差异时先核实影响。[原 Windows 验收](../../../../docs/maintenance/r1-dotnet10-runtime-migration.md#windowsgithub-与交付) |
| 框架制包 | `nupkg/pack-r2-candidates.sh` 限定 R2 预发布版本，`nupkg/pack-r4.sh` 和 `r4-candidate.props` 固定了历史版本及依赖。 | 保留普通源码身份，显式选择新主版本制包。五核心可独立产出，六个配套模块按依赖顺序消费同批实包。旧线从冻结输入复现。[候选版本与逐包约束](candidate-mapping.json) |
| 主仓最小后端 | `eng/r2_verify.py` 和 `eng/r2_packages.py` 按 R1 对照验两个目标。R2 五包有四条内部依赖，公开 R5 和本次映射另有 `Du.Abp.AspNetCore → Du.Abp`。 | 复用 [最小后端](../../../../validation/minimal-backend/README.md) 的请求与事务检查。按发行线选目标、API 对照和预期边。候选五包的五条边均锁定本批精确版本；缺少额外直连时，即使仍能经 Web.Common 解析到核心，也应指出缺边。[历史 R2](../../../../docs/maintenance/r2-core-package-consumption.md) · [签后图](inventory.md#samples-还原及包边) |
| Samples 两入口 | `R5Sample=true` 选择已有精确版本。主仓 `eng/r5-samples-runtime/net10-input.json` 固定两份旧发布物。 | 在独立副本按映射替换 Core、Web.Core、Host 和 Migrator 的直接引用。分别核对候选包与进程实载。旧发布物用于起点与回切，单入口测试的合成种子备份不能证明升级前业务已可恢复。[历史复跑](../../../../eng/r5-samples-runtime/README.md) |

### 并行准备和结果复用

框架源码、Windows 验收、制包、主仓消费者和 Samples 可按[任务表](tasks.md#批量派发与接续)并行准备。2.1 汇总框架项目、公共构建属性、候选工作流和制包入口，固定供 2.2 与 3.1 使用的同一棵源码树。各项验证使用独立副本和输出目录。主仓统一登记候选提交、树、包版本、来源和摘要。各验收者按此取件，保留各自的命令、环境、退出码和可复核原件。

候选代码或构建属性变化时，对比前后输入，重跑受影响的源码验证。候选包重制后按实际摘要重新核对其下游消费和回切证据。若只补齐同一输入的 Windows 回执，已核对的同批消费结果可以沿用。缺件时交接已完成范围、缺件与恢复执行的入口。

## Risks / Trade-offs

- 默认解、显式制包属性和 Samples 的还原图可能选择不同依赖。实施时分别记录每条受影响的直接或传递边、预期版本和选中的文件，保留普通源码构建及 Windows 默认解回归。
- 旧目标的负向还原可能因缺包而失败。用同一工具链先证明候选可供 .NET 10 项目还原，再在 .NET 9 精确引用同一候选，核对失败确由 TFM 不兼容造成，同时以旧包还原成功作为对照。

## Migration Plan

对正在使用 `10.5.x` 的 .NET 10 应用，封存当前 Host、Migrator、包清单、配置和经验证的数据库恢复点。用独立副本升级所有受影响的框架引用并发布，在隔离库先运行候选 Migrator，再用 Host 读回原业务键，核对租户、用户和实载程序集。回切演练使用上一套已验的 `10.5.x` **.NET 10** 发布物；先确认候选迁移后的库可被旧入口读取。如果需要从恢复点恢复，验证可读性并记录将失去的后续写入。保留实例、宿主、Provider 和实际运行结果后再声明适用范围。[既有同库接续与恢复方法](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执)

在旧应用中写入业务键 K1，备份后恢复到独立验证库，核实 K1 可读。候选接续原隔离库后，先读 K1，再写入并核实 K2。回切时用旧应用和独立 SQL 分别查 K1、K2，登记实际连接的库、迁移记录和两键去向。若回切依赖升级前备份，恢复到另一隔离库并说明 K2 的处置。原候选库保留到对账结束。
