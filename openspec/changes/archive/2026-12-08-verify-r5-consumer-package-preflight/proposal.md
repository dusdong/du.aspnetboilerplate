# R5 采用方包组合迁移前预检

## Why

采用方需要在迁移前识别本次构建实际解析的维护包版本及引入路径，并核对已有发布文件。固定模板和 Samples 的证据提供公开基准，采用方仍需用自己的入口和构建材料得出结论。

## What Changes

- A 提供独立可验收的包图预检。采用方给出一个 .NET 9 或 .NET 10 `PackageReference` 入口的 `project.assets.json`、根项目和显式 target，离线核对 `v10.5.4` 签后表中该入口实际消费的维护包。报告识别旧包、混用、还原问题、无适用包及独立映射引擎 `14.0.2`。
- B 复用 A 的入口与包图判定，核对同入口、同目标的 `.deps.json`、选中运行 DLL 和发布摘要。支持从实际发布目录直接读取，也支持独立摘要锚定的留存清单。每一种证据按自己的范围给出结果。
- 普通克隆可从外置只读目录取件。采用方用一次构建的实际材料即可开始；验收另用固定模板、SimpleTaskSystem 现场原件及独立引擎单根。预检结论限定在所选构建入口的解析版本和已核发布资产。[公开包组合与还原诊断](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [现场准备记录](../../../../docs/maintenance/r5-site-runtime-migration.md#实际采用方的准备记录)

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加采用方用自选入口的包图和发布证据预检公开框架组合的要求。[现行规范](../../../specs/maintenance-release-review/spec.md)

## Impact

- 规划基线为主仓 `91f1e826bc8abb9a13330fab1d27659b0d79657f`，Samples gitlink 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。实施范围为主仓维护 CLI、定向回归及采用方指南，固定模板及 Samples 子仓提供已有对照材料。[公开签后两表与摘要](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)
- 对照发行是完整框架 `v10.5.4` 的八个新包及五个沿用包。独立引擎 `14.0.2` 的采用与回退沿用 `v10.5.5` 指南。实际采用方的进程实载、数据库、业务和部署支持沿现场验收入口核定。[独立引擎指南](../../../../docs/maintenance/r5-mapper-4604-release-notes.md) · [现场演练回执](../../../../docs/maintenance/r5-site-runtime-migration.md#实际采用方的演练回执)
