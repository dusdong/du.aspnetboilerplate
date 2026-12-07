# 复跑 R5 现场 Samples 共享运行时公告

## Why

12 月 7 日人工窗口的公开工具已可复核六分支、两路反馈、现场 Core 子图及四份 NuGet 输出。现场共享运行时的部署公告结果仍需依靠原维护机的私有脚本与前轮目录，普通克隆的接手者需要能从该批进程和来源原件独立复算并对账。

## What Changes

- 第一包从四个现场进程的实载探针与宿主跟踪原件核对进程、入口、两套共享框架及运行环境，提供断网命令、最小取件范围和独立验收。
- 第二包从当日九组件仓的已接受原页独立提取适用的共享框架 runtime RID 产品区间，按四个入口的已核实载分别匹配，再与已验摘要的 `deployment/analysis.json` 对账。报告指出各层缺件、失配和责任人，保留可独立核实的结果。
- 复核范围为 2026-12-07 现场 `SimpleTaskSystem.Web.Host` 和 `SimpleTaskSystem.Migrator` 的 .NET 9 源端与 .NET 10 目标端，macOS ARM64、`osx-arm64`、框架依赖部署。引用窗口原有维护决定与检查点。新窗口、CVE-2026-56158 单项、其他运行组合和采用方按既有入口独立接续。[原窗口范围与结论](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#入口决定与承接)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加普通克隆离线复核四个现场入口共享框架实载，以及从九组件仓原件逐入口复算并对账历史范围的要求。[现行维护审查规范](../../../specs/maintenance-release-review/spec.md)

## Impact

- 主仓变更基线为 `05d0f2b17784e8bd2a79145c5d844498656fc7d0`，未来实施范围为离线工具、定向回归与公开指南。Samples 固定 gitlink 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`，实物边界取自现场 `v10.5.4` 签后消费回执。发行物、样例源码和运行验证继续引用原记录。[现场回执](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执) · [现有公开复核指南](../../../../docs/maintenance/r5-window-source-replay.md)
- 进程与窗口材料由各自保管人外置移交，接手者从普通克隆读取仓内清单和原件。实施验收需取得该批材料并记录候选身份、命令、退出码和实得结果。
