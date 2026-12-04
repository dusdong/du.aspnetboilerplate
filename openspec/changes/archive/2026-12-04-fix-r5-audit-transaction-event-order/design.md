# Design

## Context

`MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_audit_rollback.py` 中的 `verify_call` 按日志出现次序解析观测，随后分别按名称取得事务内读数和调用方终态。双租户入口 `verify_tenant_audit.py` 也调用该函数。主仓 `03807f2` 固定 Samples `6ff76c3a`，两套正式回执均可用来对照修改前后的报告。

## Goals / Non-Goals

验收同一次调用中事务内读数与调用方终态的相对位置。每次调用使用自己的日志，间隔的普通输出和其他运行观测无需紧邻或重新排序。SQL 事实沿用既有正式运行。

## Decisions

- 在共用核验函数内使用解析后的原始位置。保留既有缺行、重复事件、矛盾终态、标记和载荷诊断，为唯一且内容正确但次序颠倒的输入增加具体诊断。行序能直接重放，无需引入时钟或跨文件的全局顺序。
- 沿用 `test_audit_rollback.py` 的完整夹具。成功组只交换事务内读数与返回，回滚组只交换事务内读数与异常，分别命名为 `test_commit_read_after_return` 和 `test_rollback_read_after_exception`。在已有完整正例中夹入普通运行记录，保留原四例的判定。
- 从 Samples 的 `MultipleDbContextEfCoreDemo` 目录运行 `python3 -E -S -B aspnet-core/validation/test_audit_rollback.py -v`。两个倒序副本调用正式 CLI 时应各退出 1，六个 unittest 都命中预期时测试命令退出 0。

## Risks / Trade-offs

单租户正式运行 `run-20261204T024228Z_01a8df` 的原始日志保存在验收机，预期的两笔报告在主仓 `docs/validation/audit-rollback/sql.json`。双租户资料在 `docs/validation/tenant-audit/`，可直接从主仓检出。两套输入应各与原预期对比，观察到的倒序只在临时副本制作。B 的四组清单使用 A 交付的两个实际用例名。
