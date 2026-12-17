# Proposal

## Why

经典适配器 `abp-ng2-module 13.0.0` 的两个 Angular peer 仅接受 21。选择 Angular 22 的消费者无法在严格依赖检查下使用它。

## What Changes

- 在适配器子仓扩展 Angular common 和 core 的 peer 范围，沿用 21 工具链及既有公开入口。
- 用一份本地 tarball 分别验证 Angular 21 和 22 的独立消费者，登记来源、结果和限制。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加跨两个 Angular 主版本的适配器实包验收。

## Impact

涉及 `abp-ng2-module` 子仓、发行仓兼容指南和两个最小编译消费者。拟验证 21.2.4 和 22.3.3。固定 Angular 19 模板及其认证续期和错误恢复验收沿用各自的历史输入。此次仅验证本地候选，不涉及公开发行或真实应用运行结论。
