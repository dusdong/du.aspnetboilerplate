# Proposal

## Why

主仓协调提交 `dbde3ccc` 的三个推送作业有两个通过，R0 的缓存到期用例在第 158 行失败。现有规范能追溯单次运行，但发行维护者还需要核对原失败、同提交复跑及定向诊断之间的证据归属。[首轮运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867812)

## What Changes

- 按工作流运行、attempt、作业、主仓和固定框架提交登记两次实测，保留原失败、各自的工件摘要及三套测试结果。
- 一次获授权的原作业复跑结束后，按通过、同断言再现、不同失败或缺证分别交回结论。需要定向诊断时，使用固定源码的隔离副本记录读缓存与到期时序。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 增加同提交多次 R0 复验的证据归属和结果解释。

## Impact

主仓负责证据、复核和发行交接。R0 实际框架输入为 `6c4580c5`；`Du.AutoMapper 14.0.2` 的生产输入为 `c83883c9`，支持范围为直接引用引擎。继续沿用现有工作流和冻结包。本变更的交付是可复核的 CI 处置记录，真实发包沿用[独立发行任务](../2026-12-06-publish-r5-standalone-mapper-release/tasks.md)。
