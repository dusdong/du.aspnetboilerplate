# Tasks

## 1. 核对查询回执

- [x] 1.1 在 Samples 的 `audit_replay.py` 中关联两笔带标记的正式创建与其后的观察版 GetTasks。核对升级库、状态 200、GET 及 `/api/services/app/Task/GetTasks?State=0`。重放正式原件，以退出 0 且两笔报告逐项等于归档为准。
- [x] 1.2 加入四份单字段 HTTP 反例，分别改库名、状态为 500、方法为 POST、筛选为 State=2，保留响应正文。逐例取得非零退出和所改字段的预期、实际值。另以创建前的查询验证时序诊断，并确认既有等长错文仍点名超长标记及审计全文差异。

## 2. 独立复跑与维护决定

- [x] 2.1 在普通克隆核对受验 Samples 身份和正式原件 SHA-256，仅用 Python 标准库离线复跑正反例。保存命令、输入提交、逐例退出码、诊断和耗时，在样例指南登记可复跑入口。
- [x] 2.2 在上述回执齐备后完成 C 的 CI 评估。对照现有十九例及独立重放的输入和覆盖，记录新增覆盖、耗时、依赖和维护成本；在维护计划写明继续按需执行或另提 CI 变更的理由。

## Workflow follow-up

- 实现验收后同步本条稳定要求并归档，核对主仓接入的 Samples gitlink、复跑文档及严格校验结果。

## 验收记录

2026-12-04，主仓 `11dba80` 固定 Samples `22fdffe9`。普通克隆核对 14 份正式输入，禁网回归七例共 0.293 秒。归档两笔完全相同，六份反例分别点名预期诊断。后续轻量 CI 接入另立变更。[逐例回执](../../../../docs/validation/simpletasksystem-audit-query/replay.json) · [维护决定](../../../../docs/maintenance/du-abp-maintenance-plan.md#simpletasksystem-查询回执与补录中断接续)
