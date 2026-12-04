# Tasks

A、B 可从 Samples `581ccb54` 并行开始。C 使用合并两项成果后的同一候选。

## 1. A · 修正 Samples 汇总函数

- [x] 1.1 在 `verify-r5.py` 的 `verify_tenant_roles` 中按本轮创建、更新与会话观测核对三方 `list` 和两租户 `read-own` 的身份、操作与可见角色。用保留 B 本方读回、仅缺 B 首次列表的副本，确认错误定位到租户 B 的 `list`。
- [x] 1.2 逐阶段以业务事件核对目标库中三条 SQL 角色行的 ID、归属、名称和显示名。用只缺 `after-b-to-a` 中 B 角色行的副本，确认错误指出阶段及本轮 B 角色 ID 或标记。完整输入应保留原有报告字段和业务值。

## 2. B · 交付可在普通克隆运行的回归

- [x] 2.1 在 Samples 验证目录加入独立标准库测试，用完整构造输入和两个单处删减副本调用交付函数。用相同测试对照 `581ccb54` 与修正版，记录旧版接受两份缺损输入、修正版三例均得到预期结果。将离线命令、Python 前提和诊断含义写入样例 README。

## 3. C · 在最终候选复验并交接

- [x] 3.1 在干净 Samples 克隆复跑 DB-07 三例和 DB-05 四例，记录候选身份、逐例结果及退出码。用同一候选重放 `run-20261203T224430Z_df83fb` 完整原件及两个内存副本，核对完整角色报告与历史值一致、两个副本分别因目标缺证失败。若改动 Probe 调用、SQL 采集或回执格式，再按指南在专用 SQL Server 复跑受影响入口。
- [x] 3.2 在主仓样例页登记修正前后判定、原件重放及公开复跑入口，核对样例源码与受验候选。按 Git 交付授权先交付 Samples，从登记远端独立取回并核对，再接入主仓 gitlink，用 `git ls-tree` 回读实际指向。

## 验收记录

- 1.1、1.2 完整原件与历史报告九字段一致。只删 B 列表的副本报告 `DB-07 B/list 缺少 db07-visible 回执。`，只删末阶段 B 角色行的副本报告 `DB-07 after-b-to-a 的 SQL 缺少本轮角色 ID 6。`。两份副本分别核对单处变化、完成事件和两库独立终态快照。
- 2.1 同一组 DB-07 用例对照 Samples `581ccb54` 和修正版，基线完整用例通过，两个缺损用例均失败，退出 `1`。修正版三例全部通过，退出 `0`。[固定版 Samples README](https://github.com/dusdong/aspnetboilerplate-samples/blob/ae599373088dd3d37b13f6d1d07e98012f087601/MultipleDbContextEfCoreDemo/README.md#db-07-回执离线回归)
- 3.1 同一干净候选的 DB-07 三例和 DB-05 四例逐名通过，命令各退出 `0`。候选在两库历史终态快照上重放完整原件及两个单点缺损，命令退出 `0`。现场 Probe 与 SQL 采集文件逐字节核对通过。[样例验收与复跑](../../../../docs/validation/samples.md#db-07-核验器离线回归)
- 3.2 Samples 已交付 `ae599373088dd3d37b13f6d1d07e98012f087601`，从登记远端独立克隆并核对候选树 `df3cd0bbef769fbb487f932ece411e679d7115f1` 及三个文件摘要。公开克隆复跑的 DB-07 三例、DB-05 四例和原件重放均通过。主仓接入时通过 `git ls-tree` 回读索引树，Samples gitlink 指向该公开提交。按 Samples 提交查询到零次 Actions 运行。[Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/ae599373088dd3d37b13f6d1d07e98012f087601)
- 从远端 `main` 取回主仓 `e0491976bdf0ce8a152ca79fc5bcebb9e97ace5e`，用 `git ls-tree` 确认 Samples gitlink 指向 `ae599373088dd3d37b13f6d1d07e98012f087601`。推送作业 `verify-maintenance-python` 实际检出同一主仓提交，CONF-01 定向 49/49、维护工具 Python 全套 407/407，作业通过。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/e0491976bdf0ce8a152ca79fc5bcebb9e97ace5e) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47233193425/job/144705356954)

## Workflow follow-up

- 已同步 `maintenance-baseline` 的一条要求及三个场景，归档并核对文档入口。[稳定规范](../../../specs/maintenance-baseline/spec.md#requirement-普通-samples-克隆可离线核验-db-07-角色回执的完整性)
