# 核验已公开的 OpenTelemetry 修订主包

## Why

[独立修订](../../../../docs/maintenance/106-open-telemetry-revision-batch.md)的主包已公开，曾通过仓库验签、真实 Hangfire 作业和回环 OTLP 验证。该结果无法证明每个历史请求的官方归属。原有 `seal` 和 `link` 都只接受版本 1 的官方记录和完整渠道覆盖。只简化封存会让维护者在关联时再次遇到同一缺口。

## What Changes

- 为 `Du.Abp.OpenTelemetry 0.2.0` 的 `otel-main` 增加可提前运行的匿名验收及离线复读。按实际修订清单、锁、签后主包与消费原件核实交付。
- 让第 13 位的 `seal` 和 `link` 显式选择版本 2。复用已有当次核查和复取规则，新增修订身份、首次建账依据与封存绑定的分支。分别核准，分别复取。官方归属与处理终态未知时原样保留。
- 第 14 位继续按[独立符号专项](../../prepare-106-independent-symbol-release/proposal.md)分流。禁止发送修订主包、改动原附件或自动关联。

## Capabilities

### Modified Capabilities

- `public-package-release` 在[既存登记和修订引用](../../../specs/public-package-release/spec.md)上扩展可选证明，不改变版本 1 的读取和写入条件。

## Impact

限发行仓 Python 工具、测试和指南。消费范围为经典仓生产的 `net10.0` 修订主包及其真实依赖。七个子模块、NuGet 身份、程序集、原定稿、工作流和宿主均不变。以固定修订实物、CLI 原件可复核性和测试环境为实施基线。正式前缀、私有草稿和当次发布状态须操作时另核。该提案不开放真实登记、发送或生产切换。
