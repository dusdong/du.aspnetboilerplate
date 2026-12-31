# 精简批量发行的重复检查

## Why

同一批普通包使用同一执行提交和两个固定检查器。按当前回调推算，19 对首次全量核验仅处理 589 份源码就会触发 2,356 条 Git 命令，符号配对还会重复构建检查器。离线样本也显示，收尾步骤的显示名称能使成功作业的回读受阻。详见[对照口径](../../../../docs/maintenance/batch-release-checks.md)。

## What Changes

- 将固定输入核对、写前实时核对和只读等待分开。保留逐件核权、同键占用、依赖、单次写入和原意向查证。合并同次检查中的重复请求。
- 在同一核验环境中复用已核检查器，保留每件的独立输入、输出和断言。把平台附属步骤的展示差异与实际执行差异分开处理。
- 先用已有普通批次做离线等价对照，再按真实发行数据决定落地顺序。常规优化用于后续批次，不给 10.6 增加准入条件。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加[普通批次的复用边界及回读要求](specs/public-package-release/spec.md)。沿用[既有批量执行](../../plan-106-successor-acceptance/proposal.md)与[新批双路径](../../define-dual-release-paths/proposal.md)的分工。

## Impact

限发行仓现有托管作业、公开核验、范围执行器和回归测试。以 `c545a94` 的经典框架和 AutoMapper.Collection 普通主符对、复用的 AutoMapper 及纯包消费者作对照。七个子模块、包身份、传递依赖、SDK 支持和宿主约定不变。

本提案不切换符号布局、不缩减验收范围、不迁移历史、不引入常驻服务。当前 10.6 的冻结件、独立修订、旧授权及正式发行条件不变。
