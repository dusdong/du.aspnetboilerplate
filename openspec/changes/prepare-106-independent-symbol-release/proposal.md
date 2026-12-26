# Proposal

## Why

`Du.Abp.OpenTelemetry 0.2.0` 的公开主包与[独立修订](../../../docs/maintenance/106-open-telemetry-revision-batch.md)匹配。原第 14 件和修订符号文件同名、摘要不同。前者不能发送，后者尚未确认公开可取。既存登记需要公开实物，现有正式入口只认原 52 件。用原意向替换来源会破坏历史绑定，也可能在中断后重复发送。

## What Changes

- 仅提议在第 13 位已核准关联修订主包后，为确需提供、可证明无历史发送疑点、无在途且未占用的 `otel-symbols` 增加独立暂存及取件方式。保留同一稳定单件工作流、放行、官方 CLI 和失败查证规则。
- 修订账本独占两键核验、实际意向、恢复与回执。沿用[既存登记设计](../archive/2026-12-26-enable-106-release-continuation/design.md)的逐件顺序引用。原序列不保存修订尝试，不改原标签、原草稿或原附件。已公开、已受理或已有意向时拒绝首次发送。
- 规定两个账本的锁顺序、中断恢复、证据校验和隔离验收。未核完第 14 位不得推进，核完只重评第 15 件。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 补充独立修订符号的单件取件、受理与顺序关联条件。依赖[稳定单件](../prepare-106-stable-publishing/proposal.md)、[既存登记](../archive/2026-12-26-enable-106-release-continuation/design.md)与[只读核验](../archive/2026-12-26-verify-106-release-readiness/proposal.md)。标准定稿仍只用原固定索引，独立修订不进入该索引。

## Impact

拟调整发行仓正式入口、修订账本读写、托管取件与隔离验收。仅涉及经典仓产出的该版 `net10.0` 符号。七个子模块源码、包版本、依赖和程序集身份不变。以纯包 .NET 10 消费者核实观测插桩、符号服务及源码。实际连续前缀、官方证明覆盖、权限与独立暂存可行性均须事前重核。

本次仅交付方案，未开放新入口或赋予任何操作权限。工程交付、官方查证、登记、暂存、登录、单件发送、恢复、关联及清理分别另批。[正式任务 3.2](../prepare-106-stable-publishing/tasks.md)保持未完成。不得据此改标签、草稿、预览锁、公开 Release、生产默认 `v10.5.4` 或部署。
