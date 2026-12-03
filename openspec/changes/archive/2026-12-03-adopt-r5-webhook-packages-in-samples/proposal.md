# Proposal

## Why

R5 Webhook `10.5.4` 的本地制备已在固定 InterceptionDemo 副本验证冻结候选。两个维护样例的正式 R5 入口仍引用首轮 `v10.5.2` 组合，需要在 Samples 维护分支完成实际采用，并用同批公开包复验拦截及双库行为。

## What Changes

- 在 `InterceptionDemo` 和 `MultipleDbContextEfCoreDemo` 已有 `R5Sample=true` 入口使用 `net10.0` 和本轮 `[10.5.4]` 直接引用，同步 Samples 用户说明与验证入口的包预期。保留各自的默认 `net8.0` 原版入口，以及可按原输入复跑的历史回执。
- 允许先对同一冻结批次做本地候选验收。发行变更交付可核验的签后证据后，两个样例仅从 nuget.org 冷还原，按入口分别核对实际包图、所选资产、Release 输出与进程实载 SHA-256，再记录对应业务结果。
- 复用 InterceptionDemo 已有十例和双库样例已有 Migrator、仓储工作单元与 SQL 快照。样例交付经授权先落 Samples 维护分支，确认远端可取后再交付主仓 gitlink 与验收索引。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption`：在两个已有样例条款下分别增加 `10.5.4` 维护入口与其冻结候选、公开复验场景，保留首轮历史场景。 [稳定规范](../../../specs/core-package-consumption/spec.md)

## Impact

- 基线为协调主仓 `67833e1f5b49626b419401a46068aca3d4ed4d37`、Samples `master@3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。框架生产提交 `4ee958b9747dbff17030aa470a15750d5b513d2c`，冻结清单 SHA-256 为 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6`。签后证据由同批公开发行提供。 [本地待发指南](../../../../docs/maintenance/r5-webhook-stable-handoff.md#固定输入和接收材料) · [公开发行计划](../2026-12-03-publish-r5-webhook-outbound-release/proposal.md)
- 兼容结论限于两项样例的受测入口和原生运行环境，双库使用 EF Core SQL Server `10.0.15`。平台扩展、其他 Provider、AUTH-02、冻结 ERROR-01 及生产采用沿各自条件推进。 [样例现有证据](../../../../docs/validation/samples.md) · [维护路线](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)
