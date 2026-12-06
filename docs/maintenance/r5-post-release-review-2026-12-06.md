# 12 月 6 日独立引擎发行后的维护审查

本轮审查已完成 **6/6**，稳定规范已同步，任务已本地归档。独立引擎 `Du.AutoMapper 14.0.2` 的 #4604 修复与旧闭包回退已按公开说明复跑。完整框架继续以 `v10.5.4` 为公开基线。十个入口中八个按已验配置无需补丁，两版适配器的严格还原仍有缺口。12 月 6 日建案时进度为 **0/6**。[本轮逐入口决定](r5-public-patch-review.md#2026-12-06-独立引擎发行后首轮决定) · [维护总计划](du-abp-maintenance-plan.md#发行后的首轮维护窗口) · [已交付发行](r5-public-release.md#归档交付与同提交-ci) · [本轮归档任务](../../openspec/changes/archive/2026-12-06-review-r5-standalone-mapper-public-baseline/tasks.md)

后续两版适配器的指定 macOS ARM64 严格还原都已按失败路径收件，专项 4/4 本地归档。包侧仍各为暂不能判定。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定)

## 消费者和证据起点

| 核对对象 | 可沿用的事实 | 本轮要回答的问题 |
| --- | --- | --- |
| 直接引用 `Du.AutoMapper [14.0.2]` | 签后主包 SHA-256 为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`。公开说明提供固定提交、运行环境及三段命令。[公开复跑入口](r5-mapper-4604-release-notes.md#独立复跑公开包) | 普通克隆能否仅凭使用方可取得的材料复跑，并用新报告定位实际包图、所选资产、进程实载、修复和回退？ |
| Collection `11.0.1`、当前适配器 `10.5.4`、历史适配器 `10.5.2` | 三条路径分别精确依赖旧引擎。两版适配器依赖的内核分别为 `10.5.4`、`10.5.1`。先前两次严格还原的第三方时间戳链诊断与调整还原选项后的业务运行分开留存。[逐入口实测](r5-mapper-4604-release-scope.md#各入口能取得什么) | 各自的约束、包图和实载是否仍支持原判断？是否出现可归属到具体根包和业务配置的联动需求？ |
| 固定模板四入口、SimpleTaskSystem 两入口 | 各代 Host 与 Migrator 的还原图、输出、进程回执与构建选项已有记录。[六入口与运行边界](r5-public-patch-review.md#2026-12-05-签后映射事件复审) | 哪些实物与输入相同可沿用原件，哪些有变化需补证？仅按此前实测业务范围解释 #4604 对应用的影响。 |

## 取证分工和验收条件

消费工程师交付直接引擎的新回执及下游、应用入口的身份表。其余三组从 12 月 5 日各自检查点采集。可以先收集公告，消费图就绪后再完成适用性判断。各组使用独立输出位置，保留 UTC、来源、页末、原件摘要和未覆盖部分。[上轮完整检查点](r5-public-patch-review.md#签后映射事件各来源的下轮检查点)

| 工作 | 查询或验收范围 | 移交给汇总者 |
| --- | --- | --- |
| A · 公开消费与旧入口对照 | 在普通克隆按已公开说明复跑，核对 `14.0.1 → 14.0.2 → 14.0.1`。按原件核对其余入口。 | 三段报告与来源、对应配置、依赖路径和实载。旧配置可读回订单，旧引擎重新启用 #4604 时仍出现原异常。 |
| B · 上游 | 以三仓六分支的完整 SHA 为起点，续查提交、发行、标签、仓库公告、关联议题及评论。 | 可追溯到生产源码或实际包的变动，及每个来源最后一次完整查询的位置。 |
| C · 包公告与运行环境 | NuGet、GitHub NuGet、Microsoft 均从 `2026-12-05T03:36:27Z` 重叠起查。NuGet 上轮完整集合为 8,022 条。CVE-2026-56158 沿单项参考 `2026-11-30T23:05:28Z` 补查。 | 前后完整有效集合、实际包名及上游原名匹配、运行时与宿主适用性。缺页或官方范围不足时标明受影响的判断。 |
| D · 采用方反馈 | 主仓全部状态 Issues 从 `2026-12-05T03:46:00Z`、仓库级 Issue 评论从 `03:46:01Z` 分别查至末页。 | 两份覆盖回执及可行动反馈，包含旧议题新评论、采用入口及待补信息。 |

四组已交付原件或记录缺口。公开补丁审查页登记各入口的判定以及维护包、部署和采用方的行动。本页保留原始输入摘要、来源最后完整位置及复算方法。[逐入口决定](r5-public-patch-review.md#十个入口的维护包判定) · [独立抽查](#独立抽查与公开复跑)

## 有触发条件的工作

| 事项 | 何时下达 | 首项验收 |
| --- | --- | --- |
| Collection 或适配器联动 | 有对应根包、精确路径、#4604 使用配置和业务影响，或维护者明确选择扩展支持范围 | 只为选定入口评估改包顺序。直接引擎已公开，Collection 路径先评估 Collection，适配器还须核对其内核及派生包。在目标宿主严格还原，按实际入口验启动、原地更新、按键集合、关系型投影及旧闭包回退。[联动范围](r5-mapper-4604-release-scope.md#各下游入口的最少变更) |
| 实际采用方迁移，1/5 | 实际应用提交或发布物、两代 Host/Migrator 资料、确认的隔离库、可恢复备份及同租户业务键齐备 | 从 1.2 建立源端基线，以两个源进程和 SQL 读数核对隔离库与恢复点。[现场任务](../../openspec/changes/verify-r5-site-runtime-migration/tasks.md) |
| AUTH-02，2/4 | 任一侧交付可信采集运行、完整脱敏原件和独立摘要 | 从到件侧核对两种失败输入，四组证据齐备后汇总。[现有任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) |
| 跨实例恢复 D、冻结 ERROR-01 | D 有具体采用需求或准备发布跨实例指南时独立立项。ERROR-01 维持冻结组合的 4/5 历史结论 | D 验证备份离开源卷、停源、独立实例恢复以及原版 Host 与 SQL 读回。ERROR-01 的候选验收沿单独记录追溯。[独立事项及验收条件](du-abp-maintenance-plan.md#四份文档交付与普通克隆六项复跑) |

## 消费证据与可复跑输入

01:29:35 UTC 起，从 GitHub 普通克隆 `v10.5.5`。按标签核对 `dbde3ccc2438bc69be512fc902fd2c501db20feb`、生产 gitlink `c83883c944a898cbaca4a86f1da5a9312dbadddf` 及归档主仓 `f2b016207aa3fe8238bbdae72909de39fce4e919`。01:29:51–01:29:52 UTC 下载的公开校验附件 SHA-256 为 `cfe805faa87de4e844efc461125562edd9636339ac5b3e3a1d0e148456dab757`，与 GitHub API 附件摘要一致。其 `nuget.signedMain.sha256` 为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`，与 nuget.org 签后 149,609 字节主包相同。发布冻结主包的摘要见发行说明。[固定发行及复跑命令](r5-mapper-4604-release-notes.md#独立复跑公开包) · [公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/r5-mapper-4604-release-checksums.json)

01:29:54–01:30:16 UTC，macOS ARM64（`osx-arm64`）上使用 Python 3.14.7、.NET SDK `10.0.404` 和 `Microsoft.NETCore.App 10.0.15`，普通克隆执行三段入口，退出 0。三段各用独立空缓存，启用验签且仅配置 nuget.org。每段实际闭包由精确版本引擎、`Microsoft.Extensions.Options 8.0.0`、`Microsoft.Extensions.DependencyInjection.Abstractions 8.0.0`、`Microsoft.Extensions.Primitives 8.0.0` 组成，六个 Release 进程各在 `Default` 唯一实载引擎。基线／升级／回退映射退出分别为 1／0／1，升级同一 Mapper 得 `1`、`null`，基线与回退重新启用 #4604 均在配置时抛 `System.ArgumentException`。三段订单退出均为 0，基线写入 `4604 / 1 / dispatch-confirmed`，升级完成原地更新，回退以能启动的旧配置读回同一订单 `4604 / 2 / dispatch-confirmed`。升级与回退订单文件 SHA-256 同为 `24d7438368cfbc59ee2b61bee3366d8e59549f1854f4e4d5dcf9f547241a3116`。[预期回执与旧闭包恢复](r5-mapper-4604-release-notes.md#恢复旧版)

| 入口 | 取证身份 | `project.assets.json` SHA-256 |
| --- | --- | --- |
| 独立引擎基线 | 新跑 `net10.0`，`Du.AutoMapper [14.0.1]`，四包 | `d391bafeef2b5ef77bb5f9597cc582dd69628d283aab4a2292da013d1b77312f` |
| 独立引擎升级 | 新跑 `net10.0`，`Du.AutoMapper [14.0.2]`，四包 | `bafd1cd8c4c4afb38e5cd7b6bf408041c8387460c7ba068ffae3015ee6da1726` |
| 独立引擎回退 | 新跑 `net10.0`，恢复 `Du.AutoMapper [14.0.1]` 四包闭包 | `6103353838f0f3d701a8fc1def25f091d8c954b5cf74626fcc3dbf46a0180cff` |
| Collection | 原 `net10.0` 五包图，`Du.AutoMapper.Collection [11.0.1]` | `1c0fc2cf38ef94b6777d5c5fe558250853f6a3b80d7faaa46566d75239320b54` |
| 当前适配器 | 原 `net10.0` 30 包业务图，`Du.Abp.AutoMapper [10.5.4]` | `4934caeeed6770b50e98b6722fd93c6bd67a020d59ff5f68f06f799bfa509893` |
| 历史适配器 | 原 `net10.0` 30 包业务图，`Du.Abp.AutoMapper [10.5.2]` | `9c4a48a692c02b86cad0753e54d1af55869423aa7f258d3fc8c1c01445e63447` |
| 模板 `net9.0` Web.Host | 原 `2e953687`，116 包 | `963d0fa2963a35e0214b97ceff5b8219fa3477259c043957395513182e21860c` |
| 模板 `net9.0` Migrator | 同一模板，81 包 | `ba91c99ed42b28b181cf0586d0780731daf4f00a0518b04dfda9693f2b09fca0` |
| 模板 `net10.0` Web.Host | 同一模板，94 包 | `08aa7c23753134727f28b2fd79fd250d5cdbaf6c189546ae991ffaddb5300caa` |
| 模板 `net10.0` Migrator | 同一模板，66 包 | `1394940fb6a0151112f6bd9b0d7469062c7e250e42e695f9d3fb85f35fe80526` |
| SimpleTaskSystem `net10.0` Web.Host | 原 `2e7a9f6c`，`R5Sample=true`，94 包 | `e91201c9f4a78e204bad8aab54a702b6b710cc6308402be9f6fd2966fdac237e` |
| SimpleTaskSystem `net10.0` Migrator | 同一样例，66 包 | `fa7310627f85e799925dabc54abb4ee438df72cf41266b071617c9ecbeb437b9` |

两版适配器严格还原日志取自 2026-12-05，`10.5.4` 为 `05:21:05.797–05:21:18.228Z`（SHA-256 `81d3954095ae476eb414b62a9b72124632c846db42579dcf5a0664d7d3382e91`），`10.5.2` 为 `06:02:15.921–06:02:25.651Z`（SHA-256 `799769dbdb44c23a1fcf793a32739f5f17747773879531c1c199a68db0c48e30`）；两轮均退出 1。另取 12 月 5 日的旧业务回执，`10.5.4` 为 `05:22:50.477–05:22:57.953Z`，`10.5.2` 为 `05:23:01.054–05:23:07.930Z`，两轮仅还原进程停用自动验签，所选维护包随后各自使用 `dotnet nuget verify --all` 验签退出 0。三条下游需重新采用时，以各自 nuspec 的精确约束、目标宿主的严格空缓存还原和进程实载重新建立证据。[下游固定约束与验收](r5-mapper-4604-release-scope.md#各下游入口的最少变更) · [两版验签例外处置](r5-public-patch-review.md#十个入口的维护包判定)

模板固定提交为 `2e9536872673a7ff1986a19e798c51684d16afe5`，当前模板 `91dffff659ce485207874b7f74af7e726d79d412` 的后端树一致。样例固定提交为 `2e7a9f6cf84373cf25002a84e83f9528448f08c7`，当前 `ca9eb2e994be69e8c059b85204e5412cf28227be` 新增条件编入的 Host 观察器，启用该观察器时须引用自身构建、实载与审计证据。普通克隆按固定源码、公开安装说明及签后清单还原，按各项目保存 `project.assets.json`、Release `.deps.json`、运行时配置及实际进程资产。新图受路径等输入影响时登记自己的摘要。模板和样例的历史实测范围以二十份进程回执为准。[固定模板还原](r5-public-install.md#webhook-出站保护安装) · [样例公开命令及原图](r5-public-patch-review.md#复核原件与重建入口) · [完整框架签后清单](r5-webhook-public-evidence/README.md)

## 逐来源覆盖与下轮检查点

下表查询时间均为 UTC。分支以上轮完整 SHA 起查，读引用、固定提交对象与 Compare；其余列表依各来源上次完整位置接续。若再次查询遇到缺页、不可用或返回早于上次水位，保留该来源已确认的完整位置。[上一轮检查点](r5-public-patch-review.md#签后映射事件各来源的下轮检查点)

| 官方仓与分支 | 2026-12-05 起点、2026-12-06 终点及下轮基线 | 本轮读取引用／发起固定比较 |
| --- | --- | --- |
| [经典 ABP](https://github.com/aspnetboilerplate/aspnetboilerplate) `master` | `30ab93abccf6b69475bd834e41c8291637f040c9` | `01:31:07Z`／`01:31:14Z` |
| 经典 ABP `dev` | `745e79287802f9f6ad30ec5b462ce2b935fd03f1` | `01:31:07Z`／`01:31:14Z` |
| [AutoMapper](https://github.com/LuckyPennySoftware/AutoMapper) `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` | `01:31:08Z`／`01:31:15Z` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` | `01:31:08Z`／`01:31:15Z` |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` | `01:31:08Z`／`01:31:15Z` |
| [Collection](https://github.com/AutoMapper/AutoMapper.Collection) `master` | `5301edbc689a9696bdd7c396452669434e75989a` | `01:31:09Z`／`01:31:17Z` |

六个固定 SHA Compare 各一页 HTTP 200，分支起止一致、新提交及文件差异均为 0。三仓合计 325 件 Release、357 个标签引用和三个仓库公告均无实质差异。17 个附注标签均回读标签对象并核对解引用，轻量标签直接核对提交对象。相关标签中经典 ABP `v10.5.2` 的对象和目标为 `30ab93abccf6b69475bd834e41c8291637f040c9`，AutoMapper `v14.0.0` 为 `bf76a5819e1bad7af7db5382bf0f3a0178048a15`，Collection `v11.0.0` 为 `eafbf005becf73f989e1b1c0d52e8699439f837c`。经典 ABP #7219／#7221／#7223 按 `4ee958b9747dbff17030aa470a15750d5b513d2c` 生产 gitlink 及此前回补证据继续登记。AutoMapper #4651／#4676／#4675 继续引用既有回补，#4688 按已有四格一致的正常业务结果登记。#4567／#4607、#4605、#4655 依次等待开放泛型或继承、连续大写命名及条件委托上下文的新证据。[上游原处置与复查条件](r5-maintenance-window-2026-12-05.md#上游源码与发行)

| 来源 | 上轮位置，2026-12-05 UTC | 本轮范围，2026-12-06 UTC | 下轮接续 |
| --- | --- | --- | --- |
| 经典 ABP Release、标签、Git 标签引用、仓库公告 | `03:28:12Z` | `01:31:07Z` 起，四路分别止于 `01:31:10Z`／`01:31:09Z`／`01:31:08Z`／`01:31:08Z`。各路至末，页长 100+100+52／100+100+56／256／0，均无变化。 | `2026-12-06T01:31:07Z` 重叠全量读回，保留标签对象／解引用及公告撤回。[经典 ABP Release](https://github.com/aspnetboilerplate/aspnetboilerplate/releases) |
| AutoMapper Release、标签、Git 标签引用、仓库公告 | `03:28:13Z` | `01:31:08–01:31:09Z`，各一页至末，58／72／72／3。12 件发布资产集中在三个 Release，4 件只变化下载计数，公告 3 件均无修订或撤回。 | `2026-12-06T01:31:08Z` 重叠全量读回。[AutoMapper Release](https://github.com/LuckyPennySoftware/AutoMapper/releases) · [仓库公告](https://github.com/LuckyPennySoftware/AutoMapper/security/advisories) |
| Collection Release、标签、Git 标签引用、仓库公告 | `03:28:14Z` | `01:31:09–01:31:10Z`，各一页至末，15／29／29／0，均无变化。 | `2026-12-06T01:31:09Z` 重叠全量读回。[Collection Release](https://github.com/AutoMapper/AutoMapper.Collection/releases) |
| AutoMapper 既有映射 Issue／PR 及会话 | `03:28:19–03:28:21Z`，各端点沿原登记 | `01:31:09–01:31:14Z`。#4567、#4593、#4597、#4604、#4605、#4607、#4655、#4688 共 8 个对象和 14 条评论，16 页至末，均无变化。另在 `01:31:11–01:31:13Z` 起取五条 PR 的评审及行评论首份快照，共 13／9 条，最晚 12 月 1 日。 | `2026-12-06T01:31:09Z` 重叠全量回读原议题及评论。评审和行评论的补充基线从 `2026-12-06T01:31:11Z` 重叠。[#4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604) · [#4688](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) |
| NuGet VulnerabilityInfo | `03:36:27Z`，有效集合 667 个 ID／8,022 条 | `01:29:58–01:30:04Z`。索引直列两页 HTTP 404，同路径在官方全球 CDN 两页 HTTP 200。base 为 `2026-12-03T23:44:28.7672802Z`，新 update 为 `2026-12-05T23:44:41.148337Z` 的空对象。按包名小写化、URL、版本区间、严重度合并，新增、修订、消失均为 0。区域索引为 2023 年旧快照。 | `2026-12-06T01:29:58Z`。索引 SHA-256 `980d0d161f44721f72df47704c0c266f3bc2de0cd3849428214f6972a3bbc254`，base 与 update 摘要见下文。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) |
| GitHub NuGet 全局公告 | `03:36:27Z` | `01:29:58–01:30:15Z`，141 个相关实际及上游包名，存量含撤回 72 页、前后 modified 12 空页、原条 35 页，119 页均 HTTP 200 至末。33 条有效／68 区间，新增、修订、脱离身份、新撤回均为 0，既有撤回 `GHSA-8g9c-28fc-mcx2`、`GHSA-8rfx-6mr3-5jh3` 仍保留。 | `2026-12-06T01:29:58Z`。随实际图重查存量、modified、撤回及原条。[全局公告 API](https://docs.github.com/en/rest/security-advisories/global-advisories) |
| Microsoft 正式服务 | `03:36:27Z` | `01:29:58–01:30:16Z`，服务 Issues 与整仓会话各一空页，runtime／aspnetcore／sdk／efcore 仓各一页（96／56／14／0），110 条历史原条及发行与 CVE 索引无实质变化。另在 `01:30:28–01:30:29Z` 补取 WPF／WinForms／Docker／PowerShell／NuGet 首份平台快照（24／0／0／3／5）。 | 发行与合并源 `2026-12-06T01:29:58Z`，服务议题 `01:29:59Z`，整仓会话 `01:30:00Z`，五个补充组件 `01:30:28Z`。结合实际宿主复配。[服务公告](https://github.com/dotnet/announcements/issues) · [发行元数据](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) |
| 主仓全部状态 Issues | `03:46:00Z` | `01:40:14–01:40:14Z`，按更新时间排序，100 条一页，HTTP 200 空数组且无 `Link`，Issues 与 PR 各 0。 | 最后完整 `2026-12-06T01:40:14Z`，按本路开始时间减一秒重叠，`2026-12-06T01:40:13Z`。[官方接口](https://docs.github.com/en/rest/issues/issues#list-repository-issues) |
| 主仓仓库级 Issue 评论 | `03:46:01Z` | `01:40:14–01:40:15Z`，按评论更新时间整仓查，100 条一页，HTTP 200 空数组且无 `Link`，Issues、PR 会话及旧议题新评论均 0。 | 最后完整 `2026-12-06T01:40:15Z`，按本路开始时间减一秒重叠，同为 `2026-12-06T01:40:13Z`。[官方整仓评论接口](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) |
| CVE-2026-56158 单项 | 独立参考 `2026-11-30T23:05:28Z` | `01:29:58–01:30:29Z`，MSRC 与 CNA 单条 HTTP 404，产品及列表过滤 HTTP 200 且 0 条，产品阳性对照 6。7／11／12 月 CVRF、GitHub 精确公告和 NVD 均无目标。现代 .NET 发行列编号，Windows Framework 文档更正作用域限该产品。 | 保留 `2026-11-30T23:05:28Z`。取得现代 .NET 的组件、受影响及修复版本、OS／RID、发行形态后与实际包或宿主匹配。[MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CNA](https://www.cve.org/CVERecord?id=CVE-2026-56158) · [.NET 10 CVE 索引](https://github.com/dotnet/core/blob/main/release-notes/10.0/cve.md) · [Framework 更正](https://github.com/dotnet/docs/pull/55445) |

既有映射议题和评论各按原端点完整读回。下表时间为 UTC。5 日起点来自上一轮，各 6 日起点也是该端点下轮的重叠位置。

| 对象 | 5 日原议题／会话起点 | 6 日议题起止 | 6 日会话起止 |
| --- | --- | --- | --- |
| [#4567](https://github.com/LuckyPennySoftware/AutoMapper/issues/4567) | `03:28:19`／`03:28:19` | `01:31:11–01:31:11` | `01:31:09–01:31:10` |
| [#4593](https://github.com/LuckyPennySoftware/AutoMapper/issues/4593) | `03:28:19`／`03:28:19` | `01:31:11–01:31:12` | `01:31:10–01:31:11` |
| [#4597](https://github.com/LuckyPennySoftware/AutoMapper/issues/4597) | `03:28:19`／`03:28:19` | `01:31:11–01:31:12` | `01:31:10–01:31:11` |
| [#4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604) | `03:28:19`／`03:28:19` | `01:31:11–01:31:12` | `01:31:10–01:31:11` |
| [#4605](https://github.com/LuckyPennySoftware/AutoMapper/pull/4605) | `03:28:19`／`03:28:20` | `01:31:11–01:31:12` | `01:31:10–01:31:11` |
| [#4607](https://github.com/LuckyPennySoftware/AutoMapper/pull/4607) | `03:28:20`／`03:28:20` | `01:31:12–01:31:13` | `01:31:10–01:31:11` |
| [#4655](https://github.com/LuckyPennySoftware/AutoMapper/pull/4655) | `03:28:20`／`03:28:20` | `01:31:12–01:31:13` | `01:31:10–01:31:11` |
| [#4688](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) | `03:28:20`／`03:28:21` | `01:31:13–01:31:14` | `01:31:11–01:31:11` |

## 独立抽查与公开复跑

**公告复算。** 直接读取新图的 `net10.0` 目标、精确直接引用和选用资产，得到 `Consumer → Du.AutoMapper [14.0.2] → lib/net8.0/AutoMapper.dll`。用两份 NuGet 原页和 GitHub 72 页身份存量及公告原条匹配。实际身份 `Du.AutoMapper 14.0.2` 在两源均无条目。用上游采集源 `AutoMapper 14.0.0` 复算 GHSA-6vhm-j9h7-f9gh，NuGet `(, 15.1.4)` 命中、`[16.0.0, 16.3.0)` 不命中。GitHub `< 15.1.4` 命中、`>= 16.0.0, < 16.3.0` 不命中。NuGet base／update 字节 SHA-256 分别为 `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb`、`44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a`。GitHub 原条回执摘要 `4538b9437489196653fd309d5cfd206b686d253d92addb0a944cd28b6d52ca1c`。[上游原条与区间](https://github.com/advisories/GHSA-6vhm-j9h7-f9gh) · [上游标签](https://github.com/LuckyPennySoftware/AutoMapper/tree/v14.0.0)

本地生产树独立核验 `bf76a5819e1bad7af7db5382bf0f3a0178048a15 → f9fc56aeedd64d3f5e992f2b22fd9260d906fd05 → c83883c944a898cbaca4a86f1da5a9312dbadddf` 的祖先关系。回补对拥有有效深度限制的映射在构造前增加计数，超限返回默认值，以 `TryFinally` 归还计数，覆盖构造异常。该文件与旧生产 `54f6277af80783e5d07e896f75df0dcc0c4b4502` 一致。新版 nuspec 的仓库提交为 `c83883c9`，其签后归档成员、两份 Release DLL 及各一份进程 `Default` 实载的 SHA-256 均为 `94381b4a7792a98b619e2c8d0ff8cc5d1cbcba931d7bf6393d45d0c6b7e55b68`，MVID 为 `7e7a1722-2134-464e-b17a-be1e6170d4a5`。本轮用源码继承与包、产物、进程身份把旧回补与新引擎关联。构造深度的业务证据沿用已有回归，本轮新跑的是 #4604 的两例映射与订单回退。[回补提交](https://github.com/dusdong/AutoMapper/commit/f9fc56aeedd64d3f5e992f2b22fd9260d906fd05) · [生产源码](https://github.com/dusdong/AutoMapper/blob/c83883c944a898cbaca4a86f1da5a9312dbadddf/src/AutoMapper/Execution/TypeMapPlanBuilder.cs#L259-L270) · [原构造深度回归](r3-automapper-engine.md)

**反馈复算。** 从两条原 GET 的实际参数确认 `state=all` 与两种 `since`，再逐条读取原页头、服务器 `Date`、页体数组及分页终止。Issue 请求 ID 为 `C03C:1B45B1:49685A1:6CE4689:6B14BCFE`，评论请求 ID 为 `C043:3446E5:499AE26:6D12740:6B14BCFF`。两路原响应体摘要均为 `2ba33ca0557f1bb5b7ba88d67f9d0093c7185a36ec51fe2b7bd9372d3e001d6d`。整仓评论的更新时间条件覆盖任意创建日期的父议题，包括旧议题的新评论。续查有结果时按 `pull_request` 区分 Issue 和 PR。评论按父议题身份、创建及更新时间分类，两路各按 ID 和更新时间消除重叠。PR 行内评审、GitHub Discussions 与其他渠道属于不同来源。[分页规则](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api)

普通克隆可按公开指南执行直接引擎三段验证和模板／样例冷还原。以下只读命令复查本轮采用方端点和抽查公告，响应为执行时的公开数据。若 `Link` 有 `rel="next"`，按返回地址续查，保存每页页头、页体、UTC 和摘要。上游仓也使用相同分页规则，分别查 `releases`、`tags`、`git/matching-refs/tags/`、`security-advisories`，用固定 SHA 查 `compare/<起点>...<终点>`，逐个解引用附注标签。图变化时重建 GitHub 存量查询的实际及上游包名列表。[普通克隆的公开三段命令](r5-mapper-4604-release-notes.md#独立复跑公开包) · [附注标签接口](https://docs.github.com/en/rest/git/tags)

```sh
review_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-r5-review.XXXXXX")"
review_repo='https://api.github.com/repos/dusdong/du.aspnetboilerplate'
curl -fsS -D "$review_evidence/issues.headers" -o "$review_evidence/issues.json" \
  -H 'X-GitHub-Api-Version: 2022-11-28' \
  "$review_repo/issues?state=all&sort=updated&direction=asc&since=2026-12-05T03%3A46%3A00Z&per_page=100&page=1"
curl -fsS -D "$review_evidence/comments.headers" -o "$review_evidence/comments.json" \
  -H 'X-GitHub-Api-Version: 2022-11-28' \
  "$review_repo/issues/comments?sort=updated&direction=asc&since=2026-12-05T03%3A46%3A01Z&per_page=100&page=1"
curl -fsS -o "$review_evidence/advisory.json" \
  'https://api.github.com/advisories/GHSA-6vhm-j9h7-f9gh'
curl -fsS -o "$review_evidence/nuget-index.json" \
  'https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json'
```

按 NuGet 索引中的两个数据页 URL 下载并合并。本轮在 `api.nuget.org` 路径均为 404 后，以 `apiprod-mscdn.azureedge.net` 的同路径取得全球页。用实际包名匹配，再根据源码祖先及实物独立判定公告原名的范围。保留索引、各页摘要及时间，避免以较旧的区域镜像推断本轮集合。验收机原件另存于 `.git/r5-postrelease-20261206/`，普通克隆可按上述公开入口生成新回执。
