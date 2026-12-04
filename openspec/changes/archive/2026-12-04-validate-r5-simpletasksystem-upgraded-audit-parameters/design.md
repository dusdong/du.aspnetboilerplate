# Design

## Context

从主仓 `f62ef2d` 与 Samples `b7f64e3f` 出发，使用 [SimpleTaskSystem 双入口](../../../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#r5-公开包入口)。原版为 .NET 8 / ABP 9.1.0，R5 为 .NET 10 / 公开 v10.5.4。对齐迁移将 `AbpAuditLogs.Parameters` 从 `nvarchar(1024)` 扩为 `nvarchar(max)`，EF 模型上限 4096。经典 `AuditLog` 的默认参数上限为 4096，构造持久化实体时调用 `TruncateWithPostfix`。[迁移源码](../../../../aspnetboilerplate-samples/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.EntityFrameworkCore/Migrations/20261203100303_R5SqlServerModelAlignment.cs)

## Goals / Non-Goals

本次判定 SQL Server 2022 的 SimpleTaskSystem 升级库、正常授权创建入口和常用汉字。业务描述、审计原文和落库参数分别取证。既有十九例属于双库样例；扩充托管 CI 待本轮原件和复跑成本明确后决定。

## Decisions

1. **在自己的副本上验证同库升级。** 原版以短标记任务生成一条审计，独立 SQL 留存原行与列定义。R5 Migrator 在同一库运行后比较原行和迁移明细。查询 `sys.columns` 时，旧列的 `max_length` 期望为 2048 字节，新列为 -1。8192 字节是两笔新审计行的预期 `DATALENGTH(Parameters)`。
2. **记录截断前原文。** 通过正常 Host 调用 `CreateTask`；使用真实方法参数及实际 `IAuditSerializer` 调整描述填充，包含唯一标记，并将可识别的常用汉字或其完整转义放在两个边界都能保留的位置。留存该次调用在持久化前的 `AuditInfo.Parameters`（如需旁路观测，仅采集带本次标记的创建调用，并保留正常存储路径）。按无 BOM 的 UTF-16LE 字节数除以二计长。HTTP JSON、DTO 描述和截断后的 SQL 全文都不能单独给出这个原文。
3. **交叉核实业务和审计。** 创建前按两个标记查零行。创建后经 `GetTasks` 和独立 SQL 按标记读回 `AppTasks` 全文、ID 和指派人。用同一会话的租户（宿主会话允许为空）、用户、服务、创建方法及标记定位两个不同审计 ID。核对全文和 `DATALENGTH` 时保留三个 ASCII 句点，不把 SQL 工具的显示宽度或尾随空白修剪当成落库值。
4. **正式结果决定后续工作。** 绑定包组合、Host、实际源码提交和数据库身份，保存脱敏请求、查询响应、实际序列化原文及独立 SQL 快照。两笔实测符合规范后用同一批输入做一次离线正例及等长错文反例，并记录是否值得接入 CI 的理由；若实测偏离，先保存原件并定位差异。

## Risks / Trade-offs

请求参数封装、属性命名和汉字转义都会改变实际序列化长度。用本次 Host 的短请求确认参数形态，在两笔正式调用上逐次取回实际原文。若原文不可取得，存储读数可单列，截断结论保留待证。
