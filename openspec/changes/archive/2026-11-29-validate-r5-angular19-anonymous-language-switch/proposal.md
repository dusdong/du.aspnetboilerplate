# Proposal

## Why

TENANT-01 已在固定双包组合和全公开冻结前端上完成匿名租户往返，两侧的当前语言始终为 `en`。LANG-01 需要取得真实点击语言入口后的浏览器及后端证据，确认两份 production 前端都能在匿名宿主登录页完成英语、法语、英语的往返。[TENANT-01 实测](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#tenant-01-匿名租户切换) · [LANG-01 验收用例](../../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)

## What Changes

- 新增主仓匿名语言切换验收。每侧从独立的新 Chrome 上下文进入固定模板登录页，用页面的实际语言链接完成 `en → fr → en`。
- 按主文档核对两次重载、语言 Cookie、实发文化头、GetAll 当前语言及该文档的可见译文。用固定模板的英法资源独立校验翻译，同时确认三阶段均为匿名宿主。
- 记录两侧独立判定、跨侧比较及专用资源终态。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定 Angular 19 双包候选与全公开冻结前端的匿名宿主登录页语言往返对照。

## Impact

沿用 `module-zero-core-template` `2e9536872673a7ff1986a19e798c51684d16afe5`、Angular `19.2.1`、封存的 `abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0` 双包 production 及对应的全公开冻结 production。共用公开 `v10.5.2` Web.Host、标准 Migrator 和本轮专用 SQL Server 新库，计划在 macOS ARM64 和 Chrome 上运行。正式验收需重新核对实际输入、运行身份及宿主语言种子。交付范围为主仓验收入口、定向回归和结果文档，结论限于该固定组合的匿名宿主语言往返。[双包输入](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入) · [公开冻结前端](../../../../docs/maintenance/r5-public-angular-rebuild.md#准备和离线核验)
