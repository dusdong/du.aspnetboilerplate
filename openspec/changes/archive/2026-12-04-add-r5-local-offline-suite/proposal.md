# Proposal

## Why

主仓 `9b7ef36` 固定 Samples `ca9eb2e9`。托管作业已经汇总六项离线检查，普通克隆中却要跨工作目录执行八条业务命令。只运行旧指南中的 `handoff` 和反例命令，会漏掉已归档的六个等值正例。

## What Changes

- 在主仓提供一条本地离线命令，从当前主仓提交核对 Samples 身份，然后执行托管作业使用的六项检查，给出逐项结果和总退出码。
- 在公共输入错误或单项业务失败的隔离克隆中核对诊断、实际执行范围和退出状态。用同一提交的普通克隆、推送和手动作业对照正常结果。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 新增普通克隆一次复跑六项离线检查的要求。沿用现有各项判定、托管作业和验收原件。

## Impact

交付范围为主仓的本地命令、双库离线工作流的推送路径及复跑指南。消费样例为固定 Samples 中的 `MultipleDbContextEfCoreDemo` 与 `SimpleTaskSystem`。使用 Git、Python 标准库和随仓材料，沿用既有 gitlink 与公开包版本。
