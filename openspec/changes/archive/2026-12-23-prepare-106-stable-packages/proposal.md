# Proposal

## Why

[本机换版推演](../../../specs/local-release-rehearsal/spec.md)能列出 Mit14 从预览到稳定版本的依赖变化，[源码验证](../../../../docs/maintenance/local-106-validation.md)能检验 Stable 的行为。两者都没有给出使用稳定版本号的真实归档。维护者还需要确认打包后的依赖、程序集、来源和符号，并将同一批文件交给签名与消费验证。

## What Changes

- 新增显式本机制备和只读检查入口。复用原 27 件组合和 40 条受控边，按原工程新制 26 对主包与符号，独立复用已签引擎。保留原冻结清单、旧制包入口和源码入口的禁止打包约束。
- 独立冻结未签正式候选输入，逐件核对生产提交、生成文件、随包声明和签前摘要。缺失授权证据的部分继续标明未决。
- 保持既有默认版本和预览原件，不调用正式签名、上传或发行流程。
- 经典仓提交六份获准源码和观测补丁的精确结果后，两阶段均从发行仓固定的 Git 对象制备，不再叠加差异。原本机候选仅按原摘要只读复核。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `release-candidate-verification` 增补 10.6 稳定候选从隔离制备到签名前交接的要求。沿用[统一组件](../../../specs/unified-mit-components/spec.md)和[观测](../../../specs/framework-observability/spec.md)的行为约定。

## Impact

发行仓新增本机工具、定向测试和维护指南。使用经典仓和 AutoMapper.Collection 的原工程、已签 Du.AutoMapper 14.0.2，目标为框架 10.6.0、组件 0.2.0 和集合 11.0.2。后续 SDK 与 Web SDK 消费者从同一份交接验证。正式签发、公开仓库签名、消费结果及平台支持范围须另行核实。
