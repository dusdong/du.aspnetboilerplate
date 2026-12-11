# .NET 10 核心兼容基线与迁移盘点

2026-12-08 在 macOS 27.2.1（26B131）、ARM64、.NET SDK `10.0.404` 上求值框架项目并独立还原两份 Samples 入口。五个签后 `net10.0` DLL 已生成逐类型、成员及清单资源对照。默认解的 61 个 C# 项目中有 60 个涉及五核心，另有一个解外项目经 Module Zero 间接引用核心。Samples 的 Web.Host 解析到五个核心，Migrator 解析到三个。 [签后核心基线](core-baseline.json) · [现行引用图](reference-graphs.json) · [候选映射](candidate-mapping.json)

## 源码与制包身份

| 输入 | 提交与用途 |
| --- | --- |
| 主仓 `main` | `8dcf0518e996a963bbfee15a42533767c6f453ec`。用 `git ls-tree` 读取实际 gitlink。 |
| 框架子仓 | `4ee958b9747dbff17030aa470a15750d5b513d2c`，树 `77cd3c4491201f412e7c57e0bff5c2eb8b8aa2b7`。本轮源码求值输入，也是 `Du.Abp` 和 `Du.Abp.AspNetCore` 10.5.4 的生产提交。 |
| Samples 子仓 | `19de4d9f0c2caaeb69af31a52fe3633d37750c15`，树 `57798b02b3f655f169c79eac6a283920bda9d3d6`。两个入口均从该提交的固定源码包还原。v10.5.4 发行标签的 Samples gitlink 是 `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。 |
| R4 核心沿用包 | `bed57726b56f6f9de5c2d82e8dbe55e0130bddd0`，树 `4ade4b61447298582a66544893dfc663ec85cdfa`。Web 公共层、EF 公共层和 EF Core 的签后版本均为 `10.5.1`，以该提交求值 R4 入口。 |
| R5 六个派生包 | 从 5 个 `10.5.1` 与 1 个 `10.5.2` 签后包派生，本次使用的公开版本均为 `10.5.4`。六份 DLL 的 nuspec 仍登记编译基点 `bed57726b`。适配器 `10.5.2` 的实际制包输入是该基点加冻结的打包补丁，回放树等于生产提交 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 的树 `8b93fc58f7a8a4ba3d8f79870af270dba0707bc9`。盘点使用后者求值适配器。 |
| 独立映射包 | 签后引擎 `14.0.1` 记录 Source Link 生产提交 `54f6277af80783e5d07e896f75df0dcc0c4b4502`。主仓当期引擎 gitlink 为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，对应另一发行版本。Collection `11.0.1` 的 nuspec 编译基点为 `306b49d7a59b7335a61d8116e1ab2f623a04740e`，生产树与主仓 gitlink `d22aaf58469d760502864fbb6f575b6505dd8334` 对账。 |

[现行签后逐包清单](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json) · [适配器和 Collection 冻结输入](../2026-11-26-prepare-r5-mapping-patch-release/source-and-engine-validation.md) · [独立引擎 14.0.2 发行记录](../../../../docs/maintenance/r5-mapper-4604-release-notes.md)

正式生产 `Du.Abp` 与 `Du.Abp.AspNetCore` 均按 `Configuration=Release`、`DuR4Pack=true`、`PackageVersion=10.5.4`、`RepositoryBranch=refs/heads/dev` 求值。ASP.NET Core 额外设 `_DuR4FrameworkDependencyVersion=10.5.1`，经 `CustomAfterMicrosoftCommonTargets` 加入 `Du.Abp [10.5.4]`。同期的 `DuR5AppViewReleasePack=true` 是较早 `10.5.3` 的入口。R4 沿用件的源输入由 `nupkg/pack-r4.sh framework` 定义，适配器采用 `automapper-r5` 与 `DuR5AutoMapperPack=true`。逐目标取 `PackageId`、程序集、命名空间、制包及符号属性，与实际 `ProjectReference`、`PackageReference`、`FrameworkReference` 比对。普通源码图用项目边，R4 导入 `r4-candidate.props` 后换为包边。六个公开派生包的 `10.5.4` 版本和精确边来自签后 nuspec，制包求值记录同时保留派生前的版本和边。 [源码包生产入口](../../../../eng/r5_webhook_release_source.py) · [派生包验收入口](../../../../eng/r5_webhook_release_batch.py) · [逐目标制包读数](reference-graphs.json)

## 五份签后 DLL

| PackageId | 版本 | 公开及受保护类型 | API 记录 | 内嵌资源 |
| --- | --- | ---: | ---: | ---: |
| `Du.Abp` | 10.5.4 | 808 | 6455 | 20 |
| `Du.Abp.Web.Common` | 10.5.1 | 95 | 661 | 19 |
| `Du.Abp.AspNetCore` | 10.5.4 | 101 | 718 | 0 |
| `Du.Abp.EntityFramework.Common` | 10.5.1 | 10 | 35 | 0 |
| `Du.Abp.EntityFrameworkCore` | 10.5.1 | 40 | 347 | 0 |

从单独下载的公开包及两入口的实际缓存分别复算完整归档 SHA-256。全部 13 个包和归档成员与独立钉定的签后清单一致。NuGet 还原的配置源和每个已选包的来源均为 `https://api.nuget.org/v3/index.json`。本机通过 `curl -L` 单独取包时，实际 200 响应由重定向后的 `nuget.azure.cn` 返回。归档全量字节及 `.signature.p7s` 采用发行时原件摘要核对，仓库证书与时间戳沿用原发行验签读数。 [签后原件及仓库验签出处](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

