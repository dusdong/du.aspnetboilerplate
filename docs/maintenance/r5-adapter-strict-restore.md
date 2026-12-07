# R5 两版经典 ABP 适配器的严格还原复验

12 月 6 日发行后复审的十个入口中，八个无需补丁，两版适配器暂不能判定。原复审以 6/6 本地归档。本专项 **4/4**，按失败路径完成取证与分版复核，已同步稳定规范并本地归档。两版各自的单根消费者和指定 macOS ARM64 样例入口均在严格还原退出 `1`，两版包侧均为**暂不能判定**。[十个入口的原决定](r5-public-patch-review.md#十个入口的维护包判定) · [专项任务](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-strict-restore/tasks.md)

## 固定输入与可并行的范围

macOS 代表件对照已将 G2、G3 拒绝定位到同一中间证书，本机 Apple Valid 规则有只读查询和公开源码对照。Windows 11 ARM64 参考机已完成两版整套严格消费，均通过冷还原、四包逐件验签、Release 构建及最小映射。两个指定样例的结果见下文。[当前版代表件与规则](r5-adapter-target-follow-through.md)[macOS 节点证据](r5-adapter-follow-up.md#b--macos-同字节验签结果) · [Windows 参考机分版实测](r5-adapter-windows-reference.md#参考机分版结果)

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

两条路径均请求 `Du.Abp.AutoMapper 10.5.4`、`Du.Abp 10.5.4`、`Du.AutoMapper.Collection 11.0.1`、`Du.AutoMapper 14.0.1`，这四件均获 HTTP OK，结束时均未留下缓存归档，也未进入失败残图。常规 Host 求解时还请求 `Du.Abp 10.5.1`，该请求的 HTTP OK 同样只证明下载，失败残图中没有该内核。两轮因此没有同轮四包逐件验签、Release 构建或四 DLL 实载。常规 Host、隔离数据库和 `GetTasks` 业务验收均未启动。观察版有独立回执；常规 Host 的结论来自本轮。[观察版专项](r5-sample-observed-host.md)

`NU3028` 均报时间戳链 `ExplicitDistrust`（`Deny`），对应签名报 `NU3037`。单根使用 `Symantec SHA256 TimeStamping Signer - G3`，指纹见下文；常规 Host 另有四种包与签名组合涉及 `Symantec SHA256 TimeStamping Signer - G2`，SHA-256 为 `cf7ac17ad047ecd5fdc36822031b12d4ef078b6f2b4c5e6ba41f8ff2cf4bad67`。失败残图里的包和下载时涉及的全部包均可在原件核对。[NU3028](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3028) · [NU3037](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3037)

按 2.1 失败路径收件。代表件链诊断与范围见[当前版时间戳复核](r5-adapter-target-follow-through.md)。包侧决定和复跑入口见下文。

原件保存在维护机 Git 目录 `r5-sample-observed-host-20261206/adapter-target`。两条路径各有固定输入、宿主与信任信息、空目录、原生命令和退出码、原始日志、逐项目及去重后的逐包诊断、完整失败残图、下载和缓存清单。单根、常规 Host 的原始日志 SHA-256 分别为 `85bea8c5c78ebbe5d843757374f44908dfc66d96b4bfa605908aba885cd89e01`、`ceb0f2214a45a694eeba432f30842063febb5b5fa0f2cb06341f29f1db7d8cce`。

## 2026-12-06 历史版指定目标回执

指定目标为 `macos-arm64-interceptiondemo-r5-history`，在 macOS 27.2.1（26B131）、ARM64、SDK `10.0.404`（`2ab2854867`）和 .NET／ASP.NET Core `10.0.15` 上验证公开历史闭包与默认计时拦截器。Samples 维护者承接，个人待认领。单根固定 `Du.Abp.AutoMapper [10.5.2]` 和 `net10.0`。真实 `InterceptionProbe.csproj` 由 Samples 独立克隆 `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f` 的 Git 归档启动，以 `R5Sample=true`、`Configuration=Release`、`SelfContained=false`、`osx-arm64` 经 Application 引入 Core。Core 声明 `Du.Abp.AutoMapper [10.5.2]`、`Du.Abp.ZeroCore.EntityFrameworkCore [10.5.1]` 和 `Castle.Windsor.MsDependencyInjection 4.1.0`。主仓当前 Samples gitlink 为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。[历史样例固定源码](https://github.com/dusdong/aspnetboilerplate-samples/tree/3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f/InterceptionDemo/aspnet-core)

两轮各从六个互不共享的空目录出发，启用自动验签和在线吊销、使用同 SDK 的两束证书、默认信任与 TLS、唯一官方源 nuget.org。默认直连预检因 HTTP 302 截停，正式进程通过专用环回 TCP 透传保留原域和正常 TLS。四个官方端点预检均为 HTTP 200、零重定向，透传进程已回收。

| 原生入口与 UTC | 严格还原及逐包诊断 | 下载、缓存与失败残图 |
| --- | --- | --- |
| 单根 `Consumer.csproj`，10:07:55.082003–10:08:05.394364 | 退出 1。11 个第三方包版本，每码 14 条。 | 34 件 HTTP OK，缓存 1 件。唯一 `net10.0` 残图仅有 `Newtonsoft.Json 13.0.4`。 |
| 真实 `InterceptionProbe.csproj`，10:07:55.367820–10:08:11.060144 | 退出 1。Probe、Application、Core 各每码 14 条，原始每码 42 条，去重后每码 14 条，仍为相同的 11 个包版本。 | 54 件 HTTP OK，包含单根 34 件及新增 20 件。缓存 5 件，三个项目的 `net10.0` 与 `net10.0/osx-arm64` 残图均为同样 4 件。 |

样例残图四件为 `JetBrains.Annotations 2026.2.0`、`Microsoft.EntityFrameworkCore 10.0.15`、`Newtonsoft.Json 13.0.4` 和 `TimeZoneConverter 7.2.0`。另外留在缓存的 `Castle.Core 5.1.1` 未进入任何残图。两轮所有 `project.nuget.cache` 皆为 `success=false`。四件预期维护包（适配器 `10.5.2`、内核 `10.5.1`、Collection `11.0.1`、引擎 `14.0.1`）均 HTTP OK，均无缓存留存或残图选入。

两份原始日志按包版本、角色、诊断与相应证书指纹和同版维护机原回执核对，均匹配全部 28 项。14 条 `NU3028` 都是 G3 时间戳链 `ExplicitDistrust`，14 条 `NU3037` 都是对应签名有效期届满。历史版两轮的报错包和签名角色见下文维护机对照表。本轮单根残图留的是 `Newtonsoft.Json`，历史版维护机对照残图则留 `Microsoft.Extensions.DependencyInjection.Abstractions 10.0.15`。3.1 复核同时确认两轮都没有成功图、四个维护包逐件验签、Release 构建、DLL 实载、单根映射和样例十例运行。此前十例 PASS 证据仍按历史输入和当时运行条件使用。[样例十例的历史回执](../validation/samples.md#探针计数与退出状态复核)

两轮按 2.2 失败路径收件。单根和样例原始日志的 SHA-256 分别为 `d86558f291d74c04645d191ad08d0c3e8681b21f2234a88ba09b215773b6b647`、`87790d27cfa68853e0d38a8b83e60dd5e9a2616151779e9efa7125cca7be7489`。宿主输入、原生命令、空缓存、残图、交接及原件清单位于维护机 Git 目录 `r5-adapter-chain-followthrough-20261206/history/target`。该目录 `SHA256SUMS` 的 SHA-256 为 `d48aa544eb399927dff966249b199a66f896c09468a587303ac8c4a1bd4d3e77`。

## 指定目标的分版维护决定

| 版本与配套内核 | 任务收件、严格结果和业务范围 | 包侧决定及承接 |
| --- | --- | --- |
| `10.5.4`／`10.5.4` | 2.1 已收件。单根与常规 SimpleTaskSystem.Web.Host 均在签名阶段退出 1。未到同轮四包验签、构建、实载、映射及常规 Host 隔离库 `GetTasks`。观察版 Host 的成功实载和业务有独立条件。 | **暂不能判定**。SimpleTaskSystem 样例维护者承接，个人待认领。宿主和 SDK 验签维护者可从同宿主 G2／G3 规则与实物复核。处置可验证后，分别复跑单根和常规 Host，再验同轮四包、Release、DLL 和隔离库业务。 |
| `10.5.2`／`10.5.1` | 2.2 已收件。单根与真实 InterceptionProbe 均在签名阶段退出 1。未到同轮四包验签、构建、实载、单根映射及样例拦截十例。 | **暂不能判定**。Samples 维护者承接，个人待认领。宿主和 SDK 验签维护者用本版 G3 失败回执核对处置。处置可验证后，以本版原样例和单根各用新空缓存复跑，再验同轮四包、Release、DLL、单根映射和十个场景标识。 |

同一严格条件下，复跑需要已核实的宿主或 SDK 更新、新签名链实物，或有明确依赖边和业务依据的新闭包。目前代表件支持定位中间证书和本机规则，两版均缺证据定位到必须修改的维护包依赖边。若只收到现有失败条件的重复回执，维持暂不能判定。两版仍精确使用引擎 `14.0.1`，#4604 的 `14.0.2` 修复属于独立引擎消费组合。Samples 自维护隔离迁移已于 2026-12-07 验收 5/5。[时间戳复核与条件](r5-adapter-target-follow-through.md#apple-valid-规则与复跑条件) · [迁移验收](r5-site-runtime-migration.md)

3.1 已逐版核对两个目标入口及两个单根输入，对失败残图与最终图的边界复核通过。两版各自的错用内核、错用宿主和引用历史非严格业务结果，均在离线判据中被拒绝。目标宿主的原生失败回执亦不能进入通过分支。参考机严格通过继续按各自宿主使用。[离线判据](#回执身份) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-适配器严格还原的待判定项可按版本和宿主独立收口)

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

本轮三项低版本仅在下载和验签尝试中出现。旧图可将 `Castle.Core 4.4.0/5.1.0` 的约束分别追至 AsyncInterceptor 和 Windsor，将 `System.Diagnostics.EventLog 6.0.0` 追至 `Castle.Core 5.2.1`。该轮已定位时间戳证书和诊断，具体节点和策略当时待取证。后续代表包已单独定位链节点及本机规则。[后续链诊断](r5-adapter-target-follow-through.md)

每版最小补证为目标用途和负责人、脱敏宿主标识、OS／架构及实际 SDK／运行时、有效签名和时间戳信任来源、正常吊销与告警设置，以及独立空缓存访问 nuget.org 的回执。若宿主负责人需要隔离平台差异，可另用支持签名验证的 Windows 或 Linux SDK，在保持包字节相同的情况下对照。已定目标仍失败时，先由宿主负责人复核链和 SDK 差异，再将可定位的受影响签名与版本交对应的包或签名维护者。能定位适配器或内核必须调整的精确依赖边时，再由框架维护者提出本版补丁范围。

### 回执身份

以下诊断摘要由原件提取，保留 UTC、证书指纹、签名类型、逐包诊断、原始行号及证据摘要。维护者可以按身份向交接人索取脱敏副本。原始日志、失败残图和交接文件保存在维护机 Git 目录下 `r5-adapter-strict-20261206`，普通克隆可按下文从公开文件重建消费者。

| 维护机轮次 | 原始还原日志 SHA-256 | 失败残图 SHA-256 | 脱敏诊断 JSON SHA-256 |
| --- | --- | --- | --- |
| `10.5.4/maintenance-host-01` | `bbebd1f8797b7ef913d7af69f18de5104fafda41760a5ac7e2f43de8bcc5031e` | `c61b40cf8e35486bb7be4b051223d2a02332df48ae3455a1a28c0139593fb63b` | `c98b654f5f2284a90d501b609796a978a5c0f167ea5c32135bb001db0f6a3f14` |
| `10.5.2/maintenance-20261206T030431Z` | `6991184fd22af7fb59dd48ed269750c2a2a0aee9676bf6206ae3fbd4f1bf5aa0` | `b032fbfa2bc0bcb91a5861d190bf841ab5effaeb036a732a9a6f54e6ce8f6c71` | `896e298446b441024e180157836ff26e08558fff042506da9d8a078ea886a13f` |

离线复核对两版分别注入错内核和错宿主，并以实际历史业务回执的签名开关检验旧结果能否充当严格通过。以上三类每版均被拒绝，真实维护机失败回执也均不能进入通过分支。模拟项仅用于检验回执绑定。这是维护机回执的离线对照。两版指定目标随后分别从其原始日志和失败残图独立复核。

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
| 部署和后续维护 | Samples 自维护隔离迁移已于 2026-12-07 验收 5/5。其他采用方仍按自己的应用、两代入口、隔离库、备份和业务键复验。AUTH-02 任一侧可信原件到齐即可先复核；跨实例恢复 D 与冻结 ERROR-01 沿原条件。新维护窗口或新事件从 12 月 6 日各来源检查点接续，CVE-2026-56158 保留独立官方范围检查点。[现场迁移](r5-site-runtime-migration.md) · [条件任务](r5-post-release-review-2026-12-06.md#有触发条件的工作) · [逐来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) |
