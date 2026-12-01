# Design

## Context

回补依据为上游 #7223 合入后的 `dev` 提交 `a03ffc894799715ac87ef42140ec9014084c7dee`，在框架 fork 的 `dev` 基点 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 上移植。公开包 `Du.Abp.AspNetCore 10.5.1` 登记的生产源码为 `bed57726b56f6f9de5c2d82e8dbe55e0130bddd0`。18:16 审查已核对该实包的控制器、配置和 MVC 注册源码与生产树一致，并关联两代 Host 的历史实载。验收机原始记录见 `.git/r5-checkpoint-20261201/pass-03/`，其中 `consumption.json` 的 SHA-256 为 `36dd375a06d530842d499df9e93c62ee7117a252a735cb34af927920af2e6ec0`。[提案](proposal.md) · [18:16 增量复核](../../../../docs/maintenance/r5-public-patch-review.md#1816-增量复核)

| 证据 | 已核实的输入 |
| --- | --- |
| 框架组件 | `src/Abp.AspNetCore` 的模块注册 `IAbpAspNetCoreConfiguration`，并注册框架 MVC 部件。现有控制器有公开无参构造，`Load(string viewUrl)` 是公开 action。旧 Web Resources 的 AngularJS 集成仍会交由该 action 加载应用视图。 |
| 框架测试 | `test/Abp.AspNetCore.Tests/Abp.AspNetCore.Tests.csproj` 的目标为 `net10.0`，已有 MVC 测试宿主和应用视图资源。包项目自身同时构建 `net9.0`、`net10.0`。 |
| 冻结消费模板 | `2e9536872673a7ff1986a19e798c51684d16afe5`。其原始 Web.Core 直接引用 `Abp.AspNetCore 10.2.0`，当前模板 HEAD `870828ac916c8a7e56e320777a904232f9d64aca` 也保留这条原包引用。 |
| 精确约束来源 | 路径为 `aspnet-core/src/AbpCompanyName.AbpProjectName.Web.Core/AbpCompanyName.AbpProjectName.Web.Core.csproj`。R5 公开安装指南在「取得模板并固定引用」中执行转换。自动化消费入口 `eng/r5_template_consumer.py` 经 `eng/r3_template_net9_packages.py` 的 `project_changes` 读取冻结包版本，将原引用转换为 `Du.Abp.AspNetCore [10.5.1]`。`pass-03/consumption.json` 的 `aspNetCoreParentDependencies` 确认两个目标都由 Web.Core 引入此范围。 |

## Goals / Non-Goals

**Goals**

- 配置、MVC 行为、候选实物和四入口的证据可分别核对，并能追溯至同一个本地候选。
- 以正常 Razor 资源验证启用兼容和限制效果，保留可重复的组件回归。

**Non-Goals**

- 正式发版、发布及部署，现场入口暴露和 Razor 运行时编译设置审计，CVE-2026-56158 产品范围核查。
- 冻结模板的旧 AngularJS 派生改造、共享运行时升级、前端换包和数据库结构变更。

## Decisions

### 在原 action 边界应用宿主配置

保持公开无参构造和 `Load(string viewUrl)`。应用在既有的 `Startup.ConfigureServices`（或同等服务注册入口）调用公开的 `services.Configure<AbpAppViewOptions>(...)`，设置 `IsAppViewLoadingEnabled` 和 `AppViewAllowedPathPrefixes`。控制器从当前 MVC 请求的 `RequestServices` 读取同一宿主管理的 `IOptions<AbpAppViewOptions>.Value` 实例，因此应用注册的设置即为 action 使用的设置。

请求上下文或配置缺失，或者 `IsAppViewLoadingEnabled` 未有效设为 `true` 时，action 立即返回 HTTP 404。只有开关为 `true` 时才判断请求的视图。旧配置接口及其实现继续按现有注册和构造方式使用。直接沿用上游的必需构造依赖会改变既有构造、继承和激活契约，给原配置接口增加必需成员也会影响既有实现。

沿用上游本地 Razor 视图识别和目录前缀语义。先判断开关与路径，再形成视图结果。前缀按目录边界、区分大小写比较。空列表意味着无额外目录约束。非空列表先忽略空白项，仅含空白项时无任何允许目录。组件回归用本地正常视图名、无害内存资源和可观察的视图选取、渲染计数区分接受与拒绝。兼容检查覆盖普通 MVC 激活、旧配置实现，以及使用原公开构造或继承的已编译调用方。[核心包增量规范](specs/core-package-consumption/spec.md)

### 单独制包并使用沿用依赖

