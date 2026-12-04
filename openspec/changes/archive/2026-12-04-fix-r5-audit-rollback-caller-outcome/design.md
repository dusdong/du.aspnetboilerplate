# Design

## Context

基线为主仓 `2b23de5`、Samples `98e9e5c9`。在 `MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_audit_rollback.py` 中，每次调用已有独立日志。核验器根据场景只读取预期的那种事件。原始 SQL 与探针日志在验收机 `.git/r5-audit-rollback/run-20261204T024228Z_01a8df/`，主仓公开了[对应 SQL 结果](../../../../docs/validation/audit-rollback/sql.json)。

## Goals / Non-Goals

让核验器在同一调用被同时报告为成功和失败时给出可定位的错误，同时让下游继续使用已有命令、参数和成功报告。范围是 Samples 的回执判定。

## Decisions

1. 在每次调用对应日志中收集所有 `caller-return` 和 `caller-exception`。先断言合计一次，再核对事件种类及完整载荷。先按预期种类或预期标记筛选会隐藏多余终态。沿用现有会话、事务内读数、SQL 归属和异常断言。
2. 在同目录新增 `test_audit_rollback.py`。按正式日志格式构造一套完整输入，三个反例各只改一处。测试直接调用 SQL 实跑使用的核验函数，拒绝用例核对标记及具体原因。
3. 为 B 约定四个 unittest 名称：`test_complete_receipt`、`test_missing_failure_audit`、`test_commit_with_exception`、`test_rollback_with_return`。入口拟为 `python3 -E -S -B aspnet-core/validation/test_audit_rollback.py -v`，从样例根目录运行。同名用例按各自测试组判定。

## Risks / Trade-offs

随仓夹具可能偏离实际日志。使用验收机的三份 SQL 快照与两份探针原件，经正式命令重放并比对归档 JSON 中的 `evidence.commit` 和 `evidence.rollback`。三个反例在副本上走同一命令，各应退出 1。四例 unittest 接受预期的拒绝时，总退出应为 0。此路径无需重新运行 SQL Server。
