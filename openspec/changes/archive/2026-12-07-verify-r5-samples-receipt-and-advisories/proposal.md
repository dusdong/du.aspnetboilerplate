# Proposal

## Why

主仓 `de397d3` 已归档 Samples 自维护部署的同库迁移，现场验收 5/5。本变更补齐了必载组件、独立 SQL 库身份的离线对账，以及现场 .NET 9 两入口的 NuGet 公告核对。复审确认公开指南遗漏了用本轮快照复配历史图的命令，目标 Host 整段实载字段缺失时也只报告局部键。[现场记录](../../../../docs/maintenance/r5-site-runtime-migration.md) · [历史公告覆盖](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

## What Changes

- **A · 现场回执离线核验。** 对四个候选库进程和两个恢复读回 Host 核对 EF Core、SQL Server Provider、SqlClient 的实载与对应入口包、运行资产和发布字节。将候选库各阶段及独立恢复库的进程连接与独立 SQL 读回分别对账。以真实回执及两份各只改变一个字段的副本验证判据。
- **B · Samples NuGet 公告适用性。** 用本轮完整官方 NuGet 快照匹配 `net9.0` Web.Host 116 包、Migrator 81 包及各自实际项目子图。按实际包身份和有出处的上游源码基点列出命中路径及处置，给出 `net10.0` Web.Host 94 包、Migrator 66 包历史结论的复用依据。公告变化时复核所有受影响的既有图，保留历史审查和各来源的检查点。
- **复审后续。** 补齐公开指南的第五项离线复算和五份输出摘要校验。为目标 Host 整段 `provider` 缺失补充完整字段诊断及回归，沿用原回执正例和单项缺包诊断。[复审任务](tasks.md#4-复审后续)
- 总计划和阶段审查问题清单链接本变更。消费图计数修复已由 `e11013d` 交付，现场验收已由 `de397d3` 归档。[下一轮工作计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划) · [阶段审查问题清单](../../../../docs/maintenance/r0-r5-review-findings-2026-12-07.md)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review`：普通克隆能复核同轮的实载、入口资产与库身份，并按实际消费入口判断 NuGet 公告的适用条件。

## Impact

- 主仓负责离线核验、公告证据、回归和维护记录。`aspnetboilerplate-samples` 现行固定提交为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`，现场采集身份为 `ca9eb2e994be69e8c059b85204e5412cf28227be` 加归档构建补丁。消费者是 SimpleTaskSystem 的 `net9.0`、`net10.0` 两代 Web.Host 和 Migrator，使用公开 R5 `v10.5.4` 签后包。拟议工作限定于该组合的证据与维护决定。核验原件和本轮快照是否完整，由各自任务验收。[固定源码和构建](../../../../docs/maintenance/r5-site-runtime-replay.md#固定源码) · [签后包](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)
- 完整上游、GitHub、Microsoft 服务与采用方反馈另沿各自检查点处理。AUTH-02、冻结 ERROR-01、两版适配器、跨实例恢复 D 及其他采用方迁移沿原条件接续。新的包变更或发行需另行决定。[分来源检查点](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)
