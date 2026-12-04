# Proposal

## Why

拦截器手动作业曾在 GitHub Contents API 读取签后材料时收到 403，改从同一固定提交直接取原始文件后通过。双库样例仍走 Contents API，两处读取同一发行材料的方式已分开。

## What Changes

- 对齐双库与拦截器公开模式的固定文件地址、摘要校验与失败时机。
- 验证两个公开入口取得相同材料，以及材料变化一字节时的拒绝行为。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加两个样例用固定原始文件取得并核验公开签后材料的要求。

## Impact

以 `221f375` / `948320f5` 为起点，修改 Samples 双库验收脚本及必要的共享配置、README。公开包仍来自 nuget.org，沿用 R5 `v10.5.4`。主仓登记输入证据，可与回滚审计 SQL 实跑共用双库回执。
