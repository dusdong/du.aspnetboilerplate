# Design

## Context

Samples `ae599373` 的 MultipleDbContextEfCoreDemo 已提供两个标准库测试脚本。主仓维护工具 CI 和 SimpleTaskSystem 手动构建分别有自己的结果与触发条件。新作业复用主仓已有的检出、只读权限及 Python 设置方式。

## Goals / Non-Goals

让维护者从一条 GitHub Actions 运行记录判断某次主仓接入的 Samples 是否通过两组离线回归。测试只需 Python 和仓内构造的回执。SQL Server 的现场实测继续由样例指南记录。

## Decisions

1. 使用独立工作流，允许 `workflow_dispatch`，并监听 `main` 上路径为 `aspnetboilerplate-samples` 的 push。该路径是主仓树中的 gitlink。作业按事件 SHA 检出主仓，从该提交的 `git ls-tree` 核对模式 `160000` 和对象 ID，仅初始化指定子模块，再比对实际 Samples HEAD；身份核对通过后才运行测试。
2. 在固定样例的 `MultipleDbContextEfCoreDemo` 目录执行 README 的 `python3 -B aspnet-core/validation/test_db05_verifier.py -v` 和 `python3 -B aspnet-core/validation/test_db07_verifier.py -v`。分别保留含标准错误的逐例输出和真实退出码，按现有四个、三个用例名核对各出现一次且结果均为 `ok`。输入就绪后两组均执行，即使第一组失败也记录第二组结果。
3. 汇总输出事件、主仓期望及实际 SHA、Samples gitlink 及实际 SHA、各组结果和最终状态。用临时输入验证缺项、跳过或测试失败会使作业判定失败。首次手动运行与首次真实 gitlink push 分别登记运行链接、事件和结果；自动回执取自下一次合适的样例接入。

## Risks / Trade-offs

`unittest` 遇到跳过或少发现用例时仍可能退出零，管道末端的日志命令也可能掩盖原退出码。因此组合判定依赖逐名输出及两组实际进程状态。GitHub 取件失败标记为输入失败，并注明测试未执行，便于区别于核验器回归。
