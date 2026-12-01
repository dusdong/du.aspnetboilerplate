# Proposal

## Why

SimpleTaskSystem 的 Angular 19 消费者已经能用样例 Host 登录及查询任务。需要一个可选的真实续期入口，让普通任务查询在访问令牌自然到期后仍能从样例自己的 Identity 会话恢复。

## What Changes

- 默认保留访问令牌登录。显式启用后，样例 Host 通过 Identity 登录签发独立的短期浏览器会话，Angular 通过固定适配器的公开扩展入口使用它。
- 用样例 Host、隔离 SQL Server 及两个固定 npm 组合实际验证登录、任务查询、访问令牌到期后续期、页面重载恢复和退出。验证 Host 单侧回滚时的本地退出。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加 SimpleTaskSystem 自身 Identity 会话续期的兼容场景。

## Impact

实现位于 Samples 的 SimpleTaskSystem ASP.NET Core 8 Host 与 Angular 消费者，起点为 Samples `e53d6089` 及已验收的 Angular 19 工作树。沿用 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0` 和样例的 `Abp.* 9.1.0`。适配器并发失败契约继续由既有 AUTH-02 变更跟踪。
