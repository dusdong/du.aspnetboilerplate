# Proposal

## Why

主仓 `2b118be6` 已交付适配器在指定 macOS 宿主上的四次严格还原失败记录和代表包诊断。现有离线命令可核对较早的两份维护机回执，输出保留当时“目标宿主待指定”的事实。接手者可以从文档查到后续决定，而逐入口重算仍依赖取证机 Git 目录的原件。[维护机回执](../../../../validation/automapper/adapter-receipts/README.md) · [指定目标的分版决定](../../../../docs/maintenance/r5-adapter-strict-restore.md#指定目标的分版维护决定)

## What Changes

- 为两个版本分别交付可复算的脱敏材料，关联原日志行号、原始 SHA-256、诊断明细和原生退出状态。
- 给现有入口增加显式目标宿主模式。接手者在普通克隆中离线重算四个入口的包版本、签名角色和诊断差异，能看出哪一步失败、哪些业务未运行、什么变化值得重新还原。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 增加普通克隆离线核对指定目标宿主四次回执的要求，复用已有维护机回执规范与 SHA-256 校验方法。

## Impact

拟改动主仓回执资料、Python 工具、对应测试和操作说明。消费身份为两版冻结单根消费者、Samples `ca9eb2e9` 的常规 Web.Host 和 `3cf1c6be` 的 InterceptionProbe。本次交付范围是历史结果复核，两版包侧决定仍按现场证据登记。[工作安排](../../../../docs/maintenance/r5-adapter-target-replay.md)
