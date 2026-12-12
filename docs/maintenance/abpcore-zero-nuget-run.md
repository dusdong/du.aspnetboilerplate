# Plastic 后端本机候选验收

2026-12-12。采用项目为 `Plastic-Crm/Plastic-Crm.AbpCore`。本条记录只使用 Plastic 的固定提交、依赖和产品验收入口。Original 与 Du 使用各自的本机候选源。验收时的生产输入包含当时尚未提交的工作树覆盖及 Utilities 首次入仓清单。远端 NuGet 发行暂缓，接收范围与发行授权仍待验。[分仓与 34 项归属](abpcore-zero-nuget-plan.md) · [实施任务](../../openspec/changes/archive/2026-12-12-split-abpcore-and-package-zero/tasks.md)

## 本机输入

- 后端 `704cfbf`、AbpCore `8b8cef1`、Zero `e5b1c9b`。Plastic 自带 global.json，本机解析到 SDK 10.0.103。
- 原栈自有包 `0.2.0-preview.1`，Du 线自有包 `0.2.0-preview.2`。原厂包保留身份。适配器候选为 `Du.Abp.Plastic.AutoMapper`，保留产品版本的引擎和 Collection。
- 真实宿主静态项目图 39 项。快速测试、集成与 win-x64 发布从 Plastic 的标准入口进入；隔离副本缺席两个框架源码目录。

## 仓库与发行

公开协调仓和经典框架源码仓分别沿用 GitHub 上的 `dusdong/du.aspnetboilerplate` 与 `dusdong/aspnetboilerplate`。模板和 Utilities 由各自的私有仓维护。验收时使用 Utilities 首次入仓清单复建。当前方案无需另建 GitHub 仓。

## Plastic 实测结果

| 验证对象 | 原栈 Original | Du 选配线 |
| --- | --- | --- |
| SDK 10.0.103，独立消费副本 | 从空缓存还原并构建 `Plastic.Crm.Packages.slnf` | 从空缓存还原并构建 `Plastic.Crm.Packages.slnf` |
| 完整 Host 的实际依赖 | 268 个 NuGet 包、10 个业务工程。26 个包来自本机候选源，242 个来自 nuget.org | 268 个 NuGet 包、10 个业务工程。34 个包来自本机候选源，234 个来自 nuget.org |
| 业务快测 | 258/258，无跳过 | 258/258，无跳过。源码对照也为 258/258 |
| Plastic 产品集成套件（109 项） | 106 通过、0 失败、3 跳过，另以专属 MinIO 补验 1 项 | 相同。源码对照结果也相同，每种方式共验证 107 个不同用例 |
| 模板与映射器 | 六个私有模板库，各自保留既有 DLL 身份；装载产品专用映射适配器 | 六个私有模板库；须显式选择经典依赖剪裁，默认还原会出现同名提供方 |
| 运行时文件 | 在发行图中逐一核对 47 个相关 DLL 与真实归档 SHA-256 | 同样核对 47 个 DLL。AutoMapper 16.2.0 与 Collection 13.0.0 均来自所选包 |
| 模板 Migrator | 专用 SQL Server 2022 空库、重跑和旧库接手，53 条迁移、2 个用户、1 个租户 | 同一组场景通过；源码回切可读回业务标记 |
| Plastic 真实宿主 | 再次启动后健康、匿名会话和 Swagger 均为 200，Swagger 列出 275 个路径。匿名用户列表 401，管理员登录与已认证会话 200 | 相同。两条线的已认证用户列表均返回 1 条记录，客户联系人选项均返回专属合成库中预置的联系人 |
| 专用 MinIO 私有桶 | 匿名下载与匿名列举均返回 403，带凭据读取成功 | 相同。源码也通过；三次均核对单例 TRX。证据标识为 `checks/p05-minio-receipt.json` |
| ImageSharp 3.1.12 | macOS 上 PNG 缩放、编码与解码 1/1 通过 | macOS 上同一用例 1/1 通过 |
| win-x64 发布 | 95,562,022 字节；26 个本机候选运行 DLL 均在 ZIP 内逐字节匹配 | 95,587,693 字节；34 个本机候选运行 DLL 均在 ZIP 内逐字节匹配 |

Original ZIP SHA-256 为 `e4b38e3306e48cab26946bfae5514cd878949f3dc6c51eeddd5befb0cb0e0b02`，Du 为 `15db885fb3e61220f7edac452d5a21acd0a54078243df6206fad430f307b10af`。两者都由产品现有 PowerShell 流程生成，未部署。Debug 的 `.deps.json` 对业务 DLL `Plastic.Crm.WebApi.dll` 既列项目项又列 reference 项；源码基线相同，验证两线最终文件均来自相应业务项目。框架与适配器各有唯一运行提供方。

