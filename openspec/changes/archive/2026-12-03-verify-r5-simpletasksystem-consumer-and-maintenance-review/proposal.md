# Proposal

## Why

SimpleTaskSystem 已用公开 R5 包走通迁移与备份恢复。消费者还需要知道能否仅凭公开指南独立复现，以及固定模板四入口的公告结论哪些适用于样例 Host 与 Migrator。[交付验收](../../../../docs/validation/samples.md#simpletasksystem-r5-公开包采用) · [四入口审查](../../../../docs/maintenance/r5-public-patch-review.md#2026-12-03-公开-webhook-保护版审查)

## What Changes

- A 从登记远端干净克隆，用公开包、冻结前端和新建样例库验证原版写入、同库接续和从本轮备份独立恢复。公开说明缺步骤时，保留首跑结果，修正指南后定向复跑。
- B 将已交付样例两入口的实际包图、所选资产与实载记录纳入审查，逐项说明可沿用的模板判断、仅影响样例的差异及其依据。
- C 按既有规范从 12 月 3 日各来源检查点进入下一窗口。B 可先完成包图对照，随后与 C 共用同一批公告及截止点。D 汇总 A、B、C 的结果，更新消费者入口、维护决定及下轮起点。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加交付后从公开指南独立复跑、定位指南缺口与复验的要求。
- `maintenance-release-review` 增加同一公开版本下，将固定模板结论逐入口应用到新增真实消费者的证据要求。常规来源续查沿用现行规范。

## Impact

主仓维护指南、审查记录和跨仓证据。Samples 是固定消费者，其 README 在发现可复现说明缺口时修订。原版为 .NET 8／ABP `9.1.0`，对照版为 `v10.5.4`／.NET 10，前端固定 Angular 19，计划验证 macOS ARM64 与隔离 SQL Server。补丁、CI 和支持矩阵扩展依本轮结果另行决定。[固定版复跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/README.md#r5-公开包入口) · [维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)
