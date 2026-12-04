# Proposal

## Why

默认计时拦截器已有原版与公开 R5 双侧十五例，现有探针服务显式禁用了工作单元。应用服务同时启用两者时，调用方应能观察到正确的返回值或异常，也应能确认工作单元已正确结束。

## What Changes

- 新增专用 Castle 代理服务，在异步成功与目标异常两条路径观察工作单元事件、后置动作及调用方终态。
- 在同一候选分别运行原版和公开 R5，并保留原十五个场景。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加默认计时和工作单元共同生效的异步调用要求。

## Impact

涉及 Samples `InterceptionDemo` 探针、README 及主仓验收记录。基线为 `85c74c5` / `d4e6c6c0`，比较 `net8.0` / ABP `9.0.0` 与 `net10.0` / 公开 R5 `v10.5.4`。工作单元结论限于实载实现及生命周期。
