# Proposal

## Why

`Du.AutoMapper 14.0.2` 的稳定双包已冻结。C 批通过了模拟发行，D 批通过了本地源消费，但现有发行队列和消费命令尚不能直接承担这两个入口的公开验收。[D 批交接](../../../../docs/maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验)

## What Changes

- 让主仓真实工作流及其命令能识别本批两件冻结归档。用该入口在无远端写入的条件下验证逐件放行和中断续查。
- 在已有直接消费者上提供仅用 nuget.org 的验收方式。用已公开的旧版验证来源与实载判定，为签后稳定版保留完整的升级、回退与异常断言。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加独立引擎正式上传入口、公开源消费入口在首次上传前可验证的行为，以及准备回执与签后实测各自的验收条件。

## Impact

工作在主仓的发行工作流、批次校验和直接消费者内完成。使用 D 批冻结件及 AutoMapper 生产提交 `c83883c9`，沿用旧六件发行与本地候选调用方式。真实 Git 交付、OIDC、上传、符号读回和签后业务验收由[公开发行变更](../2026-12-06-publish-r5-standalone-mapper-release/tasks.md)承接。
