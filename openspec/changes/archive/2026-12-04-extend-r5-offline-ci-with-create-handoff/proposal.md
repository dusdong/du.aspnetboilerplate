# Proposal

## Why

创建后中断演练已在 `22bdf03` 归档。把第三批 SQL 目录中的 `handoff.json` 及其摘要行同时移除后，指南中的两条旧检查仍退出 0，实际核对的文件已从 21 份降为 20 份。现有五项 CI 覆盖前两批恢复证据，尚未执行第三批重放和已有的恢复反例脚本。[创建后中断的现场结果](../../../../docs/validation/samples.md#恢复证据离线-ci-与创建后中断接续)

## What Changes

- 工作包 B 在普通克隆中核对第三批的冻结成员和摘要，再运行现有分支检查及三段接续重放，对照验收汇总中可由这些原件复算的字段。
- 工作包 C 扩展现有离线工作流。保留五项回归，单列第三批结果，并将恢复反例的实际执行结果纳入作业成功条件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline`：增加创建后中断归档的完整性及业务复核要求，扩展双库离线 CI 的触发路径、结果摘要和成功条件。

## Impact

主仓维护 `eng/` 的正式入口、反例、GitHub Actions 与样例指南。复用 Samples 的 `check_create_handoff.py`。原件来自主仓 `3f6da90` 固定的 Samples `ca9eb2e9` 和 SQL Server 2022 运行 `restore156a53b9e2ff`。本次交付为离线回归，使用 Git 和 Python 标准库。
