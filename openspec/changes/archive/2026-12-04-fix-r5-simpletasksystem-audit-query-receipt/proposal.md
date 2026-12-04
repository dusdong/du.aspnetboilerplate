# Proposal

## Why

归档回执中的两次创建确实在升级库完成，最终任务查询也返回了 200。复核 Samples `99a2f5d0` 时，仅改变该查询的数据库、状态、方法或筛选，四个副本仍得到与现场相同的通过报告。维护者需要能凭重放结果确认业务读回来自哪一次请求。

## What Changes

- 在升级审计离线入口核对两笔正式创建之后的任务查询、目标库及响应状态，再比较任务正文与独立 SQL。
- 用同一轮原件复验正常报告、四个查询字段反例及既有等长错文反例。在普通克隆记录重放成本，据此决定是否另行接入托管 CI。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `template-maintenance-package-consumption` 补足 SimpleTaskSystem 升级审计离线重放对 HTTP 查询来源、顺序与结果的要求。

## Impact

涉及 Samples 的 `SimpleTaskSystem/validation/audit_replay.py` 和复跑说明。主仓沿用已归档的公开 R5 v10.5.4、SQL Server 2022 实跑资料，负责登记回归结果及 CI 评估。