相应 `lib/net10.0/*.dll` 的字节摘要、实际 `TargetFrameworkAttribute`、程序集名及版本、资源名和逐资源载荷摘要见基线。五份程序集的程序集版本均为 `10.5.1.0`，Culture 为 `neutral`，PublicKeyToken 为空。API 对照由现有 `ApiInventory` 从 PE 元数据生成，包含公共与受保护的类型、成员、继承/接口和签名。EF Core 基线可逐项查到 `CompileQueryExpression<TResult>(Expression, bool)` 和两个使用 `Action<UpdateSettersBuilder<TEntity>>` 的 `BatchUpdateAsync` 重载。涉及业务行为的兼容结论随候选回归补齐。 [包与逐项对照索引](core-baseline.json) · [EF Core API](api-net10/Abp.EntityFrameworkCore.json) · [API 抽取器](../../../../docs/maintenance/baseline-tools/Program.cs)

## 源码反向闭包

默认 `Abp.sln` 的 MSBuild 还原图包含 61 个项目，每个目标分别登记引用。另求值未进入默认解的两个受跟踪项目。以下统计以项目为单位，调用方统计排除了五核心本身。 [每项目、每目标、每条项目边及最短核心路径](reference-graphs.json)

| 范围 | 五核心 | 直接调用方 | 通过中间项目间接调用 | 独立项目 |
| --- | ---: | ---: | ---: | ---: |
| 默认 `Abp.sln` | 5 | 29 | 26 | 1 |
| 默认解外 | 0 | 0 | 1 | 1 |

