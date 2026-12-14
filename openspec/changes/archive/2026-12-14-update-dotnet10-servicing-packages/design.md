# Design

## Context

[本轮提案](proposal.md)覆盖维护中的 .NET 10 NuGet 服务补丁。`independent.2` 为维护基线。新批次见[本地验收记录](../../../../docs/validation/dotnet10-nuget-servicing.md)，旧图、预选值和提交只描述各自的输入。

### 两次盘点

| 时点 | 可复查的输入 | 用途 |
| --- | --- | --- |
| 2026-12-13 | 发行仓 `1f64211b`，经典 `311742f3`、Samples `19de4d9f`、公开模板 `91dffff6`、AutoMapper `c83883c9`、Collection `d22aaf58`、Angular `24adbe22`。模板 `70c84baa`、Utilities `f69e3e2b`、AbpCore 源码 `8b8cef1b`。上轮实际导出取经典 `d557e857` 和 AbpCore `5ebc8296` | 下文 58 项盘点及[应用试用回执](../2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)的对照。源码 HEAD 不足以推断已制包内容 |
| 2026-12-14 | [自研接入](../2026-12-14-ensure-zero-abp-source-coverage/adoption.md)归档后，发行仓 `5c1b6d704` 仍固定上述六个公开提交。现行开发组合另由开发仓四个直属 gitlink 和模板清单固定 | 补丁从该组合重新核实实际提交、源码叠加、导出、制备和可恢复发布。经典仓从发行仓固定的提交切到具名分支后再开发，保留两份原有文档差异，使用隔离输入验证 |

在授权环境对两批 `verified-packages.json` 的 `host.packages`、`migrator.packages` 取并集。按包 ID 去重并另查多版本，只统计 `Microsoft.` 或 `System.` 前缀且为 `10.0.x` 的包。两批均无同 ID 多个 10.0.x 版本。

| 组合 | Host 全图 | Migrator 全图 | 符合条件的 ID | 其中 10.0.15 | Host 的 JwtBearer |
| --- | ---: | ---: | ---: | ---: | --- |
| 原厂 `z106.1` | 221 | 115 | 38 | 30 | 9.0.0 |
| 自研 `independent.2` | 213 | 115 | 39 | 31 | 10.0.15 |

两图按上述口径的差集是 `Microsoft.AspNetCore.Authentication.JwtBearer`。其余八项分别是 Mvc.NewtonsoftJson 与 JsonPatch `10.0.16`，Bcl.Cryptography 和 System.IO.Hashing `10.0.2`，Data.Sqlite 及 Core `10.0.9`，Extensions.ApiDescription.Server `10.0.0`，Extensions.Http.Polly `10.0.10`。这些数字只描述双入口包图。全项目直接声明、工具、其他入口及进程装载另核。

## Goals / Non-Goals

- 按[消费者审查要求](specs/maintenance-release-review/spec.md)复算声明、还原、发布与进程实载的差异。用同一候选完成实际消费、业务、两条回退和交付组合验收。
- 保留 `10.5.x` 的既有承诺、`10.6` 的 `net10.0` 目标、命名空间、程序集、公开类型和业务语义。SDK、共享运行时、Aspire 本身只核实测输入，不随包升级。
- 不变更生产组合、无关产品和第三方版本线，不重写历史，不恢复两项暂停的 Angular 工作，不建设新发布系统。真实下游试用、公开发行和生产部署另作决定。

## Decisions

### 复核已验组合

