# Proposal

## Why

[首发方案](../archive/2026-12-17-establish-independent-npm-release/proposal.md)以单份归档完成验收，再由维护者手动发行。后续版本需要在 GitHub Actions 中复用这些检查，让维护者在 npm 批准前能核对实际提交的字节，并在中断后只接续缺少的验证。直接照搬[通用指南](../../../docs/maintenance/github-npm-publishing-guide.md)的直接发布示例会越过人工批准，也无法证明代表性应用验收对应本次归档。

2026-12-17，[交付与启用记录](tasks.md)已覆盖工具、日常 CI 与仅暂存配置。托管发行尚未实跑。后续版本准备前仍有两处缺口。当前首发复核会因新版接替 `latest` 而停止。托管工作流只上传准备成功的候选，运行器回收后无法独立取得验证报告和失败明细。

## What Changes

- 在公开组件仓建立无发布权限的 CI 和单一手动发行入口。仅为已完成手动首发的 `@du-abp/abp-ng2-module` 后续稳定版提供候选准备、OIDC 暂存和批准后匿名验证。正式目标限定 npmjs、`public`、`latest`。
- 发行仓固定组件 gitlink 与原锁，复用既有实包检查和两代消费夹具。待验归档、发行仓登记的独立摘要、脱敏代表性应用验收和一次暂存授权必须逐项对应。
- 仅 GitHub 托管的暂存作业取得 npm Trusted Publishing 身份。维护者下载待审件核对并以 2FA 批准，另行显式启动只读回读和六组公开消费。分别记录准备、暂存、批准、可匿名下载及消费结果。

- 待实现的历史复核只读验证精确版本，分别支持首发固定清单和后续原许可提交。记录标签前移，当批验收仍须匹配 `latest`。
- 待实现的托管留证按运行及尝试独立保存最小脱敏结果，覆盖失败、中断与缺证。候选仍只有三件，不扩大暂存权限。

## Capabilities

### New Capabilities

- `npm-publishing-automation` 约束适配器首发后的自动化入口、受信输入、暂存权限、复跑与公开复验。

### Modified Capabilities

无。沿用[维护基线](../../specs/maintenance-baseline/spec.md)、[首发与恢复要求](../../specs/npm-package-release/spec.md)和[本地兼容验证边界](../../specs/template-maintenance-package-consumption/spec.md#requirement-angular-21-与-22-可分别从同一经典适配器候选构建)。首发与本地兼容变更均已归档。

## Impact

涉及 `dusdong/abp-ng2-module` 的工作流、组件脚本与测试，以及 `dusdong/du.aspnetboilerplate` 的候选工具、消费夹具、发行记录与说明。拟保持 Angular 21.2.4、22.0.0、22.3.3 的全名和别名消费，另核代表性应用和恢复结果。托管环境、可信发布和公开消费以各批实测为准。

[13.1.0 首发](../../../docs/maintenance/npm-13.1.0.md)独立执行，本变更不判定其状态。不更改版本、工具链、上游资源 6.1.0、Angular 19 模板、应用依赖或 .NET 发行线。不增加付费服务，不启用直接发布、标签管理、长期凭据或自动批准。仓库实现、外部配置、实际暂存及人工批准分别验收。现有应用可按[精确版本](../../../docs/maintenance/npm-consumer.md#从-npmjs-安装)独立评估采用 13.1.0，无需等待后续发行。