源码快测原先仅接受无方括号的中央版本属性，把精确锁定的 `[$(…)]` 判作错误；修正后重新执行。纯包测试实际验证 SQL Server 两个配置入口的兼容级别均为 110，默认 Edition 的 EF SQL 仅投影主键，并读实际恢复出的图验证运行依赖。此前制包过程中发现 FileViewer 的原栈 nuspec 意外引用 Du 预览版本；已将两线构建产物目录隔离，从新的空缓存复验修正后的包。

两条线均运行 Plastic 包模式实际产出的 `AbpZeroTemplate.Web.Host.dll`，各用独立合成 SQL 库和 Redis 逻辑库。`/swagger/AbpZeroTemplate/swagger.json`、会话、用户列表及客户联系人选项均经 HTTP 实测。宿主已退出，本次宿主日志记录的缺表和异常数均为 0。维护机证据标识为 `utilities/plastic-host/original/receipt.json` 与 `utilities/plastic-host/du/receipt.json`。

源码和 Original 的首次集成运行只注入 SQL，23 项附件作业用例明确报告缺少隔离 Redis。补齐测试连接后从头运行全部 109 项；三份最终日志中的用例名称、通过与跳过状态逐项相符。本次仍需现场条件的两项分别读取 SQL Server 2012 克隆库和目标 Hangfire/Redis 的活动服务器与队列。证据标识为 `checks/plastic-integration-receipt.json`。

维护机在 `checks/` 下保存包模式宿主回执 `plastic-host-package-receipt.json`、ZIP 回执 `plastic-win-x64-receipt.json` 及三份 `*-fast-final.log`。这些证据标识相对于维护机的验收目录。

## Zero 10.5.1 独立复验

2026-12-12 在 macOS arm64 使用 SDK 10.0.103，单独导出模板维护提交 `9483371c0cdaf163bacbe486b812ecf1936e26ee`。源码模式配合 `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` 的五个固定 AbpCore 项目。实际还原图解析为 ABP 10.5.1 和 EF Core SQL Server 10.0.15。

| 验证 | 结果 |
| --- | --- |
| 源码 Web.Host 和 Migrator | 分别还原并完成 Release 构建。源码 Migrator 初始化后按 N 取消，退出 2；缺隔离参数时拒绝并退出 1 |
| 六层私有包试制 | 在第二份导出适配私有包项目文件，使用试制版 `0.2.0-preview.p1dot1051`、原栈已有扩展 `0.2.0-preview.1` 和官方原厂组件 5.1.0，六包完成制备与归档内容检查 |
| 空缓存纯包 Web | 还原 181 个包，无源码项目引用。发现用户和会话两个动态控制器方法，加载六层 12.2.1.0、本地化与邮件资源，授权 Razor 视图返回 HTTP 200。16 个输出 DLL 与归档 SHA-256 匹配，其中 8 个还与进程记录的摘要匹配；同名 Du 包提供方检查为 0 |
| 空缓存包模式 Migrator | 还原 115 个包，无源码项目引用。Release 构建成功，初始化后按 N 取消并退出 2 |

本轮运行覆盖模板装配、回环授权视图、迁移器启动及早退。SQL 实际迁移、租户预检及回滚、Redis、旧 MVC、ERP 和 Plastic 产品套件沿用各自的独立验收口径。用于复建的输入、命令、包摘要及原始日志见维护机证据索引 `rebuild/P1/handoff.md`。

## 独立原库验收

Plastic 固定提交 `8b8cef1` 的仓储测试通过 14/14。从该源码预编译的调用 DLL 在经典 Dapper 初版 `0.2.0-preview.2` 上能调用四参同步 Execute，五参 ExecuteAsync 与双参 Insert 均出现 MissingMethodException。补丁版使用独立的 `Du.Abp.Dapper 0.2.0-preview.3` 和新缓存，保留旧版候选与复现记录。Plastic 的旧调用 `ExecuteAsync("select 1")` 会绑定到末参为 `int? commandTimeout` 的四参异步签名，前述 .3 仍抛出 MissingMethodException。独立候选 `0.2.0-preview.4` 补齐该签名，以先前触发异常的同一份 DLL 在专用 SQL Server 上验证成功，并复跑 .3 的 SQL 场景。各版本均独立保存。Plastic Host 的 39 个工程未引用 Dapper。

