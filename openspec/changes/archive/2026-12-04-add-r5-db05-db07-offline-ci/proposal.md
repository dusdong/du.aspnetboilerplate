# Proposal

## Why

Samples 已交付 DB-05 四例和 DB-07 三例离线核验。主仓接入新的 Samples 提交时，维护工具 CI 运行主仓 Python 套件，维护者还需单独确认这七例在新 gitlink 上的结果。

## What Changes

- 主仓增加独立的 GitHub Actions 入口，支持手动运行及 `main` 接入新 Samples gitlink 时自动运行。
- 按事件提交取得 Samples，执行现有 README 的两条命令，分别记录逐例结果与退出状态。首次手动及首次自动作业各保留真实回执。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加在托管 CI 上按主仓 gitlink 复验双库离线用例的要求。

## Impact

规划基线为主仓 `7156523`、Samples `ae599373`。涉及主仓工作流与样例验收页，测试来自固定 Samples 中的 MultipleDbContextEfCoreDemo。七例使用 Python 标准库，SQL 现场验收和公开包发行各自沿用原入口。
