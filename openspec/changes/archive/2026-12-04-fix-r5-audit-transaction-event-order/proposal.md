# Proposal

## Why

在 Samples `6ff76c3a` 的双租户 B 回滚日志中对调事务内读数与调用方异常两行，核验仍退出 0，并生成与正式原件相同的报告。单租户与双租户验收共用这段逻辑，二者都需要分辨调用结束前取得的读数。

## What Changes

- 同次调用的事务内读数必须先于唯一的调用方返回或异常，沿用现有的身份、业务结果与 SQL 判定。
- 给回滚审计离线组增加成功、回滚各一个倒序反例，原有四例与新增两例可在普通 Samples 克隆中执行。
- 用修订版独立重放一套单租户和一套双租户正式原件，向主仓 CI 提供受验提交及六个具名用例。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 中的回滚审计离线判定要求增加事件先后检查。

## Impact

范围为 Samples 的 `MultipleDbContextEfCoreDemo` 回执核验器、离线测试和说明，以及主仓样例验收记录。基线为主仓 `03807f2`、Samples `6ff76c3a`。本次使用已有公开 R5 v10.5.4 的 SQL 与探针原件。
