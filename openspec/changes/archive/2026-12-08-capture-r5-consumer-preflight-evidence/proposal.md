# R5 采用方发布预检材料采集与离线交接

## Why

采用方在发布目录还存在时能用 `publish` 核对维护 DLL。等构建机回收，接手方就需要同轮的 assets、deps、发布摘要清单和另存的三个文件摘要。目前指南从“已取得清单和摘要”开始，构建方要自行决定收哪些文件、怎样把包内成员对应到发布路径，以及如何在交接时保留原始字节。[已交付的采用方指南](../../../../docs/maintenance/r5-site-runtime-migration.md#预检同一入口的发布资产)

## What Changes

- 构建方可从一次已经完成的框架依赖发布生成最小交接目录，并将此次采集的三个 SHA-256 留在同轮构建记录中。
- 接手方在普通克隆中使用已交付的留存模式，独立取得摘要，核对移交后的三份文件。发布目录、包缓存和数据库均可在接手方环境之外。
- 同批安排采集实现、真实签后包的 SDK 发布对照及离线交接验收。前两项可同时开始。[维护调度入口](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加从已核发布目录生成可独立复核的留存材料的要求。[现行规范](../../../specs/maintenance-release-review/spec.md)

## Impact

基线为主仓 `aee291bc658a787a6c5bbce17334e800897527ec`。改动集中在主仓维护 CLI、定向回归和采用方指南。沿用完整框架 `v10.5.4` 的签后身份及已有 `graph`、`publish` 契约。组件源码、子仓 gitlink、NuGet 发行与实际采用方迁移继续沿各自交付入口。[前序归档](../2026-12-08-verify-r5-consumer-package-preflight/tasks.md#包传递编译资产复验)
