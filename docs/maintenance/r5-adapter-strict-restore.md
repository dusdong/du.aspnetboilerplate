# R5 两版经典 ABP 适配器的严格还原复验

12 月 6 日发行后复审的十个入口中，八个无需补丁，两版适配器暂不能判定。原复审以 6/6 本地归档。本专项进度 **2/4**。当前版已取得指定 macOS ARM64 目标的严格还原失败回执，单根消费者与常规 Host 均退出 `1`，包侧仍为**暂不能判定**。历史版 `10.5.2` 的目标宿主待指定。[十个入口的原决定](r5-public-patch-review.md#十个入口的维护包判定) · [专项任务](../../openspec/changes/verify-r5-adapter-strict-restore/tasks.md)

## 固定输入与可并行的范围

同字节对照已在 macOS 把拒绝定位到中间证书，具体阻止规则的来源仍待核实。Windows 11 ARM64 参考机已完成两版整套严格消费，均通过冷还原、四包逐件验签、Release 构建及最小映射。当前版的指定目标结果见下文，历史版仍待采用方明确宿主。[macOS 节点证据](r5-adapter-follow-up.md#b--macos-同字节验签结果) · [Windows 参考机分版实测](r5-adapter-windows-reference.md#参考机分版结果)

Barn Ubuntu ARM64 同样通过两版完整参考验收。各版均有 Linux 实际信任来源、同版 Windows 的包图和资产对照，以及可从普通克隆复跑的命令。[Linux 参考机分版结果](r5-adapter-linux-reference.md#linux-分版结果)

| 还原项目的唯一直接包引用 | 应解析的内核 | 已有证据 |
| --- | --- | --- |
| `Du.Abp.AutoMapper [10.5.4]` | `Du.Abp 10.5.4` | 当前版严格日志 SHA-256 为 `81d3954095ae476eb414b62a9b72124632c846db42579dcf5a0664d7d3382e91`。 |
| `Du.Abp.AutoMapper [10.5.2]` | `Du.Abp 10.5.1` | 历史版严格日志 SHA-256 为 `799769dbdb44c23a1fcf793a32739f5f17747773879531c1c199a68db0c48e30`。 |

两行共同解析 `Du.AutoMapper.Collection 11.0.1`、`Du.AutoMapper 14.0.1`。直接引擎 `14.0.2` 已公开修复 #4604，升级至它属于另一种消费图。旧严格还原在 macOS ARM64、SDK `10.0.404`、目标 `net10.0` 下分别退出 1。四件维护主包的逐件验签与历史业务实载已有记录。[逐包签后摘要、DLL 摘要与原始诊断](r5-mapper-4604-release-scope.md#两版适配器的严格还原)

两版可共用一台明确选定的目标机，也可在不同宿主执行。先登记每版实际要支持的宿主用途、OS／架构、SDK、运行时、包源和生效的信任配置。仅记录公开证书或 SDK 信任材料的来源与可取得的指纹。目标尚未指定时，可以在现有维护机复跑公开的维护基线，注明宿主与原基线的差异；待目标确认后再决定这份回执的适用范围。此专项可以先于实际应用迁移实施。

## 2026-12-06 当前版指定目标回执

指定目标为 `SimpleTaskSystem.Web.Host`，用途是在 macOS ARM64 上用公开包严格还原，再启动常规 Host，用隔离 SQL Server 2022 库通过 `GetTasks` 验证已知任务到 `TaskDto` 的映射。Host 源码取 Samples 固定提交 `ca9eb2e994be69e8c059b85204e5412cf28227be`，以 `R5Sample=true`、`ObserveTaskAudit=false` 和 `osx-arm64` 还原实际五项目引用链。另按原规约，从主仓公开提交 `03b934b9876041d6ba1632913461c5f93fce4fd3` 重建单根包消费者，唯一根包为 `Du.Abp.AutoMapper [10.5.4]`，五份输入摘要与原基线一致。[Host 固定源码](https://github.com/dusdong/aspnetboilerplate-samples/tree/ca9eb2e994be69e8c059b85204e5412cf28227be/SimpleTaskSystem/aspnet-core) · [单根输入重建](#从普通克隆准备本版消费者)

本机为 macOS 27.2.1（26B131）、Darwin 27.2.0 ARM64、SDK `10.0.404`（`2ab2854867`），已安装 .NET 和 ASP.NET Core 运行时 `10.0.15`，两项目入口均为 `net10.0`。两次分别从六个全空目录开始，显式启用 `DOTNET_NUGET_SIGNATURE_VERIFICATION=true` 与在线吊销，保留默认签名接受及告警规则，清除回退包目录。默认网络路径把 NuGet.org 索引和包地址重定向至 `nuget.azure.cn`，预检截停该路径。随后使用进程专属的环回 TCP 透传连接 NuGet.org 官方 HTTPS 入口，保留原域名、正常 TLS 验证和宿主信任。索引、仓库签名元数据和包地址均返回 HTTP 200、零重定向，正式日志与残图只登记 `https://api.nuget.org/v3/index.json`。少量索引请求瞬断经 NuGet 自身重试恢复。包签名和时间戳均使用下文登记的 SDK `trustedroots` 两份证书包，摘要相同。[Microsoft 平台支持与信任来源](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)

| 入口与原生命令 UTC | 严格还原及诊断 | 下载及失败残图 |
| --- | --- | --- |
| 单根消费者，08:57:10.206896–08:57:34.534712 | 退出 `1`。11 个第三方包版本，共 14 条 `NU3028`、14 条 `NU3037`。按包、版本、签名类型、诊断和证书指纹与旧严格轮比较，28 项全部匹配。 | 34 件包请求全部 HTTP OK，缓存仅留 1 件。失败残图仅留 `Castle.LoggingFacility 6.0.0`。 |
| 常规 `SimpleTaskSystem.Web.Host`，08:57:10.468504–08:57:45.785807 | 退出 `1`。五项目共报 128 条 `NU3028`、128 条 `NU3037`，跨项目去重后各 47 条，涉及 32 个第三方包版本。包含单根的 28 项诊断，另有 66 项。 | 155 件包请求全部 HTTP OK，缓存留 6 件。五个项目的 NuGet 缓存元数据均为 `success=false`。Host 的 `net10.0` 和 `net10.0/osx-arm64` 各只残留 2 件包，其余四个项目各目标残留 3 件。 |

两条路径均请求 `Du.Abp.AutoMapper 10.5.4`、`Du.Abp 10.5.4`、`Du.AutoMapper.Collection 11.0.1`、`Du.AutoMapper 14.0.1`，这四件均获 HTTP OK，结束时均未留下缓存归档，也未进入失败残图。两轮因此没有同轮四包逐件验签、Release 构建或四 DLL 实载。常规 Host、隔离数据库和 `GetTasks` 业务验收均未启动。观察版有独立回执；常规 Host 的结论来自本轮。[观察版专项](r5-sample-observed-host.md)

`NU3028` 均报时间戳链 `ExplicitDistrust`（`Deny`），对应签名报 `NU3037`。单根使用 `Symantec SHA256 TimeStamping Signer - G3`，指纹见下文；常规 Host 另有四种包与签名组合涉及 `Symantec SHA256 TimeStamping Signer - G2`，SHA-256 为 `cf7ac17ad047ecd5fdc36822031b12d4ef078b6f2b4c5e6ba41f8ff2cf4bad67`。失败残图里的包和下载时涉及的全部包均可在原件核对。[NU3028](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3028) · [NU3037](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3037)

**维护决定仍为暂不能判定。** 建议由 SimpleTaskSystem 样例维护者承接，个人待认领。最小补证是在指定宿主与正常 TLS、在线吊销和信任下，核对实发包字节与 G3、G2 对应的链级拒绝归属，明确可采取的 SDK、宿主或签名上游处置，再以新工作目录和独立空缓存复跑。常规 Host 成功后，使用同轮图验证签后包、Release 实载及隔离库 `GetTasks` 映射。现有诊断尚未归因到必须修改的维护包依赖边。引擎 `14.0.2` 的 #4604 修复仍属于独立消费图。

原件保存在维护机 Git 目录 `r5-sample-observed-host-20261206/adapter-target`。两条路径各有固定输入、宿主与信任信息、空目录、原生命令和退出码、原始日志、逐项目及去重后的逐包诊断、完整失败残图、下载和缓存清单。单根、常规 Host 的原始日志 SHA-256 分别为 `85bea8c5c78ebbe5d843757374f44908dfc66d96b4bfa605908aba885cd89e01`、`ceb0f2214a45a694eeba432f30842063febb5b5fa0f2cb06341f29f1db7d8cce`。

## 2026-12-06 维护机对照及分版决定

本轮使用 macOS 27.2.1（26B131）和 Darwin 27.2.0 ARM64、SDK `10.0.404`、`net10.0`、已安装运行时 `10.0.15`，这几项与旧严格轮一致。两版各从新的消费者目录和六个空缓存／临时目录还原。唯一源为 nuget.org，清除回退包目录，显式启用签名验证，使用默认 `accept` 及宿主原有吊销和告警设置。两版日志均显示使用该 SDK 的 `trustedroots`：`codesignctl.pem` SHA-256 `77f5a5ab1d70964e0efabe14840decbd87a909990c48f55be2dda42702a17018`，`timestampctl.pem` SHA-256 `42188f73a3ddf2c10a24827def3a2ee004a4672851103c5a8fb3571e7e41760e`。Microsoft 将 macOS 上显式启用的 NuGet 包签名验证列为不受支持。[平台支持与信任来源](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)

| 适配器及精确内核 | 当轮下载、磁盘残图与四件维护包 | 包侧决定及目标承接方 |
| --- | --- | --- |
| `10.5.4` → `Du.Abp [10.5.4]`，03:04:21.612632–03:04:34.024429 UTC | 严格还原退出 `1`。34 个包文件请求获 HTTP OK，磁盘留 15 件 nupkg，失败残图 14 包。四件维护包均在残图中，所选 DLL、nuspec 精确边和缓存实物的签后包摘要均已核对，和同版历史实物一致。本轮未单独验签这四件包。 | **暂不能判定**。由当前版采用方指定目标用途与宿主，交其构建环境负责人按此闭包复验。 |
| `10.5.2` → `Du.Abp [10.5.1]`，03:04:32.155794–03:04:39.893637 UTC | 严格还原退出 `1`。请求 34 个不同包版本，四件维护包请求均获 HTTP OK。磁盘仅留 2 件 nupkg，失败残图只含 `Microsoft.Extensions.DependencyInjection.Abstractions 10.0.15`；四件维护包摘要、精确边和 DLL 身份来自同版历史签后实物。 | **暂不能判定**。由历史组合采用方确认仍维护的场景、负责人及目标宿主，再由该环境负责人用本版内核独立复验。 |

两份失败残图均标记 `success=false`。另外两轮历史业务各成功选入 30 包，当时仅在还原中关闭自动验签，随后以 `10.0.15` 执行 Castle、`IObjectMapper`、静态映射和按键集合探针，四个维护 DLL 各在 `Default` 上下文唯一实载，两版的集合变化均为更新键 10、插入键 30、移除键 20。历史四包各自单独验签退出 `0`。两版的其余两个维护包均为 `Du.AutoMapper.Collection 11.0.1` 和 `Du.AutoMapper 14.0.1`，适配器与 Collection 对引擎均为精确约束。本轮两版均未取得成功图，未做同轮 Release 构建、实载和业务运行。两版均仍使用旧引擎；#4604 由独立 `14.0.2` 修复，本次尚无实际采用方配置及业务影响可用来判定下游联动。[历史四包签后摘要和实载 DLL](r5-mapper-4604-release-scope.md#两版适配器的严格还原) · [#4604 已验配置](r5-mapper-4604-release-notes.md)

两版均在下载后的包签名验证阶段失败。各有 14 条 `NU3028`（时间戳链 `ExplicitDistrust`，策略返回 `Deny`）和 14 条 `NU3037`（相应签名有效期届满），末尾汇总重复打印。两版诊断集合相同，各自与 12 月 5 日同版旧严格轮逐项一致。时间戳响应证书均为 `Symantec SHA256 TimeStamping Signer - G3`，SHA-256 `c474ce76007d02394e0da5e4de7c14c680f9e282013cfef653ef5db71fdf61f8`。每项签名类型各对应上述两条诊断。[NU3028](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3028) · [NU3037](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3037)

| 本轮尝试的第三方包 | 签名类型 | 另轮历史业务图 |
| --- | --- | --- |
| `Castle.Core 4.4.0`、`Castle.Core 5.1.0` | 仓库主签名 | 选 `5.2.1` |
| `Castle.Core.AsyncInterceptor 2.1.0` | 仓库主签名 | 选 `2.1.0` |
| `Microsoft.Extensions.DependencyModel 6.0.0` | 作者主签名、仓库副署 | 选 `6.0.0` |
| `Nito.AsyncEx.Context 5.1.2`、`Nito.AsyncEx.Coordination 5.1.2`、`Nito.AsyncEx.Tasks 5.1.2` | 仓库主签名 | 均选 `5.1.2` |
| `Nito.Collections.Deque 1.1.1` | 仓库主签名 | 选 `1.1.1` |
| `Nito.Disposables 2.2.1` | 仓库主签名 | 选 `2.2.1` |
| `System.ComponentModel.Annotations 5.0.0` | 作者主签名、仓库副署 | 选 `5.0.0` |
| `System.Diagnostics.EventLog 6.0.0` | 作者主签名、仓库副署 | 选 `9.0.18` |

本轮三项低版本仅在下载和验签尝试中出现。旧图可将 `Castle.Core 4.4.0/5.1.0` 的约束分别追至 AsyncInterceptor 和 Windsor，将 `System.Diagnostics.EventLog 6.0.0` 追至 `Castle.Core 5.2.1`。目前可定位时间戳证书和诊断，触发 `Deny` 的具体信任链节点或策略，以及是否必须修改维护包的依赖边，仍待取证。

每版最小补证为目标用途和负责人、脱敏宿主标识、OS／架构及实际 SDK／运行时、有效签名和时间戳信任来源、正常吊销与告警设置，以及独立空缓存访问 nuget.org 的回执。若宿主负责人需要隔离平台差异，可另用支持签名验证的 Windows 或 Linux SDK，在保持包字节相同的情况下对照。已定目标仍失败时，先由宿主负责人复核链和 SDK 差异，再将可定位的受影响签名与版本交对应的包或签名维护者。能定位适配器或内核必须调整的精确依赖边时，再由框架维护者提出本版补丁范围。

### 回执身份

以下诊断摘要由原件提取，保留 UTC、证书指纹、签名类型、逐包诊断、原始行号及证据摘要。维护者可以按身份向交接人索取脱敏副本。原始日志、失败残图和交接文件保存在维护机 Git 目录下 `r5-adapter-strict-20261206`，普通克隆可按下文从公开文件重建消费者。

| 维护机轮次 | 原始还原日志 SHA-256 | 失败残图 SHA-256 | 脱敏诊断 JSON SHA-256 |
| --- | --- | --- | --- |
| `10.5.4/maintenance-host-01` | `bbebd1f8797b7ef913d7af69f18de5104fafda41760a5ac7e2f43de8bcc5031e` | `c61b40cf8e35486bb7be4b051223d2a02332df48ae3455a1a28c0139593fb63b` | `c98b654f5f2284a90d501b609796a978a5c0f167ea5c32135bb001db0f6a3f14` |
| `10.5.2/maintenance-20261206T030431Z` | `6991184fd22af7fb59dd48ed269750c2a2a0aee9676bf6206ae3fbd4f1bf5aa0` | `b032fbfa2bc0bcb91a5861d190bf841ab5effaeb036a732a9a6f54e6ce8f6c71` | `896e298446b441024e180157836ff26e08558fff042506da9d8a078ea886a13f` |

离线复核对两版分别注入错内核和错宿主，并以实际历史业务回执的签名开关检验旧结果能否充当严格通过。以上三类每版均被拒绝，真实维护机失败回执也均不能进入通过分支。模拟项仅用于检验回执绑定。当前版指定目标回执已满足 2.1 的失败取证条件，双侧复核 3.1 等待历史版 2.2 回执。

## 从普通克隆准备本版消费者

1. 每版在单独的新目录中准备 `Consumer.csproj`、`global.json`、`NuGet.Config` 及两份探针源码。取仓内的项目模板、SDK 和 NuGet 配置。项目模板中唯一的 `PackageReference` 改为上表本行的包和方括号精确版本，`Nullable` 设为 `annotations`。保留模板中隔离上级构建属性、`net10.0`、SDK `10.0.404` 及运行时 `10.0.15` 的原基线设置。目标宿主若需其他版本，登记实际选择与原因。[项目模板](../../eng/r5-mapper-nullable-runtime/Consumer.csproj) · [SDK 基线](../../eng/r5-mapper-nullable-runtime/global.json) · [单源配置](../../eng/r5-mapper-nullable-runtime/NuGet.Config)
2. 从仓内复制最小消费者的 `Program.cs` 和 `ProbeModule.cs`。历史两轮均使用单根包输入，供本次比对；完整业务探针另有 Zero 与 SQLite 直接依赖，适用于关系型投影专项。[最小探针](../../validation/automapper-minimal/Program.cs) · [模块源码](../../validation/automapper/ProbeModule.cs)
3. 在消费者目录核对 `dotnet --info`、`dotnet --version` 及实际启用的签名验证。给本版、本轮的 `NUGET_PACKAGES`、`NUGET_HTTP_CACHE_PATH`、`NUGET_SCRATCH`、`NUGET_PLUGINS_CACHE_PATH`、`DOTNET_CLI_HOME` 和 `TMPDIR`（Windows 为 `TMP`／`TEMP`）分配独立目录，记录启动还原前均为空。宿主预检使用另设的临时目录，避免写入正式缓存。显式配置清除回退包目录。令 `DOTNET_NUGET_SIGNATURE_VERIFICATION=true`，沿用宿主正常的信任、吊销与告警设置。保存项目、配置、探针的摘要、命令、UTC、退出码及脱敏日志。

本次已从匿名普通克隆的 `f2b016207aa3fe8238bbdae72909de39fce4e919` 两次重建各版的五件输入，逐字节一致。以 LF 保存时，两份 `Consumer.csproj` 的 SHA-256 分别为 `e7ea6afa05db74e6e676a69433d62c3ddc51ac7a00634c4ac52128dc31ea2350`（`10.5.4`）和 `7cd4fa8f8dfa19e1249a3931c3c87c98a024623387ed897f25233162ac8c83ee`（`10.5.2`）。两版共用的 `NuGet.Config` SHA-256 为 `8e15dc51d7cb8145c214d2a9e0800d4a02979f3d0fca2bf10e860814387c116b`，其配置树与两份旧严格轮一致。

在上述目录中执行历史严格还原命令：

```sh
dotnet restore Consumer.csproj --configfile NuGet.Config --no-http-cache --force --disable-build-servers --verbosity normal
```

## 如何判定本版回执

| 实际情况 | 工程师交付什么 | 可作出的决定 |
| --- | --- | --- |
| 严格还原成功 | 核对签名诊断、实际包源、最终 `project.assets.json` 的版本、依赖边和选中资产。对四个维护包核验签后摘要与仓库签名。在同一目录执行 `dotnet build Consumer.csproj -c Release --no-restore`，再执行 `dotnet bin/Release/net10.0/Consumer.dll probe.json`。核对四个 DLL 的输出和唯一实载，以及 Castle、`IObjectMapper`、静态映射和按键集合的结果。 | 输入、签名、实载与旧业务都吻合时，该版在此宿主可按已验业务登记无需补丁。构建或业务失败则保留其阶段与证据。 |
| 严格还原失败 | 记录包名、版本、签名类型、诊断码、信任链信息和失败阶段。旧日志各有 14 条 `NU3028` 与 14 条 `NU3037`，涉及 11 个第三方包版本；这些是对照值。逐项区分求解时下载与最终选入。例如旧失败日志涉及 `Castle.Core 4.4.0/5.1.0`，另一次成功业务图选入 `5.2.1`。失败轮次的残留图注明状态。 | 若指向宿主信任或 SDK，登记宿主负责人及下一次严格复验条件。若能追到必须改动的维护包依赖边，提出该版独立补丁范围。仅有时间戳诊断或网络错误时，包侧维持暂不能判定并列最小补证项。 |
| 仅有一版或对照机完成 | 登记该版本、宿主与实测边界，给另一版列缺少的目标资料。 | 先更新已有证据的一行。历史关闭自动验签后的业务读回只作为当时的业务对照。 |

每版用独立路径存放原始日志与摘要，按运行身份绑定通过或失败的分支。需要比较两台宿主时先核对包字节和有效配置。两份目标回执到齐后更新补丁审查与维护计划，保留首次十入口决定对应的日期。

## 归档交付与其他事项

| 工作 | 可下达的时点与交付边界 |
| --- | --- |
| 首轮复审的 Git 交付 | 基点 `f2b01620` 下的 **17 个路径（11 修改、6 新增）** 已由 `6abd7d09` 交付，随后三批一同推送至 `03b934b9`。原清单在主仓 Git 目录 `r5-postrelease-20261206/archive/worktree-after.json`，SHA-256 为 `fefe6cf9d241da688cd4f5962a6ab6d2843597accb254b98b832ea8dac99fdd5`。随后的自动回归验收归档已推送 `7ab557108c6cfebba1c1c1b1229ccb8c672fcb00`，该提交唯一触发的维护工具 Python 回归通过。Windows 和 Linux 参考验收随后分别随 `b44dd6a7`、`0f8cb80b` 交付。[四批交付记录](r5-adapter-follow-up.md#工作进度与启动条件) · [上一归档 CI 47617795763](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47617795763) · [Windows 参考机归档](r5-adapter-windows-reference.md) · [Linux 归档交付与 CI](r5-adapter-linux-reference.md#归档交付) |
| 下游联动 | 收到可复核的 #4604 配置、实际根包及业务影响，或本次证实需调整包依赖时，评估对应下游。Collection 及适配器按自己的精确依赖、宿主和业务决定范围。[下游变更与回退条件](r5-mapper-4604-release-scope.md#各下游入口的最少变更) |
| 部署和后续维护 | 现场迁移保持 1/5，五类现场资料齐备后从 1.2 接续。AUTH-02 任一侧可信原件到齐即可先复核；跨实例恢复 D 与冻结 ERROR-01 沿原条件。新维护窗口或新事件从 12 月 6 日各来源检查点接续，CVE-2026-56158 保留独立官方范围检查点。[现场迁移](r5-site-runtime-migration.md) · [条件任务](r5-post-release-review-2026-12-06.md#有触发条件的工作) · [逐来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) |
