# Du.Abp 10.6.0 正式版指南草案

**整线未验收，GitHub Release 未发布。** 生产默认仍用 [v10.5.4 完整组合](r5-public-install.md#webhook-出站保护安装)。本页展开[安装与说明草案](106-next-release-preparation.md#release-notes-草案未发布)，供隔离核验。包名链接只定位目标版本，能否使用取决于当次签后实物和消费结果。正式进度另查[当前结果](106-next-release-preparation.md)。MailKit 主符均已关闭，修订符号待查，**原 13、14 禁发**。

## 精确版本

[定稿依据](106-final-materials.md)与[冻结索引](../../eng/stable_106_inventory.json)给出 27 个身份、40 条受控直接依赖。下表按主包、符号位置列出目标版本和 [Mit14 预览起点](../../eng/mit14-preview/inventory.json)。最后一列指向直接前置的主包位置，不含第三方依赖。按需引用入口包，无须安装全部 27 个包或直接引用符号包。

| 位置 | NuGet 目标 | 预览组合 | 正式目标 | 受控前置 |
| --- | --- | --- | --- | --- |
| 1–2 | [Du.Abp](https://www.nuget.org/packages/Du.Abp/10.6.0) | 10.6.0-preview.2 | 10.6.0 | — |
| 3–4 | [Du.Abp.AspNetCore.SignalR](https://www.nuget.org/packages/Du.Abp.AspNetCore.SignalR/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 5–6 | [Du.Abp.Castle.Log4Net](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 7–8 | [Du.Abp.EntityFramework.Common](https://www.nuget.org/packages/Du.Abp.EntityFramework.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 9–10 | [Du.Abp.HangFire.AspNetCore](https://www.nuget.org/packages/Du.Abp.HangFire.AspNetCore/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 11–12 | [Du.Abp.MailKit](https://www.nuget.org/packages/Du.Abp.MailKit/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 13–14 | [Du.Abp.OpenTelemetry](https://www.nuget.org/packages/Du.Abp.OpenTelemetry/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 15–16 | [Du.Abp.RedisCache](https://www.nuget.org/packages/Du.Abp.RedisCache/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 17–18 | [Du.Abp.Web.Common](https://www.nuget.org/packages/Du.Abp.Web.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 19–20 | [Du.Abp.Zero.Common](https://www.nuget.org/packages/Du.Abp.Zero.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 21–22 | [Du.AutoMapper.Collection](https://www.nuget.org/packages/Du.AutoMapper.Collection/11.0.2) | 11.0.2-preview.1 | 11.0.2 | 复用 |
| 23–24 | [Du.Abp.AspNetCore](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1、17 |
| 25–26 | [Du.Abp.AutoMapper](https://www.nuget.org/packages/Du.Abp.AutoMapper/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1、复用、21 |
| 27–28 | [Du.Abp.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.EntityFrameworkCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 7 |
| 29–30 | [Du.Abp.Zero.Ldap](https://www.nuget.org/packages/Du.Abp.Zero.Ldap/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 19 |
| 31–32 | [Du.Abp.ZeroCore](https://www.nuget.org/packages/Du.Abp.ZeroCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 19 |
| 33–34 | [Du.Abp.Extension](https://www.nuget.org/packages/Du.Abp.Extension/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 25、19 |
| 35–36 | [Du.Abp.HtmlSanitizer](https://www.nuget.org/packages/Du.Abp.HtmlSanitizer/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1、23 |
| 37–38 | [Du.Abp.Serilog](https://www.nuget.org/packages/Du.Abp.Serilog/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 23 |
| 39–40 | [Du.Abp.ZeroCore.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.ZeroCore.EntityFrameworkCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 27、31 |
| 41–42 | [Du.Abp.ZeroCore.OpenIddict](https://www.nuget.org/packages/Du.Abp.ZeroCore.OpenIddict/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 31 |
| 43–44 | [Du.Abp.AspNetCore.OpenIddict](https://www.nuget.org/packages/Du.Abp.AspNetCore.OpenIddict/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 23、31、41 |
| 45–46 | [Du.Abp.SqlSugar](https://www.nuget.org/packages/Du.Abp.SqlSugar/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 1、33 |
| 47–48 | [Du.Abp.Web.Extension](https://www.nuget.org/packages/Du.Abp.Web.Extension/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 23、33 |
| 49–50 | [Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 19、39、41 |
| 51–52 | [Du.Abp.Infrastructure](https://www.nuget.org/packages/Du.Abp.Infrastructure/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 23、27、33、45 |
| 复用 | [Du.AutoMapper](https://www.nuget.org/packages/Du.AutoMapper/14.0.2) | 14.0.2 | 14.0.2 | — |

**观测包按[独立修订](106-open-telemetry-revision-batch.md#选择正确的材料)核实。** 表中 13–14 只标位置。修订清单 SHA-256 为 `1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae`。同名原件、内置演练批和草案均不可替用。仅按有效修订 `otel-main` 和 `otel-symbols` 的实际结果判断，旧账关联不作为条件。其余 50 件按原定稿，复用引擎及原符号只复核。已公开的修订主包只续验，符号的历史 404 无法证明从未发送。

## 最小安装复核

[2026-12-27 SignalR 实测](106-release-readiness.md#signalr-单库验收)使用 SDK 10.0.405、仅 nuget.org、空缓存，直引 `Du.Abp.AspNetCore.SignalR [10.6.0]` 与 `Du.Abp.Castle.Log4Net [10.6.0]`，传递解析同版核心。工作单元、日志和两次独立连接 Echo 通过，未验并发与异常重连。该记录只覆盖当时的组合。

**2026-12-29 单核心示例离线复验通过。** 仅把下方配置的 nuget.org 替换为本地镜像，在禁网、全新目录和空缓存中用 SDK 10.0.405 还原 32 个包，Release 构建及运行退出码均为 0。SDK 另提示“验证工作负载时遇到问题”，未更新工作负载，未确认提示原因。

- 资产图中的唯一受控包与锁文件均指向 Du.Abp 10.6.0。缓存主包与[历史签后归档](106-standard-batch-plan.md)的 SHA-256 均为 `c3bc37010cd45379d2000c2d64b5cf04b63748a5fc65d3859c4f327d17d3ed19`。其余 31 个还原归档逐个匹配定稿清单的外部依赖摘要。
- 进程加载的是 Release 输出目录中的 Abp.dll。实载、输出文件和缓存包内 DLL 的 SHA-256 均匹配下方冻结值。本轮未重新验签，未验证当前公开可用性。

**2026-12-30 第二批复核。** 仅替换下例的源地址，使用已验签后核心归档和本地第三方镜像。SDK 10.0.405 在禁网环境中以空缓存还原 32 包、Release 构建及运行通过，另以 `--locked-mode` 还原通过。归档、锁定的第三方输入和实载 DLL 摘要一致。SDK 仍提示工作负载核验问题，未更新工作负载。未访问公开源、数据库或远端服务。

**下面的公开源安装仍待复跑。** 先确认公开主包可匿名取得、验签及冻结成员匹配。在不继承仓库构建配置的全新空目录，用 POSIX shell 和 .NET SDK 10.0.405 执行。按次新建目录，禁止复用其他试验的缓存。

```sh
set -eu
test "$(dotnet --version)" = 10.0.405
export NUGET_PACKAGES="$PWD/packages" DOTNET_CLI_HOME="$PWD/home"
unset NUGET_FALLBACK_PACKAGES
cat > NuGet.Config <<'CONFIG'
<configuration>
  <packageSources><clear/><add key="nuget.org" value="https://api.nuget.org/v3/index.json"/></packageSources>
  <fallbackPackageFolders><clear/></fallbackPackageFolders>
</configuration>
CONFIG
cat > Probe.csproj <<'PROJECT'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <OutputType>Exe</OutputType>
    <DisableImplicitNuGetFallbackFolder>true</DisableImplicitNuGetFallbackFolder>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Du.Abp" Version="[10.6.0]" />
  </ItemGroup>
</Project>
PROJECT
cat > Program.cs <<'CS'
var assembly = typeof(Abp.AbpException).Assembly;
System.Console.WriteLine(assembly.Location);
var hash = System.Security.Cryptography.SHA256.HashData(System.IO.File.ReadAllBytes(assembly.Location));
System.Console.WriteLine(System.Convert.ToHexString(hash));
CS
dotnet restore Probe.csproj --configfile NuGet.Config --no-http-cache --use-lock-file
dotnet build Probe.csproj -c Release --no-restore
dotnet run --project Probe.csproj -c Release --no-build
```

对照 `packages.lock.json`、`obj/project.assets.json` 和还原日志，受控包应仅有 Du.Abp 10.6.0。将缓存主包与独立验签的公开下载比对 SHA-256。编译引用、输出与打印的实载 Abp.dll 均应匹配索引 `packages.Du.Abp.dll` 的 SHA-256（忽略大小写）`45874e6c9244b6ce8ac57b6ab66530136d7ee0703e4ebc629d8555ad953867b7`。失败保留日志并停止。此例只检查核心还原与加载。整线公开后，最小 Web 后端可另测 `Du.Abp.AspNetCore [10.6.0]` 和 `Du.Abp.EntityFrameworkCore [10.6.0]`，应同时解析同版核心、Web.Common 和 EntityFramework.Common。

## 升级和回切演练

两条路径均待实测。每条用独立副本，先跑通旧版，保存提交、SDK、精确包图和来源、锁文件、程序与迁移器、配置、迁移历史及可恢复的数据快照。记录租户、权限、关键读写与登录请求的预期结果，先验证备份可以还原。

- **从 10.5.x 出发。** 先测 v10.5.4 的八个 10.5.4、三个 10.5.1 及映射 14.0.1、11.0.1。逐项目将宿主、迁移器及引用链对齐到 `net10.0`，按表升级十一款框架包和映射两包，按需引入独立组件。逐项核配置来源、连接目标和 Provider、认证地址与回调、租户、缓存前缀、后台任务及观测出口，替换为隔离目标。核迁移差异后先跑迁移器，再启动宿主。其他 10.5.x 补丁需分别取证。
- **从 [10.6.0-preview.2 组合](mit14-preview-release.md#安装与回退)出发。** 按表替换项目或生效的集中版本文件中的所有直接引用。保留 14.0.2 引擎，分别替换集合与两组不同后缀的组件。撤出本地源、预览映射和维护包源码引用，在新目录冷还原并重建锁，审查差异后再以 `--locked-mode` 复核。任何受控包残留预览、旧版或其他来源即停止。其他预览逐批另验。

两路都核新图、实载、迁移历史、原数据及同组请求，再主动演练正常回切和迁移中断恢复。停新进程与写入，隔离新增数据并核对去向，恢复匹配的数据点、旧配置、旧应用和迁移器、原源与锁，用旧工具核历史、读写和请求。预览回切仅回到隔离试用环境。记录失败步骤与恢复耗时，未恢复一致性前保持停写，禁止仅降包连接已迁移库。

## Release Notes 草案（未发布）

Du.Abp 10.6.0 的十一款框架包仅提供 `net10.0`，保留 `Abp` / `Abp.*` 命名空间、程序集名称和公共类型全名。`Du.` 用于 NuGet 包名。相较 v10.5.4，旧目标宿主需先完成 .NET 10 迁移。十四款组件独立编号 0.2.0，集合更新至 11.0.2，引擎沿用预览组合的 14.0.2。两款映射包的冻结 DLL 位于 `lib/net8.0`，不能据此扩大框架支持范围。按[映射指南](../compatibility/automapper.md)核配置、原对象更新、集合和查询投影。

观测修订恢复 Hangfire 自动跨度及许可说明，仍依赖 `OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1`。须复核实际依赖锁、许可、插桩输出及采用方对 beta 的限制。不能删依赖后声称通过。现有[分项实证](106-release-readiness.md)不能推及整线、任意平台、数据库、浏览器或升级路径。安装与回切见上文。

发布前据下列检查回填实际日期、标签与源码固定链接、逐包校验附件、成功和失败组合、已知限制、两路回退结论及支持边界。所有安装步骤和脚本必须能从公开固定版本取得。未核项目保持待验。

## 公开附件隔离方案

**准备阶段，不发布。** 原草稿的 52 件用于核定历史及逐件执行，含禁止公开的原第 13、14 件。保持原草稿、附件、标记、附注标签及目标不动。提前准备独立的公开清单，待[两个有效修订结果](106-next-release-preparation.md#第-14-位的条件分支)、实际消费和平台操作条件均可核后再决定发布方式。

| 清单范围 | 取值依据 | 隔离检查 |
| --- | --- | --- |
| 1–12、15–52 共 50 位 | 冻结件键、生产提交和逐件公开验收 | 主包分列签前与公开签后摘要。符号引用同版主包、符号归档及服务 PDB 证据 |
| 13、14 两位 | 按独立清单核 `otel-main`、`otel-symbols` 与公开实物结果 | 不按同名或同版选件。原附件 ID、原件摘要及指向原件的链接均不得进入公开候选。修订结果未齐即列缺口 |
| 复用引擎、说明与校验文件 | 复用引擎只链接已验版本。正文和校验文件从同一有效清单准备 | 不把复用件计入 52 位，不附私有原件和运行路径。逐份核文件名、来源、字节数及摘要 |

[交付汇总](../../eng/release_delivery.py)只生成说明正文和一份 `SHA256SUMS.txt`，不重复上传二进制。53 条校验值覆盖 26 对主符和一个复用引擎主包。主包取已验签后下载摘要，符号取实际公开归档摘要。同版主包和服务 PDB 另核，PDB 摘要不能代替符号归档摘要。

- `prepare(audit, report, *, target=None, acceptance=None)` 复用实物核验及进度报告，按包源、包 ID、精确版本和种类合并。结果必须匹配位置、来源和候选摘要。只计入有证据的 `verified` 或 `reuse`。缺件、未关、未核或隔离结果只列缺口，重复键、同键异物、误用签前值和符号错配均停止。
- `verified` 和 `missing` 是本地核对明细。缺证时仍可预览说明，状态为 `draft`，`checksums` 为空，无公开附件。证据齐备才返回 `candidate`、正文和校验文件内容及其长度、SHA-256。任何情况下 `releaseReady` 都为假。发布权限单独核准，禁止将整份运行报告作为公开附件。
- `target` 来自另获准的只读观察，含 `tagObject`、`tagCommit`、既有绑定的 `draftId` 和 `assetsSha256`，以及两份带完整附件清单的 Release 对象 `original` 和 `public`。核原草稿的 52 个附件及 ID 摘要。新目标须在同仓、同固定标签与提交，ID 不同，仍为正式版的空草稿。平台允许两者并存一事尚未查实，不能据此创建新对象。不可隔离只暂停 GitHub Release，保留已验逐包结果。
- 发布后用 `readback` 比对最新观察与匿名下载的校验文件字节。核原标签、草稿、附件及标记不变，新对象已发布、正文和链接逐字一致、仅含核准校验文件且下载值一致。记录 Release ID 与时间。响应不明先查原操作。

## 余件执行和说明生成

[共用执行器](../../eng/release_scope.py)只接收[离线核对](../../eng/release_readiness.py)通过的定稿、独立修订和复用件。按目标源、包 ID、精确版本、主符种类查进度。`report` 的 `remaining` 仅统计 15–52。第 11、12 件复用关闭结果，第 14 位只核独立修订。原 13、14 不进入待发范围。

维护者只核准具体范围、执行提交、实物、来源、允许动作和 UTC 到期时间。先确认旧入口停止、无相交写入和未决意向，使用同一个持久目录。原入口的 10–12 许可不能替代本次核准。出现 `STOP`、到期或冲突时停止新增写入。已受理的主包暂不可见时，仅阻塞依赖该件的目标。已经放行的托管作业须另查结果，本地停止不能撤回已发请求。

- [批量发行](106-batch-publishing.md)按核准范围一次派发，就绪目标串行推送，已受理目标并行续验。直接依赖与符号对应的主包须先取得签后核验结果。未知发送停写。新普通件无需逐件等待凭据到期。[原托管通道](106-stable-publishing.md#第-12-件与第-1552-件托管通道)的旧意向沿用原关闭判据。
- `draft` 用同一清单生成精确版本表、安装和升级回切提示、限制与 53 条候选校验值。`candidateChecksums` 对应实际候选字节，其中主包签前值不能用来校验公开签后下载。`signedMainSha256` 仅来自实际核验。说明草稿没有公开附件，禁止上传旧草稿或据此宣布整线完成。

### 已受理普通件的公开续验

[验证端](../../eng/release_public_verify.py)只做匿名读取。每个 SDK 检查和消费使用独立目录及环境，不把上传凭据传给样例。最多并行查验四件。按公开源、执行提交、定稿、SDK 和系统环境区分证据，在原范围目录共享同一主包的签后核验结果。各件 `checks` 保留每轮结果，每次尝试单独留存。重启复用时核实绑定、摘要和原件。异物、未列出、错误签名、错版依赖、行为失败或源码不符立即停止。

| 待验原因 | 在有效读取许可内的下一步 |
| --- | --- |
| `public-index` | 补查确切返回 404 的登记或归档。主包须核精确 Listed、仓库签名、时间戳、所有者、生产来源、冻结成员和 DLL。逐包消费前核齐直接及传递依赖 |
| `restore-index` | 仅在唯一正式源明确报目标精确版本的 NU1102 时，换新空缓存重试消费。核还原图、缓存归档、编译与实载 DLL 和场景调用 |
| `pdb-index` | 同版公开 DLL 与符号归档的调试标识、校验和、嵌源和 Source Link 已核，服务 PDB 各地址均为 404 时只补查 PDB |
| `source-timeout`、`source-unavailable` | 服务 PDB 已核，按文档地址及嵌源摘要补取超时、404 和尚未核验的文档，保留首败 |

默认每轮 900 秒，整批 3600 秒，均受核准期限和停止条件约束。单轮耗尽后自动续查，总预算耗尽保留待验，另批只读。报告的 `waiting` 按件列出最近一轮待验原因，`indexWaitSeconds` 为范围退避等待。每次查验的 `verification` 分列起止时间、耗时、执行和复用项。并发耗时有重叠，不能相加作为总历时。

在发行仓运行 `python3 -ESB -m unittest eng.tests.test_release_public_verify eng.tests.test_release_consumption eng.tests.test_release_delivery eng.tests.test_release_scope -v`。虚拟时钟覆盖 39 分钟服务 PDB 延迟及单次源码超时。另按[逐件隔离消费](106-next-release-preparation.md#逐件隔离消费)运行真实候选，区分传输替身和实物验收。

### G6 整线消费与升级证据

交付汇总从调用方已验证的同一有效组合取 `acceptance`，记录六项回执的 SHA-256。每项来源和实物在对应验收入口确认，不能自行填写摘要代替实测。

| 回执 | 验收入口与范围 |
| --- | --- |
| `install` | [最小安装复核](#最小安装复核)，仅用公开源、空缓存、精确版本、锁、构建与实载 |
| `consumer` | 下节第 1 项的整线公开消费，覆盖签后主包、同版主符、40 条受控边、第三方闭包及代表行为。缺整线实证即列缺口，即使逐件已齐也不能关闭 |
| `upgrade1054`、`rollback1054` | 从 [v10.5.4](#升级和回切演练) 升级并恢复原组合 |
| `upgradePreview`、`rollbackPreview` | 从 [10.6.0-preview.2 组合](#升级和回切演练) 升级并恢复隔离试用环境 |

[单项消费](../../eng/release_consumption.py)在无上传凭据的验证端执行。[本地组合入口](../../eng/ready-106/README.md)只覆盖候选，不能提供 `consumer`。公开整线验收仍须待实物齐备后另行执行。模板、业务宿主和生产支持结论单列。

## 正式收尾条件

以下均待执行，与[正式任务 3.2](../../openspec/changes/prepare-106-stable-publishing/tasks.md)同步核证。每一步分别记录输入、环境、命令、退出码、首败、复验和结论，前项通过不授予后项权限。

1. **整线公开消费。** 按有效清单确认所有必需结果、适用关闭和复用依据，零冲突、零未决。取消旧账必须连续写满 52 行的条件。按[逐件场景](106-next-release-preparation.md#剩余组件准入与场景)核 26 对及复用引擎。逐件核来源、签前摘要、签后匿名下载摘要、签名与时间戳、冻结成员，按同版 DLL 的 CodeView、校验和核符号归档、服务 PDB、Source Link 和源码。分入口空缓存仅用 nuget.org，合并覆盖 40 条受控边及第三方闭包。核锁、缓存主包、编译、发布与实际加载，记录平台、SDK、运行时和 Provider。复跑安装示例和两路升级回切。另以普通用户身份从公开固定模板新装，核空测试库迁移、宿主 HTTP、租户与授权、授权码和刷新、双进程及真实业务。模板、单包与整线分列，缺项停止。
2. **标签、附件与 Release。** 按[原定稿规则](106-stable-publishing.md)核附注 `v10.6.0` 对象 `ff34460deb454d4f17b9b98e0a43a156269de783`、目标 `c4cad97d4135b82da2eafc8b6e5f55027754e58d`、生产提交和七个 gitlink，另记执行提交。草稿应为 `draft=true`、`prerelease=false`，`target_commitish` 与目标完整 SHA 相同。核原 52 件 ID、名称、字节、摘要、状态和标记。**不得直接公开含原 13、14 的草稿。** 保留原件，另决[公开附件隔离方案](#公开附件隔离方案)，逐项核有效修订、校验清单及说明，禁止同名覆盖、移动标签或拿签前包冒充公开下载。无法隔离即停。标签、附件、Release 分别获准后才执行相应动作。发布后匿名回读标签目标、正文、链接、附件清单及下载摘要，记录 Release ID 和时间。响应不明先查原操作。
3. **默认版与维护线。** 公开回读及兼容、升级、恢复证据齐备后，分别决定框架与模板默认组合、维护线、支持范围及 Latest。记录生效版本、回退触发条件和原入口，复跑新旧指南。未决时保留原默认，生产切换独立决定。
4. **归档。** 逐项对照任务和[公开发行规范](../../openspec/specs/public-package-release/spec.md)，依规范依赖顺序严格校验。保留本版的来源、工具、标签对象及目标、结果和附件摘要。旧原件不动，异常按需查证。仅公开脱敏结论，修订另增记录。缺证项保持活动，归档另决。

## 下版维护手册（待本轮复盘）

- **准备。** 新版本独立建批。选择版本及范围，工具自动核来源、变更、依赖、复用、主符和验证场景，生成待核清单。普通换版只改配置与必要数据，旧授权、凭据和例外不跨批。
- **执行。** 核准冻结范围后自动逐件执行、验收、记进度并报告。已确定的成功件只复用。当前[日常样例](release-daily.md)仍限隔离，P2 暂停。
- **异常。** 漂移、冲突、结果不明或预算耗尽立即停写，保留首败和原意向。已受理只续验，未知不重发。另行授权恢复前须证明安全。按[实际成本和交付结果](dual-release-paths.md#1-目标流程)改善操作。
