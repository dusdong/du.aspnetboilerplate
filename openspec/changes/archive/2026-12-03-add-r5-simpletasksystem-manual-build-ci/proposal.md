# Proposal

## Why

SimpleTaskSystem 的公开 R5 包迁移、业务接续与独立恢复已有验收记录。维护者需要从普通克隆运行一条命令，验证所选主仓提交固定的 Host 和 Migrator 能否从公开源还原并构建。

## What Changes

- 在主仓增加构建入口，从该次检出的 Samples gitlink 取源码，核对原版默认目标，再分别验证两个 R5 项目在固定 SDK 上的冷还原和 Release 构建。
- 增加仅手动触发的 GitHub Actions 工作流，调用同一入口，按项目保留输入、还原、构建及失败阶段。用一次实际托管运行验收。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加固定样例双入口的公开源构建要求，以及维护者从手动 CI 回执核对本次输入和结果的要求。

## Impact

主仓维护脚本、工作流和复跑说明。输入为 `aspnetboilerplate-samples/SimpleTaskSystem` 和公开 NuGet 包，当前参照为主仓 `9fd75f6` 固定的 Samples `d501429f` 与 R5 `v10.5.4`。首次托管运行的提交和结果待实施时记录。本批验收覆盖构建，数据库迁移、任务接续、Angular 登录与恢复继续引用各自的现场记录。[样例验收](../../../../docs/validation/samples.md#simpletasksystem-公开指南独立复跑)
