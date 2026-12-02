# Proposal

## Why

应用视图保护的正式候选 `Du.Abp.AspNetCore 10.5.2` 已冻结，本地待发验收和主仓生产指针接入已经完成。普通消费者从 nuget.org 采用该包前，还需要建立本批的单件发行入口，取得仓库签后实物、公开符号和真实公开源消费回执。[正式发包准备](../../../../docs/maintenance/r5-app-view-protection.md#正式发包准备) · [本地交接任务](../2026-12-02-prepare-r5-aspnetcore-app-view-release/tasks.md)

## What Changes

- 沿用已验收的一对主包与符号包、两个目标和十二个公开沿用包，增加本批发行入口、直接依赖放行、同名占用核对和按件续作。映射补丁的发布与复核继续使用原批次。
- 取得相应授权后交付新工作流，核实发布身份、专用 Trusted Publishing 范围和 `nuget-r5` 环境，回读最终 `main` 提交的三项生产 gitlink 和仅登录运行。拟议附注 tag `v10.5.3` 的提交目标单独核定。
- 按各步授权核对附注 tag 和草稿附件，上传冻结主包，完成匿名下载、验签和成员对账后上传符号包，回读 `net9.0`、`net10.0` 的真实公开 PDB。
- 用签后组合验证四入口、正常视图及既有业务，复验公开固定指南的独立新装。公开发行将关联实际支持范围、两条历史回退的宿主保护和校验附件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `public-package-release` 明确各发行批次的上传件、草稿附件、符号目标和公开消费条件，增加应用视图保护单包发行的可核对行为。

## Impact

主仓负责工作流、发布者入口、公开源消费者验收和发行说明。框架子仓提供已冻结的单包，AutoMapper 与 AutoMapper.Collection 生产指针随准确主仓提交核对。公开消费采用模板 `2e9536872673a7ff1986a19e798c51684d16afe5`、隔离 SQL Server 和登记的冻结 Angular 实物。新装目标为 `net10.0`，`net9.0` 用于存量同库接续，最终支持范围以本批实测为准。AUTH-02、ERROR-01、Samples 和部署分别沿其维护入口推进。[应用视图保护指南](../../../../docs/maintenance/r5-app-view-protection.md) · [公开安装草案](https://github.com/dusdong/du.aspnetboilerplate/blob/791a6d46ff82c5de304ff132a396f456f82fd998/docs/maintenance/r5-public-install.md#应用视图保护单包安装草案)
