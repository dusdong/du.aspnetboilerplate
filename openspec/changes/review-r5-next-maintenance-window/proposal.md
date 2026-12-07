# Proposal

## Why

本计划以 12 月 7 日的 NuGet 完整快照及其余来源各自的 12 月 6 日完整记录为初始交接依据。后续从每个来源最新已核实的完整位置接续，使单项新事件、局部抽查或个别来源缺页均有明确的结论边界。[完整 NuGet 快照](../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮完整快照) · [各来源检查点](../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)

## What Changes

- 窗口到期或出现可核实的新事件后，先登记触发、所涉来源、入口和既有水位。整窗复审覆盖上游、公告与部署、采用方反馈三组。单项触发按事件的实际范围取证。
- 每组保留可单独复核的脱敏证据、查询范围、摘要、最后完整位置和缺项。已齐备的组可按实际范围先复核并交付，整窗任务逐项按完整验收登记。只对已纳入且具有相应判断依据的消费入口登记维护决定。
- Samples 回执 4.2、各暂停事项和已归档的现场验收均有独立入口。窗口的启动条件取自维护窗口或事件。[总计划](../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review`：混合完整水位和局部触发下，各来源和逐入口结论可独立核对与接续。

## Impact

- 主仓维护本轮证据和处置。以已登记的公开框架 `v10.5.4` 签后包组和独立引擎 `v10.5.5` 的 `Du.AutoMapper 14.0.2` 为输入起点，核对各自实物、生产 gitlink 和固定消费图。范围按触发和实际覆盖落到直接引擎、Collection、两版适配器、模板和 Samples，实际新增组合另记身份和证据。上游以经典 ABP、AutoMapper、Collection 三仓六分支为基点。[历史十入口决定](../../../docs/maintenance/r5-public-patch-review.md#十个入口的维护包判定) · [现场 Samples 公告对照](../../../docs/maintenance/r5-nuget-consumer-graph-review.md#12-月-7-日现场-samples-公告核对)
- 本变更交付审查证据和处置。涉及回补、发包、生产部署、额外采用方验证或扩大支持范围时，按当时证据和授权独立承接。
