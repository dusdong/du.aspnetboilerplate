# Proposal

## Why

[首发方案](../establish-independent-npm-release/proposal.md)以单份归档完成验收，再由维护者手动发行。后续版本需要在 GitHub Actions 中复用这些检查，让维护者在 npm 批准前能核对实际提交的字节，并在中断后只接续缺少的验证。直接照搬[通用指南](../../../docs/maintenance/github-npm-publishing-guide.md)的直接发布示例会越过人工批准，也无法证明代表性应用验收对应本次归档。

## What Changes

- 在公开组件仓建立无发布权限的 CI 和单一手动发行入口。仅为已完成手动首发的 `@du-abp/abp-ng2-module` 后续稳定版提供候选准备、OIDC 暂存和批准后匿名验证。正式目标限定 npmjs、`public`、`latest`。
- 发行仓固定组件 gitlink 与原锁，复用既有实包检查和两代消费夹具。待验归档、发行仓登记的独立摘要、脱敏代表性应用验收和一次暂存授权必须逐项对应。
- 仅 GitHub 托管的暂存作业取得 npm Trusted Publishing 身份。维护者下载待审件核对并以 2FA 批准，另行显式启动只读回读和六组公开消费。分别记录准备、暂存、批准、可匿名下载及消费结果。

## Capabilities

### New Capabilities

- `npm-publishing-automation` 约束适配器首发后的自动化入口、受信输入、暂存权限、复跑与公开复验。

### Modified Capabilities

无。沿用[维护基线](../../specs/maintenance-baseline/spec.md)、[首发与恢复要求](../establish-independent-npm-release/specs/npm-package-release/spec.md)和[本地兼容验证边界](../extend-angular-adapter-peer-22/specs/template-maintenance-package-consumption/spec.md)。两项活动变更的任务和历史验收分别保留。

## Impact

涉及 `dusdong/abp-ng2-module` 的工作流、组件脚本与测试，以及 `dusdong/du.aspnetboilerplate` 的候选工具、消费夹具、发行记录与说明。拟保持 Angular 21.2.4、22.0.0、22.3.3 的全名和别名消费，另核代表性应用和恢复结果。托管环境、可信发布和公开消费以各批实测为准。

[13.1.0 首发](../../../docs/maintenance/npm-13.1.0.md)独立执行，本变更不判定其状态。不更改版本、工具链、上游资源 6.1.0、Angular 19 模板、应用依赖或 .NET 发行线。不增加付费服务，不启用直接发布、标签管理、长期凭据或自动批准。仓库实现、外部配置、实际暂存及人工批准分别验收。
