# Proposal

## Why

签后 `Du.AutoMapper 14.0.1` 在 #4604 的成员配置中无法构造 `MapperConfiguration`。同一引擎、同一配置已经历两次独立冷还原，字符串 `"1"` 和空值都在映射开始前失败。启用该配置的应用需要能启动并得到预期值的 14 系列补丁。[签后实测](../../../../eng/r5-mapper-nullable-runtime/README.md)

## What Changes

- 在 AutoMapper 子仓修复运行时成员映射，保持程序集身份、公开 API 和已验的正常映射行为。
- 用实际候选包验证两项业务值、受影响的消费组合及退回旧闭包的后果，向维护者交付可复验的本地候选清单。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `automapper-package-consumption` 增加修复候选在运行时成员映射上的预期结果，以及独立引擎与精确依赖下游各自的采用和回退条件。

## Impact

AutoMapper 子仓负责引擎源码、回归与制包。主仓负责对照签后基线、核对候选包及消费回执。AutoMapper.Collection 和经典框架适配器仅在计划交付相应下游组合时调整精确依赖。固定模板及 SimpleTaskSystem 六个历史入口继续按原有包图和已验业务判断。正式版本号、Git 交付与公开发行按后续选定范围办理。[事件决定](../../../../docs/maintenance/r5-public-patch-review.md#2026-12-05-签后映射事件复审)
