# Proposal

## Why

主仓 `2521e31` 的双库离线 CI 已验证手动运行和更新 Samples gitlink 后的推送。只改主仓工作流或逐例判定脚本时，当前路径过滤不会运行这七例。DB-05 失败、跳过、漏跑的回执目前保存在验收机，主仓全套回归需要能独立复验这些判定。

## What Changes

- 扩展现有工作流的推送路径，覆盖工作流自身和 `eng/r5_db_offline.py`。沿用原手动入口、gitlink 触发及输入身份检查。
- 将三种反例纳入主仓标准库回归。在 gitlink 未变化的一次真实推送上核对托管作业是否按新规则执行。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 扩展按事件 gitlink 运行双库离线回归的要求。

## Impact

涉及主仓的工作流、`eng/tests` 与样例验收页。公开样例基线为 `c4765361` 的 MultipleDbContextEfCoreDemo，正例沿用 DB-05 四例与 DB-07 三例。
