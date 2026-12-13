# Proposal

## Why

[版本线变更](../2026-12-13-align-framework-runtime-version-lines/tasks.md) 4.1 已完成公开消费。私有 AbpZeroTemplate 是 4.2 首个具名应用。试用前的 Du 批次仍锁定 10.5.x，历史 Source 及 Samples 回执无法回答升级后旧 Host 能否继续读到两代写入。

## What Changes

- 为公开签后的 `10.6.0-preview.1` 设计独立私有批次，在隔离的 `net10.0` Web.Host 和 Migrator 验证纯包闭包、实载和业务。
- 增加同租户跨代写入、原库回切和指定备份异库恢复验收。保持 Source 与 Aspire 三组合对照，向父变更提交脱敏应用回执。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `zero-binary-consumption` 让两个同为 21 包的批次可区分、可拒绝混用并能追溯公开底座。
- `zero-template-runtime` 让采用方区分原库保写回切与备份时间点恢复。

## Impact

涉及经典子仓 `aspnetboilerplate` 的私用制包、私有模板及主仓取件与验收记录。以 macOS ARM64 为首验环境，实际 SDK、SQL Server、Redis、精确批号及可恢复旧件见[应用回执](application-receipt.md)。生产仍用 `v10.5.4`。不外发、不部署，不改变公开模板、AbpCore、Plastic 产品、Utilities 或 Angular。版本决定留给父 4.2。见[试用指南](../../../../docs/maintenance/zero-framework-10.6-trial.md)。
