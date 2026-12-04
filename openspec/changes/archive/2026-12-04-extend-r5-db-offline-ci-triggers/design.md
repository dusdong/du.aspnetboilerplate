# Design

## Context

主仓 `2521e31` 的 `.github/workflows/verify-r5-db-offline.yml` 仅按 `main` 上的 Samples gitlink 过滤推送。作业从事件树取件并调用 `eng/r5_db_offline.py`。该入口逐名判定 DB-05 四例与 DB-07 三例，并分别保存两个子进程的输出和退出码。主仓维护工具全套从 `eng/tests/test_*.py` 发现测试，普通克隆也能运行。

## Goals / Non-Goals

把两种主仓文件的变更接入现有七例检查，同时使维护者能在普通主仓克隆中复验三种失败判定。SQL Server 事务和租户业务实测继续由各自的样例入口提供。

## Decisions

1. 在现有 `push.paths` 中明确列出 gitlink、工作流文件和判定脚本，沿用 `workflow_dispatch` 及 `branches: [main]`。保留按事件检出、只读权限和两组结果汇总。
2. 在主仓标准库测试中用临时目录提供两份可执行的最小 unittest 输入，沿用正式命令所需的样例相对路径与约定用例名。调用仓内真实 `eng/r5_db_offline.py`，捕获总进程及子进程结果。三次分别让一个 DB-05 用例断言失败、跳过、因改名而漏跑。每轮都核对 DB-07 的三个名称各通过一次。正式七例继续从固定的 Samples 提交运行。
3. A 的交付推送与后续 Samples 接入分开。核对触发推送的 before、after 两棵树中 gitlink 相同，变更路径含工作流或脚本，作业事件为 `push`，实际主仓 HEAD 等于 after、实际 Samples HEAD 等于 gitlink。登记运行链接、两个提交和两组逐例结果即可证明新增触发路径生效。本批已有的手动与更新 gitlink 回执可直接引用。

## Risks / Trade-offs

unittest 在跳过或漏跑时仍可能退出零，总退出码也无法说明 DB-07 是否继续执行。断言同时检查诊断中的具体测试名、两组的状态和总退出码。推送若同时更新 gitlink，只能作为原触发路径的证据。
