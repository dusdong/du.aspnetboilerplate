# Proposal

## Why

经典仓现有 Windows PR 作业覆盖 `Abp.sln`，单独执行该解无法证明另五个生产模块可构建。两个映射仓的 CI 仍指向 `master`，并留有向 MyGet 或 NuGet 自动推包的路径。维护者需要在提交前从本机复现源码检查，知道哪些项目真正产出了程序集，哪些检查仍须托管环境执行。

## What Changes

- 在发行仓增加一个本机验证命令，核实三个子仓的输入、实际 SDK、Release 构建和代表性行为。按环境输出可复核报告，缺项返回非零。
- 两映射仓固定 SDK 和维护分支的只读构建、测试，停用旧 CI 与标签自动发布。保留经典仓 Windows PR、发行仓必需检查和既有发行入口。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加 10.6 源码验证的覆盖、失败判定与两条映射维护分支的验收要求。

## Impact

涉及发行仓、`aspnetboilerplate`、`AutoMapper` 与 `AutoMapper.Collection`。拟实测 macOS ARM64 和独立 Linux ARM64 环境。范围限于源码构建和指定回归，现有消费项目、包身份、依赖版本、默认版本和已发布材料保持原样。托管运行与 Windows 结果单列待验。
