# 10.6.0-preview.1 制包输入与稳定依赖基线

2026-12-11 完成任务 2.1 的输入核验。10.6 候选承接框架 `42f4ecca` 已有的 NewtonsoftJson `10.0.16` 下限。完整稳定组合 `v10.5.4` 的 .NET 10 下限仍为 `10.0.15`，判定需单独定向回补。SimpleTaskSystem 的 Bcl.Cryptography 由 Host 的 JWT 传递链引入，由 Host 自身抬高下限。

## 固定来源

| 输入 | 精确身份与用途 |
| --- | --- |
| 本轮协调仓 | `main@ef66ec799d781da95ec3df5d47bc9f77dadde6a3`，树 `40f804c753c8f413e5e3f35a37ed71475b75120f`。下列候选框架和 Samples 来源均与开工 gitlink 一致。 |
| 候选框架源码起点 | `dev@42f4ecca481971d0d76009064ab235b77ed48ee2`，树 `e1daddb1786d40ed124684405a061b9ae857facf`。十一项目的源码 TFM 均为 `net10.0`。修订来源为 `36f66fa2639966ebd14f70cc0fc4626e74eec88a`。新批正式生产提交随制包登记。 |
| 稳定组合 | `v10.5.4` 标签对象 `d8334a3b5edc218e45e0f7918c02ba7b0e680709`，协调提交 `777277030de32d2de02d9d71642cc1b8c957fc31`，框架 gitlink `4ee958b9747dbff17030aa470a15750d5b513d2c`。签后 `Du.Abp`、`Du.Abp.AspNetCore` 来自该框架提交，其余九个框架包的签后 nuspec 记录载荷来源 `bed57726b56f6f9de5c2d82e8dbe55e0130bddd0`。独立映射包来源见下文。 |
| 两入口样例 | `aspnetboilerplate-samples@19de4d9f0c2caaeb69af31a52fe3633d37750c15`，树 `57798b02b3f655f169c79eac6a283920bda9d3d6`，以 `R5Sample=true` 导出并还原。稳定 tag 的 Samples gitlink 是较早的 `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。本次选用当前固定 Samples 源码消费稳定公开包，与历史回切演练使用同一源端。 |
| 历史对照 | 框架制包入口为 `nupkg/pack-next-major.py`。取 [历史候选映射](../2026-12-11-target-next-major-core-net10-only/candidate-mapping.json) 的拓扑作为新映射的输入，SHA-256 `1f7ce6b060d3abfc32f5b05bb25f253482b2bf5cf5ec23bb4e0f6486c13701ae`。五核心同目标契约取 [core-baseline.json](../2026-12-11-target-next-major-core-net10-only/core-baseline.json)，SHA-256 `712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498`。 |

[稳定安装和精确包号](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [稳定签后逐件证据](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json) · [固定 Samples 源端和回切输入](../../../../docs/maintenance/next-major-samples.md#固定组合复跑)

## 稳定实包与独立冷还原

每次使用各自空包目录和独立 HTTP 缓存，NuGet 配置仅含 `https://api.nuget.org/v3/index.json` 并清空回退源。用 SDK `10.0.405` 在 macOS 27.2 ARM64 执行。四个还原命令均退出 0。Web.Host 全部 13 个维护包通过 `dotnet nuget verify --all`，整包长度及 SHA-256、签名成员、各文件摘要、nuspec 来源身份逐件与稳定签后证据相同。三次样例还原所选维护包的缓存字节、来源及图上 SHA-512 逐件对账。

| 实际还原入口 | TFM | 包节点 | NewtonsoftJson | Bcl.Cryptography |
| --- | --- | ---: | --- | --- |
| 仅直接引用 `Du.Abp.AspNetCore [10.5.4]` | `net9.0` | 43 | `9.0.18` | 无 |
| 同一个单根项目 | `net10.0` | 44 | `10.0.15` | 无 |
| Samples Web.Host | `net10.0` | 94，含 13 个维护包 | `10.0.15` | `10.0.2` |
| Samples Migrator | `net10.0` | 66，含 10 个维护包 | 无 | 无 |
| Samples Web.Host 导出副本，新增 Bcl.Cryptography `10.0.16` 下限 | `net10.0` | 94，含 13 个维护包 | `10.0.15` | `10.0.16` |

