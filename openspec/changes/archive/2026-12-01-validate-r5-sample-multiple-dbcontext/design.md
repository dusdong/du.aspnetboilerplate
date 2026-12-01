# Design

## Context

当前主仓 `1f1780c38cd7fa02e35d1e2bf8f1c5ed30852f89` 的 Samples gitlink 为 `128c1ffa785b929fc61f710f8f6f01b25802084c`。该提交和上游 `e53d60895d354eb066c39d73c9e38c0c133fc69b` 的 `MultipleDbContextEfCoreDemo` 目录树均为 `29cfc21458f01e2ec94e02d2245f76bd1e491f9b`。项目声明 `net8.0`、ABP `9.3.0` 和 EF Core SQL Server `8.0.7`，运行版本仍需实测。 [样例 README](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/README.md) · [样例验证指南](../../../../docs/validation/samples.md#四首批候选一multipledbcontextefcoredemo)

`MultipleDbContextEfCoreDemoEntityFrameworkModule` 注册两个上下文，分别映射 `Persons` 和 `Courses`。两个 Configurer 都支持连接字符串及已有连接。通用仓储由 ABP 注册，样例自定义仓储基类固定到首个上下文。现有 Application 项目没有 `Person` 或 `Course` 应用服务。`Second` 由次库设计时工厂和 `CustomSecondDbMigrator` 显式读取。样例运行期只初始化默认连接字符串，源码未发现普通仓储按上下文选择 `Second` 的解析器。这一差异以原版实跑为准。现有应用测试替换上下文注册并用 InMemory Provider，覆盖用户与会话等场景。

## Goals / Non-Goals

- 通过样例正常注册、仓储和真实 SQL Server，形成可复跑的对照、目标结果及 SQL 证据。
- 保持样例模型、迁移 ID 和种子入口的历史延续。专项入口覆盖 DB-01 至 DB-04 以及单库成功提交和独立读回。异常回滚、跨库事务、多租户及其他 Provider 的矩阵留给后续专项。

## Decisions

### 固定两份消费输入

先核对既有 Samples 工作树与固定树一致，用未修改的样例构建并运行 Migrator，按需用定向入口加载原模块，观察首跑、仓储选库、已有连接和重跑。若原版 `Course` 经普通仓储无法写入 `Second`，记录实际上下文、数据库和异常，继续收集可用的迁移、种子及连接证据。先保存原版结果，再在同一工作树改造 R5 入口。若原版构建需要隔离输入，可用 `git archive` 从固定提交导出临时验收源码。原版和目标各用独立的测试库对。

目标使用样例的 Core、Application、EntityFrameworkCore 和 Migrator，以及加载实际 Application 和 EF 模块的精简定向入口。框架依赖从 `nuget.org` 空全局包缓存和空 HTTP 缓存还原。`Du.Abp.AutoMapper [10.5.2]`、`Du.Abp.ZeroCore.EntityFrameworkCore [10.5.1]` 与 Migrator 的 `Du.Abp.Castle.Log4Net [10.5.1]` 对应原项目的直接引用。传递框架闭包核对 `Du.Abp`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore` 的 `10.5.1` 以及映射引擎两包 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。EF Core SQL Server 固定为 `10.0.15`，核对 EF Core 运行组件和实际解析的 `Microsoft.Data.SqlClient`。首次运行优先沿用官方消费指南的 SDK `10.0.404` 和现有独立 SQL Server 2022 测试实例，记录实测运行时、系统架构及数据库版本。 [R5 公开发行与校验附件](../../../../docs/maintenance/r5-public-release.md) · [公开依赖参考表](../../../../docs/maintenance/r5-public-patch-dependencies.tsv)

保留各入口的 `project.assets.json` 与 `.deps.json` 作为对账依据。由实际下载的包、公开清单的 SHA-256、所选资产及加载路径核对 DLL 摘要、程序集全名、版本及目标框架，区分运行资产与设计时依赖。仅验证实际使用的包。框架资产通过包取得，样例自身沿用项目引用。

### 从样例正常 DI 入口验证路由和连接

先用目标公开包和样例的正常 DI，从容器解析 `IRepository<Person>` 与 `IRepository<Course>`。将每种实体放在独立的写入工作单元中，按实际上下文、唯一标记、生成的 ID 和目标库检查提交。随后在新作用域使用同一仓储读回，并用独立 SQL 连接从两个方向检查库名、表归属和数据。若实测仓储未路由到预期数据库，记录证据，在 Samples 工作树修正对应的连接选择并复测。按上下文区分连接时复用 ABP 已提供的上下文类型信息，保留默认连接和其余解析语义。

使用容器取得 `IDbContextResolver`，分别让两个正常注册的上下文接收指向相应库的外部已打开连接。以对象同一性、实际查询的库名、释放上下文后的连接状态、调用方再查询及主动释放来核对复用和所有权。连接字符串路径记录各自的实际库名和连接关闭情况。两条路径使用同一套注册与 SQL Server Provider，外部连接验证独立于工作单元分库验证，避免把两个库的连接混为一个共享事务。

### 在迁移后的同一对库核对业务写入

为每轮预置两个名称可区分的空库，确认 `ConnectionStrings__Default` 和 `ConnectionStrings__Second` 分别指向这两个库。构建后在包含 `log4net.config` 的 Migrator 输出目录运行 `dotnet MultipleDbContextEfCoreDemo.Migrator.dll -q`。原入口通过 `AbpZeroDbMigrator.CreateOrMigrateForHost(SeedHelper.SeedHostDb)` 运行 Default 迁移和种子，通过 `CustomSecondDbMigrator.CreateOrMigrate()` 运行 Second 迁移，次库无独立种子入口。专用库没有额外的独立租户库配置。

首跑前记录空库，首跑后逐库对照完整迁移 ID 清单。固定源码中 Default 有 29 条并以 `20240806111637_Added_Person_Entity` 结束，Second 只有 `20240806111703_Added_Course_Entity`。检查宿主和默认租户初始化的非机密键、归属和计数，以及业务表初始行数。完成仓储写读后记录重跑前 SQL，再跑原 Migrator 并比较同库迁移、种子和业务记录。该顺序让全部业务检查使用真实迁移生成的结构。

## Risks / Trade-offs

- EF Core 升级可能暴露历史快照和当前模型的差异。若出现待迁移模型或历史迁移失败，保留上下文、失败的迁移与实际 SQL 诊断，核实差异后再决定最小兼容修正。保留历史迁移及其 ID，验收以实际 Migrator 和 SQL 结果为准。
- 进程退出码不足以判断两个库的状态。每次执行都按库保留 SQL 回执、运行命令、退出码和实际异常，对账后才登记通过。证据只保留脱敏后的连接目标和查询结果。

## Migration Plan

样例改动在同一既有 Samples 工作树完成，主仓登记输入和证据。复跑使用新建的空库对，重跑比较始终在同一对库中完成。若需要复核原版行为，可从固定 Samples 提交用 `git archive` 导出临时验收输入并按原版包图复验。数据库操作限于本轮专用测试库。
