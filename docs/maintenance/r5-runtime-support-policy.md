# R5 运行时支持政策

自 **2026-12-08** 起，经典 ASP.NET Boilerplate 维护版以 **.NET 10 LTS** 作为新生产部署和常规维护的最低运行时。新装模板的 Web.Host 和 Migrator 均以 `net10.0` 为目标。部署时采用微软当前支持的 .NET 10 服务补丁。更高主版本按项目实际验过的宿主、依赖和业务路径登记支持。

微软已于 2026-11-10 结束 .NET 8 和 .NET 9 支持，.NET 10 LTS 的支持截止日为 2028-11-14。历史回执中的 SDK、共享框架补丁和平台版本用于复现当次结果。例如，SDK `10.0.404` 与共享框架 `10.0.15` 是固定发布物的验收输入。部署其他补丁时记录实际版本，按影响复验。[微软运行时支持周期和补丁政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [固定发布物的实测环境](r5-site-runtime-migration.md#实际采用方的准备记录)

2026-12-08，维护者确认其当前维护的应用中已无 .NET 9 部署。公开包使用者的宿主版本没有完整统计。常规维护以 .NET 10 应用为验收对象，旧版材料用于已登记的迁移和恢复。

## 新装、迁移和回退

| 场景 | 采用方和维护者的做法 |
| --- | --- |
| 新应用或新生产部署 | 固定模板 `2e953687` 的原始项目声明为 `net9.0`。在工作副本中将两个入口及其引用的应用项目切到 `net10.0`，再还原和发布。使用框架依赖部署时，在部署机器核对进程实际加载的共享框架版本。[固定模板安装](r5-public-install.md#webhook-出站保护安装) |
| 运行 SimpleTaskSystem 样例 | 源码默认以 `net8.0` 运行原版对照。维护版双入口构建命令设置 `R5Sample=true` 选择 `net10.0`。复现 .NET 9 迁移源端时，在该模式上再设置 `R5SampleNet9=true`。[R5 双入口构建](../validation/samples.md#simpletasksystem-r5-双入口构建) · [两代构建命令](r5-site-runtime-replay.md#构建四入口) |
| 外部采用方从 .NET 9 迁移 | 封存现有 Host、Migrator、包版本、锁定的依赖组合、assets、deps、发布清单及独立摘要。预检和交接工具继续读取源端材料，可在隔离环境复现旧版，再与目标端按同一角色比较。[两代包图比较](r5-site-runtime-migration.md#比较同一入口的两代还原图) |
| 恢复服务 | 根据已验证的数据库结构和业务写入决定能否重新启用封存的旧应用。需要恢复数据库时，从经实测可读的恢复点启动，并说明会舍弃哪些后续写入。[同库接续与两份恢复点](r5-site-runtime-migration.md#samples-目标接续与恢复回执) |
| 外部采用方报告旧宿主问题 | 当前没有具名 .NET 9 应用需要补丁。实际收到需求时，单独登记具名应用、受影响业务和包、过渡截止日，再决定是否提供该范围的修复。常规新功能和补丁的生产验收以 .NET 10 为准。 |

## 维护包的兼容承诺

`v10.5.4` 组合的 13 个签后主包中，5 个同时提供 `net9.0`、`net10.0` 的 DLL，6 个只提供 `net9.0`，另外 2 个映射包只提供 `net8.0`。采用方在 .NET 10 上可能选中这些已有资产，实际成员由入口的还原图、发布文件和进程证据确定。`v10.5.5` 单独发行的 `Du.AutoMapper 14.0.2` 按其直接消费者、适配器和 Collection 的依赖约束独立评估。[13 包签后成员](r5-webhook-public-evidence/package-evidence.json) · [独立引擎发行](r5-public-release.md#automapper-4604-独立引擎公开发行)

已发行的 `10.5.x` 包及其锁定的依赖组合可继续用于迁移与恢复。后续维护补丁保留各包已承诺的目标框架（TFM），核验包与程序集身份、`Abp` / `Abp.*` 公共 API、既有源码调用及代表性消费者。**移除已承诺的 TFM 属于破坏性变更**，须在相应组件的新主版本中另立 OpenSpec，逐包列出受影响的直接和传递消费者、替代版本、迁移与回退路径，再用候选包验证。[首批源码引用兼容规范](../../openspec/specs/runtime-migration/spec.md#requirement-同仓既有源码引用可继续使用-net-9) · [发行门禁](fork-roadmap.md#52-发布审查清单)

## 下一框架主版本

下一主版本本地候选 `11.0.0-preview.1` 的五个核心包仅提供 `net10.0`。当前采用 .NET 10 的应用可在隔离副本核对新包、模块和数据兼容性。仍有旧目标的外部应用可以沿用 `10.5.x`，选用新核心前须升级引用它的中间模块和应用项目。其他框架模块按实际依赖重建，独立映射引擎和 Collection 各自决定发行节奏。框架源码已接入，预发布候选已在隔离环境实测并[本地冻结](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md#普通克隆取件)。公开源安装另行验收，旧应用仍可按原发行记录取件。公开框架基线仍为 `v10.5.4`。[本轮的验收范围](du-abp-maintenance-plan.md#下一主版本的批量派发) · [候选范围与实测](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md) · [盘点与引用范围](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/inventory.md) · [单目标核心提案](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/proposal.md) · [源码影响与回切方案](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/design.md)

## 回归怎样选入口

本次已优先完成 B，用现行公开包在 .NET 10 上验证数据库连接和受保护查询。A 对同轮 .NET 9 发布物取证一次，供历史迁移交接。C 已对两代实测原件完成离线对账。常规维护可单独复跑受影响的 .NET 10 入口。[Samples 复验安排](du-abp-maintenance-plan.md#samples-的-sqlclient-连接与-jwtbearer-认证复验)

后续常规 CI 与发行验收优先覆盖 .NET 10。改动涉及源端材料读取、迁移或回退路径，或具名旧应用需要复验时，再运行相应的 .NET 9 入口。仅调整离线解析时可先用固定旧图回归，涉及旧进程行为时重跑受影响的 Host 或 Migrator。已发布包的目标框架、依赖、源码与程序集兼容检查按各自原有门禁执行。[采用方预检与现场证据](r5-site-runtime-migration.md#预检一个入口的还原图)
