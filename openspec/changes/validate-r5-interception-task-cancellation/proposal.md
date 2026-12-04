# Proposal

## Why

Samples `c4765361` 已对默认计时拦截器的成功、异常和重叠调用完成十一例对照。目标异步任务被取消时，调用方何时观察到取消、还能否辨认同一令牌，尚无两种公开消费组合的回执。

## What Changes

- 在既有 Castle 探针中为 `Task` 和 `Task<int>` 各增加一个 INT-06 场景，观察后置动作与目标取消的先后、代理终态、调用方异常和成功计时次数。
- 在同一候选上先实测原版，再对照 R5，登记各组十三个场景与可观察差异。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加默认计时拦截器传播目标任务取消的消费验收要求。

## Impact

涉及 Samples 的 InterceptionDemo 探针、README 和主仓验收记录。规划基线为主仓 `2521e31`、Samples `c4765361`。组合为 `net8.0`／ABP `9.0.0` 和 `net10.0`／公开 R5 `v10.5.4`。探针使用现有无参业务接口。
