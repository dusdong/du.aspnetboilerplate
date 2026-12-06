# Proposal

## Why

两版 `Du.Abp.AutoMapper` 的 macOS 严格还原都在验签阶段退出。Windows 11 ARM64 已验过两件代表包，但还没有该机从还原到映射的同轮回执。采用方需要知道，按公开说明安装整个适配器时能走到哪一步。[两件代表包的记录](../../../../validation/automapper/adapter-receipts/timestamp-evidence.md#utm-windows-和-barn-linux-的同字节对照)

## What Changes

- 在同一 Windows 参考机上分别运行当前版和历史版的公开单根包消费者。记录每版严格冷还原的实际结果，以及随后完成的构建、程序集加载与业务验证。
- 交付可从普通主仓克隆复跑的 Windows 操作说明及分版结果。参考机和采用方目标宿主分别登记。[现场专项](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `automapper-package-consumption` 补充参考宿主上公开适配器严格消费的证据要求，覆盖完整成功、阶段失败和只有一版到件三种情况。

## Impact

涉及主仓的验收说明和已有最小消费探针。两条入口分别绑定内核 `10.5.4` 和 `10.5.1`，共同使用 Collection `11.0.1` 与引擎 `14.0.1`。此次验收沿用已发布的框架、AutoMapper.Collection 和 AutoMapper 包，范围限于实测 Windows 组合及探针覆盖的旧业务。
