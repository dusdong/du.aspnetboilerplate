# Spec Delta

## ADDED Requirements

### Requirement: 普通克隆可独立构建 SimpleTaskSystem 的两个 R5 入口

主仓 SHALL 提供可复跑的命令，以本次主仓提交固定的 Samples gitlink 为源码，使用 .NET SDK `10.0.404` 核对 Web.Host 和 Migrator 的默认目标，并逐入口从 nuget.org 冷还原和构建公开 R5 组合。

#### Scenario: 从固定提交独立构建两个入口

- **WHEN** 维护者从普通主仓克隆取得其 gitlink 固定的 Samples 并运行该命令
- **THEN** 两入口在未设置 `R5Sample` 时均求值为 `net8.0`，显式设置 `-p:R5Sample=true` 时均求值为 `net10.0`
- **AND** 两入口各用独立干净源码副本、起始为空的 NuGet 缓存、中间文件和输出，只从 nuget.org 成功还原，再以 Release 和 `--no-restore` 成功构建，各自产生目标程序集

#### Scenario: 错误输入或入口失败可定位

- **WHEN** 固定源码不可取得、实际 SDK 或目标框架不符，或任一入口的还原、构建、产物核对失败
- **THEN** 命令以非零状态退出，指出失败的前置条件或项目、阶段和原因，并区分已通过、失败和未执行的步骤

### Requirement: 手动 CI 可回证固定样例的构建结果

主仓 SHALL 提供仅响应 `workflow_dispatch` 的 GitHub Actions 工作流，复用普通克隆的命令。维护者可从实际运行记录核对触发事件、实际检出的主仓提交、其 Samples gitlink、实际取用的 Samples 提交、SDK、包源和两个入口的目标与阶段结果。

#### Scenario: 在默认分支交付后手动验收

- **WHEN** 维护者手动运行已交付的工作流，托管作业取到目标主仓提交和对应的 Samples 源码
- **THEN** 运行记录可关联到该次运行，显示两端提交和 gitlink 的核对结果，以及两个项目的默认目标、R5 目标、公开源还原和 Release 构建结果
- **AND** 两个入口均验证成功时，工作流报告本次双入口构建通过

#### Scenario: 托管作业如实报告未完成的构建

- **WHEN** 托管作业的输入准备或构建命令失败
- **THEN** 作业结论为失败，回执保留已取得的输入与诊断，标明失败位置和其余未执行阶段