`src/Abp.AspNetCore/Abp.AspNetCore.csproj` 的普通 `PackageId`、`AssemblyName` 为 `Abp.AspNetCore`，`RootNamespace` 为 `Abp`，普通构建引用 `Abp.Web.Common` 项目。既有 `nupkg/r4-candidate.props` 在 `DuR4Pack` 下把项目引用映射为 `Du.` 包，默认版本为 `10.5.1`，核心包依赖使用裸版本。同一 props 的 `DuR5AutoMapperPack` 提供了限定项目单独换版本、保留旧依赖版本的范例。拟为 `Abp.AspNetCore` 增加独立显式模式，用唯一的本地预发行版本制包。两个 TFM 的包依赖组各自保留公开基线已有的依赖和版本范围。直接抬升通用打包版本会影响其他项目和引用边，重打全框架也会失去只改变一份产品包的消费对照。

公开签后包的两组实际 nuspec 均声明 `Du.Abp.Web.Common` 的裸版本 `10.5.1`，本地候选沿用这个最低版本约束。沿用 Web.Common 的两组对 `Du.Abp` 同样是裸版本 `10.5.1`。从空缓存还原冻结消费副本时，逐项核实两份沿用包均实际解析为登记的 `10.5.1`，对账归档和所选 DLL 摘要。本次换包新增的精确约束只用于该消费副本的 Web.Core → `Du.Abp.AspNetCore [候选版本]`。签后 `Du.Abp.AspNetCore 10.5.1` 归档 SHA-256 为 `3d96f4a90472e9f627b761a99f1ef38a84c14cf20a33432d362aabafb2226a22`。同目标对照中保留 Castle 依赖和 Microsoft MVC 两项依赖，后两项的公开 nuspec 版本分别为 `9.0.18`、`10.0.15`。执行时从新归档逐组重读实际值，核对所选 TFM、程序集与 API 兼容，并验证普通源码和原有打包模式。[公开主包与签后实物](../../../../docs/maintenance/r5-public-patch-review.md#主包与签后实物)

### 将候选约束应用到 R5 实际消费层

在固定提交隔离副本的 R5 版本输入和转换差异中，仅更新 Web.Core 的 `Du.Abp.AspNetCore` 精确约束以及候选来源。两代保留既有 R5 转换与运行时适配步骤，其他 R5 包沿用登记版本和实物。核对项目声明、四份 `project.assets.json`、实际源及原始依赖边，核对包成员到 Release 输出、两代 Host 的真实进程加载。仅替换输出 DLL 或给 Web.Host 顶层加范围都无法证明 Web.Core 使用了正确约束。冻结模板 Git 对象和历史公开指南保留原组合证据。[R5 公开安装与转换](../../../../docs/maintenance/r5-public-install.md#取得模板并固定引用) · [四入口原图](../../../../docs/maintenance/r5-public-patch-review.md#四入口的原始还原图) · [模板增量规范](specs/template-maintenance-package-consumption/spec.md)

## Risks / Trade-offs

- 旧业务若依赖 AngularJS 应用视图，缺省切换后会收到 404。交接指南给出宿主的启用、目录限制和正常视图验收，固定 Angular 模板的缺省运行与隔离启用分开记录。
- 历史加载清单能证明加载了 Razor 运行时编译组件。部署上该功能的有效设置和 MVC 入口实际暴露程度仍待核实。候选用已知的无害视图夹具验收，按实跑宿主与配置给出结论。[历史进程实载与本轮判断](../../../../docs/maintenance/r5-public-patch-review.md#1816-增量复核)
- `net9.0` 用于存量接续兼容，.NET 9 已结束服务。登记两代实际共享框架路径、版本与 Provider，按受测组合声明结果。CVE-2026-56158 的组件、版本区间和 RID 由独立服务公告记录接续。[CVE 范围记录](../../../../docs/maintenance/r5-public-patch-review.md#共享运行时与-cve-2026-56158)

## Migration Plan

用登记的固定模板、R5 沿用包、冻结 Angular 产物和独立空缓存生成两代 Release。先在专用空库完成新装，再选用已核对的恢复点或隔离接续库，运行对应 Migrator 并核对 SQL 实例、数据库身份、迁移历史及业务数据。保持固定前端，分别执行两代 Host 的真实登录和授权查询。默认保护先验收，显式启用只用于专用隔离 Host 的正规视图夹具。

切回公开 R4 或 R5 前，检查对应旧组合生效的宿主侧关闭或访问限制。两种公开组合共用旧 `Du.Abp.AspNetCore 10.5.1`，各用冻结包清单、独立隔离路径和已验证恢复点演练，记录候选阶段数据在同库回退后的读回结果、保护回执和对应包身份。主仓交接复跑入口、证据边界和消费者指南，正式版本及公开发布由后续授权决定。[公开包同库回退指南](../../../../docs/maintenance/r5-consumer-package-rollback.md)

## 归档交付

框架交付提交 `24eabea21ad51a7393a02d15ad3fa2218a727545` 的树与候选有效源码树 `818ee8d5d65f9f77db169f1278443de728f72cea` 一致。消费验收使用先前冻结的本地实包，运行编号为 `16155b2ccb7ea998`。实包摘要、验收范围、离线核验和历史实跑条件见候选指南。[候选消费指南](../../../../docs/maintenance/r5-app-view-protection.md#验收机原件与复跑)
