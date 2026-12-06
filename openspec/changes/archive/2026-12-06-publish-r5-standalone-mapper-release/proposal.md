# Proposal

## Why

旧映射发行工作流绑定 `v10.5.2` 的六个上传件。独立引擎批次只需一份主包和一份符号包，消费者需要从公开源验证取得的稳定版及其修复范围。[范围评估与签后要求](../../../../docs/maintenance/r5-mapper-4604-release-scope.md#正式制包与签后验证)

## What Changes

- 为独立引擎准备专属批次输入及逐件放行条件，复用既有发布和中断续作机制。先离线演练，再按授权使用正式冻结输入。
- 签后以匿名下载的主包和公开 PDB 核对生产来源，并用公开源验证 #4604 及旧闭包回退，发布供直接引用者使用的固定说明。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加独立引擎两件归档的发行、签后复验与公开消费场景。

## Impact

首批已定为直接引用 `Du.AutoMapper 14.0.2`，AutoMapper 子仓生产提交为 `c83883c9`，主包与符号包已本地待发。主仓已验收正式工作流和公开源消费命令，入口准备 5/5 已在本地归档。本变更负责 Git 身份复核、获授权的真实发布及签后结果。现有公开 Collection、适配器和应用继续按原闭包维护。[发行入口准备归档](../2026-12-05-prepare-r5-mapper-public-entrypoints/tasks.md) · [冻结交接](../../../../docs/maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验)