- 设计中的 23 个单目标直接调用方全部命中。实际求值额外找到 6 个直接调用方，即 `Abp.AspNetCore.TestBase`、`Abp.FluentValidation`、`Abp.TestBase`、`Abp.EntityFrameworkCore.Tests`、`Abp.Tests`、`Abp.Web.Common.Tests`。最后一个声明 `TargetFrameworks=net9.0`，因此未命中设计表对 `TargetFramework` 单数属性的筛选。
- 间接调用方包括经 Zero.Common 到核心的 ZeroCore、后者的 EF/NHibernate/OpenIddict 模块、经 RedisCache 的 ProtoBuf 和 Web 集成、Blob provider、测试基座的各级调用者及 demo 的 Core 和集成测试。解外的 `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 也沿 `Abp.ZeroCore.EntityFrameworkCore` 进入闭包。其后续迁移证据需单列，默认解无法覆盖。
- 56 个受影响调用方中，54 个有 `net9.0` 目标，需要同步迁移或收敛旧目标并重新构建。其中 6 个还需重制匹配的维护包。`Abp.AspNetCore.Tests` 和 `Abp.EntityFrameworkCore.Tests` 已只面向 `net10.0`，需要用新引用重新构建和运行。
- 默认解中的 `Abp.Web.Resources` 没有通往五核心的项目边，按独立资源发行处理。解外 `Abp.EntityFrameworkCore.EFPlus.Tests` 的实际求值目标仍为 `netcoreapp2.2`，无项目引用或维护包引用，本次归为独立。两个项目均分别登记在完整图中。
- 默认解的求值使用 `GenerateRestoreGraphFile`，退出 0，并报告既有重复 SourceLink 引用警告 `NU1504`。当前目标配对依据实际声明的目标集，同目标优先，唯一跨目标形态为 `net10.0` 引用仅提供 `net9.0` 的项目。整解下载、构建和 Windows 验证进入后续任务。

## Samples 还原及包边

两入口分别设置 `R5Sample=true`、`R5SampleNet9=false`，独立空缓存、同一公开源、默认无 RID。图中 `selectedProjectCount` 包含入口自身。每个中间项目分别保存本地声明和在该入口被选中的依赖。例：EF 项目本地依赖 `Microsoft.EntityFrameworkCore.Tools`，其私有依赖未导入入口图。两个入口最终包图遍历涵盖了实际选中的全部项目及包。 [逐入口选中包、编译/运行资产与完整依赖图](reference-graphs.json)

| 入口 | 项目数 | 已选包 | 可达核心 |
| --- | ---: | ---: | --- |
| `SimpleTaskSystem.Web.Host` | 5 | 94（13 个维护包） | `Abp`、`AspNetCore`、`Web.Common`、`EntityFrameworkCore`、`EntityFramework.Common` |
| `SimpleTaskSystem.Migrator` | 3 | 66（10 个维护包） | `Abp`、`EntityFrameworkCore`、`EntityFramework.Common` |

以下路径省略项目名前缀 `SimpleTaskSystem.` 和维护包名前缀 `Du.Abp.`，裸 `Du.Abp` 表示核心：

- Web.Host → Web.Core → AspNetCore → Web.Common → Du.Abp。AspNetCore 也直接声明 Du.Abp。另经 Web.Core → Application 或 EntityFrameworkCore 项目 → Core 项目 → ZeroCore.EntityFrameworkCore 包 → EntityFrameworkCore 包 → EntityFramework.Common → Du.Abp。
- Migrator → Core 项目（也可经 EntityFrameworkCore 项目）→ ZeroCore.EntityFrameworkCore 包 → EntityFrameworkCore 包 → EntityFramework.Common → Du.Abp。两入口都经各自的 Castle.Log4Net 直达 Du.Abp，经 Core 项目的 AutoMapper 和 Zero 模块还存在并行路径。

Core 项目精确要求 AutoMapper、ZeroCore.EntityFrameworkCore `[10.5.4]`。Web.Core 精确要求 AspNetCore、SignalR、ZeroCore `[10.5.4]`，两个可执行入口各自精确要求 Castle.Log4Net `[10.5.4]`。两个入口的 EF Core SQL Server 均精确选择 `10.0.15`，Host 的 JwtBearer 同为 `10.0.15`。现行解析的五个核心成员都是 `lib/net10.0`，六个框架模块都是 `lib/net9.0`，两个独立映射包是 `lib/net8.0`。 [图、签后组与资产](reference-graphs.json)

| 签后包的内部边 | 当前范围 |
| --- | --- |
| AspNetCore → Du.Abp / Web.Common | `[10.5.4]` / 裸 `10.5.1` |
| Web.Common → Du.Abp；EntityFramework.Common → Du.Abp；EntityFrameworkCore → EntityFramework.Common | 各为裸 `10.5.1` |
| SignalR、AutoMapper 适配器、Castle.Log4Net、Zero.Common → Du.Abp | 各为 `[10.5.4]` |
| ZeroCore → Zero.Common | `[10.5.4]` |
| ZeroCore.EntityFrameworkCore → ZeroCore / EntityFrameworkCore | `[10.5.4]` / `[10.5.1]` |
| AutoMapper 适配器 → Du.AutoMapper / Du.AutoMapper.Collection | `[14.0.1]` / `[11.0.1]` |
| Du.AutoMapper.Collection → Du.AutoMapper | `[14.0.1]` |

## 候选规划

以下保留 1.1–1.2 的原始计划和取件输入。实施结果见[逐项目输出](candidate-projects.json)、[实际包及符号摘要](candidate-packages.json)和[验收回执](receipt.md)。

暂定同一版本 `11.0.0-preview.1`，在本地文件源 `next-major-local` 产出五个核心及六个匹配模块，拟为全部十一件生成 `net10.0` 资产。通过包源映射限定十一件候选 ID，第三方及两个独立映射包保持 nuget.org，并使用隔离空缓存。框架内候选边规划精确使用该预发布版本。迁移后按实际产物检查 nuspec 范围、五个核心兼容清单及原有业务回归。默认解中其余受影响模块承担源码迁移和构建验证，当前样例包交付不要求将其纳入维护包批次。 [候选版本、来源、内部边与逐入口引用替换](candidate-mapping.json)

两入口都拟沿用签后 Du.AutoMapper `14.0.1` 与 Du.AutoMapper.Collection `11.0.1`。它们的已选资产适用于 .NET 10，Collection 的精确边由所登记引擎满足，两包均无对五核心的反向包边。公开 `14.0.2` 面向独立引擎消费者，当前 Collection 及适配器组合保持原约束。候选适配器需复验映射配置、实例与集合更新。Host 的计划闭包是十一件候选和两个独立包，Migrator 是八件候选和两个独立包。方案中的可达路径已与现行实际包图逐入口对应，候选实际包边、还原、发布、实载、同库业务和回切待后续验证。 [独立引擎范围](../../../../docs/maintenance/r5-mapper-4604-release-notes.md) · [后续任务](tasks.md)

## 复算入口

- 从主仓运行 `git ls-tree 8dcf0518 -- aspnetboilerplate aspnetboilerplate-samples AutoMapper AutoMapper.Collection`，从相应 Git 仓用 `git archive <固定提交>` 提取隔离源码。在框架快照目录使用其 `global.json` 及命令 `dotnet msbuild Abp.sln -nologo -t:GenerateRestoreGraphFile -p:RestoreGraphOutputPath=<新路径> -nodeReuse:false`。两个解外项目分别把 `Abp.sln` 换成对应 csproj。对照每个目标的 `restore.frameworks[*].projectReferences` 与 `frameworks[*].dependencies`。
- 从实际生产提交（适配器使用对应的冻结生产树）按上面的制包属性对每个项目分别运行 `dotnet msbuild <csproj> -nologo -getProperty:PackageId,PackageVersion,AssemblyName,RootNamespace,TargetFramework,TargetFrameworks -getItem:ProjectReference,PackageReference,FrameworkReference -p:TargetFramework=<目标>`。内部范围与签后 nuspec 对读，派生包同时与派生前签后包的登记对账。无需制包即可复算求值结果。
- 从签后清单的固定 URL 取包，分别计算 nupkg SHA-256、用 `unzip -p <包> lib/net10.0/<程序集>.dll` 提取对应程序集、复算 DLL SHA-256。以 `10.0.404` 构建 `docs/maintenance/baseline-tools/ApiInventory.csproj` 和 `eng/r2-metadata/R2Metadata.csproj`，分别将 DLL 路径传给两个已构建工具，通过 `dotnet <工具.dll> <包内 DLL>` 重生成类型、成员、资源名与 TFM 对照。资源载荷摘要来自 PE CLR 资源目录 RVA 加 `ManifestResource.Offset`，跳过四字节小端长度，按该长度计算 SHA-256。签名、归档及成员可沿用公开复验入口。 [固定 URL 和独立摘要](core-baseline.json) · [公开验包入口](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)
- 对两个 Samples 入口分别解出 `19de4d9f`，传入同一 SDK 的 `global.json`、单源 NuGet.Config 和独立的 `NUGET_PACKAGES`、`NUGET_HTTP_CACHE_PATH`、`NUGET_PLUGINS_CACHE_PATH`、`NUGET_SCRATCH`。从样例 `aspnet-core` 目录运行 `dotnet restore src/<入口>/<入口>.csproj -p:R5Sample=true -p:R5SampleNet9=false --configfile <单源配置> --no-http-cache --disable-build-servers -v:normal`。按各项目 `obj/project.assets.json` 的 `net10.0` 目标及包缓存的 `.nupkg.metadata` 复核。清单中的第三方图为本轮的还原快照。
- 本次原始求值、两入口共八份资产、逐包下载及对照原件、逐条命令参数与退出码保存在本工作树的 `.git/round-20261208-sqlclient-nextmajor/M/raw/`，明细索引和文件摘要见同级 `交接.md`。
