# 比较同一迁移入口两代实际解析的 NuGet 包

## Why

四入口交接已证明每个入口各自的维护 DLL 与签后原包一致。采用方准备迁移时，还需要知道同一个 Web.Host 或 Migrator 从 .NET 9 改为 .NET 10 后，哪些直接或传递依赖新增、移除或换了版本，以及从哪里引入。现有 `graph` 报告已经给出单侧逐包版本和引入路径。12 月 8 日留存的四份最终还原图及独立摘要使两组对照都能立即验收。[四入口独立摘要](../2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [单入口预检](../../../../docs/maintenance/r5-site-runtime-migration.md#预检一个入口的还原图)

## What Changes

- 增加离线比较入口。采用方提供同一根项目的两份最终 `project.assets.json`、各自的独立 SHA-256 和预期完整 target，分别通过现有公开 R5 包图预检后生成一份逐包差异报告。
- 区分新增、移除、版本变化、版本相同，列出包存在一侧的原始 ID、解析版本和引入路径。报告可以用于安排 EF Core、数据库驱动和认证等消费路径的定向复验。
- 以固定 Samples 的 Web.Host 和 Migrator 分别建立独立对账表，在断网普通克隆复验正常输入、身份错配、材料变动及补回后的结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加同一入口跨代还原包差异的逐项复核要求。[稳定规范](../../../specs/maintenance-release-review/spec.md)

## Impact

实施范围为主仓的维护工具、定向回归、采用方指南及验收回执。规划基线为主仓 `c8d80666`，实测材料来自 Samples `19de4d9f`、SDK `10.0.404`、公开框架 `v10.5.4`。本批覆盖同名根项目、相同 RID 条件下的 `net9.0 → net10.0` 最终还原图。Samples 提供验收输入，包发行、进程实载、公告及采用方现场迁移沿各自已有流程验收。[维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)
