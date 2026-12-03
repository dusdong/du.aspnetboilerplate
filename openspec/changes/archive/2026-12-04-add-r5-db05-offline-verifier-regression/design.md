# Design

## Context

Samples `d291e7af` 的 `MultipleDbContextEfCoreDemo/aspnet-core/validation/verify-r5.py` 已提供 `verify_scenarios(probe_output, snapshots, databases, marker)`。它对探针文本和各库终态快照做判断，可在 Python 进程内直接调用。现场三种反例均只改 Course 的 `rollback-observed` 事件。

## Goals / Non-Goals

在干净 Samples 克隆中，用标准库运行四个有名称的测试。验证范围是交付脚本对输入的判定。公开包、程序集和 SQL Server 的现场证据沿用 DB-05 的独立记录。

## Decisions

1. **同一份核验逻辑。** 在验证目录内用 Python 标准库测试直接加载交付脚本。准备一份最小的构造输入，包含 Person 和 Course 的真实事件格式、两个不同库名、相应表名、成功及回滚标记和成功行的终态快照。固定期望值独立写入测试，避免用被测函数生成答案。
2. **每次只改一个条件。** 四例分别运行，有效输入核对库、实体、提交和回滚的读数。其余三例各取原输入的副本，只删除、重复或改错 Course 的事务内观测库名。独立 SQL 快照保持一致，断言实际异常来自预期阶段及对应条数或库名。
3. **用例结果与命令退出分别记录。** 三个反例在核验器因预期原因拒绝时通过，全部四例符合预期时外层测试命令退出 0。任一反例被接受、拒绝原因错误或有效输入被拒绝时，测试命令应退出非零。

## Risks / Trade-offs

复制核验条件到测试会使业务脚本的退化漏检，因此测试必须调用 Samples 实际入口使用的函数。样例指南应标明构造数据来源，离线命令只依赖跟踪文件和 Python 标准库，原 `verify-r5.py --output` 继续承担现场 SQL 验收。[四个回归场景](specs/maintenance-baseline/spec.md)
