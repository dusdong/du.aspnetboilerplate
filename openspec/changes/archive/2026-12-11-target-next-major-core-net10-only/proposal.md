# 下一框架主版本的五个核心包仅面向 .NET 10

## Why

2026-12-08，维护者确认目前维护的应用中已无 .NET 9 部署。新主版本可以集中验证 .NET 10 的源码、包和业务行为，省去为同一修复维护两组框架依赖和 EF Core 签名的工作。公开的 `10.5.x` 继续履行已承诺的包目标。[运行时支持政策](../../../../docs/maintenance/r5-runtime-support-policy.md)

## What Changes

- **BREAKING** 下一主版本的五个核心项目只构建、打包 `net10.0`。仍以 `net9.0` 为目标的源码或包消费者，需要升级应用及中间项目才能选用新核心。
- 从默认解决方案和代表应用的实际引用图迁移受影响的模块、测试及制包入口。以现行 `net10.0` 产物核对程序集、API、资源与行为。
- 用候选包从空缓存还原并实跑 SimpleTaskSystem 的 Web.Host 和 Migrator。另用固定的 `10.5.x` 组合验证旧输入可复现，向采用方交付迁移步骤和已验证的回退条件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `runtime-migration` 增加下一主版本单目标源码闭包、默认解决方案和旧线隔离的验收要求。
- `core-package-consumption` 按发行线规定包资产与消费目标，增加新主版本的实际包、正反还原和应用消费要求。

## Impact

盘点基点为主仓 `8dcf0518`、框架 `4ee958b9`、Samples `19de4d9f`。主仓 `1b470dd8` 已收录盘点和 R5 复验工具，两个子仓输入与盘点时一致。核心包为 `Du.Abp`、`Du.Abp.Web.Common`、`Du.Abp.AspNetCore`、`Du.Abp.EntityFramework.Common` 和 `Du.Abp.EntityFrameworkCore`。[现行公开包组合](../../../../docs/maintenance/r5-webhook-public-evidence/README.md) · [签后基线与引用图](inventory.md)

当前计划迁移或重建 56 个调用方，为 Samples 配套重制六个模块，独立映射引擎和 Collection 按现有精确依赖复验。候选版本暂定 `11.0.0-preview.1`，实际版本号、生产提交和支持环境随实施登记。本变更交付本地候选、升级与回切证据，公开发行另按发行流程办理。[候选映射](candidate-mapping.json) · [批量派发与接续](tasks.md#批量派发与接续)
