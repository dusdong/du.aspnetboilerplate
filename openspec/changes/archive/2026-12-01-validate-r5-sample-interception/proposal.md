# Proposal

## Why

`InterceptionDemo` 的默认计时拦截器已有源码和注册记录，现有样例测试未直接验证代理参与、异步执行顺序或调用方终态。需要用原版实测确定对照，再用公开 R5 包核对这些行为。

## What Changes

- 在同一固定 Samples 工作树先运行原 `net8.0`、ABP `9.0.0` 对照，再用 `net10.0` 和 R5 `v10.5.2` 的公开混合包运行同一定向入口。记录两侧实际包图、关键程序集加载来源和运行结果。
- 通过真实 `InterceptionDemoApplicationModule` 和 Castle 容器验证 `MeasureDurationWithPostAsyncActionInterceptor` 的目标选择、同步返回、`Task` 和 `Task<T>` 完成、同步和异步异常。首轮覆盖 INT-01 至 INT-05。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加 InterceptionDemo 公开包对照和默认拦截器的调用行为验收要求。

## Impact

Samples 的 `InterceptionDemo/aspnet-core` 承载定向入口和消费配置。主仓记录实测输入、差异、证据及覆盖范围。样例以原 Core 和 Application 为入口，目标发行物为 R5 公开清单中实际消费的 NuGet 包。结论以实跑环境为限。两种未注册的拦截器、INT-06 至 INT-08、数据库和 UI 留待独立验收。[样例验收计划](../../../../docs/validation/samples.md#下一轮拦截器验收计划) · [公开发行](../../../../docs/maintenance/r5-public-release.md)
