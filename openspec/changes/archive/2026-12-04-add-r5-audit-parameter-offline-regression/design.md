# Design

## Context

主仓 `221f375` 与 Samples `948320f5` 已有公开 R5 在 SQL Server 2022 历史 `nvarchar(1024)` 列上的实测。`verify_audit_parameters.py` 的 `verify(database, marker, probe, before, after)` 同时读取业务输入、返回值及独立 SQL。邻近的 `test_db05_verifier.py`、`test_db07_verifier.py` 已采用标准库 `unittest` 在普通克隆验证回执。

## Goals / Non-Goals

本项只验证上一轮成功调用的参数核验器。四例随 Samples 交付，以 Python 标准库在无网络、无数据库和无 .NET 的普通克隆运行。现有 DB-05/DB-07 托管作业的范围另行维护。

## Decisions

1. 随测试构造最小的合成探针 JSON 行和 `COLUMN|`、`ADMIN|`、`ROW|` 快照，与实跑入口使用相同格式。正例包含 1024、1025 字符的序列化文本、完整业务返回值、不同的审计行 ID 和本次标记。把已知期望写在测试中，调用实际 `verify` 检查回传的两行内容及归属。
2. 从有效输入分别生成三个独立副本。删除一行时保留两次业务返回。构造等长错文时只改超长行保留前缀中标记以外的一个 ASCII 字符，维持末尾 `...` 和 2048 字节读数。错误归属仅改一行的用户或租户，保留会话与 `ADMIN` 结果。每例检查核验器的具体拒绝理由。
3. Samples 的双库 README 给出普通克隆中的定向命令，保留四个实际用例名和退出码。主仓样例页分别链接这条离线命令和已有 SQL 实测。

## Risks / Trade-offs

若一个反例同时改变多个字段，可能触发与目标无关的断言。各反例从完整输入独立派生并核对命中原因。反例正确被拒绝时，对应用例通过。核验器错误接受时，测试命令须返回非零。
