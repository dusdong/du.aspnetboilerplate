# Design

## Context

Samples `98e9e5c9` 的 `AuditRollbackProbe` 从 Default 读取一个种子管理员，`TenantRoleProbe` 已通过租户应用服务创建共享库租户 B 并查得各自管理员。现有 `audit-rollback.sql` 的 ADMIN 查询只选 Default，`verify_audit_rollback.py` 相应假定只有一组身份。Person 只有 ID 与姓名，审计存储另有 TenantId、UserId。

## Goals / Non-Goals

结论限于 Default 单库中审计记录的归属和四笔调用的业务结果。Person 按返回 ID、事务内读数和唯一标记追踪。角色可见性和用户读取审计日志的权限各有不同的验收条件。

## Decisions

1. 在现有 `verify-r5.py` 上增加独立的 `--mode tenant-audit`，复用受审服务与已有的租户创建、Identity 查找流程。先准备 A、B 两租户，结束准备阶段的工作单元。每次业务调用使用新作用域、对应的 `IAbpSession` 与 Castle 代理，调用方进入和退出时没有外层工作单元，以保留服务自身的事务边界。
2. 实际执行 A 成功、B 成功、A 回滚、B 回滚，使用四个互异标记。各自在目标事务内按 ID 和标记取数，记录唯一调用方终态。独立 SQL 先从实际租户与用户表取回两组身份并确认四个标记均无记录，结束后再用新连接按标记查询 Persons 和 AbpAuditLogs。按初始身份匹配 TenantId、UserId，按标记匹配服务、方法、参数与异常。
3. 以最终 SQL 文本的副本制作反例。保留审计 ID、行数及异常，仅把一条失败行的身份改为另一真实管理员。核验命令预期退出 1，报告具体标记及两组身份。原 SQL 现场和原件留作基准。
4. 复用双库公开包源校验、冷还原、Release 构建、实载摘要和隔离容器回收入口。新模式加入现有输入文件身份记录。留存固定 Samples 提交、SQL Server 镜像及版本、SDK、包与实载程序集、四个标记和各阶段退出结果。

## Risks / Trade-offs

后台种子及租户创建也会写审计行，按本轮四个完整标记取数可隔开这些记录。绑定实际读取的租户和用户 ID，可在新测试库复跑。保留现有单租户 `audit-rollback` 入口及 DB-07 的既有行为，先用旧回执检查涉及的共用逻辑。C 使用独立 SQL 运行，另行排期和验收。
