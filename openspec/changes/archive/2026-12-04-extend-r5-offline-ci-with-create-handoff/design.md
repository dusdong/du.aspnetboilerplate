# Design

## Context

主仓 `22bdf036761ff187a8500bf8c9689e0fe9bc283f` 及原件接入提交 `3f6da90e9c91869c187f89df194545f57ffbda81` 都固定 Samples `ca9eb2e994be69e8c059b85204e5412cf28227be`。现有主仓入口已能为前两批独立核对目录成员、清单成员、清单字节及文件摘要，但文件模式还会对其中每批执行相同的三阶段清单与十个反例。第三批有四份清单，并以三段 Host 的发送尝试为核心证据。[主仓恢复核验](../../../../eng/replay_r5_restore.py) · [Samples 接续分支与现场核验](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/check_create_handoff.py)

## Goals / Non-Goals

目标是让普通克隆与托管作业从同一批已归档输入复现第三段零写入，并拒绝缺件或业务证据矛盾。结论限于这次隔离演练。导出备份到第二个实例恢复另列为条件性现场任务。

## Decisions

1. **复用文件完整性校验，分别调度三阶段与四阶段重放。** 从 `3f6da90` 冻结第三批 21 个文件名和 `sql/SHA256SUMS` 的 SHA-256 `4da2e6d83ac0befd876a00a043502943473917a619bc8af15184fba875e3b3ef`。逐名比对目录和清单，再比对摘要。外层 `acceptance.json` 独立参与结果比较。前两批继续使用既有文件入口，第三批独立运行，避免将旧的三阶段假设用于新的四份清单。[第三批清单](../../../../docs/validation/simpletasksystem-after-create/sql/SHA256SUMS)
2. **调用已经在现场使用过的核验器。** 入口确认本次主仓 HEAD 的 gitlink 与 Samples HEAD 一致。先验证第三批及 `branch` 所用的不同 ID 批次输入，再用后者的快照运行 `branch`，用第三批 SQL 目录运行 `receipt`。将两个输出和原件数分别对照 `acceptance.json` 中的 `branchChecks`、`ordinaryClone`、`verifiedFiles`，报告差异字段和实际值。汇总的构建、历史兼容演练和现场清理字段按原取证记录引用。[现场汇总](../../../../docs/validation/simpletasksystem-after-create/acceptance.json)
3. **分别验证完整性与业务拒绝。** 在临时副本同时移除 `handoff.json` 及摘要行，观察正式入口在重放前失败。第三段多写反例只改 `task-attempts.json`，直接驱动正式入口所用的 `receipt` 业务核验并保留诊断；这样才能检验多写本身。另用完好原件加改错的汇总验证结果比较。自动执行既有四个反例，保留其名称和实际子命令回执。[现有四例](../../../../eng/check_r5_restore_counterexamples.py)
4. **向现有五项增加一个独立结果。** 在现有工作流加入第三批整个目录和新入口的路径过滤。第六项中分别报告第三批重放和反例，每个必需子结果都参与最终判定；实现可拆为多个工作流步骤。公共输入成功后，各项独立执行。用本地隔离输入验证新增项失败、反例退出异常与公共输入错误。真实推送和手动作业用于核对同一成功版本的事件身份、路径触发和结果。[现有工作流](../../../../.github/workflows/verify-r5-db-offline.yml)

## Risks / Trade-offs

只从待验目录读取清单会接受 20 份自洽的文件；独立的冻结成员表能指出缺少的具体文件。只比较归档报告会漏掉第三段的发送尝试；业务复核使用发送前记录、HTTP 与 SQL 共同判定。后续 gitlink 可以变化，每次验收分别登记当前核验器和归档取证版本。
