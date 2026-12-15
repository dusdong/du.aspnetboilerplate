# AbpCore 分仓与 Plastic 后端的私有 NuGet 方案

本文保留 Plastic 历史分仓与复建约定。后续开发见[统一源码方案](unified-framework-source.md)。

本次采用方为 `Plastic-Crm/Plastic-Crm.AbpCore`。目标是在无 `AbpCore/` 和 `AbpZeroTemplateCore/` 两个源码目录的检出中构建、测试并打包 Plastic 后端。2026-12-12 的交付范围是本机候选。[本机验收记录](abpcore-zero-nuget-run.md) · [OpenSpec 设计](../../openspec/changes/archive/2026-12-12-split-abpcore-and-package-zero/design.md) · [实施任务](../../openspec/changes/archive/2026-12-12-split-abpcore-and-package-zero/tasks.md)

## 仓库与依赖

| 主源 | 职责 | 对外产物 |
| --- | --- | --- |
| GitHub `dusdong/du.aspnetboilerplate` | 源码组合、OpenSpec、版本兼容和验收证据 | 维护清单与指南 |
| GitHub `dusdong/aspnetboilerplate` | 原库补丁、具备公开条件的新模块。同库内保留独立项目 | 可单独安装的 `Du.Abp.*`，包名变化保留原 DLL 与类型身份 |
| 私有 Zero 模板仓 | 模板领域、契约、应用层、EF、Web 入口和 Migrator | 六个私有 `Du.Abp.ZeroTemplate.*` 库；原厂组件以官方二进制依赖 |
| 私有 Utilities 仓 | 可选产品工具、附件、预览、ETL 和审计 | 按组件发布私有 NuGet，只需客户端的应用可单独还原 |
| 原 AbpCore 仓 | 保留既有产品线和未完成公开交接的源码 | 保留旧产品固定输入及未交接模块的生产入口。下列两项可观测性扩展的旧版仅供恢复 |

**目前需要在 GitHub 新建的仓库数为零。** 维护方若今后选择 GitHub 托管闭源产品，才需要决定两个私仓迁移或镜像的主源与访问范围。默认的公开主仓检出只关联公开子仓。依赖方向为 Plastic → Utilities → Zero 模板 → 公共框架；每个组件只引用实际需要的下层。经典开源的 `Abp.Zero.Common` 与商业模板和原厂组件分别登记。

## 固定输入与消费边界

| 输入 | 固定提交或版本 |
| --- | --- |
| Plastic 聚合仓 / 后端 | `64d6f469c8970e3a9ea3c5c359789427ce450e25` / `704cfbfed6f044875c2510fb0a81dae7e159b046` |
| AbpCore / AbpZeroTemplateCore | `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` / `e5b1c9b9e820792d5a2007fbaabda0caea1e24e2` |
| DuckDB / Parquet | `f36db3d164e48b7ff5c6ecf39cde6ec0eaa4a70f` / `d424dc3f59e3d0b71ff6912a5838e75dbf3a8047` |
| 经典 ABP / SqlSugar 源码 | `c1123879eac67813ef81f6b2807f80d0e7983cb7` / `f07da6679482143b7dcb81f37c351489f4b2a8e3` |
| 微信 / Learun | `e52c8d07f93f13e2e056dd02790d24f2d8179150` / `26afa891e8b80d8743788bdd7a588309aa575171` |
| 原栈与 Du 线 | 原栈 ABP 10.5.0，Plastic 候选 `0.2.0-preview.1`。Du 底座采用 10.5.4 组合，Plastic 候选 `0.2.0-preview.2`。两线均保留 AutoMapper 16.2.0、Collection 13.0.0 和 SqlSugarCore 5.1.4.216 |

