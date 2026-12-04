# Proposal

## Why

在归档主仓 `b8eb9dc`、Samples `ca9eb2e9` 上，只在进程内移除“等值正例”，总命令实际执行七条业务命令，仍报告六项通过并退出 0。保留该标签，把它指向 `handoff` 时实际执行八条命令，其中 `handoff` 执行两次，仍退出 0。

## What Changes

- 在六项业务结果之外，按独立的预期核对八个实际业务入口、必要参数、工作目录及执行次数。缺项或重复替代时报告受影响的组和具体差异，总命令退出 1。
- 将正常、漏跑、同标签重复替代三种调度的回归接入已有维护 Python 全套，并用固定 Samples 的普通克隆、同一提交的推送与手动作业验收。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 补充“普通主仓克隆可用一条命令复跑六项 R5 离线检查”的执行完整性及其持续回归要求。

## Impact

涉及主仓 `eng/run_r5_offline_suite.py`、维护 Python 测试及离线复跑指南。复用已交付的八个业务入口、固定 Samples 和冻结原件。文档工作包 A 独立交付。
