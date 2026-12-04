# Proposal

## Why

InterceptionDemo 已证明单次异步调用的结果及后置动作顺序。两个调用同时经过同一默认计时拦截器时，后启动的调用能否先完成、且返回值和后置动作均归到正确调用，尚缺原版与公开 R5 的对照。

## What Changes

- 在 Samples 的实际 Castle 代理探针中增加一个 INT-08 场景。让两个带不同标记的泛型异步调用重叠，先完成 B，再完成 A。
- 扩展新候选的场景清单和 README；原版与公开 R5 分别保存十一个场景的结果，并对并发调用记录可复核的先后关系。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加默认计时拦截器在两个重叠调用中隔离返回值与后置动作的消费验收要求。

## Impact

主仓 `7156523` 固定 Samples `ae599373`。变更落在 InterceptionDemo 验收探针、样例指南和主仓对照记录。原版沿用 `net8.0`／ABP `9.0.0`，R5 沿用 `net10.0`／公开 `v10.5.4` 的包组合。历史十例回执按原提交引用。
