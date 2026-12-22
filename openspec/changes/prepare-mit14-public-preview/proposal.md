# Proposal

## Why

[既有预览](../../../docs/maintenance/framework-10.6-preview-release.md)沿用两个旧映射包。[基础候选](../prepare-unified-mit-foundation/proposal.md)与[增量候选](../prepare-unified-mit-components/proposal.md)仅完成本机组合验收。公开试用 Mit14 需要消费者从公开源精确取得同一套可追溯的框架和组件。

## What Changes

复用已签 Du.AutoMapper 14.0.2，由 AutoMapper.Collection 生产一对新归档，aspnetboilerplate 生产二十五对。分别定义本地待发、托管放行与公开验收。2026-12-22 已另获制备授权并完成[本地验收](evidence.md)。继续将本批接入既有托管工作流，交付协调提交并按其实际 SHA 验证仅登录，逐项核对包名与授权覆盖。创建公开标签、草稿、上传及公开发行仍须另行核准。

## Capabilities

### Modified Capabilities

- release-candidate-verification 增补 Mit14 预览组合的生产、独立冻结及实包消费条件。
- public-package-release 增补沿用一件、新发二十六对的分阶段放行与公开读回。

## Impact

覆盖 .NET 10 最小后端、映射消费者、aspnetboilerplate-samples 的 SimpleTaskSystem 两入口及增量组件消费者。保持原二进制消费契约、默认组合、10.5.x 目标承诺和历史回执。稳定晋级另议。
