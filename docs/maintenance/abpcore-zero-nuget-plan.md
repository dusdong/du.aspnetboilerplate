# AbpCore 历史分仓与 NuGet 消费边界

2026-12-12 的分仓安排只适用于当时的本机候选。现行来源、统一映射与独立包见[统一源码方案](unified-framework-source.md)和[仓储与独立映射](dapper-web-resources.md)。历史输入和构建覆盖见发行仓 `0f6437847` 同路径原文。[本机验收记录](abpcore-zero-nuget-run.md)

## 仓库与依赖

| 主源 | 职责 | 对外产物 |
| --- | --- | --- |
| GitHub `dusdong/du.aspnetboilerplate` | 源码组合、OpenSpec、版本兼容和验收证据 | 维护清单与指南 |
| GitHub `dusdong/aspnetboilerplate` | 原库补丁、具备公开条件的新模块。同库内保留独立项目 | 可单独安装的 `Du.Abp.*`，包名变化保留原 DLL 与类型身份 |
| 私有 Zero 模板仓 | 模板领域、契约、应用层、EF、Web 入口和 Migrator | 六个私有 `Du.Abp.ZeroTemplate.*` 库；原厂组件以官方二进制依赖 |
| 私有 Utilities 仓 | 可选产品工具、附件、预览、ETL 和审计 | 按组件发布私有 NuGet，只需客户端的应用可单独还原 |
| 原 AbpCore 仓 | 保留既有产品线和未完成公开交接的源码 | 保留旧产品固定输入及未交接模块的生产入口。下列两项可观测性扩展的旧版仅供恢复 |

公开检出只关联公开子仓。应用可选装 Utilities，按需引用模板和框架。公共包不得反向引用业务工程、模板或 Utilities。经典开源的 `Abp.Zero.Common` 与商业模板和原厂组件分别登记。

## 固定输入与消费边界