| 独立验证 | 实际结果 |
| --- | --- |
| 经典仓回归 | 最终 .4 的 Dapper 13/13，EF Core Dapper 18/18。覆盖同步超时、异步取消、事务和两种 Insert 调用 |
| Plastic 预编译 DLL 加载补丁版 | 在专用 SQL Server 2022 库执行省参、五参异步命令和双参插入。显式标识 0、39 写入成功，重复主键失败后能在另一张表启用显式标识插入；旧单参和双参 false 均回填自增 ID，回滚后无记录 |
| 独立 DapperExtensions.dll | 从 Plastic 源码制备的独立包在 SQLite 内存库使用年度表名、旧谓词类型和结果映射读取目标记录。两份异步文件的独立来源与应附通知仍待核实 |

维护机保留独立消费者回执，包括两份不变的预编译 DLL 与包摘要。证据标识为 `dapper/v4-receipt.json`。

旧 Web API 继续按传统 Windows/net48 宿主验收。Abp.Extension 中 CommonHelper 的第三方来源影响整体公开分发，本轮使用私有生产来源。[nopCommerce 对应许可](https://github.com/nopSolutions/nopCommerce/blob/release-3.90/LICENSE.md)

## 复跑入口

在后端根目录设置 `PLASTIC_FRAMEWORK_FEED` 为本轮对应包源，`NUGET_PACKAGES` 为新建专用目录。下例选择原栈，Du 线将 `PlasticFrameworkLine` 设为 `Du` 并切换本机包源。

```sh
export PlasticFrameworkLine=Original
export RestoreConfigFile="$PWD/NuGet.FrameworkPackages.Config"
dotnet restore Plastic.Crm.Packages.slnf --configfile "$RestoreConfigFile"
dotnet build Plastic.Crm.Packages.slnf --no-restore
dotnet test Plastic.Crm/Tests/Plastic.Crm.Tests/Plastic.Crm.Tests.csproj --no-build
dotnet test Plastic.Crm/Tests/Plastic.Crm.IntegrationTests/Plastic.Crm.IntegrationTests.csproj --no-build
bash scripts/package-plastic-crm-web-host-x64.sh -Runtime win-x64
```

完整集成套件使用 `ConnectionStrings__PlasticCrmIntegrationTests` 定位测试专用 SQL Server，附件任务的租约与重试使用 `ConnectionStrings__PlasticCrmAttachmentRedisTests` 定位隔离 Redis。测试库仅在本次实例中创建。生产配置、客户备份与已有命名卷未作为输入。

## 双线干净复建

从固定 Git 对象导出两条隔离生产线。对扩展、Zero 模板、Du 经典接入及 Plastic 包消费入口逐文件记录所用工作树覆盖的 SHA-256。Utilities 从 376 项首次入仓清单逐文件核对导出。DuckDB、Parquet、Learun 与微信使用后端固定的 Git 对象。两条线的新包源各自独占，消费从空缓存还原。维护机按批次保留早期证据和正式包原件，复跑说明和回执索引为 `rebuild/P3/README.md`。

独立导出的公共父目录使用 Plastic 聚合提交的 `global.json`，消费、模板和工具实际选用 SDK 10.0.103。Du 扩展使用经典源码的 10.0.405，八个经典集成使用其固定历史提交声明的 10.0.404。试运行曾因导出缺失 SDK 锁而选中本机默认的 .NET 11 SDK。补齐聚合仓 SDK 锁后，在新目录重新制包并验收。复跑入口会先验证 SDK 选择。

两线均完成标准空缓存还原、构建、258 项快测、106 项 SQL Server 与 Redis 集成及 1 项专用 MinIO 测试。真实宿主的健康、Swagger、认证和合成客户联系人读回通过。每线在 268 个 NuGet 包的 Host 图中核对实际来源，并将 47 个相关运行 DLL 分别追溯到所用归档、Debug 输出和 ZIP。SQL Server 2012 克隆库、现场 Hangfire/Redis 队列及 Windows 实机仍待验。证据标识为 `rebuild/P3/pinned-sdk/acceptance-receipt.json`。

| 候选 | 新产包数 | win-x64 ZIP 字节 | ZIP SHA-256 |
| --- | ---: | ---: | --- |
| Original | 27 | 107,587,626 | `7a553f18d88596d9a1194b685df65d428f9b926806a10c3b7f16a6a413487d42` |
| Du | 35 | 107,613,498 | `251ed3143a5d94f087a77f2a5c5384235cc38b0aa07b76ba2e8820610c0cf56c` |

两个 ZIP 各含五个历史验收 ZIP 未收录的 Spire 文件。历史消费副本只保留 `Spire.XLS.dll`，本轮从后端固定 Git 提交导出了完整的 `References/Spire.Xls/netstandard2.0` 文件。两个额外 DLL 与三个说明 XML 的 ZIP 内容逐字节匹配固定 Git 对象，解释了约 12 MB 的体积差异。Windows 实机运行和组织许可仍按产品既有流程验收。证据标识为 `rebuild/P3/zip-delta-receipt.json`。