Zero 的两条 Plastic 候选都从 `e5b1c9b9e820792d5a2007fbaabda0caea1e24e2` 叠加私有制包改造生产。模板仓另有 `9483371c0cdaf163bacbe486b812ecf1936e26ee` 维护基线，声明 ABP 10.5.1 和 Microsoft .NET 10 维护依赖 10.0.15。它使用独立源码和试制版本复验。两条 Plastic 候选继续使用表中的提交与版本。私有制包入口见模板仓的 `packaging/README.md`。[10.5.1 复验范围](abpcore-zero-nuget-run.md#zero-1051-独立复验)

按工程绝对路径递归遍历静态 ProjectReference 并去重。条件引用、最终包版本与 RID 另用还原图和发布产物核对。

| 入口 | 总工程 | 其中 AbpCore / Zero |
| --- | ---: | ---: |
| AbpZeroTemplate.Web.Core | 13 | 5 / 8，包含两项原厂工程 |
| Plastic.Crm.Web.Host | 39 | 18 / 8 |
| Plastic.Crm.Tests | 27 | 13 / 3 |
| Plastic.Crm.IntegrationTests | 28 | 13 / 4 |

## 34 个 AbpCore 工程的归属

| 类别 | 工程，每项只列一次 | 维护与发行决定 |
| --- | --- | --- |
| 经典原库、派生及历史兼容线，4 项 | `Abp.Dapper`、`Abp.AutoMapper`、`DapperExtensions`、`Abp.Web.Api` | Dapper 补丁回经典仓。Plastic 专用映射适配器保留原 DLL，单列包 ID 与引擎范围。独立第三方派生库保留来源和程序集，传统 Web API 等实际 Windows/net48 采用方 |
| 首批通用扩展，4 项 | `Abp.Extension`、`Abp.Web.Extension`、`Abp.SqlSugar`、`Abp.Infrastructure` | 各自为可选包。该批 Abp.Extension 含 CommonHelper，按私有来源生产，依赖它的组合未据此证明可从纯公共源安装。新线已按维护方确认的范围移交源码，尚未公开发行 |
| Plastic 追加候选中的可观测性模块，2 项 | `Abp.OpenTelemetry`、`Abp.Serilog` | 旧版按本页固定输入恢复。新版源码已交付经典仓，只从两个独立工程制备本机候选，未公开发包。原七项历史范围不变。[逐项来源与阻断条件](framework-observability.md) |
| Plastic 业务入口其余追加候选，5 项 | `Abp.Storage.Abstractions`、`Abp.Storage.Local`、`Abp.Storage.Minio`、`Abp.Storage`、`Abp.Nopi` | 先按固定输入本机制包。BlobStoring 和当前 Storage 的容器、URL 及私有读取契约分别验证。NPOI 沿用 Plastic 的组织许可与平台验收约定 |
| 后续可选公共候选，4 项 | `Abp.Console`、`Abp.Message`、`Abp.Message.EasyNetQ`、`Abp.Message.RabbitMQ` | 随采用方复验目标框架。EasyNetQ 原有包标识和程序集名不同，交接时分别登记 |
| 冻结旧线，2 项 | `Abp.Monitor.Profiler`、`Abp.WebApiPlus` | 使用旧 .NET Framework；由实际旧宿主决定是否移入历史线 |
| 私有 Utilities 同族，9 项 | `Abp.Utilities.Attachment`、`Abp.Utilities.FileViewer`、`Abp.Utilities.WebService`、`Abp.Utilities.WebClient`、`Abp.Utilities.Image`、`Abp.Utilities.ExcelCake`、`Abp.Utilities.Pay`、`Abp.Utilities.JPush`、`Abp.Utilities.Sms.Interface` | 前四项在 Plastic Host 图中。附件与预览需保留私有文件读取和归档文件名处理；WebService 使用模板用户/租户类型。按组件声明依赖 |
| 私有 Utilities 的 ETL、审计及工作流，4 项 | `Abp.Auditing`、`Abp.ETL`、`Abp.ETL.Auditing`、`Abp.WorkflowCore` | Plastic Host 通过 Auditing 使用 ETL。DuckDB 与 Parquet 按实际固定提交提供；ETL.Auditing 和支付均未进入该宿主 |

### 合并原库的决定

- `Abp.Dapper` 两种实现都提供 Abp.Dapper.dll。经典仓接收三参、四参同步 Execute 、末参为超时的四参异步重载，以及同时带超时、取消令牌的五参异步重载。保留经典单参 Insert，另提供 Plastic 的双参显式标识插入。SQL Server 上的预编译调用和事务结果见[独立原库验收](abpcore-zero-nuget-run.md#独立原库验收)。历史分页及其他方言仍按各自采用方验收。
- `DapperExtensions` 在产品中是独立 DLL，经典 Dapper 内置的 `Abp.Dapper_Extensions` 处于另一命名空间。候选可单独构建。公开接收需查清独立第三方版本、本地异步文件和应附的通知。
- `Abp.Web.Api` 现存于历史链，现代经典仓已移除 System.Web 项目。Area 路由、日期绑定与授权行为须在真实传统 Web API 宿主上验收。Plastic 的现代 API 不需要引入该项目。[上游移除记录](https://github.com/aspnetboilerplate/aspnetboilerplate/commit/f14addc4297e9c7a2b1d21f61259bb65fcf5285d)
- `Abp.AutoMapper` 有 Plastic 既有的 MIT 来源记录和面向新引擎的配置构造器。使用候选 `Du.Abp.Plastic.AutoMapper`，程序集仍叫 Abp.AutoMapper.dll。与公共仓中面向其他引擎版本的同名程序集分别验收，每个运行图只能加载一个提供方。

### 私有模板的包边界

六包分别为 `Core.Shared`、`Application.Shared`、`Core`、`EntityFrameworkCore`、`Application`、`Web.Core`。契约消费者安装 Shared 层，宿主安装 Web.Core。维护者检查真实 nupkg 的依赖、DLL、资源、编译授权视图和多语言内容。私有消费包排除 C# 源码、可取回私有源码的调试材料和宿主配置。商业组件和符号仍遵循各自的授权渠道。部署应用的配置、业务模型与数据库操作归 Plastic。

## 实施与验收

1. 在生产仓用固定输入生成候选。旧仓保留迁移时的提交，完成交接后由对应目标仓接收新修复。
2. 以原栈先跑源码对照，再在没有两个源码目录的消费副本，用独占包缓存还原测试和宿主。对照依赖、映射器、附件和实际发布程序集。
3. 单独验证 Du 线。八个额外经典集成用固定公开源码构建。原厂 5.1.0 包会引入原经典包；对默认和显式剪裁的结果分别验证，保留原厂二进制。变更体现在消费配置与本机证据中。
4. 运行 Plastic 的产品测试、带限定测试库名前缀的 SQL 集成及标准 win-x64 脚本。SQL Server 2012 克隆、真实 Windows Server、目标 Redis/Hangfire 和组织许可仍按产品既有治理流程验收。本任务的服务器、数据库与发布范围限于本机专用测试资源。
5. 源码模式通过原 solution 与 gitlink 恢复。远端 NuGet 发行暂缓，取得接收范围与发行授权后单独验收。
