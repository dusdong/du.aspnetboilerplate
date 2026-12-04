# Design

## Context

[现有分段演练](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/restore.py) 会重启恢复库原版 Host，按新清单调用 CreateTask，再通过 GetTasks 和独立 SQL 取回任务。AppTasks 的 [Id 列](../../../../aspnetboilerplate-samples/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.EntityFrameworkCore/Migrations/20240214111727_Added_Task_Entity.cs) 使用 SQL Server 自增值。已有终态快照中的两笔新 ID 都是 2。[升级侧](../../../../docs/validation/simpletasksystem-interrupted-restore/source-final.json) · [恢复侧](../../../../docs/validation/simpletasksystem-interrupted-restore/after.json)

## Goals / Non-Goals

验收旧任务沿用备份 ID、新任务按业务标记跨库关联这两种行为。保留已发布连续与中断演练的原命令，把 ID 空档设置限于本轮新建的隔离恢复库。SQL 按需实跑。

## Decisions

- 在现有中断演练提供可选的不同 ID 场景。独立恢复后先核实目标库名、数据库身份及文件路径，随后仅在该库推进 AppTasks 自增计数，使下一次自动分配值与升级侧已知新 ID 错开。记录准备前后自增读数和任务行，证明这一步未增加业务行；从原版 Host 创建后再查实际 ID。历史副本里的 37 仅是离线对照值。
- 复用已有两段 Host 和同一测试账号：首次只更新旧任务；独立 SQL 读到提交结果后结束 Host，重新登录并用两库新快照计算中间清单。原版 Host 按唯一待创建项执行 POST。只统计绑定恢复库的业务 HTTP 请求。
- 从新会话 GetTasks 列表按标记取出本库 ID，并从两库独立 SQL 读数取得源、目标 ID 对。分别验证每个标记恰有一条记录、旧任务保留原 ID、新 ID 确有差异、状态、描述与指派人正确。用三组快照复算清单，并与升级侧停写快照比较任务行。
- B 可先准备场景和复跑说明。正式 SQL 运行采用已通过 A 离线核验的共同 Samples 提交；将备份身份、运行标记和文件快照交给 A，用业务回执单独验收 B。

## Risks / Trade-offs

直接改写归档 JSON 只能验证对账器如何解释不同 ID。现场验收须保留自增准备记录、独立 SQL、两段脱敏 HTTP 和从目标库读回的结果；回收本轮专用 Host、容器和卷前保留复算所需资料。
