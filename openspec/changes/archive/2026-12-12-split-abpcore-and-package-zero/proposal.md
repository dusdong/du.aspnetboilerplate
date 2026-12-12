# Proposal

## Why

Plastic-Crm.AbpCore 当前直接编译两个框架源码目录。公开框架的补丁、私有后台和可选业务工具混在同一构建图，应用开发者需要取得模板源码，维护者也无法分别交付这些组件。

## What Changes

- 在经典框架子仓接收可公开的原库增强及独立新增模块，按程序集、许可证和真实消费方决定接入顺序。
- 沿用 Zero 私仓，建立独立 Utilities 私仓。通过可追溯的二进制 NuGet 向消费方交付。
- 先对照 Plastic 固定的经典 ABP 10.5.0，再逐包验证 Du 基础组合。对模板入口、Plastic Host 和迁移分别验收，保留源码模式作为回退。

## Capabilities

### New Capabilities

- `abpcore-module-ownership` — 维护项目来源、可见性、包身份及原库增强的兼容边界。
- `zero-binary-consumption` — 使用私有包运行模板、选装 Utilities 并验证 Plastic 的无框架源码交付。

### Modified Capabilities

沿用既有维护基线、候选验收与公开发行规则。

## Impact

影响经典框架子仓、AbpZeroTemplateCore、Abp.Utilities、Plastic 后端及其业务引用方。登记 34 个工程的归属，验证首批扩展、Plastic 映射适配器及六个模板包。首个消费目标为 net10.0；旧 Web API 仅随对应 Windows 宿主验证。原厂组件、第三方源码与实际私有包源可见性须按各自来源核实。
