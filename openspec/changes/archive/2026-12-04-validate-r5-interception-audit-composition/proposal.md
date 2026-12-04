# Proposal

## Why

InterceptionDemo 两侧原始代理链已列出 ABP 审计和默认计时拦截器。要判断两者共同启用后能否保持业务行为，还需要把真实审计存储收到的记录与同一次调用的返回值或异常对上。

## What Changes

- 在探针范围内启用审计，为一次成功和一次目标异常各建立独立 INT-07 场景。观察审计写入次数、服务、方法、异常和计时，并从调用方独立核对业务结果。
- 承接 INT-06 接入后的 Samples 提交及十三例清单，对同一候选执行原版与公开 R5 对照。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加默认计时拦截器与经典 ABP 审计共同生效的消费验收要求。

## Impact

涉及 Samples 的 InterceptionDemo 探针、README 及主仓验收记录。原版为 `net8.0`／ABP `9.0.0`，R5 为 `net10.0`／公开 `v10.5.4`。当前规划依据来自 `c4765361`。实施时以主仓已经接入的 INT-06 提交为起点。工作单元组合另有验收范围。
