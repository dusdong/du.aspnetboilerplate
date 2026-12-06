# Proposal

## Why

四入口离线复核已在主仓 `2b118be6` 的普通克隆覆盖候选文件后通过，原专项 4/4。直接从项目远端检出这个基点仍只能运行旧工具。还需确认接手者能从实际交付提交直接得到两份相同的报告，并且该提交的维护 CI 确实执行了新增的八项回归。[本地复核](../../../../docs/maintenance/r5-adapter-target-replay.md#复跑命令与本地结果)

## What Changes

- 按已验候选内容归档原专项并冻结交付清单，将代码、四份回执、索引、测试与文档核对到实际提交树。
- 从项目远端取得同一提交，使用仓内文件运行两种模式；按同一推送 SHA 和逐例日志验收现有维护工作流。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 在既有“维护工具 Python 全套持续核对两版适配器离线回执”要求中补充远端分发四入口工具后的验收场景。

## Impact

范围为主仓的离线工具、回执、文档和同提交 CI 证据。Samples `ca9eb2e9` 和 `3cf1c6be` 是既有回执记录的输入。本批交付使用主仓现有工作流，验收不需要还原 NuGet 包、启动样例或调整宿主信任。[分批交付与验收条件](../../../../docs/maintenance/r5-adapter-target-replay-delivery.md)