1. 接收私有开发仓的保留清单标识及摘要。按[工作区指南](../../../../docs/maintenance/zero-workspace.md#源码覆盖复核)核两层指针、原锁、消费与生产输入、实际引用的缓存、两套发布目录、备份介质和对应工具。静态记录与隔离实还原分开留证，原件不可覆盖或重签。修改依赖前先确认两套旧入口和各自恢复依据可用。后续备份工具建设独立推进。
2. 默认 Source 直连自研 Core、Web，保留已登记的上游输入。Du 以 `0.2.0-preview.independent.2` 六层和 `0.1.0-preview.independent.2` 两库为基线，复用 `z106.1` 十五件支撑及十件 `10.6.0-preview.1` 签后框架。两入口合计 33 件维护包，逐个入口按实际子集复算。`z106.1` 保留原厂 5.1.0，限授权对照与整批应急恢复。
3. 各阶段按原锁复核留存材料。aspire1 原 19 件缺双入口原清单、还原和运行图、包及发布物，仅能核留存恢复记录和原选择规则。obs1 缺制包前后完整导出，核留存实物、重新消费图及恢复记录。仅此两项保留原非零结论并列为永久未验证，无需先找回，也不可用重建替代。发现原件或提交、来源、依赖、用途变化时先复核。任何当前维护、选装、复用、对照或实际回退所需材料缺失仍阻断。

### 逐包确定目标

2026-12-13 上海，按已跟踪工程、props、targets、脚本覆盖和上述回执合并公开 ID，查询 [NuGet V3](https://api.nuget.org/v3/index.json) 的 `v3-flatcontainer/{小写ID}/index.json`（本机跟随到 nuget.azure.cn），取三段纯数字且主版本为 10 的数值最大值。按 ID 去重的 58 项含 35 个声明、覆盖或测试项，21 个仅在样本中传递观察的项，另有两个独立工具。下表 56 个均列出 **10.0.16**，作为本轮预选。已达标、受约束和仅传递的项按实际图判定，不能据此推算须修改的数量，参见 [EF Core](https://www.nuget.org/packages/Microsoft.EntityFrameworkCore/10.0.16) 和 [Bcl.Cryptography](https://www.nuget.org/packages/Microsoft.Bcl.Cryptography/10.0.16)。前缀与后缀用点连接，单独的「本体」指前缀自身。右列只在此次样本中作为传递项跟踪，实际角色按入口确定。

| 前缀 | 直接声明、覆盖或工具 | 仅传递观察 |
| --- | --- | --- |
| Microsoft.AspNetCore.Authentication | Facebook、Google、JwtBearer、MicrosoftAccount、OpenIdConnect、Twitter、WsFederation | — |
| Microsoft.AspNetCore | Mvc.NewtonsoftJson、Mvc.Razor.RuntimeCompilation、Mvc.Testing、TestHost | JsonPatch |
| Microsoft | Data.Sqlite | Bcl.Cryptography、Data.Sqlite.Core |
| Microsoft.EntityFrameworkCore | 本体、Design、InMemory、Relational、SqlServer、Sqlite、Tools | Abstractions、Analyzers |
| Microsoft.Extensions | Caching.Memory、Configuration.Binder、Configuration.EnvironmentVariables、Configuration.Json、Configuration.UserSecrets、DependencyInjection、Hosting.Abstractions、Hosting.WindowsServices、Logging.Abstractions、Options | ApiDescription.Server、Caching.Abstractions、Configuration、Configuration.Abstractions、Configuration.FileExtensions、DependencyInjection.Abstractions、DependencyModel、FileProviders.Abstractions、FileProviders.Physical、FileSystemGlobbing、Http.Polly、Logging、Primitives |
| System | Diagnostics.PerformanceCounter、Drawing.Common、Formats.Nrbf、Security.Cryptography.Pkcs、Security.Cryptography.Xml、Text.Json | Configuration.ConfigurationManager、IO.Hashing、Security.Cryptography.ProtectedData |

另两项独立工具为 Microsoft.SourceLink.GitHub（经典 10.0.203，索引最高 10.0.405，关联符号与构建工具链，保留）和 Microsoft.VisualStudio.Web.CodeGeneration.Design（10.0.3 已在该线最高）。Serilog.Settings.Configuration、Swashbuckle、LumiSoft、AutoMapper、Abp 和 Du 包的 10.x 各有发行线。PrunePackageReference 的 10.0.0 是裁剪阈值。上述数字均不参与按服务补丁替换。

实施前以冻结时刻重查公开 ID 的官方版本、列出状态、发布时间、弃用与公告、依赖范围和目标资产，核实源与实物摘要。按 ID、入口、TFM、RID、模式记录原值、最高稳定、选定值、理由和复查条件。索引最大值只作发现线索。逐 ID 确认官方维护的主次版本线，本轮按 10.0.x 内适用的最新稳定补丁选择，其他次版本单独评估，不自动跨线或采用预览。镜像差异、缺证或冲突先阻断该项。冻结后新增版本另批评估，输入改变重冻并复验。上表为升级前预选，实际还原与逐入口例外见本地验收记录。

2026-12-14 用 NuGet 官方页面抽查 [EF Core](https://www.nuget.org/packages/Microsoft.EntityFrameworkCore/10.0.16)、[JwtBearer](https://www.nuget.org/packages/Microsoft.AspNetCore.Authentication.JwtBearer/10.0.16) 和 [Bcl.Cryptography](https://www.nuget.org/packages/Microsoft.Bcl.Cryptography/10.0.16) 均列出 `10.0.16`。这三项抽查仅供准备，任务 1.2 按最终图重新逐项核准。

### 维护入口与保留项

| 入口 | 新输入与对照 |
| --- | --- |
| 经典 src、test、nupkg | Abp.Infrastructure 的 SqlServer .7 及 PlasticFrameworkCandidate 导入 plastic-framework-extension.props 的 Update .10 同查，Abp.Serilog 的 EF .10 与 Abp.Plastic.AutoMapper 的 Logging.Abstractions .15 分别处理。Abp 的 JSON、Memory、Options、EF Design，EF 与 Relational、Razor、TestHost 从 .15 更新，MVC .16 保持下限。保留非 10 系列及条件分支。覆盖 ZeroCore.SampleApp、ZeroCore、EF、Dapper 测试和 aspnet-core-demo 的两种数据库、InMemory、Mvc.Testing、Design、Tools，保持 PrivateAssets 与工具隔离。 |
| 主仓与经典打包 | validation/minimal-backend 的 net10.0 SqliteVersion .15、validation/automapper 调用方、pack-next-major.py 与 eng/next_major_public_consumer.py 的 SQLite 覆盖按批处理。核 eng/next-major-samples/build.py 的 BCL 下限、verify_preview_handoff.py 的 JWT、迁移与运行时断言。保留 r2_packages、r3_template_net10_upgrade、r5_public_mapping_consumer、r5-mapper-nullable-runtime、旧 module-zero 与 signalr-log4net 回放输入。CI 追到实际调用，SDK 10.0.404/405 和 RuntimeFrameworkVersion 不随包改。 |
| Samples | SimpleTaskSystem/aspnet-core/src/Directory.Build.props 的 R5Sample=true 且非 R5SampleNet9 路径升级 EF 和 JwtBearer 精确锁，MultipleDbContextEfCoreDemo 的 EntityFrameworkCore 工程同查 R5Sample 的 EF 锁。两条验证链分开，保留旧库历史行与原迁移源码。InterceptionDemo 按传递影响复验。保留默认原样、net9.0 和既有 Du 10.5.4 对照，单列候选替换。 |
| 私有 Zero | eng/PackageVersions.props .15 共享值覆盖认证、配置、PerformanceCounter 和 EF，另查 Pkcs、Xml、直接引用共享值的社交认证、DI 和 Razor。核 common.props、ZeroTemplate.Packages.props、Vendor 裁剪与脚本复制后的实际引用。本地清单及摘要按下节独立登记，原 eng/zero-trial.json、eng/zero-independent-2.json 及旧制备依据不变，保留旧锁及 Source 的上游 10.5.1。 |
| AbpCore 与 Utilities | 按[归属](../../../../docs/maintenance/abpcore-zero-nuget-plan.md)核 AbpCore 的 eng/PackageVersions.props .10（EF、配置、Hosting、Logging）、TestPackageVersions.props 的 Sqlite 及 Auditing、FileViewer 散点。仅改仍维护或实际导出的输入，旧产品、已交接副本和恢复用观测工程保留，共用属性影响旧线时隔离新导出。Utilities 的 src 中 Auditing、FileViewer、ETL、Attachment、Pay、WorkflowCore 直接 .10 分别核 Binder、Drawing、Nrbf 和 SqlServer，覆盖 UtilitiesUseDu，legacy 保留。 |
| 其他组件 | 公开 module-zero-core-template 的原 net9.0 与固定历史转换保留，仅受影响的 net10.0 转换另验。AutoMapper、Collection 未见对应直接服务包，保留多目标、独立版本与工具，复验适配器消费。abp-ng2-module 无此 NuGet 入口，API 契约影响才做相关消费回归。 |

按模式评估 MSBuild 导入顺序、Include/Update、VersionOverride、命令行属性、生成工程与 nuspec，比较锁文件和真实导出。未见统一 packages.lock.json 可代替专有锁。优先改控制该边的声明，保留精确锁或最低范围原语义。传递项先升级父边，仍落后时查最短路径、上限、资产与公告，必要时只在受影响入口说明并验证显式约束。禁止无差别直引、压制 NU1605/NU1608 或放宽来源映射。

### Samples 的两个验证入口

- **SimpleTaskSystem。** eng/next-major-samples/build.py 只导出此样例。旧 10.6 模式将正式包映射与 2026-12-11 归档的 Samples 拓扑合并，校验 baseSamplesCommit 与 r5.INPUT 的 `19de4d9f`，按角色替换 projectPinChanges，Host 另加 Bcl.Cryptography 下限。保留公开回放的签后源及哈希。新本地模式单独冻结新 Samples 提交、映射及拓扑摘要、原引用与替换后摘要，逐角色核候选集合与独立复用项（旧 Host 11、Migrator 8），拒绝套用旧拓扑或从当前目录隐式取件。replay.py 分开读取旧发布基线与新输入，在隔离 SQL Server 跑新装、升级与同库回切。样例 validation/lab.py 由 restore.py 等调用，负责历史升级快照及迁移断言，保留旧 ProductVersion，新建库另核新行。
- **MultipleDbContextEfCoreDemo。** aspnet-core/validation/verify-r5.py 运行 Migrator 与 Probe，verify_packages.py 固定原批摘要、框架、Provider 与共享版本。保留公开模式和原 --batch，另设互斥的本地 db05 输入，冻结两入口的新包映射、导出替换和实载预期。验 Default/Person 和 Second/Course 的独立提交、重读、异常回滚及迁移复跑。db07 与审计仍受原公开模式限制，按影响复验，不能从 db05 外推。

### Zero 未公开候选的取件边界

[选批要求](specs/zero-binary-consumption/spec.md)单列本地框架候选。`pack-zero-trial.py` 原签后模式固定 `SOURCE`、`FRAMEWORK` 与 `SIGNED`。模板 `common.props` 的 `ZeroIndependent` 和 `ZeroTrial` 分别绑定 `independent.2` 与 `z106.1`，`scripts/zero_feed.py` 还核对原清单的摘要和底座。只改包版本可能触发拒绝或选择历史依赖。

原计划在模板 `eng/zero-workspace.json` 中另登记本地批次及摘要。该文件还约束上游提交和历史输入。当前候选依赖固定提交与受控差异，若直接改写上游锁，就会把未交付差异混入原 HEAD 的复核。因此保留工作树中的旧锁、提交语义和历史入口，仅由 `scripts/zero_feed.py`、`common.props` 的 `ZeroLocal` 选择、独立本地清单与带外摘要共同绑定本地 Du 组合。Source 只在受控发布导出中将该文件的观测模式设为 `candidate` 并更新 Serilog 工程摘要，分别核模板原快照和导出差异。交付时仍须核真实提交、清单和观测输入。

`independent.4` 正向复核 33 件、12 张图，两个入口和 Aspire 使用同批发布。缺件、多件、未知批、错摘要、错源、混批、重复提供方和源码回落均有拒绝验证。旧批继续使用原入口和各自指纹，不得通过替换旧登记或仅按件数接受新件。

本轮同时升级框架和支撑包。新增模式显式选批，保留[仅修订自研实现时复用签后件的规则](../../../specs/zero-binary-consumption/spec.md)。新批次按以下顺序核对。

1. 为本地制备显式登记新批身份，分阶段冻结不可变清单，以父摘要串联框架十一件、私有十五件、自研两件和模板六层。记录来源角色、源码与导出提交、逐件 ID、版本、SHA-256、允许依赖边、每个制备阶段及最终入口的预期子集。先验十一件全集，再按角色给出本地可见子集。旧 z106.1 用产品映射适配器，排除公共适配器，Migrator 另排除 SignalR，Host 框架 10、私有 21，Migrator 框架 9、私有 10。新图逐 ID 比较，差异先审明再冻结，禁止按件数选批。
2. 在经典导出和观测制包中增加独立本地模式，显式传新源码、底座和已验本地框架子集。模板 zero_feed.py、common.props、层与入口绑定、pack-zero.py、publish-zero.py、verify-zero.py 共用该批选择。框架与私有件分别精确映射至专属本地源，第三方沿登记来源，自研组件不得回流原厂，原厂仅在对照与恢复时沿登记来源，禁止其他源补齐。每阶段核实实际源、文件身份和摘要，双入口各自空缓存独立发布，绑定图、发布目录及探针摘要。
3. 模板 `AbpZeroTemplate.AppHost/DuBatch.cs` 与 `du.py` 经 `ZERO_DU_VERSION`、`ZERO_DU_BATCH`、`ZERO_DU_SHA256` 绑定版本、目录和原指纹，另核清单、来源、发布物与探针摘要。Aspire 启动前复核同批发布，启动后按 PID 对账。请求本地模式但未指定批次、未知批、错源、缺件、多件、混批、摘要错或源码替代均拒绝，不能自动调用历史探测。未请求本地模式时保留原有默认及显式选择规则。

### 本次运行与认证

`validation/runtime/trial.py` 原入口固定 `z106.1`，`adoption.py` 固定 Source 和 `independent.2`，`oidc_run.py` 沿用 `adoption.prepare`。为新候选显式传入已核的源发布及 Du 发布身份和摘要，保留原锁与旧入口。先核输入，再启动各自隔离的宿主、迁移器、SQL Server 与 Redis，拒绝借用旧回执。

- 以 `adoption.py` 的业务场景核对登录、匿名 401、权限不足 403、两租户读写隔离、Standard 人数上限、套餐切换及聊天开关。拒绝时核实无越权写入。保留 Source 备份另库恢复的回归。
- 复用 `oidc_issuer.py`、`oidc_run.py` 和 `oidc_host.py`。新 Source、新 Du 分别用真实隔离 Keycloak 和合成用户核注册与重登、唯一关联、租户会话以及各四次身份拒绝。核对审计、日志脱敏、数据库前后状态及实际 JwtBearer 装载。请求、令牌和原始身份信息不得写入公开材料。
- 用 Web 契约和 `oidc-controller.cs` 等夹具复核配置、元数据、网络、持久化故障及取消语义，按[既有规范](../../../specs/zero-template-runtime/spec.md)与真实请求分列。未测的其他提供方、浏览器回调及租户级颁发方单列。
- 隔离 Aspire 按原 P5 复核 Source、Du 与独立发布，Du 必须使用同批实物。按实测进程记录日志、指标、追踪、停用观测和恢复后业务结果。

### 两条独立回退路径

保留 `crossover.py` 的 `obs1 → z106.1` 和 `adoption.py` 的 `z106.1 → independent.2` 历史路径及其证据边界。新模式只接受下表配对。新候选使用同一清单、双入口发布及摘要。两次演练分开使用合成租户、原库、缓存、业务键、备份和回执。拒绝角色互换、同批、跨路径借用或单换 DLL。

`crossover.prepare` 目前要求 `Du.Abp.ZeroTemplate.Web.Core` 和 `Du.Abp.OpenTelemetry` 同版。原 `z106.1` 满足该条件。`independent.2` 的两包分别为 `0.2.0-preview.independent.2` 和 `0.2.0-preview.z106.1`，自研两库另用 `0.1.0-preview.independent.2`。因此新路径必须按清单逐包匹配，不能套用旧版同号判断，也不能把所有不同号都放行。`adoption.Rollback.prepare` 针对原厂与自研的组件差异检查继续保留。自研之间以两份不同批次的版本、指纹、包和发布清单核对来源，程序集版本或单个 DLL 的异同不足以识别整批。

| 用途 | 起点和回切终点 | 必须证明 |
| --- | --- | --- |
| 常规维护 | `independent.2` | 自研旧版能够接续自研候选写入，回切后无原厂组件 |
| 应急恢复 | `z106.1` | 封存原厂组合能接续同一候选写入，按原授权、来源、配置和发布物恢复 |

每条路径分别按[运行增量要求](specs/zero-template-runtime/spec.md)执行。

1. 以该路径旧版写 K1，停写并备份 B1。候选迁移并复跑，核历史和种子，读 K1、授权写 K2，停写并备份 B2。
2. 停候选，按旧清单整批回切。旧 Host 重登未还原的同一库，唯一读回 K1、K2，拒绝越权。对账旧版身份、原库标识、租户、迁移、种子及 SQL。
3. 分别将 B1、B2 还原到独立的新实例，核介质及库身份，用本路径旧 Migrator、旧 Host 和 SQL 分别核到仅 K1、同时有 K1 和 K2，再核原库未变。两条同库回切和四个恢复点逐项判定。

## Risks / Trade-offs

- 同号不同内容或旧脚本读错快照 → 新身份、独立目录和空缓存，保留 eng/next_major_archive.py 对工作树归档副本的读取及历史提交原 gitPath，旧摘要和旧回执原样回放。
- 还原版本与进程不同 → 每入口生成旧、新对照图，逐边关联项目子图、assets、nuspec、发布 deps、DLL 摘要、共享框架选择与 PID 探针。标明工具、仅可达、被裁剪及实际加载，解释所有差异。按[维护政策](../../../../docs/maintenance/r5-runtime-support-policy.md)分列原生 Windows、Linux、macOS 实测，源码通过不外推实包，Drawing 等平台限定单列。
- 旧库被覆盖或错误回退 → 仅用隔离合成数据，先验证备份可实还原，失败停写保存现场。不能证明同库兼容时阻断升级，另库恢复仅证明备份时点。

## Migration Plan

1. 先封存当期与实际回退所需的图、包、配置与可恢复发布。分离源码验证与实包验证。按经典 Abp.sln Release、相关独立工程、私有 Source、Samples 条件分支验证。新候选身份和制备另获授权后，经典十一包先行，再用 pack-zero-trial.py 的新增本地模式核 SOURCE、BASE、LEGACY 与实际导出，依序核八集成、五扩展、两观测包、自研两件、模板 scripts/pack-zero.py 六层，按需核 Utilities eng/pack-support.py 和 pack.py。原厂二进制与授权来源保持隔离。
2. 按[试用流程](../../../../docs/maintenance/zero-framework-10.6-trial.md)保留历史入口。新候选用独立输入完成冷发布、四个环节核对、业务、身份、编排与两条回退。模板 `scripts/verify_current_coverage.py` 绑定 `independent.2` 的版本、原报告及历史例外，保留原工具和原锁。新批次用自己的输入、覆盖记录与真实报告验证 Source、Du、选装、复用及实际回退，不能替换原摘要或沿用原通过状态。
3. 需要提交才能导出的阶段先按授权核对应提交。公开子仓提交从登记源可取后，更新发行仓对应 gitlink 并复验匿名递归检出。私有子仓按依赖交付，模板复核 `eng/zero-workspace.json`、观测源码清单及摘要（原 17 项，按实际输入重算）。最后按授权更新开发仓四个直属 gitlink 中受影响的项。两层分别用 `git ls-tree` 核实。发行仓 `eng/zero_workspace.py` 的 `REVISION` 仅服务旧初始化，保持原值。
4. 用干净检出核开发仓 `--check`、真实消费和联合结果，标明实际交付状态。更新[维护路线](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)及脱敏证据。本地综合结论仅对应已验的封存输入。未获 Git 交付授权时，保留新提交、登记来源、两层指针和全新检出待办，交付后按实物重核。若另获公开发行授权，按实际签后字节、签名和来源重新冻结，重验受影响的制备、消费与回切。
