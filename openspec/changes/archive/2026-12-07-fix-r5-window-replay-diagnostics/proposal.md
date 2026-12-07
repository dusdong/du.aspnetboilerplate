# Proposal

## Why

12 月 7 日 R5 人工窗口的离线复核在材料与工具齐备时通过。使用只改末尾换行的历史图清单副本，或仅从复核进程的 `PATH` 隐去一个工具时，现有报告会把接手者引向错误的材料保管人。[本机对照与影响](../../../../docs/maintenance/r0-r5-review-findings-2026-12-07.md#窗口原件复核的两项诊断问题)

## What Changes

- 第一包在运行历史组匹配前，按已公开的独立 SHA-256 核对历史 A 批图清单。历史输入不符时指出该清单和保管人，留存输出确有失配时仍指出相应窗口材料。其他可复核的输出与 Core 公告照常处理。
- 第二包在报告里说明本机缺少 `dotnet` 或 `cmp` 时由谁处理、哪些环节未完成，以及哪些复算或独立核验已完成。各包均须能从普通克隆、公开指南及外置保管材料独立验收。
- 现行调度沿用已归档的 14 入口决定和各来源检查点。维护窗口及其他专项继续按总计划的条件接续。[下一轮 R5 工作计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增补指定历史窗口复核的输入身份、失败归责和可独立验收的部分结果。

## Impact

- 实施范围在主仓的窗口复核入口、定向回归和公开复跑说明，继续使用现有匹配器、比较器和 NuGet 区间组件。[原件复核指南](../../../../docs/maintenance/r5-window-source-replay.md)
- 开工主仓为 `a6d8d500760c816c9df7fd60b9b97680bf3b6c01`，Samples gitlink 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。固定证据仍为框架 `v10.5.4`、独立引擎 `v10.5.5`、历史 A 批消费图，以及 Samples SimpleTaskSystem 两代现场图和 .NET 9 Web.Host 的 Core 子图。子仓源码、发行物、历史原件及回执均为验收输入。规划基于 macOS ARM64、Python 3.12 与 .NET SDK `10.0.404` 的现场观察，修复候选还需在普通克隆中独立验证。[已交付的验收基线](../2026-12-07-verify-r5-window-source-replay/tasks.md#git-交付与托管验证)
