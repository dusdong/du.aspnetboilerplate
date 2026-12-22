# Proposal

## Why

[统一源码线](../../../../docs/maintenance/unified-framework-source.md)此前只接受本地研究用的 16/13。公开的 [Du.AutoMapper 14.0.2](../../../../docs/maintenance/r5-mapper-4604-release-notes.md) 已修复 #4604，已发 Collection 11.0.1 和适配器仍精确引用旧引擎。需要一条可逐件核验、沿用 MIT 上游的 10.6 候选路线，同时更新基础十包的第三方依赖。

## What Changes

- 显式选择 14/11，复用公开签后引擎，从 AutoMapper.Collection 的 11 系列制备精确依赖该引擎的新本地预发行包。经典仓只用一个适配器工程。保留原构建和原批复验。
- 按最新兼容稳定版优先升级经典仓基础十包的依赖，连同同版适配器、两件独立映射包，核实 13 件受控包的来源、符号、实际消费和回退边界。
- 仅建立本机候选的验收条件。保持历史工具、已发行组合和公开放行流程不变。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `automapper-package-consumption` 区分正式候选路线与 16/13 本地研究，核对映射行为、回补和许可来源。
- `core-package-consumption` 核验十件基础依赖、同版适配器和独立消费者。
- `release-candidate-verification` 增加本地十三件交接、拒绝条件及与正式待发的边界。

## Impact

涉及 aspnetboilerplate、AutoMapper.Collection 的生产和制包入口，AutoMapper 只取已发实物并核来源。消费者为 .NET 10 最小后端、独立映射探针和旧版编译的调用方。兼容范围待本批实测。暂不升级其他集成、观测、扩展、数据库服务及选装组件，不授权外发、稳定晋级或生产切换。
