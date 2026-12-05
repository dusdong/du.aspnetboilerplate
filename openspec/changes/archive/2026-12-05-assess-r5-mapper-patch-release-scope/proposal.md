# Proposal

## Why

直接引用 `Du.AutoMapper 14.0.2-local.1` 的消费者已验证 #4604 修复和回退。公开 Collection 和两版经典 ABP 适配器仍锁定 `14.0.1`，适配器在本机严格还原时还涉及第三方签名时间戳。维护者需要知道每种发行选择能让哪些应用取得修复。[候选与实际解析](../../../../docs/maintenance/r5-mapper-4604-patch-plan.md#实际解析与采用边界)

## What Changes

- 将一个直接引擎入口和三个下游入口的包约束、实载引擎、严格还原和正常业务结果放入同一份发行评估。
- 针对独立引擎、下游联动和暂缓发行，列出可覆盖的消费者、尚缺的实测、回退条件和下一位承接人。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 增加独立组件候选通过后，按精确依赖和还原条件交接发行范围建议的场景。

## Impact

主仓维护评估及证据索引。比对 AutoMapper 子仓的本地候选、公开 `Du.AutoMapper.Collection 11.0.1` 和 `Du.Abp.AutoMapper 10.5.4 / 10.5.2`。联动制包、正式版本号和公开发行由维护者在评估后分别决定。固定模板和 SimpleTaskSystem 的六个历史入口按原业务路径继续引用已有结论。
