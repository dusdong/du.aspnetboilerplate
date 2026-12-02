# R5 Webhook 出站保护候选指南

本页登记默认发送边界、迁移责任、冻结候选实物和四入口验证方法。Webhook 业务回执、数据库接续与回退使用同一批候选。框架补丁已交付源码，本地候选验收及 OpenSpec 归档已完成，Webhook 补丁的正式发行和签后复验另行推进。[归档任务](../../openspec/changes/archive/2026-12-02-backport-r5-webhook-outbound-protection/tasks.md) · [四入口预期清单](r5-webhook-candidate-matrix.json)

## 固定输入及公开证据

| 输入 | 固定身份 |
| --- | --- |
| 公开组合 | `v10.5.3`，解引用为 `791a6d46ff82c5de304ff132a396f456f82fd998`。 |
| 公开框架基点 | `aspnetboilerplate@7d9a9d88e491567bc36c7e8d14c5ed930574e69b`，与公开 `v10.5.3` 的框架 gitlink 一致。核心签后包的 Webhook 源码与此基点相同，基点已包含 #7223 应用视图保护。 |
| Webhook 源码交付 | `aspnetboilerplate/dev@4ee958b9747dbff17030aa470a15750d5b513d2c`，唯一父提交为上述框架基点，树为 `77cd3c4491201f412e7c57e0bff5c2eb8b8aa2b7`。五份文件的差异已逐件与受验原件核对。[框架交付提交](https://github.com/dusdong/aspnetboilerplate/commit/4ee958b9747dbff17030aa470a15750d5b513d2c) |
| 消费模板 | `module-zero-core-template@2e9536872673a7ff1986a19e798c51684d16afe5`，树为 `b6a9e7386e3073e820eed83fe418d6c6096468bc`。公开 tag 中另有模板 gitlink `870828ac916c8a7e56e320777a904232f9d64aca`。 |
| 消费样例起点 | `aspnetboilerplate-samples@3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。固定模板的 Webhook 表迁移可作架构参考，实际通知回执取维护方消费的运行结果。 |

包一复用发布者在 macOS ARM64、SDK `10.0.404`、`osx-arm64` 和单一 nuget.org V3 源下的四份 `v10.5.3` 原图。逐入口核对随发行登记的构建报告、图摘要、所选资产、缓存归档和来源。用公开校验附件、历史验签登记与签名成员摘要确认 13 个签后归档的身份。两代 Host 的前版 `v10.5.2` 原图只在 `Du.Abp.AspNetCore` 的解析版本有差异，两代 Migrator 的解析包版本一致。机器清单含两版原图摘要和逐包签后 SHA-256、nuspec 组、资产和依赖边。[公开实包与原图审查](r5-public-patch-review.md#两版四入口的原图和资产差异) · [发行校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json)

原图是历史公开发行构建保存的 `project.assets.json`。普通克隆缺少原件时，可基于固定模板在隔离副本按公开版本改写精确引用，再分别用对应 TFM 和独立空缓存从单一公开源还原各入口。将这种结果登记为定向补图，记录对应版本、源码、环境、包源、命令、退出码和新图摘要。补图用于重查依赖闭包，发行时的字节、Release 和进程证据仍取各自的历史原件。本次四份 `v10.5.3` 原图均核对通过，定向补图为 0。[公开消费命令及输入](r5-public-release.md#应用视图保护单包的公开消费) · [定向补图条件](../../openspec/changes/archive/2026-12-02-review-r5-app-view-public-baseline/design.md#工作包-3--原图运行回执和定向补图)

## 候选包与四入口

八个候选统一使用本地预发行版本 **`10.5.3-webhook.20261202.1`**。发布在公开组合中的裸版本 `10.5.1` 是含下限的最低版本。该候选高于 `10.5.1` 和 `10.5.2`，公开沿用件的最低约束继续成立。候选间原有精确边改为 `[10.5.3-webhook.20261202.1]`，模板换包层也以该值精确声明候选，显式把预发行版本纳入解析。保留候选到沿用件的原约束。已用 SDK `10.0.404` 自带的 `NuGet.Versioning` 验算有关最低范围和精确范围，实际解析以四入口的独立空缓存原图为准。此版本仅用于本地候选，正式版本、tag 和公开发行另行决定。[NuGet 版本范围](https://learn.microsoft.com/en-us/nuget/concepts/package-versioning) · [预发行版本解析](https://learn.microsoft.com/en-us/nuget/concepts/dependency-resolution#version-ranges-and-prerelease-versions-with-packagereference)

| 类别 | 包及公开版本 | 依据 |
| --- | --- | --- |
| 源码回补 | `Du.Abp 10.5.1`、`Du.Abp.AspNetCore 10.5.2` | 分别覆盖核心默认传输和 ASP.NET Core 默认具名传输。保留 `net9.0` 与 `net10.0` 两套资产。 |
| 只调整依赖 | `Du.Abp.AspNetCore.SignalR 10.5.1`、`Du.Abp.AutoMapper 10.5.2`、`Du.Abp.Castle.Log4Net 10.5.1`、`Du.Abp.Zero.Common 10.5.1` | 四包分别精确依赖公开核心。在实际入口所选的 `net9.0` 组改为精确依赖候选核心。 |
| 只调整依赖 | `Du.Abp.ZeroCore 10.5.1`、`Du.Abp.ZeroCore.EntityFrameworkCore 10.5.1` | 沿 `ZeroCore.EntityFrameworkCore → ZeroCore → Zero.Common` 两级精确边纳入候选。第一项依赖候选 Zero.Common，第二项依赖候选 ZeroCore 和公开 EF Core 包。两代入口均选 `net9.0` 组。 |
| 沿用公开签后归档 | `Du.Abp.Web.Common 10.5.1`、`Du.Abp.EntityFramework.Common 10.5.1`、`Du.Abp.EntityFrameworkCore 10.5.1` | 前两项对核心为裸最低版本，第三项对 EF 公共组件同为裸最低版本。保留三个原归档和已核验的版本。 |
| 沿用公开签后归档 | `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1` | 保留适配器对两包及 Collection 对引擎的精确依赖，两代入口都选 `net8.0` 组。 |

| 入口 | 候选数 | 沿用数 | 所选 Web 组件 |
| --- | ---: | ---: | --- |
| `net9.0` Web.Host | 8 | 5 | ASP.NET Core、SignalR、Web.Common |
| `net9.0` Migrator | 6 | 4 | 无 |
| `net10.0` Web.Host | 8 | 5 | ASP.NET Core、SignalR、Web.Common |
| `net10.0` Migrator | 6 | 4 | 无 |

隔离副本保留原有项目引用关系。Core 精确引用 `Du.Abp.AutoMapper` 和 `Du.Abp.ZeroCore.EntityFrameworkCore`。Web.Core 精确引用 `Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR` 和 `Du.Abp.ZeroCore`。Web.Host 和 Migrator 各自精确引用 `Du.Abp.Castle.Log4Net`。固定模板提交使用对应的原名 `Abp.* 10.2.0`，改写只发生在消费副本。

候选验收使用独立本地候选源和已核验的公开沿用归档。以四入口清单核对实际版本、来源、所选资产和约束，重点核对被裸最低边引用的 `Du.Abp` 最终解析为同批候选。四入口逐包关联实际归档、Release 输出和进程；两代 Migrator 在三处核对三个 Web 组件的缺席。[每包及每入口预期清单](r5-webhook-candidate-matrix.json)

## 本地制包和四入口复核

在带本次源码和工具的主仓克隆中执行。子模块初始化后确认框架 HEAD 为交付提交且工作树干净，父提交和固定模板对象均可读。工具从交付提交与其父提交生成制包差异，模板消费从固定对象导出。

```sh
git submodule update --init aspnetboilerplate module-zero-core-template
git -C aspnetboilerplate rev-parse HEAD HEAD^
git -C aspnetboilerplate status --short
git -C module-zero-core-template cat-file -t 2e9536872673a7ff1986a19e798c51684d16afe5
```

若子模块采用浅克隆，先用 `git -C <子模块目录> fetch --unshallow origin` 补齐对象。已具备基点和受验工作树的历史复跑可在制包命令上追加 `--source-diff "$framework_diff" --source-diff-sha256 "$framework_diff_sha256"`，两项分别取交接中的原差异及独立登记的摘要。

需要 Python 3.12 或更高版本及 .NET SDK `10.0.404`。本地签后原件可用小写 NuGet 文件名汇集，并通过 `--originals` 输入。省略该参数时从 nuget.org 下载逐件核对，实际字节须符合预期清单。使用可用空间足够的临时目录作为 `--scratch`。四个消费入口各自创建新的包缓存、HTTP 缓存、插件缓存和 CLI 主目录。

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 eng/r5_webhook_candidate.py "$batch" --scratch "$scratch"
python3 eng/r5_webhook_candidate.py "$symbol_evidence" \
  --verify-symbols-from "$batch" --manifest-sha256 "$batch_sha256" --scratch "$scratch"
python3 eng/r5_webhook_consumer.py "$batch" "$build_evidence" \
  --manifest-sha256 "$batch_sha256" --scratch "$scratch"
python3 eng/r5_webhook_runtime.py "$build_evidence" "$runtime_evidence" --scratch "$scratch"
```

`batch`、`symbol_evidence`、`build_evidence` 和 `runtime_evidence` 取尚未创建的目录。制包命令输出新批次的 `manifest.json` SHA-256，填入 `batch_sha256`，并与八枚归档一同登记。沿用件在 `carry/`，两枚源码包的符号归档在 `symbols/`，各自的输入签后原件在 `originals/`。同名同版本的重建包属于新批次，业务与 Release 回执按各自清单区分。

复核原冻结件时，`batch` 指向从交接取得的原始目录，`batch_sha256` 使用下节登记的历史清单摘要，直接执行 `--verify-symbols-from`。符号入口核对批次内的历史差异原件及冻结清单所记源码，从干净的交付检出逐文件对账，再验证原包的 DLL 与 Portable PDB。

`Du.Abp` 与 `Du.Abp.AspNetCore` 使用框架已有 R4 和应用视图候选打包入口，保留双目标库及对应 Portable PDB。编译产品版本里登记工作树指纹，PDB 嵌入实际源码，包元数据不声明生产提交。ASP.NET Core 构建阶段取同批核心的对应资产，nuspec 保持对 `Du.Abp.Web.Common 10.5.1` 的原下限。六个依赖候选直接保留原签后包载荷和二进制来源，替换候选号及必要精确边，并移除修改后失效的原签名。原签后包保存在独立目录。五个沿用组件原封装使用签后归档。

补充 `--public-graph-index <包一 sources.json>` 可在保有历史原图的机器上逐入口验证快照 SHA-256，并输出公开原图与当前图的包版本和依赖差异。普通克隆可用上节的公开对照步骤复核历史约束。候选构建每入口保留原图、分源配置、实际解析来源及摘要、模板补丁、构建退出码、Release 输出清单。四个独立还原结果和 `bin/Release` 可供后续验收复用。

进程复核需要本机 Docker、运行时 9 和 10，以及入口脚本登记的 SQL Server 镜像。工具在本地环回创建本次独占容器和两个测试库，执行真实 Migrator 和 Host 入口，Host 使用独立的仅 API 静态清单请求匿名应用配置以验证启动。冻结 Release 文件保持原样。仅观测实际加载的程序集，未触发装载的映射组件在报告中记录。复核结束后清理本次容器。工作包 4 根据自身的新装、同库接续和回退场景准备数据库及恢复点，可直接以同一批次的 Release 清单和八枚候选为输入。

### 本批验收结果

冻结清单 SHA-256 为 `020abe525a73cec94d8dec6124e8fd2650636c9f0ceec6d3be58aee0c73db1a9`。框架工作树差异 SHA-256 为 `19cf749349c54c3bdb627c614c7c12f7d0ac525f9fb368311a36bb3054d8c247`。维护机的证据索引为 `.git/backport-r5-webhook-outbound-protection/package-3/handoff.md`。转交时需要随附冻结批次和所需回执。

macOS ARM64 上，两代 Host 的图及 Release 各含 8 个候选与 5 个签后沿用包，两代 Migrator 各含 6 个候选与 4 个签后沿用包。四组与公开原图相比，仅候选包的版本或依赖约束有变化。两代 Host 分别在运行时 `9.0.10` 和 `10.0.15` 返回匿名应用配置 HTTP 200，实载同批 `Du.Abp` 和 `Du.Abp.AspNetCore`。两代 Migrator 均正常退出，实载同批核心，三个 Web 组件在图、Release 输出及进程均未出现。

两代 Host 未加载 `AutoMapper.Collection`。两代 Migrator 未加载 `Abp.AutoMapper`、`AutoMapper`、`AutoMapper.Collection`。这些组件的所选包及输出已对账。本轮进程执行到真实启动和数据库迁移观测即可，映射业务、Webhook 业务和 Angular 登录由相应消费场景负责。

## 默认保护与扩展责任

| 使用方式 | 保护责任及验收 |
| --- | --- |
| 核心默认传输 | `DefaultWebhookSender` 默认负责实际发送。回补后，框架只向策略允许且传输层可确认的公开 HTTP(S) 目标发送。拒绝和无法确认均通过既有失败契约登记。 |
| ASP.NET Core 默认传输 | 模块将 `IWebhookSender` 替换为 `AspNetCoreWebhookSender`，由工厂取得 `WebhookSenderHttpClient`。该具名客户端的默认主传输执行同一策略。合法目标的请求内容、签名、附加头、超时、响应读回及租户归属沿用原契约。后续目的地也须经策略许可。 |
| 附加请求处理或客户端设置 | 保留默认主传输时，由框架控制实际目的地。应用验证附加处理仍经过受保护传输。 |
| 应用接管实际传输 | 自定义主处理程序、替换发送器、覆盖传输方法或使用独立传输的处理程序，由应用落实等效出站约束。验收应从实际应用配置与受控接收结果确认允许交付及拒绝零交付。 |
| 代理代为连接 | 应用负责人和代理运营者共同确认谁核准并控制最终目的地、谁保留拒绝记录。以实际代理配置、应用进程配置和受控回执核对职责履行。默认路径在无法确认等效约束时拒绝交付。 |

保持 `IWebhookSender.SendWebhookAsync`、`IWebhooksConfiguration` 现有成员、两种发送器构造函数和 `CreateWebhookRequestMessage`、`AddAdditionalHeaders`、`SendHttpRequest` 的既有扩展签名，保留具名客户端常量及标识。失败尝试沿用原租户、订阅、重试计数和停用语义，诊断只记录可识别的拒绝原因和必要关联信息。候选公开契约按发布前组件与实包验收确认。[Webhook 稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-框架默认只向策略允许的公开目标交付-webhook)

## 默认传输回补与组件验收

两条默认发送路径使用同一个主处理程序。建立连接时解析实际目标并逐个判断返回地址。通过后，使用该批已核验地址建立连接。无法解析、混合公网与非公网地址，以及保留地址均登记为策略失败。框架默认传输在实际连接前核对系统代理。若目的地需要代理，该次通知失败，发送方保存固定拒绝原因。应用明确替换主处理程序、工厂或发送方法后，由应用负责核实最终目的地。保留主处理程序的客户端配置和附加处理程序继续经过默认保护。

默认传输只使用支持连接校验的 HTTP/1.x 或 HTTP/2。若客户端要求走 HTTP/3 或允许协商更高版本，该次通知按策略失败处理。接收方提出 HTTP 转交时，默认传输停止并在原发送尝试中登记策略原因。订阅应指向最终接收地址。当前版本策略依据 .NET 连接回调的适用范围，以及 IANA 的特殊地址与 IPv6 公网单播分配登记。[.NET 连接回调](https://learn.microsoft.com/en-us/dotnet/api/system.net.http.socketshttphandler.connectcallback?view=net-10.0) · [IPv4 特殊地址](https://www.iana.org/assignments/iana-ipv4-special-registry) · [IPv6 特殊地址](https://www.iana.org/assignments/iana-ipv6-special-registry) · [IPv6 公网分配](https://www.iana.org/assignments/ipv6-unicast-address-assignments)

在 `aspnetboilerplate` 子仓以 SDK `10.0.404` 执行以下定向回归。两代核心各通过 16 项，ASP.NET Core 通过 20 项，其中 #7223 为 14 项，ZeroCore 租户隔离通过 12 项。两代核心的全项目回归各通过 1121 项、跳过 2 项，ASP.NET Core 通过 171 项，ZeroCore 通过 168 项。核心 `net9.0` 全项目首轮的一项后台作业存储测试失败，同一二进制重跑通过。

```sh
dotnet test test/Abp.Tests/Abp.Tests.csproj -f net9.0 --filter 'FullyQualifiedName~WebhookOutboundProtection_Tests'
dotnet test test/Abp.Tests/Abp.Tests.csproj -f net10.0 --filter 'FullyQualifiedName~WebhookOutboundProtection_Tests'
dotnet test test/Abp.AspNetCore.Tests/Abp.AspNetCore.Tests.csproj -f net10.0 --filter 'FullyQualifiedName~WebhookNamedClient_Tests|FullyQualifiedName~AbpAppViewController_Tests'
dotnet test test/Abp.ZeroCore.Tests/Abp.ZeroCore.Tests.csproj -f net9.0 --filter 'FullyQualifiedName~WebhookSubscriptionsStore_'
```

组件回执在本机独占环回端口读取实际 HTTP 方法、附加头、原正文并重算签名。允许场景使用合成解析数据和连接替身，直接连到该测试端口。实际模块的默认具名传输另行验证拒绝和零连接。独立的旧二进制调用方引入公开签后程序集编译，原调用方 DLL 原样加载两代源码回补 DLL，验证配置接口、两种构造及扩展、具名客户端标识和响应登记。

工作包 4 的真实消费应登记由维护方控制、应用可直接访问的策略允许目标，确保所有解析结果符合策略并使用最终接收地址。接收端应按事件标识关联通知、重算签名、保存响应与接收计数。另设维护方控制的策略拒绝接收端，确认发送失败时计数为零。候选实包加载在本工作包登记。发布、订阅、后台任务和回退继续取工作包 4 的消费证据。

## 既有内网订阅迁移

1. 应用维护方按租户清点启用订阅、目标归属、订阅维护权限及实际传输。标记曾依赖默认路径连接内网的业务，并与接收方确定切换窗口。
2. 默认传输将拒绝内网目标。先在受控部署选择满足默认策略的业务接收方式。接收面仍由接收方管理其鉴权、签名核验和访问限制，保持事件及订阅归属。
3. 在切换前，用测试租户经正常订阅、发布和发送验证接收方签名及回执。核对发送记录、接收计数、失败重试和自动停用，完成后按租户迁移订阅并关注拒绝原因。
4. 如果业务必须保持内网接收，交由应用与运行环境负责人评估应用接管实际传输的范围、租户权限、等效出站约束及受控验收条件。采用现有公开扩展时按上表落实实际传输责任。恢复公开 `v10.5.3` 前，由部署方确认宿主视图保护和独立出站控制已生效，再从已核验恢复点验证同库业务和 Webhook 回执。

新增公共配置或内网特例需要独立决定，因为会扩大默认可达范围并改变租户与部署边界。允许更宽的出站策略需要核对实际连接控制、责任及迁移影响。闭包之外的包或部署组合若有新增依赖或行为证据，应登记入口和影响再决定是否扩大验收。现有作用范围以四入口、已核验包和稳定规范为准。

## 固定模板业务、实际通知和公开回退复跑

从带本变更的普通主仓克隆运行。初始化框架和模板子模块，确认模板 Git 对象 `2e9536872673a7ff1986a19e798c51684d16afe5` 可读。需要 macOS、Docker Desktop 的本地 Unix socket、Chrome、.NET SDK `10.0.404`、.NET 与 ASP.NET Core 运行时 9 和 10，以及带 `pymssql`、`playwright` 的独立 Python 环境。Docker 本地预备 SQL Server 镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c` 的 `linux/amd64` 资产，以及提供 .NET 10 和 curl 的 `mcr.microsoft.com/dotnet/sdk:10.0.401-noble`。后者用于隔离网络中的真实模板宿主及接收端，报告记录镜像摘要和容器可用运行时。

可从交接直接取得 `batch/` 和 `build/`，或按上节从框架交付提交及公开包重新完成制包、冷还原与构建。重建使用新批次摘要。交接的 `replay/` 包含以下可搬移输入，`SHA256SUMS` 可用 `shasum -a 256 -c SHA256SUMS` 核对。

| 输入 | 内容与取得方式 |
| --- | --- |
| `frozen-candidate-batch.tar.gz`、`frozen-candidate-build.tar.gz` | 可直接解出冻结的 `batch/` 和四入口的 `build/`。包含八枚候选、五枚签后沿用、十三枚签后原件、四份 Release 及还原与构建回执。两份压缩文件的 SHA-256 见交接 `SHA256SUMS`。 |
| `framework-candidate.diff` | 在框架基点应用的验收源码差异，SHA-256 为 `19cf749349c54c3bdb627c614c7c12f7d0ac525f9fb368311a36bb3054d8c247`。可直接复用本地冻结批次内同名原件。 |
| `public-v10.5.3-web-host.tar.gz` | 已验的公开签后 `net10.0` 固定模板 Web.Host Release、`report.json`、`build-assets.json` 和 `Web.Host-output.json`。SHA-256 为 `169e76a19ce1c8c62274ed3328bf07c8656b9fa7707e19b7fce5cd2c3a69a4ca`。使用公开发行的签后消费构建记录也可提供同结构目录。回退启动前会与本批 `originals/` 中的十三个签后原件和对应归档成员逐项对账。公开版本对应 `v10.5.3 → 791a6d46ff82c5de304ff132a396f456f82fd998`。 |
| `angular-production.tar.gz` | 冻结的 1193 个生产前端文件和清单，SHA-256 为 `ba34933d790a90a36901a1b3ffb6b60f28bdde151a6e19a92a509bbc42c2713a`。也可按公开 Angular 指南从固定模板和锁文件重建，运行入口以清单及完整字节身份判定。 |

[公开签后消费与依赖](r5-public-release.md#应用视图保护单包公开发行结果) · [Angular 重建与离线核验](r5-public-angular-rebuild.md#准备和离线核验)

将下面的 `replay`、`batch`、`build_evidence` 和 `work` 设为所选交接、候选批次、四入口构建和本轮数据位置。`python` 指带上述两个包的虚拟环境入口，`chrome` 指本机 Chrome 可执行文件。`batch_sha256` 取独立交接的 `manifest.json` 摘要。

```sh
(cd "$replay" && shasum -a 256 -c SHA256SUMS)
# 需要搬移本批时，在现有工作目录解出独立的 batch/ 和 build/。
tar -xzf "$replay/frozen-candidate-batch.tar.gz" -C "$work"
tar -xzf "$replay/frozen-candidate-build.tar.gz" -C "$work"
batch="$work/batch"
build_evidence="$work/build"
mkdir "$work/public" "$work/angular"
tar -xzf "$replay/public-v10.5.3-web-host.tar.gz" -C "$work/public"
tar -xzf "$replay/angular-production.tar.gz" -C "$work/angular"
"$python" -B eng/r5_webhook_acceptance.py \
  --batch "$batch" --batch-sha256 "$batch_sha256" --build "$build_evidence" \
  --public-build "$work/public" \
  --angular "$work/angular/source/angular/dist/browser" \
  --angular-manifest "$work/angular/angular-production-files.json" \
  --angular-sha256 99a2520978f5917fdc98545dc043b90ff5f9f2ed83872b52dbb8e273fa71c12b \
  --chrome "$chrome" --output "$work/business"
```

- 使用两代已冻结的 Release。额外 Host 接入通过启动钩子注册两个编译视图、只读视图观测及单次订单通知入口。订单入口使用租户会话、原有订阅管理器、发布器、后台任务、发送器和 SQL 持久化。它随验收工具构建，两条传输的主处理程序沿用对应包，Release 与包归档保留原字节。[验收入口](../../eng/r5_webhook_acceptance.py) · [验收 Host 接入](../../eng/r5-webhook-acceptance/Fixture.cs)
- `net10.0` 从空库新装，以 Angular 登录并筛选应用创建的验收用户。`net9.0` 在独立空库开始接续，保存第一份已实恢复的库备份，再由 `net10.0` Migrator 在同库接续。两代分别观察默认关闭和显式启用后的正常视图选择及渲染。Angular 浏览器回执关联实际授权请求、SQL 连接目标与同库数据。
- 候选真实通知使用 `net10.0` Host 和两台独立计数接收器。所有业务容器位于无默认路由的本轮内部网络。策略允许接收器只在这个隔离网络分配一个公网格式的 IPv4 地址，实际包使用默认套接字。私有地址接收器在候选发布前可由同一网络访问，订单 POST 计数由接收器独立记录。验收配置对失败订阅启用一次失败停用，以在恢复前核对发送尝试、失败停用和后台任务终态。签名按接收器记录的原始正文字节与隔离库生成的订阅密钥核对，报告不保存密钥。[隔离传输与核验](../../eng/r5_webhook_delivery.py) · [独立接收端](../../eng/r5-webhook-receiver/Program.cs)
- 备份后在恢复库依次启动候选和公开 Host。公开 Angular 登录阶段的 macOS 宿主出站只放行本轮 SQL 端口，预先实测允许 SQL 及拒绝另一个自有环回端口。公开通知阶段的 Linux 宿主接入允许网络，拒绝端仍运行在独立内部网段。启动前先验证无默认路由、允许端可达和拒绝端不可达。应用接流量前，对应用视图加载 action 的宿主过滤器要求正常 GET 和明确允许的视图，再通过本轮两个正常视图请求检查允许与拒绝。验证完成后才向同一个受保护公开宿主开放订单发布。回退读回该恢复点由候选写入的用户与 Webhook 记录，并单独发出一笔新通知以核对独立出站控制。
- 主报告 `report.json` 按阶段记录命令、退出码、数据库、迁移、浏览器、正常视图、进程装载及恢复结果。原始对应文件有 `*-migration.jsonl`、`*-loaded.json`、`*-queries.jsonl`、`*-views.jsonl`、进程日志与 `sql-commands.json`。每轮 `webhook-*/` 包含实际发布、业务输入、接收端原件及进程加载。失败由执行阶段返回非零并保留现场回执。脚本仅移除本轮有归属标签的容器、内部网络、临时运行副本和 Angular 服务副本。两份已校验、已恢复的备份留在 `recovery-media/`，将其与报告的备份集 GUID、SHA-256 一同保留。再次执行需传入新的输出目录。


### 2026-12-02 批次实测

候选批次 `10.5.3-webhook.20261202.1`，清单 SHA-256 为 `020abe525a73cec94d8dec6124e8fd2650636c9f0ceec6d3be58aee0c73db1a9`。运行 `6871e12128a5ada1` 使用已解出的公开 Release 与 Angular 交接产物。数据库为 SQL Server `16.0.4236.2`。在 macOS ARM64 上，两代模板进程实载运行时分别是 `9.0.10` 和 `10.0.15`。实际通知的候选和公开宿主跑在隔离 Linux ARM64 容器内，运行时为 `10.0.12`。

| 验收 | 结果 |
| --- | --- |
| 空库新装、两代同库接续 | 三次真实 Migrator 正常退出，连接到登记库。两代接续前后的数据库标识、迁移历史、架构和阶段数据一致。五次固定 Angular 租户登录，八次实际授权查询均通过。 |
| #7223 正常视图 | 两代默认的两个正常视图请求均为 HTTP 404、选取和渲染为零。显式启用后允许视图均为 HTTP 200，各选取并渲染一次，其他正常视图均为 HTTP 404。 |
| 实包候选正常通知 | ASP.NET Core 默认发送器。允许端 HTTP 200，独立接收计数 1、HMAC 签名匹配。拒绝端独立计数 0，尝试登记框架出站策略原因。两条尝试属于同一事件和 `Default` 租户，后台待处理数为零。 |
| 公开 `v10.5.3` 回退 | 两个恢复点均通过校验且实恢复。在同一恢复库读回两个候选用户、同一 Webhook 事件的两条候选发送记录。公开 Host 在发布前验证了独立出站与视图配置。允许通知 HTTP 200、接收计数 1、签名匹配。独立网络拒绝的接收计数为零，尝试记录网络不可达，后台待处理数为零。 |
| 资源终态 | 该轮 SQL Server、两轮各三个业务容器与两个内部网络、应用监听均已释放。两份有摘要的恢复介质保留在本轮回执目录。 |

本机交接索引为 `.git/backport-r5-webhook-outbound-protection/package-4/handoff.md`，实测原件在其中的 `verified-run/`，可复跑的可搬移输入在 `replay/`。核心默认传输及两条路径的各类边界由包二组件结果登记。实包回执覆盖固定模板的 ASP.NET Core 默认真实路径。Webhook 候选的未来正式发行和公开签后复验属于独立阶段。
