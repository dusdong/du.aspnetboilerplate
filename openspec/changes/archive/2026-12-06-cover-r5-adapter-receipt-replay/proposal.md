# Proposal

## Why

12 月 6 日的归档证明，普通克隆能离线重放两版适配器的维护机回执，并能识别缺件和换版。主仓的维护工具 Python 全套尚未调用这条命令。将来即使漏掉一个版本或把原还原失败报成通过，全套检查也可能照常通过。

## What Changes

- 在现有 `eng/tests/test_*.py` 自动发现范围内增加对正式重放命令的回归。完整材料核对两版各自的来源、阶段和判据，异常材料核对退出码及诊断位置。
- 用现有的本地全套和实施提交触发的维护工具工作流验收，分别保留结果。[重放交接](../../../../docs/maintenance/r5-adapter-receipt-handoff.md) · [维护工具工作流](../../../../.github/workflows/verify-maintenance-python.yml)

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 为主仓 Python 全套增加适配器回执重放的持续验证要求。

## Impact

实施涉及主仓测试与验收记录。输入是经典框架公开适配器 `10.5.4`、`10.5.2` 已归档的脱敏回执。子模块、公开包和采用方宿主均沿用各自的维护记录。现场严格还原仍由[原专项](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)承接。
