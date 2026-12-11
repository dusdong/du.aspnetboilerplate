# 修复首个单目标预发布版的消费依赖并重新冻结

## Why

冻结框架 `Du.Abp.AspNetCore` 将 `Microsoft.AspNetCore.Mvc.NewtonsoftJson` 的最低依赖声明为 `10.0.15`，最小后端和 Samples Host 的实测冷还原均选中公告影响版本。Samples Host 还解析到 `Microsoft.Bcl.Cryptography 10.0.2`，冻结的共享框架为 `10.0.15`。三项读数对应包的声明、应用的解析结果和运行中的宿主，需要分别处置。[四入口审计](../../../../docs/maintenance/next-major-preview-inventory.md#相关依赖审计)

## What Changes

- 提高框架直接依赖的最低修复版本，修正 Samples 消费组合中的传递包选择，并在已修复的 .NET 10 共享框架上实测。
- 从新的可追溯生产提交重制十一对预发布实物，用空缓存还原图、实际加载与业务结果复验。以旧冻结批次作为比较输入，单独保存新的冻结清单及取件位置。
- 将托管与公开消费工具重新绑定到新批次，在最终主仓 SHA 用现有策略重新验证仅登录，交付维护者可据以核准公开发行的批次信息。

## Capabilities

### New Capabilities

### Modified Capabilities

- `release-candidate-verification` 增加默认安装解决已命中公告、受影响包与实载共享框架分别取证，以及重制批次可与新发行身份对应的验收场景。

## Impact

涉及框架 `dusdong/aspnetboilerplate` 的显式依赖、构建测试及制包入口，协调仓的四入口复验、公开指南和托管工具。Samples 从 `19de4d9f` 建立可重复的消费副本，独立映射包沿用已验版本。工作基点为框架 `377d7acc`、主仓 `e9b017ca`。拟沿用尚待发行的 `11.0.0-preview.1`，实施时先核实版本占用及上传意向。本变更的终点是新批次待发和仅登录回执。公开动作沿用[发行任务 2.3–4.3](../2026-12-11-publish-next-major-preview/tasks.md)及单独授权。
