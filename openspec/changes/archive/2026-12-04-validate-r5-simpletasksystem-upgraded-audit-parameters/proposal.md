# Proposal

## Why

SimpleTaskSystem 同库迁移将审计参数列扩宽，模型声明的上限为 4096。双库样例已验收的 1024 单元历史列与这里的配置不同。消费者需要知道迁移前的审计是否保留，以及长任务描述和对应审计各自能读回多少。

## What Changes

- 在本轮独立的 SQL Server 2022 副本上，以原版生成短任务审计，经 R5 Migrator 同库升级，逐项核对原行和列定义。
- 在 R5 经真实任务入口创建两笔含中文的任务，使实际审计序列化文本分别达到 4096、4097 个 UTF-16 代码单元。用任务查询及独立 SQL 核对完整业务值、审计归属、参数全文和存储字节数。
- 取得正式 SQL 原件后离线重放两笔结果，验证等长错文能被识别，并据实决定是否另行接入 CI。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `template-maintenance-package-consumption` 增加 SimpleTaskSystem 升级后历史审计保留以及新任务审计边界的场景。

## Impact

验证公开 R5 v10.5.4 在 SimpleTaskSystem Web.Host、Migrator 和 SQL Server 2022 上的表现。Samples 承载必要的取证入口和复跑说明，主仓维护版本组合、增量规范与实测记录。
