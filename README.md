# Du ASP.NET Boilerplate

本仓是经典 ASP.NET Boilerplate 的独立维护与发行协调仓。七个 Git 子模块分别承载框架、Angular 适配器、Web Resources 分发、免费启动模板、示例、AutoMapper 和 AutoMapper.Collection。主仓固定源码组合，维护 OpenSpec、兼容指南和跨仓验收证据。各组件的开发与测试入口由子仓维护。

## 当前阶段

**经典 Angular 适配器 [13.1.0 已公开发行](docs/maintenance/npm-13.1.0.md#首发回执)。** `@du-abp/abp-ng2-module@13.1.0` 已在 Angular 21.2.4、22.0.0 和 22.3.3 上分别通过全名和旧名别名公开安装验证。[安装与回退](docs/maintenance/npm-consumer.md#从-npmjs-安装)。[Web Resources](docs/compatibility/angular-ecosystem.md#web-resources-分发维护登记)继续使用上游 `6.1.0`。

10.6 的[经典仓](aspnetboilerplate/src/Abp.Dapper/README.md)统一提供 `Du.Abp.Dapper` 和 `Du.DapperExtensions`，原有 C# 仓储入口与 EF 集成维持兼容。[验收记录](docs/maintenance/dapper-web-resources.md)列出本地候选的源码与二进制兼容范围。

项目处于 **R5 持续维护**。生产默认采用 [Du.Abp v10.6.0](docs/maintenance/106-stable-guide.md#生产默认组合)。**10.x 面向 .NET 10**，`10.5.x` 是最后一个保留既有 .NET 9 资产的系列。**11.x 预留给 .NET 11，短期无发行计划。** [运行时支持政策](docs/maintenance/r5-runtime-support-policy.md) · [下一轮 R5 工作计划](docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

**历史预览 [10.6.0-preview.2](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.2) 供 .NET 10 隔离试用。** 从 [nuget.org](https://www.nuget.org/packages/Du.Abp/10.6.0-preview.2) 按需安装。十一件框架包仅提供 `net10.0`，映射引擎、集合及增量组件各有独立版本。请按[精确安装与回退指南](docs/maintenance/mit14-preview-release.md#安装与回退)整批对齐。[公开验收与校验附件](openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公开验收) · [上一预览记录](docs/maintenance/framework-10.6-preview-release.md)

## 公开发行

**[Du.Abp 10.6.0](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0) 已正式发布。** 11 个框架包面向 .NET 10，组件与映射包按[精确版本表](docs/maintenance/106-stable-guide.md#精确版本)选用。参见[安装、升级与回退](docs/maintenance/106-stable-guide.md)和[下载校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.6.0/SHA256SUMS.txt)。`Du.Abp.OpenTelemetry 0.2.0` 的独立调试符号未核验。现有项目保留原锁，升级与部署另行安排。

从固定模板新装时，按指南将 Web.Host、Migrator 及其引用的应用项目从 `net9.0` 切到 `net10.0`。运行 SimpleTaskSystem 样例时，使用 R5 双入口构建命令，它通过 `R5Sample=true` 选择 .NET 10。[固定模板安装](docs/maintenance/106-stable-guide.md#固定模板新装) · [Samples 双入口构建](docs/validation/samples.md#simpletasksystem-r5-双入口构建)

**独立引擎 `v10.5.5`** 发布 `Du.AutoMapper 14.0.2`，修复直接引用时的 #4604 可空成员运行时映射。公开源已验证 `14.0.1 → 14.0.2 → 14.0.1`，当时的集合和适配器仍精确依赖 `14.0.1`。`10.6.0` 的适配器与集合则精确依赖 `14.0.2`。[NuGet 包](https://www.nuget.org/packages/Du.AutoMapper/14.0.2) · [发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/r5-mapper-4604-release-checksums.json)

**上一生产默认与回退组合 `v10.5.4`** 修复 Webhook 默认发送路径（#7221），沿用旧 AngularJS 应用视图保护（#7223）。nuget.org 提供八个新维护包和五个沿用包。全新安装使用 `net10.0`，存量应用可参照已实测的 `net9.0 → net10.0` 同库接续和受保护回退。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [固定新库安装指南](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [公开包与符号校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.4/R5-WEBHOOK-PACKAGE-CHECKSUMS.json)

**历史预发布 `11.0.0-preview.1` 已撤回。** GitHub Release 和远端 tag 已删除，NuGet 官网显示十一款框架包均已下架并弃用。历史精确版本仍可还原，新装使用稳定组合。[逐包撤回记录](docs/maintenance/framework-preview-withdrawal.md) · [稳定安装](docs/maintenance/106-stable-guide.md#生产默认组合)

前一公开版 `v10.5.3` 通过 `Du.Abp.AspNetCore 10.5.2` 回补 #7223，默认关闭旧 AngularJS 应用视图加载，显式启用时限制在配置目录内。其余十二个维护包沿用映射补丁组合。公开源实测覆盖 `net10.0` 新装、`net9.0 → net10.0` 同库接续及独立消费者新装。[NuGet 包](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.5.2) · [发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) · [新库安装指南](docs/maintenance/r5-public-install.md#应用视图保护单包安装) · [包与符号校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json)

`v10.5.3` 沿用的 `Du.Abp 10.5.1` 和新发的 `Du.Abp.AspNetCore 10.5.2` 尚缺 #7221 的 Webhook 出站防护。实际部署影响取决于是否使用 Webhook、谁可创建或修改订阅，以及部署的出站策略。使用方可先核对这些条件，按业务将出站目的地限制在受信任范围。[12 月 2 日审查](docs/maintenance/r5-public-patch-review.md#2026-12-02-公开应用视图保护版审查) · [部署与应用侧行动](docs/maintenance/r5-public-patch-review.md#责任与下轮续查)

公开映射补丁 `v10.5.2` 修复集合映射上下文问题。nuget.org 提供 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper.Collection 11.0.1` 和 `Du.AutoMapper 14.0.1`，其余十个维护包沿用 `10.5.1`。从公开源完成了 `net10.0` 新库安装，并在 `9.0.10` 到 `10.0.15` 上完成存量应用同库接续实测。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.2) · [新库安装指南](docs/maintenance/r5-public-install.md) · [包与符号校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json)

首个稳定版 `v10.5.1` 的完整包组提供 R4 首发与回退对照。[R4 发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.1) · [R4 公开源验收](docs/maintenance/r4-release-candidate.md#公开源模板消费)

## 获取源码

首次克隆时，在准备存放仓库的目录执行：

```sh
git clone --recurse-submodules https://github.com/dusdong/du.aspnetboilerplate.git
cd du.aspnetboilerplate
```

已有主仓克隆时，在主仓根目录初始化并检出所选提交固定的子模块版本：

```sh
git submodule update --init --recursive
```

子模块地址见 [`.gitmodules`](.gitmodules)。各组件的职责及如何核对指定主仓提交的 gitlink，见[项目文档](docs/README.md)。

本仓独立维护七个公开子模块。在本仓运行 `python3 -B eng/zero_workspace.py --status` 可查看公开组合的本地进度。授权维护者在外层私有开发仓运行同名命令查看完整进度，见 [Zero 工作区指南](docs/maintenance/zero-workspace.md)。

## 历次维护交付

12 月 6 日的四批维护成果已一次推送至 `main`。适配器离线回执的四个新增 Python 用例在本地及托管 CI 均通过，回归变更已在本地归档。macOS 对两个代表包的同字节验签均退出 1，两版经典 ABP 映射适配器仍待采用方逐版指定目标宿主。[实测结果与到件条件](docs/maintenance/r5-adapter-follow-up.md)

Webhook `v10.5.4` 的公开发行 22/22 项及 Samples 采用 10/10 项已归档。InterceptionDemo 和 MultipleDbContextEfCoreDemo 的验收取自已接入主仓的 Samples `84181428`。[发行和运行实测](docs/maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收) · [订阅运行验收](docs/maintenance/r5-public-install.md#订阅运行验收) · [Samples 交付与复跑](docs/validation/samples.md#r5-webhook-1054-样例采用) · [发行归档](openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md) · [样例归档](openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md)

12 月 3 日审查确认，公开 `v10.5.4` 在固定模板 `2e953687` 的 `net9.0` 和 `net10.0` Web.Host、Migrator 四入口无需追加维护包补丁。#4688 的签后引擎执行计划有差异，所验四格的正常业务结果一致。CVE-2026-56158 的部署适用性仍待官方组件、版本和 RID 范围，沿 `2026-11-30T23:05:28Z` 的独立服务参考续查。[审查记录](docs/maintenance/r5-public-patch-review.md#2026-12-03-公开-webhook-保护版审查) · [运行环境与现场行动](docs/maintenance/r5-public-patch-review.md#运行环境适用性与现场行动)

SimpleTaskSystem 已用 `v10.5.4` 接续原版 .NET 8 写入的任务，并用升级前备份在独立 SQL Server 库恢复原版业务。主仓 `dc6e32c` 固定 Samples `2e7a9f6c`，11/11 项任务已归档。[样例交付与实测](docs/validation/samples.md#simpletasksystem-r5-公开包采用)

主仓 `9fd75f6` 已接入 Samples `d501429f` 的修订指南。干净克隆固定 SDK 和隔离 HTTPS 端口后，验证了原任务同库接续及从本轮备份独立恢复。按本轮公告快照，样例两个入口与固定模板四入口均可沿用 `v10.5.4`。[指南复跑](docs/validation/samples.md#simpletasksystem-公开指南独立复跑) · [维护决定](docs/maintenance/r5-public-patch-review.md#2026-12-03-simpletasksystem-消费与维护复核) · [下轮检查点](docs/maintenance/r5-public-patch-review.md#本批各来源的下轮检查点)

维护者可从普通克隆或 GitHub Actions 手动构建 SimpleTaskSystem 的 Web.Host 和 Migrator。首次托管运行在主仓 `4927bf4` 固定的 Samples `d501429f` 上完成，两入口分别从 nuget.org 冷还原并通过 `net10.0` Release 构建。[本地命令与手动运行说明](docs/validation/samples.md#simpletasksystem-r5-双入口构建)

`v10.5.4` 的固定模板四入口审查已随主仓 `95cc272` 交付并归档，提交的 CI 通过 CONF-01 定向 49/49 和主仓 Python 全套 405/405。[审查交付](https://github.com/dusdong/du.aspnetboilerplate/commit/95cc272f31b8746d935cca8e0216f31c40eabe2b) · [归档任务](openspec/changes/archive/2026-12-03-review-r5-webhook-public-baseline/tasks.md) · [CI 回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47056215624/job/144080128786)

截至 2026-12-01，R0–R4 已完成，项目处于 R5 持续维护。AUTH-01 已确认固定模板 Users 查询成功。调用方显式传入非 Bearer 认证头 `TestAuth fixture-custom` 且存储已有令牌时，两种包来源均观察到该头被存储 Bearer 替换。AUTH-02 活动任务为 2/4，注册可选刷新服务的消费者仍缺四组跨轮回执。原冻结 ERROR-01 保留 4/5，修复模板按自己的提交记录双侧验收。[AUTH-01 实测](docs/maintenance/r5-angular19-request-authorization.md) · [AUTH-02 基线与重放](docs/maintenance/r5-angular19-auth-refresh.md) · [原冻结与修复验收](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选)

截至 2026-11-29，固定 Angular 19.2.1 双包与全公开冻结前端已完成匿名首次启动、租户往返和宿主英法切换。LANG-01 随 `bc55f69` 交付，`92d1c9e` 登记该提交的 R0 CI 回执。三组匿名判定的 Python 回归已接入 GitHub Actions，实施和单实现文件触发各通过 54 项。CI 规范随 `ca5da8d` 归档。[LANG-01 实测与范围](docs/maintenance/r5-angular19-anonymous-bootstrap.md#lang-01-匿名宿主语言切换) · [R5 CI 回执](docs/maintenance/r5-angular19-anonymous-bootstrap.md#主仓-r5-匿名判定回归) · [后续维护计划](docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

CONF-01 已在 macOS ARM64 的 Chrome for Testing `158.0.8127.88` 通过双侧本地验收。Angular `19.2.1` 双包和全公开冻结前端均完成选择 `Default`、登录、授权查询及退出，完整存储与实发请求证据齐备。原版 Chrome 的历史报告缺少全上下文存储证据。稳定规范已同步，六项任务已归档。[CONF-01 实测](docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置) · [归档任务](openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-user-configuration/tasks.md)

CONF-01 随 `db01920` 交付，`60ef394` 已登记远端 R0 和 R5 匿名三组回执。

主仓维护工具 Python 回归已接入每次 `main` 推送。实施、回执文档及归档提交 `9bbd789` 的三次检查均通过 CONF-01 49 项和全套 201 项，四项任务已归档。[回执与复跑](docs/maintenance/r5-angular19-anonymous-bootstrap.md#主仓维护工具-python-回归) · [维护基线规范](openspec/specs/maintenance-baseline/spec.md#requirement-主仓持续验证-conf-01-定向及维护工具-python-全套) · [归档任务](openspec/changes/archive/2026-11-29-add-maintenance-python-regression-ci/tasks.md)

PROXY-01 已在 macOS ARM64 完成双侧验收并随 `996a680` 归档。该提交的维护工具 CI 通过 CONF-01 49 项、全套 226 项。[PROXY-01 验收及归档回执](docs/maintenance/r5-angular19-service-proxies.md#归档提交复核)

UI-01 的全公开和本地双包冻结前端在 macOS ARM64 Chrome 分别通过创建、取消删除、确认删除。两侧均确认保存等待状态、英语提示、列表刷新和 SQL 软删除。[UI-01 实测与复跑](docs/maintenance/r5-angular19-user-dialog-lifecycle.md)

UI-01 已在 `bbd5cb2` 归档，归档 CI 通过 254 项主仓 Python 回归。

ERROR-01 在原冻结组合复现关闭重名提示后页脚仍禁用。模板修复提交 `c09eac5` 的两套重建在关闭提示后首次就绪时均可保存或取消，完整页面和实包夹具验收通过。[原冻结实测](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-重名后的表单恢复) · [修复候选实测](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选)

Angular 模板提交 `13687f3` 恢复了标准组件测试。全公开与封存双包各通过两例，覆盖应用创建与异步创建失败后的页脚恢复。[组件测试实测与复跑](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-组件回归)

模板 `048cb540` 的公开锁 Karma CI 首轮通过三例，主仓 `12fc963` 固定该模板。模板 `b8deeca` 增加编辑用户重名恢复作为第四例，其 CI 和公开 R5 的真实 Users 页面与 SQL 均通过，由主仓 `8d52043` 固定。两项变更已同步规范并归档。[三例 CI 交付](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#主仓接入与复核) · [四例与现场验收](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后的页面恢复) · [后续维护计划](docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

2026-11-30，模板 `870828a` 的公开锁 Karma CI 通过五例。新增用例覆盖编辑重名失败后取消，公开 R5 现场从原邮箱筛选重开同一用户，详情和三次 SQL 均读到原名及仅角色 A。两份稳定规范已同步，五项任务已归档。[组件和现场验收](docs/maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后取消并重开) · [归档任务](openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-cancel-after-error/tasks.md)

R5 首轮维护审查已在 `4d051e8` 归档。存量 `net9.0` 应用迁往 `net10.0` 的指引已交付，迁移与增量审查变更已归档。增量审查记录了六条上游分支、依赖公告与两套共享运行时的续查结果。[存量迁移指引](docs/maintenance/r5-r4-net10-migration.md) · [增量审查](docs/maintenance/r5-runtime-migration-review.md) · [迁移与审查归档](openspec/changes/archive/2026-11-26-review-r5-runtime-migration-readiness/)

集合映射补丁的 7 项本地验收已完成，变更已归档。三个冻结候选与十个 R4 公开包通过固定模板的 `net10.0` 新库安装、`net9.0` 至 `net10.0` 同库接续。固定 `net10.0` 的公开 R4、候选、公开 R4 三阶段均读到首阶段通过应用写入的同一租户用户。公开发行设有独立交接条件。[固定模板结果与复跑](docs/maintenance/r5-automapper-template.md) · [三包冻结与独立消费](openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/three-package-validation.md)

主仓 `cebc3e38` 固定了 `v10.5.2` 的生产组合，R0 基线复验通过。三个新包、三个公开 PDB 和三项公开消费均已核验。公开发行规范已同步，R5 发行变更已归档。[R5 发行验收记录](docs/maintenance/r5-public-release.md) · [发行归档](openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/) · [R0 工作流](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/45846709281)

`v10.5.2` 已在 `0d42db5` 完成发行收尾。补丁后维护审查在 `800cdbe` 归档。12 月 1 日 07:05 对固定模板两代 Web.Host 和 Migrator 四个入口的公告与反馈复核，当时未发现需要追加维护包补丁的依据。存量 `.NET 9` 部署继续按已验路径迁往 `.NET 10`。[12 月 1 日早间复核](docs/maintenance/r5-public-patch-review.md#0705-增量复核) · [审查归档](openspec/changes/archive/2026-11-27-review-r5-public-patch-baseline/)

固定 `net10.0` 模板在公开 R4 → R5 → R4 同库切换后，从同一租户查回两版各自创建的用户。验证范围为 macOS ARM64、.NET 和 ASP.NET Core `10.0.15`、SQL Server Developer `16.0.4236.2` 与冻结 Angular。[实测结果与写入边界](docs/maintenance/r5-automapper-template.md#公开-r4r5-同库回退实测) · [同库回退归档](openspec/changes/archive/2026-11-27-validate-r5-public-package-rollback/)

### 已归档的基线与迁移

截至 2026-11-25，上游 `v10.5.1` 的 R0 基线、R1 首项 .NET 9 查询过滤补丁和 R1 首批 .NET 10 / EF Core 10 源码迁移均已验收并归档。R1 源码兼容证据覆盖 macOS ARM64 回归、.NET 9 调用方、UTM Windows ARM64 和 GitHub 托管 Windows x64。[维护路线](docs/maintenance/fork-roadmap.md) · [R1 首项验收记录](docs/maintenance/r1-efcore-query-filter.md) · [R1 运行时迁移验收](docs/maintenance/r1-dotnet10-runtime-migration.md)

R2 已归档。首批五个核心候选包 `10.5.1-r2.1` 已通过本机 macOS ARM64 上的 `net9.0`、`net10.0` 独立后端与 SQLite 验收。框架 `dev` 已交付同树的打包实现，主仓 gitlink 记录该框架提交。[R2 验收与复跑](docs/maintenance/r2-core-package-consumption.md) · [核心候选包消费规范](openspec/specs/core-package-consumption/spec.md)

R3 首包和第二包均已归档。首包记录固定模板原版 Web.Host 的包图及六个维护包缺口。第二包用 `10.5.1-r3.1` 在 macOS ARM64 的独立 `net9.0` 宿主验证 SignalR 通知和 Log4Net 日志。框架 `dev` 已交付同树实现，主仓 gitlink 记录相应提交。[原版 Web.Host 基线](docs/maintenance/r3-web-host-baseline.md) · [第二包验收](docs/maintenance/r3-signalr-log4net-candidates.md) · [集成候选包消费规范](openspec/specs/web-host-integration-package-consumption/spec.md) · [第二包归档](openspec/changes/archive/2026-11-25-add-r3-signalr-log4net-candidates/)

Module Zero 的三个候选包 `10.5.1-r3.3` 已通过 macOS ARM64 上的独立 `net9.0` 实包验收，覆盖 SQLite 角色提交和双向租户隔离。框架 `dev` 已交付通过验收的源码树，主仓 gitlink 固定对应提交，OpenSpec 已同步并归档。[Module Zero 候选验收](docs/maintenance/r3-module-zero-candidates.md) · [稳定消费规范](openspec/specs/module-zero-package-consumption/spec.md)

R3.4 AutoMapper 的引擎、Collection 和 ABP 适配器候选已通过本机独立 `net9.0` 实包验收，覆盖单一引擎加载、已有用户更新、按键集合和 SQLite 投影。三个子仓的源码均已交付，主仓固定相应 gitlink，OpenSpec 已同步并归档。固定模板 Web.Host 的六个缺口均已取得独立候选。[AutoMapper 本机验收](docs/maintenance/r3-automapper-downstream.md#消费验收记录) · [Git 交付](docs/maintenance/r3-automapper-downstream.md#git-交付) · [稳定消费规范](openspec/specs/automapper-package-consumption/spec.md)

R3 原版模板的 SQL Server 恢复、Angular 租户登录和授权查询已通过两轮本机验收，OpenSpec 已同步并归档。[运行对照与恢复点](docs/maintenance/r3-template-runtime-baseline.md#交接数据恢复点) · [稳定规范](openspec/specs/template-runtime-baseline/spec.md)

R3 固定模板 `net9.0` 同目标换包已验收并归档。13 个冻结维护包在 macOS ARM64、.NET 9.0.10、SQL Server 和原版 Angular production 客户端组合下复现租户登录与授权查询。候选库新增一条成功登录记录，独立对照库计数未变。[验收与复跑](docs/maintenance/r3-template-net9-packages.md) · [稳定规范](openspec/specs/template-maintenance-package-consumption/spec.md) · [归档](openspec/changes/archive/2026-11-25-validate-r3-net9-template-package-migration/)

R3 固定维护版模板的 .NET 10 / EF Core 10 升级已通过本机实测，OpenSpec 已同步并归档。在同一候选库完成两代迁移、租户登录与权限查询，两库成功登录计数从 `1/1` 经 `2/1` 到 `3/1`。升级前后备份均已恢复至独立新库。[正式运行与恢复点](docs/maintenance/r3-template-net10-upgrade.md#2026-11-25-正式运行验收) · [稳定规范](openspec/specs/template-runtime-upgrade/spec.md) · [归档](openspec/changes/archive/2026-11-25-validate-r3-net10-template-runtime-upgrade/)

R3 固定原版模板已在升级前后两个 SQL Server 恢复点通过本机回退实测，OpenSpec 已同步并归档。原版 Migrator 保留 30 条迁移与已核对的表结构，原版 Host 完成 Angular 租户登录和授权查询。直接在升级后状态切回应用会保留 .NET 10 成功登录行。恢复到升级前状态会舍弃该写入。[回退步骤与正式证据](docs/maintenance/r3-original-template-rollback.md#正式运行结果) · [稳定规范](openspec/specs/template-application-rollback/spec.md) · [归档](openspec/changes/archive/2026-11-26-validate-r3-original-template-rollback/)

在主仓根目录运行 `python3 eng/verify.py --profile r0` 可复验固定 R0 源码。统一复验已完成本地与 GitHub Actions 的配对验收并归档。[复验手册](docs/maintenance/baseline-evidence/README.md#统一入口) · [配对验收记录](docs/maintenance/baseline-evidence/README.md#统一入口验收记录) · [统一复验归档](openspec/changes/archive/2026-11-24-unify-r0-baseline-verification/)

参与维护时先阅读[项目协作约定](AGENTS.md)。
