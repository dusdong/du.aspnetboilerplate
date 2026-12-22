# Proposal

## Why

[既有预览](../../../../docs/maintenance/framework-10.6-preview-release.md)沿用两个旧映射包。[基础候选](../2026-12-22-prepare-unified-mit-foundation/proposal.md)与[增量候选](../2026-12-22-prepare-unified-mit-components/proposal.md)仅完成本机组合验收。公开试用 Mit14 需要消费者从公开源精确取得同一套可追溯的框架和组件。

## What Changes

复用已签 Du.AutoMapper 14.0.2，由 AutoMapper.Collection 生产一对新归档，aspnetboilerplate 生产二十五对。2026-12-22 完成本地制备、托管接入、逐件发行及[公开验收](evidence.md)。集合主包因精确权限漏项遭拒，修复后获准的唯一一次关联续作已通过。冻结归档、原回执与发行工作流保持不变。

## Capabilities

### Modified Capabilities

- release-candidate-verification 增补 Mit14 预览组合的生产、独立冻结及实包消费条件。
- public-package-release 增补沿用一件、新发二十六对的分阶段放行与公开读回。

## Impact

覆盖 .NET 10 最小后端、映射消费者、aspnetboilerplate-samples 的 SimpleTaskSystem 两入口及增量组件消费者。保持原二进制消费契约、默认组合、10.5.x 目标承诺和历史回执。稳定晋级另议。
