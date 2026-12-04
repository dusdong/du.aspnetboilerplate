# Proposal

## Why

现场汇总 `acceptance.json` 和公开离线回执 `offline-acceptance.json` 取自同一批恢复演练原件。主仓 `56ff102` 的原件与两份记录一致，但只把公开回执中的第三段写尝试从 0 改为 1，现有 `handoff` 仍退出 0，维护者无法从该次检查发现公开回执写错。

## What Changes

- 普通克隆从两批冻结输入重放，将完整输出与公开回执的 `result` 对照，并继续执行现场汇总的既有核验。
- 在已交付的第六项 CI 中执行同一检查，实际运行只改公开回执的反例，给出文件、字段、重算值和归档值。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 的创建后中断核验增加对公开离线回执的完整比对，普通克隆与托管作业共用判据。

## Impact

变更位于主仓的恢复重放入口、反例脚本、双库离线工作流及样例指南。SimpleTaskSystem 沿用主仓 `56ff102` 固定的 Samples `ca9eb2e9`。受验对象是已发布到主仓的 JSON 回执，本轮可用现存文件离线复验，无需更改组件源码、NuGet 包或 SQL 数据。
