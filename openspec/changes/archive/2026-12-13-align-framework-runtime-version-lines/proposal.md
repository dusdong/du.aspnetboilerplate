# Proposal

## Why

运行 .NET 10 的采用方需要一条可持续升级的 10.x 发行线。已经公开过的 `11.0.0-preview.1` 实际使用 .NET 10，继续按这个编号派发会让采用方误判宿主要求。当前生产安装仍使用完整框架 `v10.5.4` 的逐包组合。

## What Changes

- **BREAKING** 从 `10.6.0-preview.1` 开始，五个核心包和六个配套框架包只提供 `net10.0`。切换点为 `10.6.0` 系列，后续 10.x 延续这一目标。既有 `10.5.x` 逐包保留原承诺。
- 撤回历史 `11.0.0-preview.1`，保留精确版本的来源、摘要和回执。GitHub Release、远端 tag、NuGet 列出状态和弃用状态分项登记。
- 11.x 预留给未来的 .NET 11。短期没有 .NET 11 发行计划。本变更仅交付 .NET 10 的制包、消费与迁移路径。
- 4.1 [公开消费](../../../../docs/maintenance/framework-10.6-preview-release.md)已完成。私有 AbpZeroTemplate [隔离试用](../2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)通过。[4.2](tasks.md#42-验收决定) 已选择进入下一预发布验收，未授权发行。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 规定 10.6 的一次性兼容例外、独立组件范围及采用方选线方式。
- `runtime-migration` 将单目标源码与调用方验收对应到 10.6 的 .NET 10 输入。
- `core-package-consumption` 指定 10.6 的包资产、下游依赖、新旧目标还原对照及旧应用回切。
- `public-package-release` 按版本区分历史撤回和新候选的公开消费，核对替代版本的实际可用性。

## Impact

框架子仓 `aspnetboilerplate` 负责十一款框架包，主仓负责批次、发行说明和证据。代表性消费入口为最小后端、映射探针及 `aspnetboilerplate-samples` 的 SimpleTaskSystem Web.Host、Migrator。固定模板沿用稳定安装路径。独立映射引擎、Collection 和 npm 包沿各自版本线发行。4.1 已核对公开实物。4.2 的应用结论限于 macOS ARM64 实测组合。[版本线与采用指南](../../../../docs/maintenance/r5-runtime-support-policy.md) · [原批次回执](../../../../docs/maintenance/next-major-preview-release.md)
