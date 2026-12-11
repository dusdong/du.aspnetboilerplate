# 发行首个 .NET 10 单目标框架预发布版

## Why

`11.0.0-preview.1` 的修订批次已从框架 `42f4ecca481971d0d76009064ab235b77ed48ee2` 冻结十一对实物。采用方还需要可按精确版本安装的 NuGet 包、可由调试器取得的符号，以及能在普通克隆中复跑的升级和回切说明。本变更已交付单目标专用入口。后续公开发行使用[修订批次实物](../../../../docs/maintenance/next-major-preview-revision/receipt.md)，集成交接见[依赖修订任务](../2026-12-11-remediate-next-major-preview-dependencies/tasks.md)。

## What Changes

- 让发布者用本批冻结文件演练正式上传入口，按独立授权建立附注 tag、运行单件发布并在中断后按已受理项接续。
- 让普通接收者匿名核实十一份签后主包与十一份公开 PDB 的身份，并从 nuget.org 实际还原、安装和运行 .NET 10 消费者。
- 在协调仓交付标记为预发布的 Release、分阶段校验清单和采用说明，继续向常规生产安装提供现行稳定版指南。

## Capabilities

### New Capabilities

### Modified Capabilities

- `public-package-release` 增加下一主版本预发布批次的逐件放行、公开源安装与版本交接场景。

## Impact

协调仓 `dusdong/du.aspnetboilerplate` 负责工作流、发行工具、文档和回执。原冻结实物和 Samples `19de4d9f` 作为比较基线。公开发行登记修订后的最终框架、Samples 消费输入、独立映射包和各自摘要。范围为五核心、六个配套模块、十一份符号包、最小后端及 SimpleTaskSystem 两入口。发布目标拟为 nuget.org 与协调仓 `v11.0.0-preview.1`，实际工作流 SHA、tag 目标、账号策略和公开结果在执行时登记。[冻结清单](../2026-12-11-prepare-next-major-preview-packages/manifest.json) · [既有发行规范](../../../specs/public-package-release/spec.md)
