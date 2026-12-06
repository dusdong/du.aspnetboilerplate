# Design

## Context

主仓 `0f8cb80b` 的 Samples gitlink 为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。样例构建脚本生成五组输出，只有 `observed-Web.Host` 同时设置两个属性。样例的 `ObserveTaskAudit.cs` 记录参数后调用原审计存储。主仓的程序集观察工具有独立的 `host` 模式，退出时写出 PID、加载上下文、程序集路径、MVID 和磁盘文件 SHA-256。[构建入口](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/build.sh) · [审计观察器](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/ObserveTaskAudit.cs) · [程序集观察工具](../../../../eng/r3-template-observer/StartupHook.cs)

## Goals / Non-Goals

拟验范围为一个样例提交上的一个 Host 配置。还原图说明能解析哪些包，进程回执说明本轮真正使用了哪些组件，HTTP 与 SQL 说明这些组件一起运行时得到了什么业务结果。已有六入口审查、适配器采用方决定和生产迁移可独立续办。

## Decisions

1. 先检查现存原件。只有同一提交、构建选项、Release 摘要、Host 进程与业务运行均能对应时才复用该轮。缺少对应关系时，按样例 README 用新目录构建并在一个专用 SQL Server 2022 容器执行 `validation/audit.py`。原版和 R5 Migrator 按脚本先后运行，维持样例已有的迁移顺序。
2. 优先复用主仓程序集观察工具。只为目标 `observed-Web.Host` 子进程配置实载采集和专用输出路径。可以在验收启动器中按本次入口注入。全局注入会令此前运行的 Migrator 或原版 Host 也写回执。保留工具版本、输出摘要和样例自身的 Host 摘要，采集须允许 Host 正常退出并写完记录。
3. 以该轮的运行标记、库名和 HTTP 中的 `hostPid` 对齐程序集回执。按路径、摘要与还原资产对账包内 DLL、Release 副本和实载文件，按实际路径记录共享框架版本。两笔创建后的 `GetTasks?State=0`、`AppTasks`、持久化前的 `server.jsonl` 与 `AbpAuditLogs` 逐笔关联。对无法关联的项目记清缺项和最短补采步骤。
4. 复核人在接收的只读副本上重算本轮结果。沿用样例的正常重放和等长错文反例，另在临时副本换用其他 PID 的实载回执，验证身份核对能指出错配。原始回执与副本分开保存。

## Risks / Trade-offs

- 两笔 SQL 读数均为 8192 字节，仅看长度会接受错误正文。按持久化前原文计算预期全文或前缀，再逐字比较。
- 旧轮与新轮的 PID 可能重复。运行标记、库、进程生命周期、入口摘要及一次性输出目录共同确定归属。
- SQL 容器、环回端口和构建缓存由本轮独占。保留脱敏结果，按样例入口回收本轮进程与卷。报告只列运行标识和清理结果。样例验收不需要采用方凭据。
