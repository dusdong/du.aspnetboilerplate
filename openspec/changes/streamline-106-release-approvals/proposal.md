# Proposal

## Why

10.6 逐件发行时，维护者可能反复回答同一个外部在途问题，也可能把登录成功误作发送许可。第 9–12 件提供两组主符配对样本，可以检验能减少哪些中断，哪些决定必须等到新证据出现。

## What Changes

- P0 先按原定稿处理 HangFire 主符。机器重查动态事实，维护者在限定窗口内只声明一次外部在途与独占情况。同一时点可作出的决定合并询问、分别留证。
- 每件仍独立核准仅登录和登录后预检。取得底稿后另批本件实际摘要及动作，关闭后才评下一件。沿用[单件入口](../../../docs/maintenance/106-stable-publishing.md)与[操作提示](../../../docs/maintenance/106-release-approvals.md)。
- P1 以 MailKit 同类对照，分别衡量中断、许可、运行与实际用时。省去独立仅登录只作无写隔离比较，后续版本另由[新批 P4](../define-dual-release-paths/design.md#p4-新批正式接入准备)规划。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加 10.6 普通组件窗口声明复用、逐件询问时序和效果验收要求。沿用现有预检、续验、公开消费与关闭判据。

## Impact

范围限经典框架子模块提供的 `Du.Abp.HangFire.AspNetCore`、`Du.Abp.MailKit` 各 `0.2.0` 主包及符号，复核 `Du.Abp 10.6.0` 及实际传递依赖。使用独立 `net10.0` 纯包消费者。正式基线须当次核实原账前缀、执行提交、生产和执行指针、账户策略与权限。

本提案不改子模块、依赖、包、工作流、命令、回执或账本格式，不授权外部操作，不关闭[正式发行 3.2](../prepare-106-stable-publishing/tasks.md)。
