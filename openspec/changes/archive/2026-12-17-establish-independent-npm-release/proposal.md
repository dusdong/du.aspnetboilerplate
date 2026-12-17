# Proposal

## Why

公开的 `abp-ng2-module 13.0.0` 只声明 Angular 21。已经过双版本编译验证的本地候选沿用相同包名和版本，消费者凭版本号无法选到支持 Angular 22 的维护包。需要给维护版独立身份，并让使用者能够核对来源、兼容范围和回退路径。

## What Changes

- 在自有 scope 下独立维护经典 Angular 适配器和 Web Resources 的发行身份。首批只计划向 npmjs 公开发行适配器，正式目标为 `@du-abp/abp-ng2-module@13.1.0`。组织控制权已回读，实际发布权限未验证，上传须另获授权。
- 从生产库制成一份归档，验证类型、公开 API、实际运行依赖和包内拦截器。用同一份归档完成 Angular 21、22 的干净消费及新包名、旧导入别名两种验证。
- 明确上传前验收、授权、公开源回读和异常续作条件。区分已准备、已上传和公开消费通过。
- 经典仓继续独占资源实现，分发仓管理清单与许可。现阶段沿用公开 `abp-web-resources 6.1.0`，记录将来独立发行的触发条件。

## Capabilities

### New Capabilities

- `npm-package-release` 管理经典前端 npm 包的身份、实包兼容性、发行和恢复。

### Modified Capabilities

无。现有 `public-package-release` 约束 NuGet 批次，`template-maintenance-package-consumption` 中的历史消费组合继续按原输入复验。

## Impact

涉及 `abp-ng2-module` 子仓的生产库、测试与说明，发行仓的核验工具、发行记录、兼容指南及独立消费示例。复用 [Angular 21 和 22 本地候选](../../../../docs/compatibility/angular-ecosystem.md)的编译基线。保留原 TypeScript 入口导出及全局 `abp` 契约。免费模板 Angular 19、资源包源码与现有 .NET 发行批次不切换。本提案不创建 scope、不执行发布。
