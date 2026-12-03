# Proposal

## Why

SimpleTaskSystem 的双入口构建已经验证了两种失败：Samples 未初始化，以及只有 Web.Host 构建失败。这两次运行的原件保存在验收机上。将用例随主仓交付，维护者就能在普通克隆中判断后续修改是否误报成功，或遗漏仍应执行的 Migrator。[上轮负例与首次手动构建](../../../../docs/validation/samples.md#simpletasksystem-r5-双入口构建)

## What Changes

- 为实际构建命令增加两项离线回归，从进程退出码和逐入口阶段结果判定通过或失败。
- 让既有维护工具 Python 全套自动发现并执行两例，在样例验证指南中登记定向命令、全套入口和证据范围。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加在普通主仓克隆中离线复验上述两种失败、并随维护工具全套持续执行的要求。

## Impact

主仓的 `eng/tests/` 与样例验证文档负责交付。规划基线为主仓 `80db5dd`，其 Samples gitlink 为 `d501429f`。两例只需 Python、Git 和随仓测试材料。公开 R5 实包构建沿用手动工作流，SQL 与 Angular 业务证据沿用既有验收。
