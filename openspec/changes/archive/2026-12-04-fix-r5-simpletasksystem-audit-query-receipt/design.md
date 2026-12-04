# Design

## Context

[归档 HTTP](../../../../docs/validation/simpletasksystem-upgraded-audit/http.json) 同时记录了登录、长度校准、两笔带标记的正式创建及最终任务查询。Samples `99a2f5d0` 的 [audit_replay.py](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/audit_replay.py) 根据观察模式和路径中的 `GetTasks?` 取最后一份响应，随后核对任务与 SQL。保留正确的响应正文就能掩盖查询字段错误。

## Goals / Non-Goals

让正式报告可以追溯到两笔创建之后、在该升级库成功执行的全部任务查询。本次交付为 Python 标准库离线校验、回归及 CI 评估。现场 SQL 原件继续作为固定输入。

## Decisions

- 先从本轮 SQL 快照取得目标数据库，从 HTTP 序列定位两笔已成功的带标记创建，再检查承担读回证明的观察版查询。按 HTTP 记录位置判断先后，不依赖时钟。校准记录、登录记录、较早的查询均不能代替该回执。
- 分别核对数据库、HTTP 状态、方法、路径和任务筛选。合法值为本轮目标库、200、GET 及 `/api/services/app/Task/GetTasks?State=0`。在比较任务正文前报告具体不符字段及预期、实际值。原有任务、实测服务端原文、SQL 审计参数及归属检查继续执行。
- 在普通克隆核对 Samples 版本和正式输入的 SHA-256。四份 HTTP 工作副本各只改变一个字段，各自使用正式 SQL 执行业务核验；另将唯一一次正式查询移到第二笔创建前，覆盖时序。沿用原有 `--sql` 错文副本检验 SQL 诊断。报告及诊断分别与[正式报告](../../../../docs/validation/simpletasksystem-upgraded-audit/report.json)和预期比较。
- A 验收后记录离线命令、耗时、依赖及现有十九例覆盖差异，给出继续按需运行或另提轻量 CI 的理由。工作流改动单独排期。

## Risks / Trade-offs

若只校验工作副本的文件摘要，内容错误不会抵达业务核验器。先核对原件，再对副本运行同一个业务入口并核对具体诊断，可区分输入损坏和查询来源错误。
