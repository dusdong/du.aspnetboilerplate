# Proposal

## Why

DB-07 已在公开 R5 包上验证共享 Default 库的角色隔离。收尾时，维护者分别从通过轮回执中删除租户 B 的列表观测、最后阶段 SQL 中属于 B 的角色行，Samples 的汇总函数仍接受了两个副本。维护者需要在普通克隆中复验这两类缺证，并能从失败原因找到缺少的观测。[审查记录](../../../../docs/validation/samples.md#收尾审查与回执完整性)

## What Changes

- 在 DB-07 正常验收使用的汇总函数内，按本轮身份、操作和角色核对业务观测与四阶段 SQL。缺证时终止汇总并给出可定位的原因。
- 在 Samples 加入三例 Python 标准库回归。从一个完整输入分别构造两个缺损副本，使用相同的完成事件和外部 SQL 快照。
- 用留存的 DB-07 通过轮原件复验最终候选，同一组合复跑 DB-05 离线四例，样例指南和主仓记录分别给出日常回归与原件验证结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加普通 Samples 克隆离线判定 DB-07 回执完整性的要求。现场角色隔离沿用 [`core-package-consumption` 的既有要求](../../../specs/core-package-consumption/spec.md#requirement-r5-双库样例可验证共享-default-库角色的租户隔离)。

## Impact

主仓 `8270336` 固定 Samples `581ccb54`。本次对象是 `MultipleDbContextEfCoreDemo` 的 Python 验收脚本、随仓测试和指南。现场输入沿用该样例在公开 R5 `v10.5.4` 组合上的 SQL Server 回执，源码与包身份见[样例验收页](../../../../docs/validation/samples.md#公开包源码和数据库输入)。
