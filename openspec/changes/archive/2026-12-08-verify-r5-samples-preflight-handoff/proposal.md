# SimpleTaskSystem 两代发布的四入口交接

## Why

采用方迁移前需要知道源端和目标端的 Web.Host、Migrator 是否都已核实。现有采集验收在一个真实 Web.Host 核实了两个维护 DLL；历史四入口留下了 46 项维护成员摘要，这 46 个历史发布 DLL 已不在保管目录。[单入口验收](../2026-12-08-capture-r5-consumer-preflight-evidence/tasks.md#独立交接验收回执) · [历史材料边界](../2026-12-08-verify-r5-consumer-package-preflight/design.md#验收材料与交接)

## What Changes

- 在同一固定 Samples 提交上分别还原并发布两代 Web.Host 和 Migrator，用实际落盘的 DLL、签后包成员和独立读数验收四份交接材料。
- 在采用方指南中提供可执行的四入口复核示例。接手方事先指定每一行的项目、程序集和目标，然后从独立构建记录取得摘要。逐行运行现有留存预检，报告哪一行缺件、错放或已经通过。
- 给出脱敏的逐入口回执和重试示例，保留目录实读与接收端留存复核各自的结果。这批新发布物有自己的构建身份。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加对两代 Host／Migrator 成套交接的可核查要求。完整交接要覆盖四个预期入口；只取得部分输入时可以交付已核实的分项。[稳定规范](../../../specs/maintenance-release-review/spec.md)

## Impact

主仓基线为 `2a7ca2ec`，Samples gitlink 为 `19de4d9f`。复用已交付的 `capture` 和 `publish`、固定样例源码与公开 `v10.5.4` 包。计划交付物是主仓指南、可复制的复核示例和同轮验收回执。构建产物、还原缓存及原始路径由执行方另行保管。现场部署、数据库与业务读回继续按现场迁移计划取件。[调度入口](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)
