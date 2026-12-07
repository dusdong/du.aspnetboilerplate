# Proposal

## Why

12 月 7 日 R5 人工维护窗口已归档，普通克隆可复算四份 NuGet 输出。三仓六分支、两路主仓反馈和现场 .NET 9 Core 子图的原件对账也已通过，接手者目前还需要验收机的核验脚本和目录映射才能重跑这部分交叉核验。[人工窗口回执](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#独立复核与交接)

## What Changes

- 第一包提供这次历史窗口的断网复核入口，从 12 月 6 日保管基线及 12 月 7 日原件核对经典 ABP、AutoMapper 和 AutoMapper.Collection 三仓六分支的 ref、提交对象与固定 Compare，并分别核对主仓 Issues 和仓库级 Issue 评论的实际请求、页链、末页及接续点。
- 第二包核对现场 Samples .NET 9 Web.Host 的 `SimpleTaskSystem.Core` 指定子图，用原 assets、GitHub 原条、NuGet 区间和有出处的源码映射重现一项实际包名及三项上游包名命中。复用已验收的窗口快照比较和三组匹配输出。
- 允许两包串行实施。材料可由保管人移交到克隆外的任意目录。配齐一部分时按分支、反馈通道、命中身份或已复算输出交付可证范围，登记缺件、补查入口和它影响的结论。
- 后续维护窗口及专项继续由[总计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)按各自条件调度。历史窗口复核沿用原件和原检查点。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增补 12 月 7 日归档窗口已抽核范围的便携离线原件复核要求。

## Impact

- 预计实施落在主仓 `eng/` 的小型核验入口、定向样本与回归，以及复跑说明。继续采用现有 NuGet 比较器、消费图匹配器和 SDK 的区间判断。
- 固定历史发行边界为框架 `v10.5.4` 与独立引擎 `v10.5.5`。12 月 7 日现场以 Samples `ca9eb2e994be69e8c059b85204e5412cf28227be` 加构建补丁取得该 Core 子图，图键为 `net9.0` 且无目标 RID。Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 交付可复现的源码，两条源码路径核对同一 252 份文件。主仓 `de397d3` 归档现场原回执和构建补丁。以原始构建材料和已登记图摘要确认身份。[现场回执与两条源码路径](../../../../docs/maintenance/r5-site-runtime-migration.md#普通克隆核对) · [窗口证据索引](../../../../docs/maintenance/r5-manual-window-2026-12-07-evidence.json) · [现场图及复算](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮材料与离线复算)
- 既有发行、子仓、历史回执与补丁判定是固定输入。该范围只证明当时所核对的来源和消费图，适配器待判定状态及采用方部署条件沿原回执。