- **NewtonsoftJson 归属框架包。** 从稳定签后 `Du.Abp.AspNetCore 10.5.4` 归档读出的两个依赖组分别声明 `9.0.18`、`10.0.15`。其整包 SHA-256 为 `730d5c527af77726501bbe80fd0dbfa5c896253695b6e3c26103c485e6bd540e`。稳定源码声明和单根解析结果与其一致。Web.Host 由 `SimpleTaskSystem.Web.Core` 精确引用该框架包，解析 `Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15`，选中 `lib/net10.0/Microsoft.AspNetCore.Mvc.NewtonsoftJson.dll`。公告命中 10.0.0 至 10.0.15，10.0.16 修复。[微软公告 GHSA-ffhp-5cmr-mj35](https://github.com/advisories/GHSA-ffhp-5cmr-mj35)
- **Bcl.Cryptography 归属 Host 组合。** 实际引入路径为 `Web.Host → Web.Core → Microsoft.AspNetCore.Authentication.JwtBearer [10.0.15] → Microsoft.IdentityModel.Protocols.OpenIdConnect 8.19.2 → Microsoft.IdentityModel.Protocols 8.19.2 → Microsoft.IdentityModel.Tokens 8.19.2 → Microsoft.Bcl.Cryptography 10.0.2`。图中另有经 `System.IdentityModel.Tokens.Jwt 8.19.2` 到达同一 Tokens 的路径。Tokens 是 Bcl.Cryptography 的唯一入边，声明下限 `10.0.2`，稳定图选中 `lib/net10.0/Microsoft.Bcl.Cryptography.dll`。Host 导出副本只添加一个最低版本直接引用，原传递边仍在，最终解析 `10.0.16`。Migrator 选择的 Tokens `7.7.1` 没有此依赖。公告命中 10.0.0 至 10.0.15，10.0.16 修复。[微软公告 GHSA-jhxf-6qff-p2jg](https://github.com/advisories/GHSA-jhxf-6qff-p2jg)

### 回补决定

- **稳定框架需定向补丁。** 由框架子仓从稳定生产来源承接，仅把 `Du.Abp.AspNetCore` 的 `net10.0` 组 NewtonsoftJson 下限提高到 `10.0.16`，继续履行 `net9.0` 与 `net10.0` 契约。发布用独立新版本，核对现有精确边及传递闭包，先通过双 TFM 签后资产和下限、无应用覆盖冷还原及影响到的 Host 正常业务回归。现有签后 `10.5.4` 实物保留作为对照和恢复输入，补丁尚未实施。
- **10.6 框架沿用已修源码。** 从 `42f4ecca` 保留 `net10.0` 的 NewtonsoftJson `10.0.16` 下限，主包和符号包各自用实际 nuspec 验证。独立最小后端从新实包还原时由框架下限决定，无需应用覆盖。
- **Samples 由 Host 消费入口修订。** 10.6 验收的 Samples Host 导出副本使用直接的 Bcl.Cryptography `10.0.16` 下限，后续稳定 Samples 采用也按同一 Host 作用域承接。保持 Migrator 和框架核定依赖范围。当前正例只完成稳定公开包上的最终还原对照，候选仍需核对 Host 目标与子图、发布物及运行时证据。

## 10.6 制包输入清单

沿用五核心与六配套包的项目名称。新批十一包一律为 `10.6.0-preview.1`，制取同 ID、同版本的主包及符号包。下表列出的框架内部直接边均使用精确范围 `[10.6.0-preview.1]`。各框架项目路径为 `src/<程序集名>/<程序集名>.csproj`，项目名对应包 ID 去掉 `Du.` 前缀。

| 作用域 | 包 | `v10.5.4` 组合内版本 | 新批内部前序 |
| --- | --- | --- | --- |
| 核心 | `Du.Abp` | `10.5.4` | 无 |
| 核心 | `Du.Abp.Web.Common` | `10.5.1` | `Du.Abp` |
| 核心 | `Du.Abp.AspNetCore` | `10.5.4` | `Du.Abp`、`Du.Abp.Web.Common` |
| 核心 | `Du.Abp.EntityFramework.Common` | `10.5.1` | `Du.Abp` |
| 核心 | `Du.Abp.EntityFrameworkCore` | `10.5.1` | `Du.Abp.EntityFramework.Common` |
| 配套 | `Du.Abp.AutoMapper` | `10.5.4` | `Du.Abp` |
| 配套 | `Du.Abp.AspNetCore.SignalR` | `10.5.4` | `Du.Abp` |
| 配套 | `Du.Abp.Castle.Log4Net` | `10.5.4` | `Du.Abp` |
| 配套 | `Du.Abp.Zero.Common` | `10.5.4` | `Du.Abp` |
| 配套 | `Du.Abp.ZeroCore` | `10.5.4` | `Du.Abp.Zero.Common` |
| 配套 | `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.5.4` | `Du.Abp.EntityFrameworkCore`、`Du.Abp.ZeroCore` |

- **来源及映射。** 十一候选 ID 精确映射到新本地文件源。独立映射组件及第三方包只用 nuget.org。适配器继续精确引用 `Du.AutoMapper [14.0.1]` 和 `Du.AutoMapper.Collection [11.0.1]`，Collection 同样精确引用引擎。两份沿用包为 `net8.0`，签后 nuspec 来源分别为 `54f6277af80783e5d07e896f75df0dcc0c4b4502` 和 `306b49d7a59b7335a61d8116e1ab2f623a04740e`，核验 SHA-256 分别为 `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` 和 `1a18668579da5051d6df46d7c7b00afd3186ab50a41df3bd5a91a64db2532004`。
- **宿主。** 候选固定 SDK `10.0.405`、`Microsoft.NETCore.App 10.0.16` 与 `Microsoft.AspNetCore.App 10.0.16`，本机已观察到三项均安装。本次冷还原使用该 SDK。历史旧发布物回切保留 SDK `10.0.404` 与两套共享框架 `10.0.15` 的固定输入；这三个版本也在本机安装清单中。部署采用当时仍受微软支持的服务补丁。[.NET 10 服务版本](https://dotnet.microsoft.com/en-us/download/dotnet/10.0) · [运行时支持政策](../../../../docs/maintenance/r5-runtime-support-policy.md)
- **数据库 Provider。** 框架确认 `Microsoft.EntityFrameworkCore`、`Microsoft.EntityFrameworkCore.Relational` 源码下限 `10.0.15`。最小后端及映射探针使用 SQLite `[10.0.15]`，映射探针取模板 Git 对象 `2e9536872673a7ff1986a19e798c51684d16afe5`。Samples 两入口均使用 SQL Server Provider `[10.0.15]`，本轮还原解出 `Microsoft.Data.SqlClient 6.1.7`。Host 的 JwtBearer 仍固定 `[10.0.15]`。后续业务验证沿用 SQL Server 2022 Developer `16.0.4236.2` 的历史 Linux/amd64 镜像输入，本轮仅核实本机已有镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`。[原运行和 Provider 证据](../../../../docs/maintenance/next-major-preview-revision/receipt.md#四入口消费)

## 证据与范围

原始材料在本机 `/private/tmp/duabp-10.6-input-baseline.f1ypce`。从协调仓根复核，以下 `evidence` 为该目录的绝对路径。

```sh
evidence=/private/tmp/duabp-10.6-input-baseline.f1ypce
cat "$evidence"/*/commands.jsonl
cat "$evidence/Web.Host-first/verify.exit" "$evidence/Web.Host-first/verify.command"
jq '.["Du.Abp.AspNetCore/10.5.4"].dependencyGroups' "$evidence/stable-signed-packages.json"
jq . "$evidence/graph-observations.json"
python3 -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$evidence/advisory-manifest.json" --graphs "$evidence/graph-manifest.json"
```

独立复跑时，从固定 Samples 提交导出三个单独目录，将各入口项目路径传给 `dotnet restore <project> --configfile <单一公开源配置> --packages <空目录> --no-http-cache --force-evaluate --disable-build-servers -p:R5Sample=true`。第三个导出副本只在 Host 增加 `PackageReference Include="Microsoft.Bcl.Cryptography" Version="10.0.16"`。双 TFM 单根项目保存在 `stable-core-first/StableAspNetCore.csproj`，还原时省去 Samples 属性。各入口命令日志记载实际输入、工作目录和退出码。恢复或业务回切按原发布物及独立摘要单独执行。

公告离线核对使用 NuGet 全球 CDN 当轮索引及全部两页，水位 `2026-12-11T05:33:20.636857Z`，基础页 675 个包名，更新页为空。首次直接解析下载的索引返回退出 5，原始 HTTP 200 响应是 gzip，解压后取得索引及两页。签后实包和图对账工具首次退出 1，单根项目第二个目标误用了包目录路径，修正后退出 0。首次公告匹配缺上游映射，第二次缺映射来源摘要，两次均退出 1。补齐来源和摘要后使用既有映射完整复算，退出 0，按上表顺序的实际包名命中数为 0、1、2、0、1。三个样例图按原名 `AutoMapper 14.0.0` 各匹配三项公告，继续适用同一签后 DLL 的已验证回补结论及原低栈观测边界。[既有 Samples 原包身份映射](../../../../docs/maintenance/r5-nuget-samples-evidence-2026-12-07.json) · [原同 DLL 审查](../../../../docs/maintenance/r5-public-patch-review.md#逐项处置与四入口公告匹配)

本轮新证据覆盖签后稳定实包、五份所选目标的还原结果和公告区间、候选源码及环境输入。历史修订批的主包、符号、程序集、实载和业务结果绑定其原 `11.0.0-preview.1` 归档及回执。10.6 归档、对应 Source Link、Windows 与 Linux 构建、实载、SQLite 和 SQL Server 业务、升级回切以及公开回读由后续任务按各自实际产物验证。[原修订批固定证据](../../../../docs/maintenance/next-major-preview-revision/receipt.md)
