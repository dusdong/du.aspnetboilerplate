# 交付下一主版本源码并保留归档后的复跑能力

## Why

五个核心的单目标候选已在本地通过 9/9，主仓仍记录旧框架提交。两个复跑工具从活动变更目录读取输入，直接归档会使下一次取件失败，外部克隆也还取不到已验候选的本地分支。

## What Changes

- 在同一次主仓变更中修复输入路径、同步并归档 `target-next-major-core-net10-only`，验证普通克隆可从唯一的归档基线启动两条消费路径。
- 交付框架候选源码，单列原 `10.5.x` 可恢复的源码入口、候选提交与实际接入提交。核实 Windows x64 PR 运行与最后接入树的关系。
- 从 `.gitmodules` 指定的远端证明可取后，更新主仓框架 gitlink，从干净克隆回读主仓及子仓。公开安装指引继续采用已发布组合。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加归档输入可复跑、两代源码可追溯及跨仓交付的验收场景。

## Impact

涉及协调仓 `eng/`、说明与规范，框架仓 `dusdong/aspnetboilerplate` 及其工作流。起点为主仓 `1b470dd8`、旧框架 `4ee958b9`、候选 `5bdb4228`、Samples `19de4d9f`。保留原有 .NET 10 最小后端与 Samples 两入口，旧目标仅复验既有兼容边界。实际远端分支、PR 检出树及接入 SHA 在执行时确认。[候选验收](../2026-12-11-target-next-major-core-net10-only/receipt.md) · [维护来源](../../../specs/maintenance-baseline/spec.md#requirement-维护来源可追溯)

本变更不发行包。新符号和候选冻结可按[预发布包准备](../2026-12-11-prepare-next-major-preview-packages/proposal.md)并行推进。
