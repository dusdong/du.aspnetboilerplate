# Proposal

## Why

在指定 macOS ARM64 宿主，`10.5.4` 单根消费者和常规 SimpleTaskSystem.Web.Host 都停在公开包验签。单根的 11 个第三方包版本全部出现在 Host 的 32 个之中。Host 还出现 G2 时间戳签名，此前两个代表包的节点诊断只覆盖 G3。要决定由谁处理，需要把本次涉及的归档字节、签名角色和链节点对上。[目标宿主回执](../../../../docs/maintenance/r5-adapter-strict-restore.md#2026-12-06-当前版指定目标回执)

## What Changes

- 从两份正式还原日志重建诊断差集，区分下载、验签、缓存留存和失败残图。
- 在指定宿主按实物核对 G2 的两种签名角色，复用同字节 G3 对照。逐项登记能定位的节点、可支持的处置、仍缺的依据和重新还原条件。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 增加单根消费者与应用入口的签名差异如何核对到包实物和时间戳链的要求。

## Impact

本次调查涉及主仓维护记录、Samples `ca9eb2e9` 常规 Web.Host、公开适配器及内核 `10.5.4`、Collection `11.0.1` 和引擎 `14.0.1`。交付件是可复核的归因或明确缺口。历史版宿主验收与两版维护决定按[原专项归档](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)登记。[取证范围与分工](../../../../docs/maintenance/r5-adapter-target-follow-through.md)
