# Du.AutoMapper 14.0.2 发行前工作安排

D 批 `Du.AutoMapper 14.0.2` 已公开，首批覆盖直接引用引擎的应用。发行材料准备 **4/4**、正式发行 **8/8** 已同步规范并本地归档。R0 已本地归档。本页保留发行准备时点的回执与提交前清单。48 个路径已随归档提交交付。[归档交付与 CI](r5-public-release.md#归档交付与同提交-ci) · [公开 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [发行交接](r5-mapper-4604-public-handoff.md#公开-release-回执) · [各入口的公开依赖](r5-mapper-4604-release-scope.md#各入口能取得什么)

## 三批验收结果

| 工作 | 验收结果 |
| --- | --- |
| A · R0 | 一项需求、三个场景已同步至 `maintenance-baseline`。从归档可追到同一协调提交两轮的原始 ZIP、报告和各三份 TRX。各 1,315 项逐例比较，首轮通过/失败/未执行为 1,312/1/2，复跑为 1,313/0/2。唯一变化是 `DefaultAbsoluteExpireTimeFactory_Test` 由失败转为通过。首轮原因未定。[归档任务](../../openspec/changes/archive/2026-12-05-review-r0-coordinator-ci-rerun/tasks.md) · [两轮原件与摘要](r0-coordinator-ci-2026-12-05.md#同提交托管复跑) |
| B · 只读预检 | 固定提交、生产 gitlink、工作流和环境分支匹配。同提交正式发行工作流 0 条。公开包、标签和账户内策略的可见范围见下表。[只读核对](#仅登录前的只读核对) |
| C · 发行材料 | 直接消费者的安装、两例映射和完整旧闭包回退已写入说明。冻结实物已复算。仅冻结和模拟仅主包签后两份副本均按预期通过，四种错填均被拒绝。正式任务的每一栏均保留所需的公开回执来源。[发行说明底稿](r5-mapper-4604-release-notes.draft.md) · [校验附件底稿](r5-mapper-4604-release-checksums.draft.json) · [材料任务](../../openspec/changes/archive/2026-12-06-prepare-r5-mapper-release-evidence/tasks.md) |

## 仅登录前的只读核对

2026-12-05 09:35:14–09:35:34 UTC，使用 `git ls-remote` 和匿名 HTTP GET 读取以下公开状态。官方策略字段补查至 09:39:40 UTC。验收机在 `.git/r5-4604-standalone/publication-preparation/B/` 保存逐项命令、UTC、退出码、响应及摘要。

| 对象 | 状态 | 实际读回 |
| --- | --- | --- |
| 主仓与子仓 | 匹配 | 指定远端主仓 `main` 为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。其 `AutoMapper` 为模式 `160000`，指向 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，与 `.gitmodules` 指定远端的 `maintenance/v14` 相同。[协调提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dbde3ccc2438bc69be512fc902fd2c501db20feb) · [生产提交](https://github.com/dusdong/AutoMapper/commit/c83883c944a898cbaca4a86f1da5a9312dbadddf) |
| 工作流与部署环境 | 匹配 | 固定提交中 `.github/workflows/publish-r5-standalone-mapper.yml` 的 Git blob 为 `66a035d3262a1e63343c5a5ec26c8e1dd099307b`，工作流 ID `441813948`，状态 `active`。`nuget-r5` 仅允许分支 `main`，规则 ID `68433612`。[固定工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/dbde3ccc2438bc69be512fc902fd2c501db20feb/.github/workflows/publish-r5-standalone-mapper.yml) |
| 已有运行 | 正式工作流 0 条 | 按完整 SHA 查询全部模式，无对应运行 ID 或登录回执。该提交的三条 push CI 已成功，R0 `47498867812` 为 attempt 2，R5 匿名回归 `47498867800` 与维护工具 `47498867763` 均为 attempt 1。[该工作流](https://github.com/dusdong/du.aspnetboilerplate/actions/workflows/publish-r5-standalone-mapper.yml) · [R0 两轮](r0-coordinator-ci-2026-12-05.md#同提交托管复跑) |
| 拟用标签 | 精确引用未见 | `v10.5.5` 拟指向上述主仓协调提交，本地和远端均未见该引用，REST 为 404。实际标签对象和目标待创建后核对。[标签引用](https://api.github.com/repos/dusdong/du.aspnetboilerplate/git/ref/tags/v10.5.5) |
| NuGet 精确版号 | 目标版未见，网页有回退 | `Du.AutoMapper 14.0.2` 的 V3 注册、归档和 Gallery V2 精确查询均为 404。Gallery 展示页返回 200，并提示未找到该版，实际显示 `14.0.1`。旧版三个精确入口均为 200，下载摘要与历史签后原件一致。[版本索引](https://api.nuget.org/v3-flatcontainer/du.automapper/index.json) · [公开旧版](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) |
| 包身份和发布策略 | 所有者可见，账户策略不可见 | Gallery 的 `Du.AutoMapper` 公开 Owners 仅列 `dusdong`，包的源码仓为 `dusdong/AutoMapper`。实际发行工作流位于主仓。匿名访问 Trusted Publishing 返回 302 转登录。账户持有人随后确认已核实策略。托管 OIDC 交换和实际包推送分别按对应运行回执登记。[包所有者](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) · [NuGet 官方说明](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing) |

2026-12-05，账户持有人回复“已核实”。该次账户核对的预期字段为 `Package Owner=dusdong`、Provider 为 `GitHub Actions`、`Repository Owner=dusdong`、`Repository=du.aspnetboilerplate`、`Workflow File=publish-r5-standalone-mapper.yml` 和 `Environment=nuget-r5`。核对范围还包括策略状态、临时策略的到期时间、`Select Scopes` 允许 `PackagePushVersion`、`Glob Patterns and Packages` 覆盖 `Du.AutoMapper`。[官方策略表单](https://github.com/NuGet/NuGetGallery/blob/main/src/NuGetGallery/Views/Users/TrustedPublishing.cshtml)

## 相对协调提交的待交付文件

发行材料准备时，以 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 为基线，主仓累计有 34 个状态路径，其中 10 个修改、5 个原路径删除、19 个新增。下表保留当时的路径与分项结果。以 Git 路径计数，归档移动的两端分别列出。AutoMapper 子仓工作树干净，主仓生产 gitlink 与基线相同。

| 路径或目录 | 待交付文件 |
| --- | --- |
| `docs/` | 修改 `README.md`。 |
| `docs/maintenance/` | 修改 `du-abp-maintenance-plan.md`、`fork-roadmap.md`、`r5-mapper-4604-public-handoff.md`、`r5-mapper-4604-standalone-release-plan.md`。新增 `r0-coordinator-ci-2026-12-05.md`、`r5-mapper-4604-publication-readiness.md`、`r5-mapper-4604-release-notes.draft.md`、`r5-mapper-4604-release-checksums.draft.json`。 |
| `openspec/specs/` | 修改 `maintenance-baseline/spec.md` 和 `public-package-release/spec.md`，分别纳入 R0 复核、前序发行入口准备的需求。 |
| `openspec/changes/publish-r5-standalone-mapper-release/` | 修改 `proposal.md`、`design.md`、`tasks.md`，记录前序发行计划和验收依赖。 |
| `openspec/changes/prepare-r5-mapper-public-entrypoints/` → `openspec/changes/archive/2026-12-05-prepare-r5-mapper-public-entrypoints/` | 前序归档。原目录删除、新目录新增各五件，均为 `.openspec.yaml`、`proposal.md`、`design.md`、`tasks.md`、`specs/public-package-release/spec.md`。 |
| `openspec/changes/archive/2026-12-05-review-r0-coordinator-ci-rerun/` | 本轮归档。相对协调提交新增 `.openspec.yaml`、`proposal.md`、`design.md`、`tasks.md`、`specs/maintenance-baseline/spec.md`。归档前的活动目录只存在于本地工作树。 |
| `openspec/changes/prepare-r5-mapper-release-evidence/` | 材料准备变更，新增 `.openspec.yaml`、`proposal.md`、`design.md`、`tasks.md`、`specs/public-package-release/spec.md`。 |

主仓验收通过材料变更与稳定规范的定向严格校验、全仓严格校验 20/20、历史归档严格校验 107/107，以及 3,560 处本地链接与锚点检查。此次累计变更涉及的 928 处链接与锚点均有效，`git diff --check` 通过。

主仓独立复审记录在验收机的 `.git/r5-4604-standalone/publication-preparation/review/`，包括两轮 R0 原件对比、B 批公开响应核对、C 批隔离试填、校验日志及逐路径清单。该目录的 `git-delivery.json` 保留当时的 34 路径清单。登录回执只适用于实际运行的工作流提交。

### 归档后的待交付范围

2026-12-06，以同一协调提交为基线，提交前清单登记 **48 个路径**，包括 12 个修改、10 个删除、26 个新增。材料准备与正式发行各同步一条需求及三个场景，再依次归档。逐文件状态与内容摘要见本地 `.git/r5-4604-standalone/publication-preparation/final-archive/git-delivery.json`。随后主仓以相同的生产 gitlink 交付该清单，见[归档交付与 CI](r5-public-release.md#归档交付与同提交-ci)。[材料准备归档](../../openspec/changes/archive/2026-12-06-prepare-r5-mapper-release-evidence/tasks.md) · [正式发行归档](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md) · [公开发行稳定规范](../../openspec/specs/public-package-release/spec.md)

正式发行说明和校验附件使用公开 Release 的原件字节。归档只更新工作树发行说明底稿的任务链接，校验附件底稿字节沿用发行准备时的原件。发行前试填快照及其原始摘要保存在 `.git/r5-4604-standalone/publication-preparation/C/`。

## 发行前的策略核对与授权

2026-12-06（北京时间）在 Chrome 中以 `dusdong` 登录 NuGet Gallery，逐条回读 Trusted Publishing 页面的三条活动策略。唯一覆盖 `Du.AutoMapper` 的策略为 `r5-mapping-patch`。包所有者为 `dusdong`，发布者为 GitHub Actions，仓库为 `dusdong/du.aspnetboilerplate`，环境为 `nuget-r5`，权限为向已有包推送新版本。该策略绑定 `publish-r5-mapping.yml`。其余两条分别绑定 `publish-r5-app-view.yml` 和 `publish-r5-webhook.yml`。三条均未绑定本批正式工作流 `publish-r5-standalone-mapper.yml`。

同日按维护者授权新增独立策略 `r5-standalone-mapper-release`。保存后从 NuGet Gallery 的 Manage 列表回读，状态为 `Active`，Package owner 为 `dusdong`，Publisher 为 `GitHubActions`，仓库为 `dusdong/du.aspnetboilerplate`，工作流为 `publish-r5-standalone-mapper.yml`，环境为 `nuget-r5`。包范围精确为 `Du.AutoMapper`，唯一权限为 `Push only new package versions`。随后取得一次托管 OIDC 登录验证授权。

### 托管 OIDC 仅登录回执

2026-12-05 23:29 UTC（北京时间 12 月 6 日 07:29），派发前以 Git 和 GitHub REST 核对远端 `main`、环境 `nuget-r5`、工作流登记及完整 SHA，工作流在该提交上为 0 条。向 `dusdong/du.aspnetboilerplate` 的 `publish-r5-standalone-mapper.yml` 仅派发一次，`ref=main`，只传 `mode=login-only` 与完整 `workflow_commit=dbde3ccc2438bc69be512fc902fd2c501db20feb`，返回 HTTP 204。最终查询仅有这一条匹配运行。[工作流](../../.github/workflows/publish-r5-standalone-mapper.yml) · [运行 47582680709](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47582680709)

运行 `47582680709` attempt 1 成功。作业 `145870555872` 的检出、工作流提交与 `AutoMapper` gitlink `c83883c944a898cbaca4a86f1da5a9312dbadddf` 检查、NuGet OIDC 交换及登录检查均通过。准备 NuGet CLI、核对单件放行与冻结实物、上传步骤均跳过，发送 0 件。正式 `mapper_release login-receipt` 在 23:29:52 UTC 复验通过，返回 `oidc=success`、`upload=skipped`。原始回执、完整命令和退出码保存在本地 `.git/r5-4604-standalone/publication-preparation/oidc-login/`。[作业步骤](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47582680709/job/145870555872) · [正式复验入口](r5-mapper-4604-hosted-entrypoint.md#取得同提交仅登录回执并核对草稿)

仅登录完成时正式发行进度为 **2/8**。随后按授权完成任务 2.1 和 2.2，回读附注标签、草稿及两件资产，当时正式发行进度为 **4/8**。仅登录回执绑定以上工作流提交。后续主包、符号、消费及公开 Release 的完成回执见下一节。[附注标签与双包草稿回执](r5-mapper-4604-public-handoff.md#附注标签与双包草稿回执)

## 登录之后的依赖

以下为各任务执行时的条件和验收结果。

| 正式任务 | 执行状态 | 验收回执 |
| --- | --- | --- |
| 2.1、2.2 · 标签与草稿 | 已完成。附注标签目标与工作流提交均为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。 | 该步读回草稿 `470744021` 为 `draft=true`。两件冻结资产已独立下载核对，附同提交成功登录回执交主包发布方。[正式回执](r5-mapper-4604-public-handoff.md#附注标签与双包草稿回执) |
| 2.3 · 主包 | 已完成。主包在唯一托管运行中获 NuGet 受理，签后主包可匿名下载。 | 仓库验签、所有者与 9 个冻结成员对账通过，独立签后 SHA-256 为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`。[主包受理与签后回执](r5-mapper-4604-public-handoff.md#主包受理与签后回执) |
| 2.4 · 符号 | 已完成。唯一托管运行 `47586645955` 的 `symbol-push` 返回 HTTP 201。 | 沿原意向按签后 DLL 的调试标识取得官方 PDB，下载字节与冻结 PDB 一致。[符号包回执](r5-mapper-4604-public-handoff.md#符号包回执) |
| 3.1 · 公开消费 | 已完成。普通克隆仅用 nuget.org，三段独立冷还原及验签通过。 | 同一 Mapper 的两个目的实例值为 `1`、`null`。完整旧闭包读回 `4604 / 2 / dispatch-confirmed`，并复现旧引擎的 #4604 配置构造异常。[公开消费回执](r5-mapper-4604-public-handoff.md#公开消费回执) |
| 3.2 · 公开 Release | 已完成。两路签后回执与正式材料通过复核，按授权公开同一 Release。 | 已匿名核对标签对象和目标、正文、两件冻结归档及正式校验附件。[公开 Release 回执](r5-mapper-4604-public-handoff.md#公开-release-回执) |

逐件等待、续查与重试的约束见托管操作指南。发行前检查时，实际采用方迁移刚完成准备清单。12 月 7 日的 Samples 自维护验收另见现场回执。[逐件操作及续查](r5-mapper-4604-hosted-entrypoint.md) · [发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md) · [Samples 现场回执](r5-site-runtime-migration.md)
