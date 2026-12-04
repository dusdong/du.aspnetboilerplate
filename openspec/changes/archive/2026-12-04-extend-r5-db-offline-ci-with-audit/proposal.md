# Proposal

## Why

双库 CI 目前只执行 DB-05 四例和 DB-07 三例。旧审计参数的四例已有离线入口，回滚审计四例将在同批 Samples 修正中交付。将四组纳入同一作业，主仓接入新 gitlink 后即可发现审计回归。

## What Changes

- 扩展现有总入口与工作流，逐名判定四组共十五例，保留已有手动与路径触发行为。
- 扩展主仓失败回归，覆盖新增组断言失败、跳过和漏跑，并检查其他组执行完整。
- 在含 A 四例的固定 Samples 上核对普通克隆结果与一次真实接入推送的托管回执。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline`：修订主仓双库离线 CI 和普通克隆复验总入口失败结果的两条要求。

## Impact

主仓修改 `eng/r5_db_offline.py`、`eng/tests/test_r5_db_offline.py` 和既有双库工作流。Samples 提供四组测试。公开包与数据库沿用已有消费结论，作业的测试阶段只需 Python。