原栈使用 ABP 10.5.0 与自有候选 `0.2.0-preview.1`，Du 线使用 10.5.4 组合与自有候选 `0.2.0-preview.2`。两线均保留 AutoMapper 16.2.0、Collection 13.0.0 和 SqlSugarCore 5.1.4.216。模板维护基线的 [10.5.1 复验](abpcore-zero-nuget-run.md#zero-1051-独立复验)另有独立输入。

按工程绝对路径递归遍历静态 ProjectReference 并去重。条件引用、最终包版本与 RID 另用还原图和发布产物核对。

## 34 个 AbpCore 工程的归属

| 类别 | 工程，每项只列一次 | 维护与发行决定 |
| --- | --- | --- |
| 经典原库、派生及历史兼容线，4 项 | `Abp.Dapper`、`Abp.AutoMapper`、`DapperExtensions`、`Abp.Web.Api` | Dapper 补丁回经典仓。历史专用映射适配器只随原锁恢复。独立第三方派生库保留来源和程序集，传统 Web API 等实际 Windows/net48 采用方 |
| 首批通用扩展，4 项 | `Abp.Extension`、`Abp.Web.Extension`、`Abp.SqlSugar`、`Abp.Infrastructure` | 各自为可选包。该批 Abp.Extension 含 CommonHelper，按私有来源生产，依赖它的组合未据此证明可从纯公共源安装。新线已按维护方确认的范围移交源码，尚未公开发行 |
| 可观测性模块，2 项 | `Abp.OpenTelemetry`、`Abp.Serilog` | 旧版按原提交和锁定输入恢复。新版源码已交付经典仓，只从两个独立工程制备本机候选，未公开发包。[逐项来源与阻断条件](framework-observability.md) |
| 历史选装项，5 项 | `Abp.Storage.Abstractions`、`Abp.Storage.Local`、`Abp.Storage.Minio`、`Abp.Storage`、`Abp.Nopi` | 先按固定输入本机制包。BlobStoring 和当前 Storage 的容器、URL 及私有读取契约分别验证。NPOI 按采用方许可与平台另验 |
| 后续可选公共候选，4 项 | `Abp.Console`、`Abp.Message`、`Abp.Message.EasyNetQ`、`Abp.Message.RabbitMQ` | 随采用方复验目标框架。EasyNetQ 原有包标识和程序集名不同，交接时分别登记 |
| 冻结旧线，2 项 | `Abp.Monitor.Profiler`、`Abp.WebApiPlus` | 使用旧 .NET Framework；由实际旧宿主决定是否移入历史线 |
| 私有 Utilities 同族，9 项 | `Abp.Utilities.Attachment`、`Abp.Utilities.FileViewer`、`Abp.Utilities.WebService`、`Abp.Utilities.WebClient`、`Abp.Utilities.Image`、`Abp.Utilities.ExcelCake`、`Abp.Utilities.Pay`、`Abp.Utilities.JPush`、`Abp.Utilities.Sms.Interface` | 附件与预览需保留私有文件读取和归档文件名处理；WebService 使用模板用户/租户类型。按组件声明依赖 |
| 私有 Utilities 的 ETL、审计及工作流，4 项 | `Abp.Auditing`、`Abp.ETL`、`Abp.ETL.Auditing`、`Abp.WorkflowCore` | 按实际选装组件登记独立来源和依赖 |

### 合并原库的决定

- `Abp.Dapper` 两种实现都提供 Abp.Dapper.dll。经典仓接收三参、四参同步 Execute、末参为超时的四参异步重载，以及同时带超时、取消令牌的五参异步重载。保留经典单参 Insert，兼容双参显式标识插入。SQL Server 上的预编译调用和事务结果见[独立原库验收](abpcore-zero-nuget-run.md#独立原库验收)。历史分页及其他方言仍按各自采用方验收。
- `DapperExtensions` 在产品中是独立 DLL，经典 Dapper 内置的 `Abp.Dapper_Extensions` 处于另一命名空间。候选可单独构建。公开接收需查清独立第三方版本、本地异步文件和应附的通知。
- `Abp.Web.Api` 现存于历史链，现代经典仓已移除 System.Web 项目。Area 路由、日期绑定与授权行为须在真实传统 Web API 宿主上验收。[上游移除记录](https://github.com/aspnetboilerplate/aspnetboilerplate/commit/f14addc4297e9c7a2b1d21f61259bb65fcf5285d)
- 现行默认 14/11 与统一 16/13 构建使用同一 `Abp.AutoMapper` 工程和 `Du.Abp.AutoMapper` 包身份，保留原 DLL 和公共类型。历史五包仅从锁定提交取回原脚本和依赖。各运行图只允许一个提供方。

### 私有模板的包边界

六包分别为 `Core.Shared`、`Application.Shared`、`Core`、`EntityFrameworkCore`、`Application`、`Web.Core`。契约消费者安装 Shared 层，宿主安装 Web.Core。维护者检查真实 nupkg 的依赖、DLL、资源、编译授权视图和多语言内容。私有消费包排除 C# 源码、可取回私有源码的调试材料和宿主配置。商业组件和符号仍遵循各自的授权渠道。应用部署配置、业务模型与数据库操作由采用方维护。

## 实施与验收

1. 在生产仓用固定输入生成候选。旧仓保留迁移时的提交，完成交接后由对应目标仓接收新修复。
2. 以原栈先跑源码对照，再在没有框架与模板源码目录的消费副本，用独占包缓存还原测试和宿主。对照依赖、映射器、选装组件和实际发布程序集。
3. 单独验证 Du 线。八个额外经典集成用固定公开源码构建。原厂 5.1.0 包会引入原经典包；对默认和显式剪裁的结果分别验证，保留原厂二进制。变更体现在消费配置与本机证据中。
4. 按入口运行快速测试、隔离数据库集成和发布，对照实际宿主、迁移与业务读回，记录未验平台、依赖和回退条件。
5. 源码模式通过原 solution 与 gitlink 恢复。远端 NuGet 发行暂缓，取得接收范围与发行授权后单独验收。
