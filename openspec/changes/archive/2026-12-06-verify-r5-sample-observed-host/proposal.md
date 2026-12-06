# Proposal

## Why

12 月 3 日采集 SimpleTaskSystem 进程回执时，Samples 指向 `2e7a9f6c`。当前主仓固定的是 `ca9eb2e9`，其中 Web.Host 可编入一个观察器，记录审计参数传给原存储前的全文。历史进程回执和已有 SQL 边界用例各自回答了一个问题。要判断当前构建实际加载了什么、该进程写出了哪两笔审计，还需把两类证据对应到同一轮。[原审查范围](../../../../docs/maintenance/r5-maintenance-window-2026-12-05.md#包公告与运行环境)

## What Changes

- 从主仓 gitlink 核对 Samples 源码，取得启用两个构建属性的 Web.Host 还原图、Release 文件和处理请求的进程实载记录。
- 在样例隔离库中按本轮标记核对任务查询、持久化前全文与 SQL 审计行，验证离线复核能识别错配的进程回执和等长错文。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 增加样例 Host 构建选项改变时，将实载组件与对应业务结果关联到具体进程的验收要求。

## Impact

范围为主仓维护记录、固定 Samples 的 `SimpleTaskSystem.Web.Host` 及其公开 R5 包。原版 Host 和两代 Migrator 仅用于制备隔离库。六个历史应用入口、采用方目标宿主、NuGet 包及生产数据库各沿原有记录维护。[本批输入与验收](../../../../docs/maintenance/r5-sample-observed-host.md)
