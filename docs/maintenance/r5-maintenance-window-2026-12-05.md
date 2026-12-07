# 2026-12-05 R5 公开维护审查

**签后 `v10.5.4` 在已核对的六个入口均无需补丁。** 本轮由 NuGet 更换基础页触发，复查了固定模板四入口和 SimpleTaskSystem 两入口的上游、包与运行环境、消费者反馈。两个历史 .NET 9 入口的部署继续迁往 .NET 10 LTS，CVE-2026-56158 的部署适用性沿单项参考续查。[六入口决定与责任](r5-public-patch-review.md#2026-12-05-公开维护窗口决定) · [本窗口检查点](r5-public-patch-review.md#12-月-5-日各来源的下轮检查点) · [同日签后映射事件复审](r5-public-patch-review.md#2026-12-05-签后映射事件复审) · [归档任务](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/tasks.md)

## 触发依据

12 月 5 日从 NuGet 官方全球 CDN 读取索引，按索引路径取得两份数据页。按包 ID、公告 URL、版本区间和严重程度，用完整条目与 12 月 3 日封存集合对照。以下 SHA-256 均按解压后的原始字节计算。[官方索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [12 月 3 日索引和数据页摘要](r5-public-patch-review.md#本批各来源的下轮检查点)

| 12 月 5 日读回的输入 | 时间或内容 | SHA-256 |
| --- | --- | --- |
| 官方索引 | 指向下列 base、update 两页 | `c8c8a46976e315ef516a35b7597421f6dd6a7b479f77ab7d47bab947ed255a31` |
| [固定 base](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.03.23.44.28/vulnerability.base.json) | `2026-12-03T23:44:28.7672802Z`，667 个包 ID | `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb` |
| [固定 update](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.03.23.44.28/2026.12.04.23.44.34/vulnerability.update.json) | `2026-12-04T23:44:34.922811Z`，空对象 | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |

从[上轮固定 base](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.11.30.23.39.07/vulnerability.base.json) 和[上轮固定 update](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.11.30.23.39.07/2026.12.03.05.39.24/vulnerability.update.json) 可复算上轮集合。上轮为 **666 个包 ID、8,021 条**，本次为 **667 个包 ID、8,022 条**。唯一差异是新增 `ajaxpro.2`，区间 `(, 6.10.6.2]`、严重程度原值 `3`。该包在上轮正式包名及上游原名清单中的匹配为零。本次只确认这条变化对该清单的匹配结果。实施时如索引再次更新，下一份快照单独记录。[公告](https://github.com/advisories/GHSA-6r7c-6w96-8pvw) · [上轮有效集合及包清单摘要](r5-public-patch-review.md#复核原件与重建入口)

## 消费输入与分工

主仓从 `112db06` 接续，固定 Samples `ca9eb2e9`、模板 `91dffff6`。12 月 3 日实际采集的六入口来自模板 `2e953687`（.NET 9、.NET 10）和 Samples `2e7a9f6c`（.NET 10），每个组合各有 Web.Host、Migrator。使用这些原图时沿用相应提交和实载条件。若结论覆盖更新的提交，先核对入口输入差异，只有相关变化才需补图或复测。[六入口及签后发行基线](r5-public-patch-review.md#样例与固定模板逐入口对照) · [普通克隆重建入口](r5-public-patch-review.md#复核原件与重建入口)

| 工作包 | 从哪里继续 | 要交付什么 |
| --- | --- | --- |
| 1 · 上游 | [三仓六分支完整 SHA 和上轮分页](r5-public-patch-review.md#本批各来源的下轮检查点) | 核对分支、Release、标签对象及其目标、仓库公告。对相关修复说明维护包是否已回补及依据。 |
| 2 · 包及环境 | NuGet 用完整索引及各页，GitHub NuGet 从 `2026-12-03T11:29:48Z`、Microsoft 从 `2026-12-03T11:29:40Z` 重叠续查 | 完整公告集合的变化、六入口的实际适用性、部署方动作。CVE-2026-56158 从最后完整参考 `2026-11-30T23:05:28Z` 单独补查。[官方范围缺项](r5-public-patch-review.md#运行环境与部署待核实项) |
| 3 · 消费者反馈 | 主仓 Issues、Issue 评论均从 `2026-12-03T11:30:47Z` 各自重叠续查 | 两个来源各自的范围和末页，包括旧议题新评论。有可行动反馈时注明消费组合、复现材料和承接方。 |
| 4 · 维护决定 | 1、2、3 各自产出结果或明确缺口后开始 | 针对经核实的组合做出一项补丁决定，分列维护包、模板、部署环境和消费者行动。每个来源留下下轮起点。 |

AUTH-02 在任一侧交付可信采集运行、完整脱敏原件和独立摘要时，按侧核验。跨实例 SQL 恢复 D 在有具体采用需求或准备发布相应指南时单独立项。冻结 ERROR-01 继续保留旧模板的历史结果。[独立事项与验收动作](du-abp-maintenance-plan.md#四份文档交付与普通克隆六项复跑)

## 上游源码与发行

**本轮上游变化未触发签后 `v10.5.4` 的新补丁。** 2026-12-05 `01:06:26–01:07:24 UTC` 以官方 GitHub REST 逐页接续 12 月 3 日封存，共 58 个查询、62 个成功 HTTP 页。六条分支的比较各一页，领先、落后、差异提交和文件均为 0。各行终点作为下轮分支起点。[12 月 3 日完整起点](r5-public-patch-review.md#本批各来源的下轮检查点) · [官方引用接口](https://docs.github.com/en/rest/git/refs)

| 官方仓与分支 | 本轮起点完整 SHA | 本轮终点完整 SHA／下轮起点 |
| --- | --- | --- |
| 经典 ABP `master` | `30ab93abccf6b69475bd834e41c8291637f040c9` | `30ab93abccf6b69475bd834e41c8291637f040c9` |
| 经典 ABP `dev` | `745e79287802f9f6ad30ec5b462ce2b935fd03f1` | `745e79287802f9f6ad30ec5b462ce2b935fd03f1` |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` | `6fb123e235695267d63355a5871773c206db200b` |
| Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `5301edbc689a9696bdd7c396452669434e75989a` |

| 官方仓 | Release 各页 | 标签名称及提交各页 | REST 原始标签引用各页 | 仓库公告各页 |
| --- | --- | --- | --- | --- |
| 经典 ABP | 100＋100＋52 | 100＋100＋56 | 256 | 0 |
| AutoMapper | 58 | 72 | 72 | 3 |
| Collection | 15 | 29 | 29 | 0 |

- **发行。** 三仓各到末页，无新增或删除，发行正文、时间及资产身份和已公开摘要一致。经典 ABP `v10.5.2`（Release ID `467554644`，`2026-12-03T10:08:47Z` 发布）只新增了 3 次互动的统计，独立资产清单仍为 0。AutoMapper `v16.3.0` 的主包和符号包下载次数分别由 115、112 增至 121、118，`v17.0.0` 的 SBOM 及校验文件下载次数分别由 29、24 增至 30、25。上述计数不改变发行适用性。[ABP v10.5.2](https://github.com/aspnetboilerplate/aspnetboilerplate/releases/tag/v10.5.2) · [AutoMapper v16.3.0](https://github.com/LuckyPennySoftware/AutoMapper/releases/tag/v16.3.0) · [AutoMapper v17.0.0](https://github.com/LuckyPennySoftware/AutoMapper/releases/tag/v17.0.0) · [Collection 发行](https://github.com/AutoMapper/AutoMapper.Collection/releases)
- **标签。** 三仓所有分页均到末页，名称无新增或删除。原始标签对象及其解引用提交各自零变化。轻量标签分别为 256／66／18，附注标签分别为 0／6／11。17 个附注对象均从官方对象接口独立解引用，与标签分页目标逐名一致。10 个历史相关标签的对象、目标及 Release ID 见证据摘要；经典 ABP `v10.5.2` 为轻量标签，直指上表 `master` 终点。[官方标签对象接口](https://docs.github.com/en/rest/git/tags)
- **仓库公告。** 三仓各到末页。AutoMapper 的三条仓库公告无新增、修订、删除或撤回，另两仓各为零。[经典 ABP 公告](https://github.com/aspnetboilerplate/aspnetboilerplate/security/advisories) · [AutoMapper 公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories) · [Collection 公告](https://github.com/AutoMapper/AutoMapper.Collection/security/advisories)

本轮按签后清单复核本机留存的 `Du.Abp 10.5.4`、`Du.Abp.AspNetCore 10.5.4`、`Du.Abp.EntityFrameworkCore 10.5.1`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1` 的整包及所有成员摘要、nuspec 源码提交和原验签回执。源码归属按公开发行 `777277030de32d2de02d9d71642cc1b8c957fc31` 的生产 gitlink 核对，指定回补均在对应源码祖先链中，选取的生产文件与回补提交中的文件字节一致。行为结论沿用历史实载和专项，范围限于已验组合。[签后清单与公网上的复验入口](r5-webhook-public-evidence/README.md) · [模板与样例的入口差异](r5-public-patch-review.md#样例与固定模板逐入口对照)

| 事项 | 处置及重查条件 |
| --- | --- |
| 经典 ABP #7219、#7221、#7223 | **已有回补。** 分别对应 EF Core 编译查询的 `d08617b5`（签后编译提交 `bed57726`）、Webhook 核心和 ASP.NET Core 两包的 `4ee958b9`、旧应用视图的 `24eabea2`（包含于 `4ee958b9`）。三组沿用固定签后包和既有运行证据。更换 Provider 或查询路径、定制 Webhook 传输或出站策略、启用旧视图或改动 Razor 配置后，由相应消费者复验。[官方 v10.5.2 与回补对照](r5-public-patch-review.md#官方-abp-v1052-与三项已有回补) |
| AutoMapper 三条旧公告及 #4651／#4676／#4675 | **已有回补。** `f9fc56ae` 与集合上下文修复 `d264ff75` 均为引擎签后包源码 `54f6277a` 的祖先。保留同 DLL 的深度、分派和正常异常恢复证据，以及固定引擎和集合组合的冷态、暖态及订单行为。实际 CLR 低栈仍未观测。切换引擎或集合版本时按实际输入复验。[原逐项处置](r5-public-patch-review.md#逐项处置与四入口公告匹配) |
| AutoMapper #4688 | **沿用专项结果。** 四格样本可见执行计划差异，所验正常业务观测一致。出现固定引擎实物的可观察差异时复查。[既有四格结果](r5-public-patch-review.md#逐项处置与四入口公告匹配) · [上游 PR](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) |
| AutoMapper #4604、#4607／#4567、#4605、#4655 | **窗口审查延续原处置。** 8 个原 Issue／PR 及各自的议题评论均已到末页，共 14 条评论。12 月 3 日起未见相关记录更新。窗口审查时 #4604 待固定包证据，随后签后专项复现了独立引擎的配置异常。其余仍暂缓，分别等待开放泛型注册顺序或继承、连续大写命名、条件委托接收值的实际兼容差异。[#4604 后续实包复核](r5-public-patch-review.md#automapper-4604-签后实包复核) · [#4567](https://github.com/LuckyPennySoftware/AutoMapper/issues/4567) · [#4605](https://github.com/LuckyPennySoftware/AutoMapper/pull/4605) · [#4655](https://github.com/LuckyPennySoftware/AutoMapper/pull/4655) |
| 后续引擎、许可及 TFM 修复 | **固定组合不适用。** #4576、#4582、#4606、#4645 对应较新许可线，#4681、Collection #192／#196 对应后续 TFM 或引擎大版本。采用相应版本或框架时重查。[既有版本范围](r5-first-maintenance-review.md#较新映射维护线的其他修复) |

上游公开范围内未发现分页或引用缺口。下轮以本节六个完整 SHA 续查分支，以本轮全量 Release、标签引用及解引用提交和仓库公告清单比较。分仓分源的 UTC、资产字段差异、相关议题与评论分页、命令和脱敏原件保存在验收机 `.git/r5-window-1205-session/p1/`，所用汇总 `summary.json` 的 SHA-256 为 `7908d88ce44d1675c1e3b0744605b42315cf57a7ab15fc060b8b55f893dd2d01`。本节结论供同版六入口的综合补丁决定使用。

## 包公告与运行环境

**本轮的包与运行环境证据支持六个历史入口沿用签后 `v10.5.4`。** 两个历史 `net9.0` 入口的部署仍需迁往受支持的 .NET 10 LTS。`CVE-2026-56158` 的现代 .NET 产品范围待核实，当前来源尚无将该编号归于实际应用包或维护源码的产品记录。[上轮六入口和包证据](r5-public-patch-review.md#样例与固定模板逐入口对照) · [Microsoft 支持政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

| 来源 | 2026-12-05 实际窗口和结果（UTC） | 下轮独立起点 |
| --- | --- | --- |
| NuGet VulnerabilityInfo | `01:18:02–01:18:08`。全球索引及两页的解压后 SHA-256 均与[触发依据](#触发依据)相同。相对 12 月 3 日增加 `ajaxpro.2` 一条，修订和消失各 0，667 个 ID／8,022 条。地区入口仍指向 2023 年旧页。全球索引所列同路径的 `api.nuget.org` 两页均 404，经官方全球 CDN 补回均 200，所列页已取齐。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) | 索引 `c8c8a46976e315ef516a35b7597421f6dd6a7b479f77ab7d47bab947ed255a31`，base `2026-12-03T23:44:28.7672802Z`，空 update `2026-12-04T23:44:34.922811Z`。按下一次索引取齐所有页再对照。 |
| GitHub NuGet | 从 `2026-12-03T11:29:48Z` 重叠，`01:18:02–01:18:24`。141 个 ID 分 12 批，已审查、未审查及恶意三类分别查存量和仅撤回，共 72 次。两轮 `modified` 共 12 次，与存量查询均一页到末。窗口内唯一公开变动为 AjaxPro 的既有公告修订，登记 `AjaxNetProfessional`、`AjaxPro.2` 两个身份，均不在六入口及工具子图。按六入口身份精查 35 条，在效 33 条／68 个区间，新增、修订、脱离身份和新撤回均为 0。保留原有两条撤回 `GHSA-8g9c-28fc-mcx2`、`GHSA-8rfx-6mr3-5jh3`。[全局公告接口](https://docs.github.com/en/rest/security-advisories/global-advisories) · [AjaxPro 公告](https://github.com/advisories/GHSA-6r7c-6w96-8pvw) | `2026-12-05T01:18:02Z`。 |
| Microsoft 服务 | 从 `2026-12-03T11:29:40Z` 重叠，`01:18:02–01:18:23`。公告议题、评论各一页到末，均 0 条。Runtime／ASP.NET Core／SDK／EF Core 仓库公告各一页，分别 96／56／14／0 条。已登记的 110 条逐项回读，相关版本范围、修订及撤回均未改变；两代发行历史及安全索引字节不变。[服务公告仓](https://github.com/dotnet/announcements/issues) · [正式发行索引](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) | `2026-12-05T01:18:02Z`。 |

重新核对了 12 月 3 日封存快照、141 个包名、216 个唯一 ID／版本组合（模板四入口 403 行、样例清单 134 行），以及六份原始还原图、原进程回执、各入口的应用资产与构建工具选项。下表两套共享框架依次为 `Microsoft.NETCore.App`、`Microsoft.AspNetCore.App`。六入口原构建均使用 macOS ARM64、`osx-arm64`、SDK `10.0.404`，均为框架依赖型。固定模板 `91dffff6` 与历史 `2e953687` 的 `aspnet-core` 树一致。当前 Samples `ca9eb2e9` 相对历史 `2e7a9f6c`，Host 只在 `R5Sample=true` 且 `ObserveTaskAudit=true` 时加入观察器源文件，并将模块声明改为 `partial`。后端包引用、TFM、Migrator 输入保持一致。本轮复核的是历史还原和实载。12 月 6 日的固定提交观察版另有同轮构建、实载、HTTP 与 SQL 验收，适用范围见专项。[原图摘要与重建入口](r5-public-patch-review.md#复核原件与重建入口) · [观察版样例验收](r5-sample-observed-host.md)

| 历史入口 | 最终图直接＋传递／已选与实载的 Du 包 | 实载共享框架 | 两源包身份和 Microsoft 服务处置 |
| --- | --- | --- | --- |
| 模板 `net9.0` Web.Host | 2＋114／13、12 | `9.0.10 / 9.0.10` | `ajaxpro.2` 实际名及原名均无版本、入边或实载。实载 AutoMapper；两套共享框架落入已有服务公告区间，部署迁向 .NET 10。 |
| 模板 `net9.0` Migrator | 1＋80／10、7 | `9.0.10 / 9.0.10` | 同样无 `ajaxpro.2`。AutoMapper 有输出，原进程未实载。两套共享框架落入已有服务公告区间，部署迁向 .NET 10。 |
| 模板 `net10.0` Web.Host | 2＋92／13、12 | `10.0.15 / 10.0.15` | 无 `ajaxpro.2`。实载 AutoMapper；Microsoft 265 个范围校对零命中。 |
| 模板 `net10.0` Migrator | 1＋65／10、7 | `10.0.15 / 10.0.15` | 无 `ajaxpro.2`。AutoMapper 有输出，原进程未实载；Microsoft 267 个范围校对零命中。 |
| 样例 `net10.0` Web.Host | 2＋92／13、12 | `10.0.15 / 10.0.15` | 无 `ajaxpro.2`。实载 AutoMapper；Microsoft 265 个范围校对零命中。 |
| 样例 `net10.0` Migrator | 1＋65／10、7 | `10.0.15 / 10.0.15` | 无 `ajaxpro.2`。AutoMapper 有输出，原进程未实载；Microsoft 267 个范围校对零命中。 |

- 六份最终入口图的包公告在效命中仍仅见于上游原名 `AutoMapper 14.0.0`（`<15.1.1`、两条 `<15.1.4`）。实际选择的 `Du.AutoMapper 14.0.1` 无命中，三种 Host 均由 `Web.Core → Application → Core → Du.Abp.AutoMapper 10.5.4` 引入，三个 Migrator 由 `Core → Du.Abp.AutoMapper 10.5.4` 引入。六入口均指向已验签后 `lib/net8.0/AutoMapper.dll`，沿用同实物三项回补。构建工具按子图及工具路径匹配，`Microsoft.EntityFrameworkCore.Design`、`Tools` 和 Roslyn 的原范围保持。更换应用包、工具、映射配置或启用迁移映射时，按实际图和加载复查。[既有实物处置](r5-public-patch-review.md#样例与固定模板逐入口对照)
- 模板 `net9.0` 的 `Core` 子图和 Host 的 `Application` 子图，经 `Core → Castle.Windsor.MsDependencyInjection 4.1.0 → Castle.Windsor 6.0.0 → Microsoft.Extensions.DependencyModel 6.0.0` 解析 `System.Text.Json 6.0.0`，两源同命中一条存量公告。两个最终入口经 EF Core SQL Server 解析为 `9.0.5`，原进程未实载 `6.0.0` 包资产。独立消费 `Core`、`Application` 或改变最终还原入口时，由应用维护者按实际图和进程重查。[System.Text.Json 公告](https://github.com/advisories/GHSA-8g4q-xg66-9fp4)
- 模板 `net9.0` 两入口的两套共享框架均有已知范围命中，是否经过受影响功能按实际入口判断。`net9.0` Migrator 经 EF Core SQL Server `9.0.5`、SqlClient `5.1.6` 解析 `Microsoft.IdentityModel.JsonWebTokens` 和 `System.IdentityModel.Tokens.Jwt` 各 `6.35.0`，有输出、原进程均未实载。仓库公告的 `<7.1.2` 原字段粗匹配，两源分支区间都排除 `6.35.0`，公告正文面向启用联合身份验证的 Web 生成项目，该控制台入口也无相应集成。现场启用相应认证功能后按实际加载资产复查。[Microsoft 原公告](https://github.com/dotnet/aspnetcore/security/advisories/GHSA-59j7-ghrg-fj52) · [全局分支区间](https://github.com/advisories/GHSA-59j7-ghrg-fj52)
- `9.0.23` 为 .NET 9 两套共享框架的末版，已于 2026-11-10 结束支持。已验 .NET 10 两套 `10.0.15` 与 SDK `10.0.404` 仍为当前发行线。该 SDK 已达到 VSTest 和 dotnet-watch 的相应修复，六入口图未采用相应独立 TestPlatform CLI、Aspire watch 或 Identity 生成器。Windows 带外及 Linux tarball／源构建事项按实际平台和发行形态处理。镜像、工具、生成代码或 RID 改变时，由部署与应用维护者分别核对两个进程的实载版本及项目的实际组件。[Windows 带外](https://github.com/dotnet/announcements/issues/493) · [Linux 范围](https://github.com/dotnet/announcements/issues/495) · [dotnet-watch](https://github.com/dotnet/announcements/issues/502) · [VSTest](https://github.com/dotnet/announcements/issues/517) · [Identity 生成](https://github.com/dotnet/announcements/issues/525)

### CVE-2026-56158 产品范围

独立补查窗口为 `2026-12-05T01:18:02–01:19:20Z`，最后完整服务参考仍为 `2026-11-30T23:05:28Z`。

| 官方范围 | 本轮证据 |
| --- | --- |
| 现代 .NET | `8.0.29`、`9.0.18`、`10.0.10` 的 2026-07-14 发行说明和元数据均登记该 ID。组件、受影响及修复版本区间、OS／RID 和发行形态仍缺。发行批次可作补查线索。[.NET 8 说明](https://github.com/dotnet/core/blob/main/release-notes/8.0/8.0.29/8.0.29.md) · [.NET 9 说明](https://github.com/dotnet/core/blob/main/release-notes/9.0/9.0.18/9.0.18.md) · [.NET 10 说明](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md) |
| Windows .NET Framework | 官方修订删除七月文档中该条，当前回读的正式源码和英、法、葡文页面均无该 ID。历史记录属于 Windows .NET Framework 文档，现代 .NET 各平台仍以独立产品矩阵为准。[官方更正](https://github.com/dotnet/docs/pull/55445) |
| Microsoft 与 CNA 产品矩阵 | MSRC 单项和 CVE Program 单项 API 为 404，CVE Program 文件接口也为 404，原始文件域超时。MSRC 受影响产品为 0，同接口阳性对照为 6，CVE Program 阳性对照为 200。7、11、12 月 CVRF 均可读，均无此 ID。NVD 和 GitHub 全局精确查询亦无匹配。[MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158) |

运行环境及部署负责人从保留的单项参考重查 MSRC 产品表、Microsoft 正式公告和 CVE Program CNA。取得组件、受影响及修复区间、OS／RID 和发行形态后，以实际宿主和进程分别核对共享框架、SDK 工具、独立包及平台。若官方范围指向应用包、原包名或维护源码，交包维护者按该入口依赖路径重开补丁判断。当前缺口保留在部署适用性，其他已完成的包和服务结果可独立引用。

本节以 2026-12-05 的 GitHub REST、NuGet 官方全球 CDN、Microsoft 正式服务／安全源、CVE Program 和 NVD 公开数据进行只读采集。验收机 `.git/r5-window-1205-session/p2/` 保存脱敏原件、逐查询 UTC 和末页、错误与恢复、签后历史输入摘要、逐入口包路径／工具／实载对照及复跑命令。逐入口原件为 `entry-applicability.json`，分来源对照为 `summary.json`，单项产品范围为 `cve-matrix.json`。

## 消费者反馈

**主仓公开反馈中未发现需要处理的事项。** 2026-12-05 通过 GitHub REST 只读查询 `dusdong/du.aspnetboilerplate`，仓库公开，Issues 已启用，Discussions 未启用。两路分别从 12 月 3 日各自的 `2026-12-03T11:30:47Z` 重叠续查。[上轮独立检查点](r5-public-patch-review.md#本批各来源的下轮检查点) · [主仓 Issues](https://github.com/dusdong/du.aspnetboilerplate/issues)

| 来源 | 2026-12-05 实际查询窗口（UTC） | 分页与记录数 | 下轮独立重叠起点 |
| --- | --- | --- | --- |
| [主仓 Issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues) | `01:31:19–01:31:20` | `state=all`。第 1 页 HTTP 200，无分页 `Link`，共 0 条，Issue 和 PR 条目各 0。 | `2026-12-05T01:31:19Z` |
| [主仓 Issue 评论](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) | `01:31:20–01:31:21` | 整仓评论按更新时间独立查询，覆盖窗口前创建的议题。第 1 页 HTTP 200，无分页 `Link`，共 0 条，Issue 评论和 PR 会话评论各 0，旧议题的新评论 0。 | `2026-12-05T01:31:20Z` |

两路分别到末页，无缺页或父议题分类缺项。范围为主仓在查询时可见的 Issues 及会话评论。PR 行内评审及其他仓库不在本次覆盖范围。可行动反馈为 0，无对应消费组合、复现材料或转办事项。下轮由主仓维护者按上表各自接续，有新反馈时按实际包、TFM、入口及复现材料确定承接方。

验收机 `.git/r5-window-1205-session/p3/` 保存只读命令、脱敏页头和原始响应。原件索引为 `github/requests.jsonl`，`github/summary.json` 的 SHA-256 为 `b53061ba11392ab0010e5415541d0af4e66b32a0a6e9907a8e72add7a25d7338`。[GitHub 分页规则](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api)

## 合并决定与复核

从发行标签解引用提交反查三个生产 gitlink 和签后清单。从六份原始还原图枚举各入口正式解析名，按消费证据清单映射本入口使用的上游原名。分别用前后两次索引及各自全部数据页重算差异，只有 `ajaxpro.2` 一条新增。GitHub 同公告的两个包名在六个最终入口和对应子图均无匹配。复读两路反馈的原请求、响应页头和正文，各为 HTTP 200、单页到末、零记录，分别保留自身 UTC 起点。复算输入、命令和回执位于验收机 `.git/r5-window-1205-session/p4/`。[六入口决定与证据链](r5-public-patch-review.md#2026-12-05-公开维护窗口决定) · [公开输入与普通克隆重建](r5-public-patch-review.md#复核原件与重建入口)

### 本地交付验收

12 月 5 日，四个工作包依次完成并通过独立复审。原交付基于主仓 `112db06`，当时九个变更文件均在本地工作树，暂存区为空，六个子模块与该提交一致。

| 复核对象 | 结果与证据位置 |
| --- | --- |
| 来源与消费输入 | 四包 SHA-256 清单分别校验 313、1,840、17、8 项，全部吻合。复算使用了 30 份历史输入，其中包括六份还原图和二十份进程回执。实载结论限于原 macOS ARM64 环境和构建选项。 |
| OpenSpec 与文档 | 六项任务全部完成。原交付的定向严格校验通过，全仓严格校验 18/18；当时变更 Markdown 中的 735 处本地链接及锚点均可解析。逐文件计数与命令退出码见验收机 `p4/delivery-checks.json`。 |

本轮六项任务已在本地归档，稳定规范已合入公告索引更换基础页的场景。归档时复验了全仓规范、归档任务及文档双向链接。主仓随后在 `dbde3ccc` 收入本页和该轮归档。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dbde3ccc2438bc69be512fc902fd2c501db20feb) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#scenario-同一公开版本的公告源更换基础页) · [归档提案](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/proposal.md) · [归档设计](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/design.md) · [归档任务](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/tasks.md)

保有本批及 12 月 3 日原件的验收机可从主仓根目录执行 `python3 -B .git/r5-window-1205-session/p4/check-sources.py`，复算公告差异、逐入口匹配和两路反馈。普通克隆可按固定源码、公开包和原构建选项重建消费图，并为新结果单独登记输入与摘要。[普通克隆重建入口](r5-public-patch-review.md#复核原件与重建入口)
