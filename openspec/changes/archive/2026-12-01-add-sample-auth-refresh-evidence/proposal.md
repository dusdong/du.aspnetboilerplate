# Proposal

## Why

SimpleTaskSystem 已在公开锁和封存双包上实测过访问令牌自然到期后的单次任务查询续期。维护者需要一条可复跑的采集入口，让主仓能用本次运行的独立摘要离线复核原件，并追溯该次查询实际用了哪份样例候选、npm 实装和生产构建。[样例双侧实测](../../../../docs/validation/samples.md#simpletasksystem-identity-会话续期实测)

## What Changes

- 使用真实样例页面、Web.Host 和隔离 SQL Server，在两种包来源上分别采集正常只读任务查询的脱敏原件。记录一次自然到期后的查询、关联的续期结果、业务重试、调用终态和资源终态。
- 主仓按所选包来源独立离线重放原件，用同次采集日志登记的 SHA-256 核对原字节，并核对实际运行输入、生产构建和浏览器实收脚本。单侧先完成时即可复核该侧，两侧均须实际采集并通过才能完成本变更验收。
- 样例回执记录实测行为及尚缺场景。AUTH-02 按既有固定适配器夹具及四格口径继续验收。样例的运行故障依旧向适配器交付 `false`。[AUTH-02 提案](../../validate-r5-angular19-auth-refresh/proposal.md) · [样例续期变更](../2026-12-01-add-sample-identity-session-refresh/proposal.md)

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加真实样例任务续期证据采集与单侧离线核验的要求。

## Impact

采集使用 Samples 的 SimpleTaskSystem Angular 消费者及 ASP.NET Core 8 Web.Host。主仓 `eng/` 负责离线核验，样例验证指南登记入口和证据。验证起点为主仓 `36c65b669825fb41315b82492f9ce7183bea104f`、Samples `e53d60895d354eb066c39d73c9e38c0c133fc69b` 和已验收的累计工作树候选。沿用 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`、上游 `Abp.* 9.1.0` 及 macOS ARM64、SQL Server 2022、Chrome for Testing 的实测组合，后续以各次实际输入和实跑结果为准。保留样例的认证行为、固定适配器和现有包版本。[维护基线](../../../specs/maintenance-baseline/spec.md) · [双包封存身份](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入)
