# Design

## Context

[现有对账函数](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/reconcile.py)被离线命令和现场补录共同调用。[备份时快照](../../../../docs/validation/simpletasksystem-interrupted-restore/backup.json)中的 `files` 来自 `sys.database_files`。本演练含一个数据文件和一个日志文件；恢复时沿用逻辑名，物理位置单独分配。基线用路径集合求交，空集合也能通过。

## Goals / Non-Goals

在生成“更新”“创建”或“一致”的判定前，证明本轮两库文件记录齐全、路径彼此分离。支持范围为已登记的 SQL Server 演练。使用实际快照里的逻辑名和物理路径，避免依赖测试机目录名或文件扩展名。

## Decisions

- 在共用对账函数中先核对备份快照具备本演练的 `ROWS` 和 `LOG` 记录，再按逻辑名、类型逐一对应升级库和恢复库。检查每项都报告了非空物理路径，再比较两库的全部路径。错误须可定位到快照及相应文件、类型或冲突路径。
- 保留现有成功清单格式及数据库身份、迁移、账号和业务行检查。基于[归档重放索引](../../../../docs/validation/simpletasksystem-interrupted-restore/replay.json)取三组实际输入，先核对原件摘要，再把反例副本直接传给正式入口，取得业务诊断。
- A 负责离线反例；A 与 B 的改动汇入同一 Samples 候选后，B 的一次现场提供本轮备份、升级和恢复快照供 A 复核。按受验提交和运行标记引用同一套原件。

## Risks / Trade-offs

- 若直接将备份与恢复侧的路径逐字比较，两库正确使用独立文件时也会失败。逻辑名和类型用于建立对应关系，物理路径用于检查两库分离。
- 只验证原件摘要会使经过修改的反例在文件层提前失败。反例回执须来自正式对账命令，并包含退出状态、具体诊断和未产出任务清单的结果。
