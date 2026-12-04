# Proposal

## Why

Samples `98e9e5c9` 的回滚审计核验器在成功日志同时含有异常、或回滚日志同时含有返回值时仍退出 0。正式日志各只有一个终态，能作为修订判定的正例。

## What Changes

- 每次代理调用只接受一个调用方终态，核对事件与该次标记、返回 ID 或异常一致。
- 在普通 Samples 克隆提供四个具名离线用例，覆盖完整回执、失败审计缺行和两个方向的矛盾终态。
- 用修正版重放留存的正式输入，将四个用例交给主仓离线 CI 接入。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline`：新增回滚审计回执的离线判定要求。

## Impact

实现位于 Samples 的 `MultipleDbContextEfCoreDemo/aspnet-core/validation`，主仓维护回执索引与跨仓验收。基线为主仓 `2b23de5` 固定的 Samples `98e9e5c9`，复用公开 R5 v10.5.4 在 Default 单库的既有 SQL 证据。
