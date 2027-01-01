# du.aspnetboilerplate 文档

本项目面向经典 ASP.NET Boilerplate 的独立维护与发行。克隆和初始化子模块见[项目首页](../README.md)，参与维护见[项目协作约定](../AGENTS.md)。

## 按任务查阅

| 任务 | 入口 |
| --- | --- |
| 准备正式 NuGet 新批 | [先查适用范围和实际限制](maintenance/nuget-batch-policy.md#先判断本批能否使用) · [实包换版及接续记录](../openspec/changes/archive/2027-01-01-extend-main-package-release/tasks.md) · [正式验收清单](maintenance/nuget-batch-policy.md#下一次真实发行验收清单) |
| 复核批量发行检查 | [检查时点、离线对照与回退](maintenance/batch-release-checks.md) · [归档任务](../openspec/changes/archive/2026-12-31-simplify-batch-release-checks/tasks.md) |
| 安装生产默认版 `v10.6.0` | [固定模板新装](maintenance/106-stable-guide.md#固定模板新装) · [精确清单、安装、两路升级回退、Release Notes 与收尾检查](maintenance/106-stable-guide.md) · [正式发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0) |
| 核对 10.6 余件 | [普通范围与隔离复验](maintenance/106-batch-publishing.md) · [当前进度和修订分支](maintenance/106-next-release-preparation.md) · [第 9 件独立例外与后件续接](maintenance/106-component-acceptance.md#原批限定续接) · [凭据证据与准入](maintenance/release-credential-evidence.md) |
| 核对 10.6 普通组件原流程 | [逐件询问](maintenance/106-release-approvals.md) · [第 9–12 件验收](maintenance/106-component-acceptance.md) · [续验与报告](maintenance/106-item-verification.md) |
| 复核原主符隔离演练 | [离线操作与停写](maintenance/dual-release-paths.md) · [日常进度](maintenance/release-daily.md) · [旧账与恢复](maintenance/release-recovery.md) · [普通主符对隔离验收](maintenance/release-daily.md#普通日志补丁的一对隔离验收) |
| 核对独立修订与新批边界 | [第 13 位修订主包实测](maintenance/106-open-telemetry-revision-batch.md) · [第 14 位独立符号提案](../openspec/changes/archive/2027-01-01-prepare-106-independent-symbol-release/proposal.md) · [新批有界续验隔离结果](../openspec/changes/archive/2026-12-31-bound-release-verification/tasks.md) |
| 单人核对发行准备与换版影响 | [本机只读预演与源码证据](maintenance/release-plan.md) · [审阅 Mit14 发行账本](maintenance/release-ledger.md) |
| 核对 10.6 当前可用范围和开发任务 | [逐件公开结果与待核范围](maintenance/106-standard-batch-plan.md) · [实物、验签与消费复跑](maintenance/106-release-readiness.md) · [只读核验归档](../openspec/changes/archive/2026-12-26-verify-106-release-readiness/tasks.md) |
| 规划 10.6 下一步 | [日常发行、恢复与逐件准备](maintenance/106-next-release-preparation.md) · [SignalR 验收](maintenance/106-release-readiness.md#signalr-单库验收) · [逐件关联](maintenance/106-stable-publishing.md#按原序号逐件关联) |
| 提交前验证 10.6 源码 | [本机维护构建、ARM64 复跑与覆盖范围](maintenance/local-106-validation.md) |
| 核对 10.6 稳定候选 | [制备与独立冻结签前输入](maintenance/prepare-106-stable-packages.md) · [说明定稿与新批演练](maintenance/106-final-materials.md) · [原批与冻结后新批的隔离签名及实包消费](maintenance/106-signed-consumption.md) |
| 演练 10.6 稳定候选发行步骤 | [原批逐件演练](maintenance/106-stable-rehearsal.md) · [独立的仅登录检查](maintenance/106-stable-login.md) · [定稿批托管发行准备](maintenance/106-stable-publishing.md) |
| 查证 10.6 已有尝试、既存件或修订件 | [正式单件规则](maintenance/106-stable-publishing.md) · [OpenTelemetry 修订批](maintenance/106-open-telemetry-revision-batch.md) · [历史符号异常登记](maintenance/historical-symbol-anomalies-20261224.md) |
| 复跑 Angular 21 和 22 适配器隔离验证 | [固定来源实测与锁摘要](maintenance/npm-13.1.0.md#六组独立消费) · [冻结与核验归档](maintenance/npm-candidate.md) · [全名和别名六组消费](maintenance/npm-consumer.md) |
| 安装经典 Angular 适配器 | [公开安装与回退](maintenance/npm-consumer.md#从-npmjs-安装) · [13.1.0 首发回执和公开锁](maintenance/npm-13.1.0.md#首发回执) · [身份、兼容矩阵和归档交接](maintenance/npm-package-release.md) · [首发提案归档](../openspec/changes/archive/2026-12-17-establish-independent-npm-release/proposal.md) · [发行规范](../openspec/specs/npm-package-release/spec.md) · [任务](../openspec/changes/archive/2026-12-17-establish-independent-npm-release/tasks.md) |
| 准备适配器后续版本 | [启用状态](maintenance/npm-package-release.md#后续版本的受控流程) · [批次复核](maintenance/npm-automation.md) · [自动化规范](../openspec/specs/npm-publishing-automation/spec.md) · [基础归档](../openspec/changes/archive/2026-12-17-automate-npm-package-publishing/proposal.md) · [验证规范](../openspec/specs/npm-publishing-verification/spec.md) · [验证工具交付](../openspec/changes/archive/2026-12-23-improve-npm-publishing-verification/evidence.md#分仓交付) · [真实发行验收](../openspec/changes/validate-trusted-npm-release/proposal.md) · [原任务和场景对照](maintenance/npm-automation.md#自动化变更对照) · [组件操作手册](../abp-ng2-module/PUBLISH.MD) |
| 核对 10.6 仓储、独立映射和 Web Resources | [源码组合、验证结果与复跑](maintenance/dapper-web-resources.md) |
| 为集成测试选择经典 HangFire 和 TestBase | [单包与组合验证](maintenance/unified-framework-source.md#经典-hangfire-与-testbase-的独立候选) · [制备与独立消费](../aspnetboilerplate/nupkg/README.test-support.md) |
| 核对 10.6 新线的源码归属、映射与包消费进度 | [现状、交接条件与验证顺序](maintenance/unified-framework-source.md) |
| 复核 .NET 10 NuGet 服务补丁 | [本轮范围与决策](maintenance/du-abp-maintenance-plan.md#本轮-nuget-服务补丁) · [本地结果与未验项](validation/dotnet10-nuget-servicing.md) |
| 在私有开发仓检出 Zero 模板、运行真实后端或选装 Utilities | [工作区与复跑指南](maintenance/zero-workspace.md) · [主源映射与验收记录](../openspec/changes/archive/2026-12-12-integrate-private-zero-workspace/receipt.md) |
| 复核模板的隔离试用与下一预发布验收方向 | [4.2 验收决定](../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定) · [应用验收回执](../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md) · [私有 AbpZeroTemplate 与 10.6](maintenance/zero-framework-10.6-trial.md) |
| 用 Aspire 启动私有 Zero 后端并在 Rider 调试 | [开发入口](maintenance/zero-workspace.md#aspire-开发) · [验收与回退](../openspec/changes/archive/2026-12-12-add-zero-aspire-development/receipt.md) |
| 从 Zero 请求查日志、追踪和指标，核对候选与回退 | [框架可观测性指南](maintenance/framework-observability.md) |
| 复核旧 AbpCore 分仓、Zero 模板与 Utilities 的历史制包安排 | [历史组件归属与依赖方向](maintenance/abpcore-zero-nuget-plan.md) · [模板、仓储与包消费复验](maintenance/abpcore-zero-nuget-run.md) · [OpenSpec](../openspec/changes/archive/2026-12-12-split-abpcore-and-package-zero/proposal.md) |
| 选择 10.5.x 或 10.6，确认旧宿主迁移和回切路径 | [R5 运行时支持政策](maintenance/r5-runtime-support-policy.md) · [下版维护手册](maintenance/106-stable-guide.md#下版维护手册) |
| 在 .NET 10 隔离试用 `10.6.0-preview.2` | [安装与回退](maintenance/mit14-preview-release.md#安装与回退) · [版本和精确依赖](../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/inventory.md) · [公开验收](../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公开验收) · [GitHub 预发布](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.2) |
| 复核上一预览 `10.6.0-preview.1` 的安装、回切与交付证据 | [候选复算](maintenance/r5-runtime-support-policy.md#复核本地候选) · [本地冻结](../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md) · [NuGet 与 GitHub 预发布回执](maintenance/framework-10.6-preview-release.md) · [公开安装与核验](maintenance/framework-10.6-preview-public.md) · [实施提案](../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/proposal.md) · [归档任务](../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md) |
| 核实历史 .NET 10 单目标批次的源码交付和包冻结 | [批量验收](maintenance/du-abp-maintenance-plan.md#下一主版本的批量派发) · [冻结清单](../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/manifest.json) · [归档修复与跨仓接入](../openspec/changes/archive/2026-12-11-deliver-next-major-core-source/receipt.md) · [符号、源码取件与实包复验](../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md) |
| 修复预发布消费依赖、核对运行时并重新冻结 | [四入口审计](maintenance/next-major-preview-inventory.md#相关依赖审计) · [八项修订任务](../openspec/changes/archive/2026-12-11-remediate-next-major-preview-dependencies/tasks.md) |
| 核对历史预发布 `11.0.0-preview.1` 的撤回结果 | [撤回记录](maintenance/framework-preview-withdrawal.md) · [历史发行回执](maintenance/next-major-preview-release.md) · [校验附件](maintenance/next-major-preview-public-checks.json) |
| 复核历史 .NET 10 单目标候选包、消费和回切 | [本地候选回执](../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md) · [Samples 升级与回切](maintenance/next-major-samples.md) · [最小后端](../validation/minimal-backend/README.md#下一主版本候选) · [已完成的九项验收](../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/tasks.md) · [签后基线与引用图](../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/inventory.md) · [单目标提案](../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/proposal.md) · [现有工具如何复用](../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/design.md#既有入口如何接续) |
| 用 `v10.5.4` 公开包将固定模板切到 `net10.0`，完成新库安装或存量升级 | [旧版安装与回退](maintenance/r5-public-install.md#webhook-出站保护安装) · [已验收的固定指南](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [签后包与符号校验](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-webhook-public-evidence/README.md) |
| 回顾 R0–R5，判断哪些结论可用于实际部署 | [阶段回顾与四条实现路径](maintenance/r0-r5-retrospective-2026-12-07.md) · [问题优先级与验收条件](maintenance/r0-r5-review-findings-2026-12-07.md) |
| 用自己的 Web.Host 或 Migrator 预检公开维护包和发布 DLL | [还原图预检](maintenance/r5-site-runtime-migration.md#预检一个入口的还原图) · [发布目录与留存清单核对](maintenance/r5-site-runtime-migration.md#预检同一入口的发布资产) |
| 在构建机回收前移交预检材料，供接手方断网复核 | [构建侧采集与交接](maintenance/r5-site-runtime-migration.md#构建侧采集与交接) · [单入口留存复核](maintenance/r5-site-runtime-migration.md#接收侧留存复核) · [两代 Web.Host 和 Migrator 四入口复核](maintenance/r5-site-runtime-migration.md#两代四入口接收复核) |
| 按 .NET 10 入口复跑数据库与认证，或离线核对两代封存结果 | [单入口命令与数据库准备](../eng/r5-samples-runtime/README.md#按受影响入口复跑) · [逐入口回执](../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md) · [稳定规范](../openspec/specs/maintenance-release-review/spec.md#requirement-samples-的数据库驱动与认证包差异可按实际入口和业务结果复核) |
| 安排下一轮 R5 工作，查人工窗口的维护决定和各来源接续点 | [下一轮 R5 工作计划](maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划) · [12 月 7 日人工窗口及逐来源接续](maintenance/r5-manual-window-2026-12-07.md#来源与接续) |
| 查阅 12 月 7 日人工窗口的独立复核与取件方式 | [已验离线复算和保管材料](maintenance/r5-manual-window-2026-12-07.md#独立复核与交接) · [普通克隆原件复核](maintenance/r5-window-source-replay.md) |
| 查阅 R5 工具交付和此前的维护决定 | [12 月 7 日阶段交付与维护复审](maintenance/r5-maintenance-review-2026-12-07.md) · [12 月 6 日十入口补丁决定](maintenance/r5-public-patch-review.md#2026-12-06-独立引擎发行后首轮决定) |
| 核对 Samples 的 .NET 9 到 .NET 10 R5 同库接续，或准备其他采用方复验 | [现场证据与支持范围](maintenance/r5-site-runtime-migration.md) · [普通克隆复跑](maintenance/r5-site-runtime-replay.md) · [下一轮维护计划](maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划) |
| 离线比较两轮 NuGet 公告，或复算完整快照在消费图中的命中 | [快照比较命令](maintenance/r5-nuget-snapshot-diff.md) · [消费图复算命令](maintenance/r5-nuget-consumer-graph-review.md#运行命令) · [离线材料与十入口结果](maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) · [消费图任务归档](../openspec/changes/archive/2026-12-07-match-r5-nuget-advisories-to-consumer-graphs/tasks.md) |
| 复跑两版 R5 适配器公开包的参考机严格消费 | [Linux 分版回执与复跑](maintenance/r5-adapter-linux-reference.md) · [Windows 分版回执与复跑](maintenance/r5-adapter-windows-reference.md) · [采用方现场验收](maintenance/r5-adapter-strict-restore.md) |
| 复核适配器四个目标入口的离线回执及同提交验收 | [本地命令与四入口结果](maintenance/r5-adapter-target-replay.md#复跑命令与本地结果) · [远端克隆与同提交 CI 验收](maintenance/r5-adapter-target-replay-delivery.md) |
| 查看 AutoMapper #4604 候选验收、下游验签及发行选择 | [候选与回退验收](maintenance/r5-mapper-4604-patch-plan.md) · [发行范围评估](maintenance/r5-mapper-4604-release-scope.md) |
| 查看独立引擎 `14.0.2` 的安装、回退和公开验收 | [发行说明](maintenance/r5-mapper-4604-release-notes.md) · [校验附件](maintenance/r5-mapper-4604-release-checksums.json) · [公开 Release 回执](maintenance/r5-mapper-4604-public-handoff.md#公开-release-回执) · [冻结实物与离线复验](maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) |
| 查看 `Du.AutoMapper 14.0.2` 协调提交的 CI 和 R0 复跑结果 | [协调提交 CI 与复跑证据](maintenance/r0-coordinator-ci-2026-12-05.md) · [两仓交付与公开发行的顺序](maintenance/r5-mapper-4604-public-handoff.md#两仓交付与公开发行的顺序) |
| 安装 R5 映射补丁，在新 SQL Server 测试库运行 `net10.0` 模板 | [R5 新库安装指南](maintenance/r5-public-install.md) · [发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.2) · [校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json) |
| 安装 R5 应用视图保护单包，在新 SQL Server 测试库运行 `net10.0` 模板 | [新库安装指南](maintenance/r5-public-install.md#应用视图保护单包安装) · [发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) · [校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) |
| 核验 Webhook 稳定候选、安装升级、恢复演练或交接待发包 | [R5 Webhook 10.5.4 本地待发指南](maintenance/r5-webhook-stable-handoff.md) |
| 查阅 Webhook `v10.5.4` 发行、受保护回退和订阅验收 | [公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [发行及隔离运行实测](maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收) · [订阅运行验收](maintenance/r5-public-install.md#订阅运行验收) · [发行归档](../openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md) |
| 复验已交付的两个 Webhook `10.5.4` 维护样例 | [Samples 交付与复跑](validation/samples.md#r5-webhook-1054-样例采用) · [样例归档](../openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md) |
| 将 SimpleTaskSystem 原版任务迁到公开 R5，从升级前备份恢复 | [交付与验收](validation/samples.md#simpletasksystem-r5-公开包采用) · [初次采用的固定复跑步骤](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/README.md#r5-公开包入口) |
| 复跑 SimpleTaskSystem 恢复证据离线 CI 和创建后中断接续 | [四个工作包的结果](maintenance/du-abp-maintenance-plan.md#simpletasksystem-恢复证据离线-ci-与创建后中断接续) · [离线 CI 与 SQL 实测](validation/samples.md#恢复证据离线-ci-与创建后中断接续) |
| 在普通克隆复跑当前六项双库与审计检查 | [总命令、分项命令与回执](validation/r5-db-offline.md) · [交付与验收](maintenance/du-abp-maintenance-plan.md#四份文档交付与普通克隆六项复跑) · [总命令漏跑与重复替代复现](validation/r5-local-offline-suite/dispatch-coverage-review.md) · [调度修复验收](validation/r5-db-offline.md#调度修复的同提交回执) |
| 复跑创建后中断的 21 份原件与六项离线 CI | [复跑命令、反例及托管回执](validation/samples.md#第三批创建后中断原件的离线验收) · [B、C 验收结果](maintenance/du-abp-maintenance-plan.md#simpletasksystem-第三批恢复原件与托管验收) |
| 核对第三批恢复汇总与重放结果 | [`56ff102` 公开回执旧行为](validation/simpletasksystem-create-handoff-ci/offline-report-review.md) · [`491871b` 字段核对与托管验收](validation/samples.md#创建后中断公开回执的完整比对) · [`828c08e` 两份汇总的数值精度复现](validation/simpletasksystem-create-handoff-ci/number-precision-review.md) · [精度修复与验收](maintenance/du-abp-maintenance-plan.md#第三批恢复汇总的数值精度修复) |
| 核对两份恢复汇总的六个等值正例 | [`a72dfd0` 隔离复核与冻结输出](validation/simpletasksystem-create-handoff-ci/equivalent-number-coverage.md) · [第六项 CI 验收](maintenance/du-abp-maintenance-plan.md#第六项-ci-的六个等值数值正例) |
| 复跑 SimpleTaskSystem 公开指南并核对本轮 R5 维护审查 | [已交付修订指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口) · [独立复跑实测](validation/samples.md#simpletasksystem-公开指南独立复跑) · [逐入口维护审查](maintenance/r5-public-patch-review.md#2026-12-03-simpletasksystem-消费与维护复核) · [OpenSpec 归档任务](../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/tasks.md) |
| 复跑 SimpleTaskSystem 双入口冷还原和 Release 构建 | [本地命令与首次托管回执](validation/samples.md#simpletasksystem-r5-双入口构建) · [A、B、C 交付记录](maintenance/du-abp-maintenance-plan.md#simpletasksystem-双入口构建与文档交付) · [OpenSpec 归档任务](../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-manual-build-ci/tasks.md) |
| 复跑 SimpleTaskSystem 双入口构建的离线失败回归 | [复跑命令与交付回执](validation/samples.md#双入口构建失败的离线回归) · [本批维护记录](maintenance/du-abp-maintenance-plan.md#双入口离线回归与维护审查安排) · [OpenSpec 归档任务](../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-offline-build-failure-regression/tasks.md) |
| 复核 `Du.Abp.AspNetCore 10.5.2` 的冻结原件和带宿主保护的两条历史回退 | [正式候选消费验收](maintenance/r5-app-view-protection.md#正式候选的本地消费验收) · [离线核验与现场重跑](maintenance/r5-app-view-protection.md#正式候选的验收机回执) |
| 复核 R5 应用视图保护的历史预发行候选与源码交付 | [源码交付与 CI](maintenance/r5-app-view-protection.md#源码交付与-ci) · [历史候选原件与复跑](maintenance/r5-app-view-protection.md#验收机原件与复跑) |
| 安装 R4 稳定维护包，在新 SQL Server 测试库运行 `net10.0` 模板 | [发行说明与包链接](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.1) · [已实跑安装指南](maintenance/r4-public-install.md) · [公开包与符号校验清单](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.1/R4-PACKAGE-CHECKSUMS.json) |
| 查看各阶段目标与发行条件 | [维护型 fork 路线](maintenance/fork-roadmap.md) |
| 用公开 R4 与 R5 对照已有用户更新、按键集合与 SQLite 投影 | [逐项实测和公开复跑](maintenance/r5-public-mapping-behavior.md) · [对照计划](maintenance/r5-public-mapping-consumer-plan.md) |
| 对照两代公开包的固定模板用户角色更新提交 | [实测结果与复跑](maintenance/r5-template-user-role-update.md) · [验收计划](maintenance/r5-template-user-role-update-plan.md) · [OpenSpec 归档任务](../openspec/changes/archive/2026-11-27-validate-r5-template-user-role-update/tasks.md) |
| 对照两代公开包的固定 Angular 用户角色编辑 | [实测结果与复跑](maintenance/r5-angular-user-role-edit.md) · [验收计划](maintenance/r5-angular-user-role-edit-plan.md) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-两代公开包可通过固定-angular-模板对照用户角色编辑) · [OpenSpec 归档任务](../openspec/changes/archive/2026-11-27-validate-r5-angular-user-role-edit/tasks.md) |
| 从公开模板重建验收用冻结 Angular 前端 | [准备与离线核验](maintenance/r5-public-angular-rebuild.md#准备和离线核验) · [实测结果](maintenance/r5-public-angular-rebuild.md#实测结果) · [字体诊断实测](maintenance/r5-public-angular-rebuild.md#字体诊断修正实测) · [固定基线](maintenance/r5-public-angular-rebuild-plan.md) · [字体诊断修正计划](maintenance/r5-angular-font-diagnostics-plan.md) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-公开消费者可独立准备冻结-angular-前端) · [OpenSpec 归档任务](../openspec/changes/archive/2026-11-27-prepare-r5-public-angular-rebuild/tasks.md) |
| 复跑 Angular 19 适配器源码制包与固定模板编译消费 | [实测结果](maintenance/r5-angular19-adapter-package-plan.md#实测结果) · [复跑](maintenance/r5-angular19-adapter-package-plan.md#从普通克隆复跑) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可验收源码制成的适配器包) · [OpenSpec 归档](../openspec/changes/archive/2026-11-28-validate-r5-angular19-adapter-package/tasks.md) |
| 复跑 Angular 19 适配器与 Web Resources 双候选冻结消费 | [实测结果与复跑](maintenance/r5-angular19-package-pair.md) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可同时验收两份本地-npm-候选) · [归档任务](../openspec/changes/archive/2026-11-28-validate-r5-angular19-package-pair/tasks.md) |
| 用 Angular 19 双包候选和全公开前端对照匿名首次启动 | [实测与复跑](maintenance/r5-angular19-anonymous-bootstrap.md) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名首次启动) · [归档任务](../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-bootstrap/tasks.md) |
| 从公开 R5 Host 重新生成 Angular 服务代理并验证 Users | [PROXY-01 实测与复跑](maintenance/r5-angular19-service-proxies.md) · [OpenSpec 归档任务](../openspec/changes/archive/2026-11-29-validate-r5-angular19-regenerated-service-proxies/tasks.md) |
| 对照全公开和本地双包前端的用户创建、取消及确认删除 | [UI-01 实测与复跑](maintenance/r5-angular19-user-dialog-lifecycle.md) |
| 对照重名后的表单恢复及普通 JSON 与 Blob 错误传播 | [ERROR-01 实测与复跑](maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-重名后的表单恢复) |
| 复跑免费模板的应用创建及错误后页脚恢复组件测试 | [Karma 实测与复跑](maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-组件回归) · [OpenSpec 任务](../openspec/changes/archive/2026-11-29-restore-r5-angular19-template-karma-regression/tasks.md) |
| 核对免费模板公开锁的 Karma CI 与改名重试 | [同一 PR 与 master 实测](maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-ci-和改名重试) · [OpenSpec 任务](../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/tasks.md) |
| 验证编辑用户重名后保留表单和角色，在原弹窗更新同一账号 | [组件、现场与复跑](maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后的页面恢复) · [OpenSpec 任务](../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-error-recovery/tasks.md) |
| 验证编辑用户重名后直接取消并从原邮箱筛选重开 | [组件、现场与复跑](maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后取消并重开) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-编辑用户重名失败后可取消修改并重开原账号) · [归档任务](../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-cancel-after-error/tasks.md) |
| 复跑 Angular 19 登录页面的实时通知与自动重连 | [现场与复跑](maintenance/r5-angular19-realtime-reconnect.md#现场结果) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-公开依赖模板能在实时连接恢复后继续接收租户用户通知) · [归档任务](../openspec/changes/archive/2026-11-30-validate-r5-angular19-realtime-reconnect/tasks.md) |
| 核对 Angular 19 正常请求认证头与登录后的真实 Users 筛选 | [AUTH-01 实测与复跑](maintenance/r5-angular19-request-authorization.md) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-消费者可核对正常请求的认证头来源) · [归档任务](../openspec/changes/archive/2026-11-30-validate-r5-angular19-request-authorization/tasks.md) |
| 复跑 Angular 19 固定组合的匿名宿主语言往返 | [LANG-01 实测与复跑](maintenance/r5-angular19-anonymous-bootstrap.md#lang-01-匿名宿主语言切换) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名宿主语言切换) · [归档任务](../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-language-switch/tasks.md) |
| 核对 R5 发行验收、交付和缓存处置 | [公开发行验收记录](maintenance/r5-public-release.md) · [收尾交付](maintenance/fork-roadmap.md#2026-11-27-公开发行收尾) · [52 项缓存处置](maintenance/fork-roadmap.md#本轮缓存处置) |
| 查阅 R4 首发证据与决定制备 R5 映射补丁的依据 | [R4 归档后复核](maintenance/r4-release-candidate.md#首发归档后复核) · [R5 首轮维护审查](maintenance/r5-first-maintenance-review.md#本轮决定) |
| 核对 `v10.5.2` 维护决定、四入口包图及公告续查 | [本轮决定](maintenance/r5-public-patch-review.md#本轮维护决定) · [四入口依赖清单](maintenance/r5-public-patch-dependencies.tsv) · [后续检查点](maintenance/r5-public-patch-review.md#下轮检查点与验证边界) |
| 用公开包独立演练 R4 → R5 → R4 同库回退 | [消费者指南](maintenance/r5-consumer-package-rollback.md) · [API 独立验收](maintenance/r5-automapper-template.md#独立消费者验收) · [历史 Angular 实测](maintenance/r5-automapper-template.md#公开-r4r5-同库回退实测) · [备份恢复与写入边界](maintenance/r5-r4-net10-migration.md#创建恢复点并用目标版回读) |
| 准备存量 R4 应用迁往 `net10.0`，接续上游与公告审查 | [存量迁移指引](maintenance/r5-r4-net10-migration.md) · [增量审查与续查水位](maintenance/r5-runtime-migration-review.md) · [迁移与审查归档](../openspec/changes/archive/2026-11-26-review-r5-runtime-migration-readiness/) · [R4 公开包同库实测](maintenance/r4-release-candidate.md#公开源模板消费) |
| 复验 R5 集合补丁、冻结三包及独立消费者 | [固定模板安装、迁移与同库回退](maintenance/r5-automapper-template.md) · [引擎实包验收与复跑](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/engine-package-validation.md) · [共享集合计划对照](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/shared-collection-plan-observation.md) · [三包冻结与消费](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/three-package-validation.md) · [补丁提案](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/proposal.md) · [候选设计](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/design.md) · [归档任务清单](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/tasks.md) |
| 用 `python3 eng/verify.py --profile r0` 复验 R0 的还原、Release 构建、公共 API 与回归 | [统一复验入口](maintenance/baseline-evidence/README.md#统一入口) · [本地与 GitHub Actions 配对验收](maintenance/baseline-evidence/README.md#统一入口验收记录) |
| 核对 EF Core 查询过滤补丁的提交、兼容行为与回归结果 | [R1 首项补丁验收记录](maintenance/r1-efcore-query-filter.md) |
| 核对 R1 运行时迁移的 Git 交付、.NET 9 源码兼容和 Windows 验收 | [R1 运行时迁移验收](maintenance/r1-dotnet10-runtime-migration.md) |
| 复验首批五个核心候选包的实际还原、程序集加载和 SQLite HTTP 请求 | [R2 候选包消费验收](maintenance/r2-core-package-consumption.md) |
| 复跑原版 Web.Host 的还原与 Release 构建，核对迁移前的包图和候选缺口 | [R3 Web.Host 基线](maintenance/r3-web-host-baseline.md) · [首次通过清单](maintenance/r3-web-host-baseline.json) |
| 复跑原版模板的 SQL Server 种子、Angular 租户登录、用户搜索和备份恢复 | [R3 原版模板运行对照](maintenance/r3-template-runtime-baseline.md) · [同目标换包恢复点](maintenance/r3-template-runtime-baseline.md#交接数据恢复点) |
| 复跑固定 net9.0 模板的维护包构建及 SQL Server、Angular 业务对照 | [R3 模板换包验收](maintenance/r3-template-net9-packages.md#正式运行结果) · [运行复验](maintenance/r3-template-net9-packages.md#运行复验) |
| 复跑固定维护版模板的 .NET 10 升级，核对同库迁移、Angular 业务和两个恢复点 | [升级构建与完整运行入口](maintenance/r3-template-net10-upgrade.md#完整运行复验) · [稳定规范](../openspec/specs/template-runtime-upgrade/spec.md) · [归档](../openspec/changes/archive/2026-11-25-validate-r3-net10-template-runtime-upgrade/) |
| 从升级前后两份介质复跑固定原版应用回退，核对查询和成功登录的实际目标库 | [复跑与正式结果](maintenance/r3-original-template-rollback.md) · [稳定规范](../openspec/specs/template-application-rollback/spec.md) · [归档](../openspec/changes/archive/2026-11-26-validate-r3-original-template-rollback/) |
| 生成或复验 SignalR 与 Log4Net 本地候选，核对独立宿主的通知和日志 | [R3 SignalR 与 Log4Net 候选验收](maintenance/r3-signalr-log4net-candidates.md) · [Git 交付](maintenance/r3-signalr-log4net-candidates.md#git-交付) |
| 生成或复验 Module Zero 本地候选，核对 SQLite 角色提交及双向租户隔离 | [R3 Module Zero 候选验收](maintenance/r3-module-zero-candidates.md) |
| 核对 R4 首发冻结归档、公开源模板与历史回退 | [R4 组合与复验](maintenance/r4-release-candidate.md) · [公开源模板消费](maintenance/r4-release-candidate.md#公开源模板消费) · [发布者交接](maintenance/r4-release-candidate.md#发布者交接) |
| 核对 GitHub Actions 向 NuGet 发布补丁的权限和实际运行 | [R5 受信任发布与续作记录](maintenance/r5-public-release.md#nuget-受信任发布) · [发行手册](maintenance/r5-automapper-template.md#执行待发交接手册) |
| 查阅 GitHub 上 JS/TS 项目的 npm 自动发布通用参考 | [GitHub 与 npm 自动发布指南](maintenance/github-npm-publishing-guide.md) |
| 比较第三方 fork 的迁移、补丁与独立发包实践 | [ASP.NET Boilerplate fork 调研](maintenance/fork-references.md) |
| 复验 R3 映射候选、Collection 依赖与模板业务投影 | [AutoMapper 兼容维护](compatibility/automapper.md) · [原版基线](maintenance/r3-automapper-baseline.md) · [引擎验收](maintenance/r3-automapper-engine.md) · [独立消费者验收与复跑](maintenance/r3-automapper-downstream.md#主仓实包消费与复验) · [Git 交付](maintenance/r3-automapper-downstream.md#git-交付) |
| 核对 Angular 适配器、Web Resources 与模板的版本组合 | [Angular 生态维护](compatibility/angular-ecosystem.md) · [Web Resources 实测与复跑](maintenance/r5-angular19-web-resources-plan.md#实测结果) · [稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可验收从经典框架-git-制成的资源包) · [归档任务](../openspec/changes/archive/2026-11-28-validate-r5-angular19-web-resources/tasks.md) |
| 启用和复验 SimpleTaskSystem 的 Identity 会话续期 | [双侧实测](validation/samples.md#simpletasksystem-identity-会话续期实测) · [样例配置](../aspnetboilerplate-samples/SimpleTaskSystem/README.md#登录与续期) · [归档任务](../openspec/changes/archive/2026-12-01-add-sample-identity-session-refresh/tasks.md) |
| 采集和离线复核 SimpleTaskSystem 的自然到期任务查询 | [两侧实测、采集与重放](validation/samples.md#simpletasksystem-自然到期证据采集与离线复核) · [归档任务](../openspec/changes/archive/2026-12-01-add-sample-auth-refresh-evidence/tasks.md) |
| 复验 R5 样例的双 DbContext 路由及迁移 | [双库实测与复跑](validation/samples.md#45-r5-公开包双库实测) · [稳定规范](../openspec/specs/core-package-consumption/spec.md#requirement-r5-多-dbcontext-样例使用可追溯的公开包) |
| 复验 Default 的 `nvarchar(1024)` 审计列如何保存 1024 与 1025 字符的序列化参数 | [SQL 复跑命令与边界结果](validation/samples.md#旧库审计参数实际落库) · [独立 SQL 读回与缺行反例](validation/audit-parameters/audit-parameters.json) |
| 复验共享 Default 库两位管理员的成功与回滚审计归属 | [四笔调用与 SQL](validation/samples.md#两租户的审计归属) · [包与实载程序集](validation/tenant-audit/packages.json) · [错归属诊断](validation/tenant-audit/receipts/tenant-audit-wrong-owner-check.log) |
| 复验 Default 单库回滚后的失败审计及两个样例的公开输入 | [提交、回滚与独立 SQL](validation/samples.md#回滚后的失败审计) · [公开签后材料](validation/samples.md#两个样例的公开签后材料) · [旧审计列四例离线回归](validation/samples.md#旧审计列核验器的四例离线回归) |
| 复验 DB-05 两库各自的提交与异常回滚 | [四个场景的 SQL 读数及复跑](validation/samples.md#db-05-单库事务实测) · [稳定规范](../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可逐库验证单个工作单元的提交与异常回滚) · [归档任务](../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-single-db-rollback/tasks.md) |
| 复跑 DB-05 核验器的四例离线回归 | [离线命令与结果](validation/samples.md#db-05-核验器离线回归) · [稳定规范](../openspec/specs/maintenance-baseline/spec.md#requirement-普通-samples-克隆可离线复验-db-05-的回执判定) · [归档任务](../openspec/changes/archive/2026-12-04-add-r5-db05-offline-verifier-regression/tasks.md#验收记录) |
| 复验 DB-07 共享 Default 库的角色租户隔离 | [实测结果与复跑](validation/samples.md#db-07-共享-default-库角色租户隔离实测) · [核验器离线复跑](validation/samples.md#db-07-核验器离线回归) · [稳定规范](../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可验证共享-default-库角色的租户隔离) · [归档任务](../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-tenant-roles/tasks.md#验收记录) |
| 复跑双库与审计四组十九例、核对固定版本与双租户原件 | [当前十九例命令](validation/samples.md#十九例离线回归与固定版本重放) · [中文参数 SQL 实测](validation/samples.md#中文审计参数落库与离线重放) · [历史十七例](validation/samples.md#审计事件顺序十七例与原件重放) |
| 复验 InterceptionDemo 默认计时拦截器的原版和公开 R5 行为 | [十七例复跑与手动作业](validation/samples.md#拦截器双版本手动-ci) · [工作单元](validation/samples.md#默认计时与工作单元生命周期) · [审计](validation/samples.md#int-07-审计与默认计时组合) · [取消](validation/samples.md#int-06-目标任务取消传播) · [并发](validation/samples.md#int-08-并发隔离) |
| 选择样例专项消费验收场景 | [Samples 取舍与兼容验收](validation/samples.md) |

## 权威来源

| 要核对的事实 | 查阅位置 |
| --- | --- |
| 子模块仓库地址和路径 | [`.gitmodules`](../.gitmodules) |
| 指定主仓提交固定的子模块版本 | 该提交树中的 gitlink，见下文命令 |
| 长期可验收的要求 | [维护基线规范](../openspec/specs/maintenance-baseline/spec.md) · [EF Core 查询过滤规范](../openspec/specs/efcore-query-filters/spec.md) · [运行时迁移规范](../openspec/specs/runtime-migration/spec.md) · [核心候选包消费规范](../openspec/specs/core-package-consumption/spec.md) · [模板 Web.Host 基线规范](../openspec/specs/template-host-baseline/spec.md) · [原版模板运行规范](../openspec/specs/template-runtime-baseline/spec.md) · [集成候选包消费规范](../openspec/specs/web-host-integration-package-consumption/spec.md) · [Module Zero 候选包消费规范](../openspec/specs/module-zero-package-consumption/spec.md) · [AutoMapper 候选包消费规范](../openspec/specs/automapper-package-consumption/spec.md) · [模板维护包消费规范](../openspec/specs/template-maintenance-package-consumption/spec.md) · [模板运行时升级规范](../openspec/specs/template-runtime-upgrade/spec.md) |
| 正在推进的提案、设计、任务与验收条件 | 主仓根目录执行 `openspec-cn list`，按列表查阅[变更目录](../openspec/changes/) |
| 已完成变更的历史方案及当时的验收范围 | [OpenSpec 归档](../openspec/changes/archive/) |
| R0 的固定来源、五包映射、依赖闭包、环境和实测结果 | [R0 维护基线](maintenance/release-baseline.json) |
| 某次验收实际执行的项目、环境和结果 | [R1 首项补丁验收记录](maintenance/r1-efcore-query-filter.md) · [R1 运行时迁移验收](maintenance/r1-dotnet10-runtime-migration.md) · [R2 候选包消费验收](maintenance/r2-core-package-consumption.md) · [R3 首包验收](maintenance/r3-web-host-baseline.md) · [R3 第二包验收](maintenance/r3-signalr-log4net-candidates.md) · [R3 Module Zero 验收](maintenance/r3-module-zero-candidates.md) · [R3 AutoMapper 验收](maintenance/r3-automapper-downstream.md#消费验收记录) · [R3 原版模板运行返修验收](maintenance/r3-template-runtime-baseline.md#2026-11-25-返修复验) · [R3 模板换包正式验收](maintenance/r3-template-net9-packages.md#正式运行结果) · [R3 模板升级正式验收](maintenance/r3-template-net10-upgrade.md#2026-11-25-正式运行验收) |
| 当时的组织和实施建议 | [文档组织与治理建议稿](maintenance/du-abp-documentation-governance.md) · [主仓改进建议与实施路线](maintenance/du-abp-maintenance-plan.md)，两稿均基于 R0 快照 `92a31c2` |
| 当前生产宿主下限、旧入口复验条件与包兼容承诺 | [R5 运行时支持政策](maintenance/r5-runtime-support-policy.md) |
| 某一版本实际交付的源码、包与支持范围 | 对应版本的发行清单和验收证据，由该次发行记录 |
| R4 首发与 R5 局部补丁的公开交付条件和复验范围 | [公开发行稳定规范](../openspec/specs/public-package-release/spec.md) · [R4 首发归档](../openspec/changes/archive/2026-11-26-publish-r4-first-public-release/) · [R4 发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.1) · [R5 发行归档](../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/) |
| 应用视图保护单包的公开实物、签后消费结果与历史冻结原件 | [公开发行验收](maintenance/r5-public-release.md#应用视图保护单包公开发行结果) · [单包冻结核验](maintenance/r5-public-release.md#应用视图保护单包的本地冻结核验) · [发行归档](../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md) |
| 发行后的维护审查规则、历史工作制品及本次处置 | [维护审查稳定规范](../openspec/specs/maintenance-release-review/spec.md) · [R5 首轮归档](../openspec/changes/archive/2026-11-26-review-r5-first-maintenance-cycle/) · [首轮审查记录](maintenance/r5-first-maintenance-review.md) · [增量审查记录](maintenance/r5-runtime-migration-review.md) |

## 子模块分工

| 子模块 | 用途 |
| --- | --- |
| `aspnetboilerplate` | 框架、Module Zero、AutoMapper 适配器和经典 Web Resources 源码 |
| `abp-ng2-module` | 经典 Angular 适配器源码、生产库、包契约、回归及独立消费示例。发行仓固定版本与[公开发行条件](maintenance/npm-package-release.md) |
| `abp-web-resources` | [浏览器资源分发](compatibility/angular-ecosystem.md#web-resources-分发维护登记)，分发元数据和许可由 `dusdong/bower-abp-resources` 提供 |
| `module-zero-core-template` | 免费启动模板与完整应用集成验收 |
| `aspnetboilerplate-samples` | 上游示例参考与精选消费者维护及专项验收，见 [Samples 维护范围](validation/samples.md#样例维护范围) |
| `AutoMapper` | 映射引擎兼容维护 |
| `AutoMapper.Collection` | 集合映射扩展及其依赖闭包 |

在主仓根目录执行以下命令。查阅历史版本时，把第一条中的 `HEAD` 换成指定的主仓提交。第二条读取主仓索引中的 gitlink，第三条显示本地子模块检出状态。

```sh
git ls-tree HEAD -- aspnetboilerplate abp-ng2-module abp-web-resources module-zero-core-template aspnetboilerplate-samples AutoMapper AutoMapper.Collection
git submodule status --cached
git submodule status
```

历史基线可为兼容研究选用另一参考提交。各专题页首注明当前使用的参考、源码核对与消费验收范围。

## OpenSpec

主仓使用 `openspec-cn` 的 `spec-driven` 工作流。项目约束见 [OpenSpec 配置](../openspec/config.yaml)。

2027-01-01，[10.6 正式发行收尾](../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md#2027-01-01-手册复验与归档)与[第三版实包换版及接续](../openspec/changes/archive/2027-01-01-extend-main-package-release/tasks.md)已依次同步规范并归档。后续按[下版维护手册](maintenance/106-stable-guide.md#下版维护手册)核实际需求，部署另决。

[第 9 件离线复核](../openspec/changes/archive/2026-12-28-gate-release-on-item-acceptance/tasks.md)保留原汇总缺证，仅按[限定历史例外](maintenance/106-component-acceptance.md#第-9-件独立历史例外)关闭，两次凭据的实际处置仍未知。第 10 件[恢复及关闭](maintenance/106-component-acceptance.md#原第十件恢复关闭)已核实。第 11、12 件均已关闭。[当前进度](maintenance/106-next-release-preparation.md)保留 53 个冻结位置，本次已验收 52 件。15–52 的[普通 19 对](maintenance/106-batch-publishing.md#正式恢复与公开验收)均已验，禁止重发。原 13、14 禁发，修订符号 14 已获本次豁免，未计为通过。见[公开组合实测](maintenance/106-stable-guide.md#公开固定模板实测)和[生产默认组合](maintenance/106-stable-guide.md#生产默认组合)。

[独立符号专项](../openspec/changes/archive/2027-01-01-prepare-106-independent-symbol-release/proposal.md)已按本次豁免归档，未执行补传。

**第三版单主包。** 尚未冻结且明确采用第三版的正式 NuGet 新批按[发行规则](maintenance/nuget-batch-policy.md)操作。稳定规范覆盖[主包候选](../openspec/specs/release-candidate-verification/spec.md#requirement-新批主包必须独立提供可验证的调试资产)、[选件与恢复](../openspec/specs/dual-release-paths/spec.md#requirement-新批发行方案按具体收益取舍复杂度)和[正式推送与公开验收](../openspec/specs/public-package-release/spec.md#requirement-新契约按核准范围推送正式主包)。[候选开发](../openspec/changes/archive/2026-12-31-compare-portable-pdb-delivery/tasks.md)与[批量隔离验收](../openspec/changes/archive/2026-12-31-define-dual-release-paths/tasks.md#p7-新契约实施与验收)已归档。[三组独立换版](maintenance/release-symbols.md#三组独立换版)已核实包和调试，源码续验与[托管查证](maintenance/release-contract.md#第三版外部检查接口)仅验隔离传输。实际换版、依赖变化及正式公开消费按[当批清单](maintenance/nuget-batch-policy.md#下一次真实发行验收清单)另验。

旧归档引用原活动目录时，主符试验见[候选任务](../openspec/changes/archive/2026-12-31-compare-portable-pdb-delivery/tasks.md)，双路径见[提案](../openspec/changes/archive/2026-12-31-define-dual-release-paths/proposal.md)、[增量](../openspec/changes/archive/2026-12-31-define-dual-release-paths/specs/dual-release-paths/spec.md)、[P4 设计](../openspec/changes/archive/2026-12-31-define-dual-release-paths/design.md#p4-新批正式接入准备)和[任务记录](../openspec/changes/archive/2026-12-31-define-dual-release-paths/tasks.md#p4-新批正式接入准备)。

**2026-12-31 发行变更归档。** 原第 9–12 件单件规则不适用于 15–52。后者仍按[普通范围](../openspec/changes/archive/2027-01-01-plan-106-successor-acceptance/tasks.md)另行核准。查阅 [12 月 28 日准入提案](../openspec/changes/archive/2026-12-28-gate-release-on-item-acceptance/proposal.md)时，原“现行回放”和“单件验收”两处引用请用下表同名链接。

| 适用范围 | 归档记录 |
| --- | --- |
| [公开发行规范](../openspec/specs/public-package-release/spec.md)中的第 9–12 件 | [单件验收](../openspec/changes/archive/2026-12-31-verify-106-component-consumption/proposal.md) · [现行回放](../openspec/changes/archive/2026-12-31-streamline-106-release-approvals/evidence.md#13-怎样续验) · [原窗口接续与关闭](../openspec/changes/archive/2026-12-31-continue-106-approved-items/tasks.md) |
| 第 10 件恢复 | [撤回专用只读工作流](../openspec/changes/archive/2026-12-31-verify-106-hosted-readonly/proposal.md) · [撤回专用登记与阶段许可](../openspec/changes/archive/2026-12-31-bind-106-recovery-authorization/proposal.md) · [按原意向恢复](../openspec/changes/archive/2026-12-31-recover-106-unsent-item-10/tasks.md) |
| 普通批次检查精简 | [复用和回读要求](../openspec/specs/public-package-release/spec.md#requirement-普通批次按输入的有效范围复用检查) · [隔离验收记录](../openspec/changes/archive/2026-12-31-simplify-batch-release-checks/tasks.md#本地实现与验收记录) |
| 原主符隔离验证 | [有界续验规范](../openspec/specs/dual-release-paths/spec.md#requirement-受理件仅在单件许可和时限内自动观察)及[验收结果](../openspec/changes/archive/2026-12-31-bound-release-verification/tasks.md) · [主符对隔离执行](../openspec/changes/archive/2026-12-31-simplify-component-release-execution/tasks.md#2026-12-28-发行仓隔离复验) · [取消独立正式试点](../openspec/changes/archive/2026-12-31-simplify-component-release-execution/tasks.md#5-正式试点须另决) |

以下进度仅指各日期的历史快照。

2026-12-28，[公开发行规范](../openspec/specs/public-package-release/spec.md)已同步[单件只读预检](../openspec/changes/archive/2026-12-28-prepare-106-item-preflight/tasks.md)、[原定稿受理件续验与离线报告](../openspec/changes/archive/2026-12-28-verify-106-accepted-item/tasks.md)、[单件关闭与后件准入](../openspec/specs/public-package-release/spec.md#requirement-后件准入同时依赖正式进度和适用的关闭结果)及[第 13 位修订主包交付证明](../openspec/changes/archive/2026-12-28-verify-106-otel-main-delivery/tasks.md)。封存和关联须分别核准，主包验收不能证明第 14 位符号可用。

2026-12-27，[公开发行规范](../openspec/specs/public-package-release/spec.md)已同步 [SignalR 版本 2](maintenance/106-stable-publishing.md#signalr-实物验收)和 [Log4Net 逐件关联](maintenance/106-stable-publishing.md#按原序号逐件关联)的本地规则。正式连续 2/52，3、4 尚未登记，5、6 独立已验尚未关联。[正式任务 3.2](../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md)当时未完成。

2026-12-26，10.6 的[只读核验](../openspec/changes/archive/2026-12-26-verify-106-release-readiness/tasks.md)和[既存登记的本地实施与隔离验收](../openspec/changes/archive/2026-12-26-enable-106-release-continuation/tasks.md)已同步稳定规范并归档。

2026-12-23，10.6 [原布局仅登录](../openspec/changes/archive/2026-12-23-verify-106-stable-login/tasks.md)、[原批离线演练](../openspec/changes/archive/2026-12-23-rehearse-106-stable-release/tasks.md)和[说明定稿与联合验收](../openspec/changes/archive/2026-12-23-finalize-106-package-materials/tasks.md)已同步规范并归档。[稳定版单件发行准备](../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md)当时仍在进行。旧提交的登录回执不适用于新增写入作业后的最终提交，当时尚未验收正式发行与公开签后消费。

2026-12-23，10.6 的[同步工作者来源与专项决定](../openspec/changes/archive/2026-12-23-resolve-106-worker-provenance/tasks.md)、[签前输入冻结](../openspec/changes/archive/2026-12-23-prepare-106-stable-packages/tasks.md#2026-12-23-正式候选签前冻结)和[隔离签名与消费](../openspec/changes/archive/2026-12-23-verify-106-signed-consumption/tasks.md#冻结后新批结果)已同步规范并归档。冻结后新批的 26 个主包副本已在隔离环境验证临时作者签名和包内时间戳。测试件禁止上传。正式发行须另获授权，公开签后消费仍待验证。

2026-12-23，[10.6 源码依赖与维护样例](../openspec/changes/archive/2026-12-23-prepare-106-stable-dependencies/evidence.md)、[本机源码验证](../openspec/changes/archive/2026-12-23-enable-local-106-validation/evidence.md)、[发行准备预演](../openspec/changes/archive/2026-12-23-plan-local-release-rehearsal/evidence.md)和[账本离线审阅](../openspec/changes/archive/2026-12-23-inspect-release-ledger/evidence.md)已同步规范并归档。按[本机预演规范](../openspec/specs/local-release-rehearsal/spec.md)区分当前检出与历史冻结输入。当时默认组合为 `v10.5.4`。

2026-12-14，[源码覆盖与自研接入](../openspec/changes/archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md)和[NuGet 服务补丁](../openspec/changes/archive/2026-12-14-update-dotnet10-servicing-packages/tasks.md)均已同步稳定规范并归档。本地候选详见[实测范围与试用条件](validation/dotnet10-nuget-servicing.md)。

2026-12-13，[10.6 版本线](../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md)和[私有模板试用](../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/tasks.md)已同步稳定规范并归档。复核入口见[运行时支持政策](maintenance/r5-runtime-support-policy.md)及[应用试用指南](maintenance/zero-framework-10.6-trial.md)。

截至 2026-11-25，R0 基线、R0 统一复验、R1 首项 .NET 9 查询过滤补丁、R1 首批核心源码运行时迁移、R2 首批核心候选包的本机双目标消费验收，以及 R3 原版 Web.Host 基线、SignalR 与 Log4Net 候选验收、Module Zero 候选验收、AutoMapper 候选验收、原版模板运行对照、固定模板 `net9.0` 同目标换包和维护版模板 .NET 10 运行时升级均已归档。[R0 基线归档](../openspec/changes/archive/2026-11-24-establish-maintenance-baseline/) · [R0 统一复验归档](../openspec/changes/archive/2026-11-24-unify-r0-baseline-verification/) · [R1 首项归档](../openspec/changes/archive/2026-11-24-adopt-efcore-query-filter-fix/) · [R1 运行时迁移归档](../openspec/changes/archive/2026-11-25-migrate-r1-core-to-dotnet10/) · [R2 归档](../openspec/changes/archive/2026-11-25-validate-r2-core-package-consumption/) · [R3 首包归档](../openspec/changes/archive/2026-11-25-baseline-r3-web-host-dependencies/) · [R3 第二包归档](../openspec/changes/archive/2026-11-25-add-r3-signalr-log4net-candidates/) · [R3 Module Zero 归档](../openspec/changes/archive/2026-11-25-add-r3-module-zero-candidates/) · [R3 AutoMapper 归档](../openspec/changes/archive/2026-11-25-add-r3-automapper-candidates/) · [R3 原版模板运行归档](../openspec/changes/archive/2026-11-25-baseline-r3-original-template-runtime/) · [R3 模板换包归档](../openspec/changes/archive/2026-11-25-validate-r3-net9-template-package-migration/) · [R3 模板升级归档](../openspec/changes/archive/2026-11-25-validate-r3-net10-template-runtime-upgrade/) · [维护路线](maintenance/fork-roadmap.md)

2026-11-26，R3 固定模板原版应用回退同步了稳定规范并归档。[回退稳定规范](../openspec/specs/template-application-rollback/spec.md) · [回退归档](../openspec/changes/archive/2026-11-26-validate-r3-original-template-rollback/)

2026-11-26，R4 首次发行候选完成本地制备、消费者验收和发布者交接，稳定规范已同步，变更已归档。[首发候选验收稳定规范](../openspec/specs/release-candidate-verification/spec.md) · [R4 候选归档](../openspec/changes/archive/2026-11-26-prepare-r4-first-release-candidate/)

同批 13 个包及其符号已公开，两代公开源消费者和 `net10.0` 新库安装验收通过。首次公开发行的稳定规范已同步，变更已归档。[公开发行规范](../openspec/specs/public-package-release/spec.md) · [首发归档](../openspec/changes/archive/2026-11-26-publish-r4-first-public-release/) · [R4 首次公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.1)

2026-11-26，R5 的存量迁移与增量审查、集合映射补丁候选均已同步规范并归档。[维护审查稳定规范](../openspec/specs/maintenance-release-review/spec.md) · [迁移与审查归档](../openspec/changes/archive/2026-11-26-review-r5-runtime-migration-readiness/) · [映射消费稳定规范](../openspec/specs/automapper-package-consumption/spec.md) · [集合补丁归档](../openspec/changes/archive/2026-11-26-fix-r5-automapper-collection-context/)

三包发行准备已同步候选验收规范并归档。2026-11-27，R5 包、符号和三项公开消费验收通过，`v10.5.2` 已公开并读回，公开发行规范已同步，发行变更已归档。[公开发行验收记录](maintenance/r5-public-release.md) · [正式发行任务清单](../openspec/changes/archive/2026-11-27-publish-r5-mapping-patch/tasks.md) · [公开发行稳定规范](../openspec/specs/public-package-release/spec.md) · [局部补丁候选验收规范](../openspec/specs/release-candidate-verification/spec.md#requirement-局部补丁可从已验候选交接为本地待发批次) · [发行准备归档](../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/)

2026-11-27，`v10.5.2` 补丁后的维护审查已同步稳定规范并归档，覆盖跨公开版本的包图对照、上游未决事项和公告适用性。[跨公开补丁的审查要求](../openspec/specs/maintenance-release-review/spec.md#requirement-跨公开补丁的审查能说明既有结论的适用范围) · [审查任务归档](../openspec/changes/archive/2026-11-27-review-r5-public-patch-baseline/tasks.md)

2026-11-27，公开 R4、R5 同库回退的五项任务已完成并归档，映射消费规范新增回退后的授权读回和失败判定场景。[同库回退稳定规范](../openspec/specs/automapper-package-consumption/spec.md#scenario-切回公开旧版后仍可查询新版写入) · [同库回退任务归档](../openspec/changes/archive/2026-11-27-validate-r5-public-package-rollback/tasks.md)

2026-11-27，公开 R4、R5 映射业务对照的四项任务已完成并归档，同一 .NET 10 环境下的公开包业务对照要求已同步至稳定规范。[业务实测](maintenance/r5-public-mapping-behavior.md) · [对照验收规范](../openspec/specs/automapper-package-consumption/spec.md#requirement-消费者可在同一-net-10-环境对照两代公开映射包) · [任务归档](../openspec/changes/archive/2026-11-27-validate-r5-public-mapping-behavior/tasks.md)

2026-11-27，公开 R4、R5 的固定 Angular 用户角色编辑验收已完成并归档，一条要求及七个场景已同步至模板维护包消费规范。[稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-两代公开包可通过固定-angular-模板对照用户角色编辑) · [归档任务](../openspec/changes/archive/2026-11-27-validate-r5-angular-user-role-edit/tasks.md)

2026-11-27，冻结 Angular 前端的公开重建、隔离读回和字体诊断回放通过独立复核，七项任务已归档。一条要求及七个场景已同步至模板维护包消费规范。[稳定规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-公开消费者可独立准备冻结-angular-前端) · [归档任务](../openspec/changes/archive/2026-11-27-prepare-r5-public-angular-rebuild/tasks.md)

2026-12-01，R5 应用视图保护本地候选验收的九项任务已归档，六条需求和十三个场景已同步到稳定规范。[核心包规范](../openspec/specs/core-package-consumption/spec.md#requirement-旧-angularjs-应用视图加载由宿主显式开启) · [模板消费规范](../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-冻结模板的两代-host-可追溯到同一应用视图保护候选) · [归档任务](../openspec/changes/archive/2026-12-01-backport-r5-aspnetcore-app-view-protection/tasks.md)

2026-12-02，正式单包 `Du.Abp.AspNetCore 10.5.2` 的本地制备完成 11/11 项，三条要求和八个场景已同步到候选验收规范。随后公开发行 `v10.5.3`，签后主包、两个公开 PDB 与三项公开源消费通过核对。发行任务 13/13，四条公开发行要求已同步并归档。[本地制备归档](../openspec/changes/archive/2026-12-02-prepare-r5-aspnetcore-app-view-release/tasks.md) · [公开发行实测](maintenance/r5-public-release.md#应用视图保护单包公开发行结果) · [发行归档](../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md) · [公开发行规范](../openspec/specs/public-package-release/spec.md)

2026-12-02，公开 `v10.5.3` 的维护审查已完成 6/6 项，三个场景已同步到稳定规范，变更已归档。本轮结论为**需补丁**，涉及 `Du.Abp 10.5.1` 和 `Du.Abp.AspNetCore 10.5.2` 的 Webhook 出站防护（上游 #7221）。[审查归档](../openspec/changes/archive/2026-12-02-review-r5-app-view-public-baseline/tasks.md) · [本轮审查结论](maintenance/r5-public-patch-review.md#三仓六分支与本轮源码处置) · [责任与下轮续查](maintenance/r5-public-patch-review.md#责任与下轮续查)

2026-12-02，R5 Webhook 出站保护已交付到框架提交 `4ee958b9`。历史预发 `10.5.3-webhook.20261202.1` 的两条发送路径、两代四入口、实际业务和受保护回退均已验收。12 项任务已归档，5 项要求和 10 个场景已同步至稳定规范。当时最新公开的 `v10.5.3` 是应用视图保护组合。[历史预发指南与回执](maintenance/r5-webhook-outbound-protection.md) · [归档任务](../openspec/changes/archive/2026-12-02-backport-r5-webhook-outbound-protection/tasks.md)

2026-12-03，R5 Webhook 稳定候选 `10.5.4` 的六个工作包已完成 17/17 项，达到本地待发状态。四份稳定规范已同步，制备变更已归档。[归档提案](../openspec/changes/archive/2026-12-03-prepare-r5-webhook-outbound-release/proposal.md) · [归档任务](../openspec/changes/archive/2026-12-03-prepare-r5-webhook-outbound-release/tasks.md)

`v10.5.4` 已正式公开，发行 22/22、拦截与双库样例采用 10/10、SimpleTaskSystem 采用 11/11 均已归档。后续公开指南复跑与维护审查也已归档，11/11 项完成。本次核对覆盖样例两入口和固定模板四入口，结论为沿用现有维护包。CVE-2026-56158 的部署适用性继续沿单项检查点复查。[六入口审查决定](maintenance/r5-public-patch-review.md#2026-12-03-simpletasksystem-消费与维护复核) · [该轮来源检查点](maintenance/r5-public-patch-review.md#本批各来源的下轮检查点) · [SimpleTaskSystem 采用归档](../openspec/changes/archive/2026-12-03-adopt-r5-public-packages-in-simpletasksystem/tasks.md) · [公开指南复跑归档](../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/tasks.md) · [此前模板审查归档](../openspec/changes/archive/2026-12-03-review-r5-webhook-public-baseline/tasks.md) · [公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [发行归档](../openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md) · [样例归档](../openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md)

2026-12-06，固定 Samples `ca9eb2e9` 的审计观察版 Host 专项 **4/4**，已同步规范并本地归档。同一进程的实载、两笔任务和 SQL 审计均可复核。[专项验收、对账和普通克隆复跑](maintenance/r5-sample-observed-host.md)

2026-12-05 早间，签后 `v10.5.4` 的六入口维护窗口已在本地完成复审、规范同步与归档，维护包均无需补丁。两个历史 .NET 9 入口的部署继续迁往 .NET 10 LTS，CVE-2026-56158 沿独立参考续查。[早间窗口决定](maintenance/r5-public-patch-review.md#2026-12-05-公开维护窗口决定) · [归档任务](../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/tasks.md)

同日，独立消费确认签后 `Du.AutoMapper 14.0.1` 的 #4604 配置偏差。首批 `14.0.2` 固定为直接引擎，正式主包在制备阶段以冻结实物通过三段冷还原和回退。制备 6/6 已归档，一项需求和三个场景已同步至候选验收稳定规范。固定模板和样例六入口沿用已验业务配置。[事件决定与验收范围](maintenance/r5-public-patch-review.md#2026-12-05-签后映射事件复审) · [稳定包验收](maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) · [评估归档](../openspec/changes/archive/2026-12-05-assess-r5-mapper-patch-release-scope/tasks.md) · [制备归档](../openspec/changes/archive/2026-12-05-prepare-r5-standalone-mapper-release/tasks.md) · [候选验收稳定规范](../openspec/specs/release-candidate-verification/spec.md#requirement-独立映射引擎的待发归档可由直接消费者验证)

独立引擎 `14.0.2` 正式发行 **8/8**，已同步规范并本地归档。签后主包和官方 PDB 已核对，普通克隆仅用 nuget.org 完成 `14.0.1 → 14.0.2 → 14.0.1`，GitHub Release 已匿名读回标签、正文和三件附件。[GitHub Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [公开发行回执](maintenance/r5-mapper-4604-public-handoff.md#公开-release-回执) · [公开发行任务](../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

R0 同提交复核已本地归档，发行材料准备 4/4 已同步规范并本地归档。发行前的只读核对、独立工作流的 NuGet 发布策略和材料底稿保留各自的时点记录。[发行前工作安排](maintenance/r5-mapper-4604-publication-readiness.md) · [固定复跑入口](../eng/r5-mapper-nullable-runtime/README.standalone.md#仅用-nugetorg-验收公开签后包)

- 新能力、重大行为变化或跨子模块架构调整，先核对 `openspec/specs/` 和 `openspec/changes/`。可用 `openspec-cn list --specs` 和 `openspec-cn list` 查看。
- 用 `openspec-cn new change <name>` 创建变更，在 `openspec/changes/<name>/` 中完成提案、增量规范、设计和任务清单。
- 实施后记录子模块提交、实际验证结果及适用的兼容范围。运行 `openspec-cn validate --all --strict --no-interactive`，完成的变更使用 `openspec-cn archive <name>` 归档。
