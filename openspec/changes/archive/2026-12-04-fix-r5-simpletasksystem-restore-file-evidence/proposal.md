# Proposal

## Why

固定 Samples `0c20b1f7` 的对账入口能拒绝两库共用物理路径，却接受恢复库文件清单为空或缺少日志文件的快照，两种副本都返回零项待补录。维护者需要先确认读取了独立恢复库的完整文件记录，再采用任务清单。

## What Changes

- 以备份时的 SQL 文件快照为依据，在只读对账和现场演练共用的入口核对升级库、恢复库的数据文件、日志文件及其物理路径。
- 使用既有三组快照重放正常清单，在隔离副本验证缺记录、缺路径及跨库路径重合，记录具体失败诊断。
- 与跨库任务 ID 演练共用一次 SQL 现场，分别登记本项文件核验结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加 SimpleTaskSystem 恢复对账对数据库文件证据完整性与隔离性的要求。

## Impact

涉及 Samples 的 `SimpleTaskSystem/validation/reconcile.py`、样例复跑说明和主仓回执。输入基线为主仓 `1253939`、Samples `0c20b1f7` 的固定 SQL Server 2022 演练，现有档案可直接用于离线验收。
