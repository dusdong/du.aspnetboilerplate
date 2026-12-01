# Proposal

## Why

2026-12-01 18:16 的 R5 增量审查将维护决定更新为「需补丁」。经典 ABP #7223 已合入上游 `dev`，公开 R5 `v10.5.2` 和 R4 共用的 `Du.Abp.AspNetCore 10.5.1` 缺少默认关闭和显式启用后的视图路径限制。[18:16 增量复核](../../../../docs/maintenance/r5-public-patch-review.md#1816-增量复核)

## What Changes

- **BREAKING（有意改变默认行为）** 旧 AngularJS 应用视图加载默认关闭。宿主可通过 `IsAppViewLoadingEnabled` 显式开启，对正规本地应用视图可选配 `AppViewAllowedPathPrefixes`。关闭或拒绝时返回 HTTP 404，视图不进入选取或渲染。保留公开控制器构造边界、既有配置实现和正常启用的 AngularJS 用法。
- 只生成一份独立的本地 `Du.Abp.AspNetCore` 候选，覆盖 `net9.0` 与 `net10.0`。实包核对依赖组、沿用包来源及普通构建行为。
- 从冻结模板重放 R5 换包，在实际转换层更新 Web.Core 的精确版本约束。用空缓存完成两代 Web.Host、Migrator 的四图及实物对账，验证默认与隔离启用的视图行为、正常登录及授权查询、新装、Migrator 同库接续和保留宿主保护的 R4/R5 回退。
- 交接本地实包、验收证据和消费者指南。正式版本号与发布需独立授权。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption`：定义应用视图保护、既有配置与构造兼容边界，以及单包候选的资产与依赖证据。
- `template-maintenance-package-consumption`：定义冻结模板四入口对该候选的消费、合法视图与既有业务回归，以及保持宿主保护的回退。

## Impact

框架实现、定向回归与制包入口归 `aspnetboilerplate`。主仓记录候选和消费证据。消费输入为 `module-zero-core-template@2e9536872673a7ff1986a19e798c51684d16afe5` 的隔离副本以及已登记的 R5 沿用实包。拟以 macOS ARM64、专用 SQL Server 和两代原生 Release Host 验收，准确 SDK、共享框架、Provider 及结果随候选记录。部署的入口暴露与 Razor 运行时编译生效状态待部署方核实。CVE-2026-56158 的现代 .NET 精确产品范围为独立待核项。[安装基线](../../../../docs/maintenance/r5-public-install.md) · [CVE 范围记录](../../../../docs/maintenance/r5-public-patch-review.md#共享运行时与-cve-2026-56158)
