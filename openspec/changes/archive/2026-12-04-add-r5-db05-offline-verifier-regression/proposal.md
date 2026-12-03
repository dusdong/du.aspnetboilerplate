# Proposal

## Why

DB-05 已在真实 SQL Server 上验收，现场还重放过事务内读数缺失、重复和错库的三个反例。这些回放输入只在验收机保存。维护者修改核验脚本时，需要能在普通 Samples 克隆中快速识别判定逻辑退化。

## What Changes

- 在 Samples 双库样例中添加标准库 Python 回归。以一组最小有效输入驱动交付版核验函数，再分别改变 Course 的一个事务内观察条件。
- 在 Samples README 提供离线命令，在主仓样例页分别指向随仓回归与原 SQL 验收。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加普通 Samples 克隆离线复验 DB-05 核验器的要求。

## Impact

基线为主仓 `afc0004` 和 Samples `d291e7af`。变更落在 Samples 验证目录和指南，主仓接续验收记录与 gitlink。输入采用构造回执，对应的现场消费基线为公开 `v10.5.4`。此项可独立于 DB-07 实施。
