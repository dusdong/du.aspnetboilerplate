# Proposal

## Why

提交 `03807f2` 的双库 CI 已按名核对十五例。主仓同时保存了双租户 SQL 验收的 13 份原件、摘要和四笔预期报告，可在每次接入 Samples 时用当前核验器直接重放。

## What Changes

- 将 A 新增的两例纳入现有四组总入口与失败回归，使普通克隆和托管作业均逐名核对十七例。
- 在同一工作流独立执行原件重放，校验文件身份、四笔正确结果和错归属反例的具体诊断。
- 将原件、摘要与重放入口纳入路径触发，在一次真实 gitlink 推送中核对主子仓身份与两项结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 修订双库 CI 和总入口失败回归的用例数，并增加双租户原件在普通克隆及 CI 中重放的要求。

## Impact

主仓涉及 `eng/r5_db_offline.py`、维护测试、双库工作流及样例指南。原件由主仓持有，核验器由 gitlink 固定的 Samples 提供。测试与重放只需 Python 标准库，旧 SQL 验收的输入提交可以与本次核验器提交分别追溯。
