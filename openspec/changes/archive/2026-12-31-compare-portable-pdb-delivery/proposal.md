# 新批正式候选随主包交付 Portable PDB 与 Source Link

## Why

[三包对照](../../../../docs/maintenance/release-symbols.md)证明同源 PDB 可放入主包，也测到了还原增量与默认输出缺符号。统一以一个主包承载同版运行与调试资产，消除独立归档的上传和服务等待。后续[本地实测](tasks.md#2026-12-31-a-开发验收)验证了正常制包及显式复制后的真实断点，公开签后消费未验。

## What Changes

- 按[新批规则](../../../../docs/maintenance/nuget-batch-policy.md)调整制备、候选验证和冻结字段。对尚未冻结且采用新契约的正式 NuGet 新批，每个 ID 与版本组合只发行一份主包。原 10.6、独立修订、历史例外及既有演练继续按原约。
- 以同源对照支撑调试、体积、兼容和回退验收。方案已经选定，不再设置布局选择或单独试点门禁。缺陷阻断对应候选，禁止以重封副本冒充正式候选。

## Capabilities

### Modified Capabilities

- [release-candidate-verification](specs/release-candidate-verification/spec.md) 调整主符配对、依赖核对及观察边界，新增主包内调试、真实消费与冻结验收。正式推送与公开回读由[批量发行变更](../2026-12-31-define-dual-release-paths/proposal.md)负责。

## Impact

首组沿用经典仓核心、SignalR、Log4Net 和纯包 .NET 10 消费者的场景。新版本按实际计划覆盖经典框架、适用的 AutoMapper、AutoMapper.Collection 与代表宿主，实际提交、SDK、包数和支持组合由当批核定。保留包身份、公共接口、精确依赖、签名用途及旧读者。发行仓已接入第三版制备和候选校验，未更改七个子模块或冻结归档，不授予发送权限。
