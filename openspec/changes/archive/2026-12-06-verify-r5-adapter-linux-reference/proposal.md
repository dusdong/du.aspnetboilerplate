# Proposal

## Why

Windows 11 ARM64 已取得两版公开适配器完整的严格消费回执。Barn Ubuntu ARM64 只验过两个代表包，且当时实际使用 SDK 回退信任材料。Linux 采用方仍缺少从公开还原到实载和业务映射的分版参考。[Windows 结果](../../../../docs/maintenance/r5-adapter-windows-reference.md#参考机分版结果) · [Linux 单包证据](../../../../validation/automapper/adapter-receipts/timestamp-evidence.md#utm-windows-和-barn-linux-的同字节对照)

## What Changes

- 在任务专用的 Barn Linux ARM64 客体上，用 Windows 同一消费提交的五件输入，分别验证当前版与历史版的严格冷还原、四包签名、Release 构建和既有映射。
- 逐版比较 Linux 与 Windows 的实际信任来源、包图、选中资产、唯一实载及业务结果。记录可复跑的 Linux 操作和每一阶段的真实退出码。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `automapper-package-consumption` 在既有参考宿主严格消费要求中增加同版跨平台对照场景，说明差异或失败怎样影响可声明的范围。

## Impact

消费入口为 `Du.Abp.AutoMapper [10.5.4]` 和 `[10.5.2]`，各自内核为 `10.5.4` 和 `10.5.1`。两版继续使用 Collection `11.0.1`、引擎 `14.0.1`。实施仅涉及主仓维护文档、现有消费者的验收及参考机回执。实际采用方仍由[目标宿主专项](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)分版跟踪。
