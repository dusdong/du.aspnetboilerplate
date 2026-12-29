## Why

原批第 10 件 `Du.Abp.HangFire.AspNetCore.0.2.0.snupkg` 首次作业失败。派发端五次读取仍未核到精确标题。排队时只见通用标题，终态才确认正确。托管端在准备阶段读取先前登录作业的日志时 `gh` 非零，具体原因未知，当时尚未等待附件标记。

[现有仅登录作业](../../../.github/workflows/publish-next-major-preview.yml)没有 `actions: read`。仅登录成功和本机读到日志均不能证明上传作业能跨运行读取。现缺少可在正式派发前独立验证这两项条件的无上传入口。

## What Changes

- 提供一个仅供本件使用的手动只读作业候选。外部观察者测动态标题，托管作业用与正式准备阶段相同的代码读取一次新登录证据。禁用 OIDC、写权限、上传和任意代码输入。
- 设计一份由独立复核方固定的脱敏结果，供[本件恢复方案](../recover-106-unsent-item-10/design.md)核验。过期、来源缺失、冲突或仅有模拟结果时停止。验证成功不产生任何操作许可。
- 保留[限定续接](../continue-106-approved-items/design.md)与[单件放行](../../../docs/maintenance/106-stable-publishing.md)全部限制。正式运行仍须逐次独立核验。
- 对接已实现的[结果读者](../../../eng/stable_106_hosted_check.py)，补齐检出前独立核准、一次读取的 HTTP 状态、计时、环境与队列证据。整段正式放行的耗时和生产登记由[独立登记提案](../bind-106-recovery-authorization/proposal.md)另核。无可靠来源时只返回脱敏失败。
- 预置发布工作流编号，补齐登录日志读取前的双端核验，精确标题命中后的观测持续拒绝状态回退。

## Capabilities

### Modified Capabilities

- `public-package-release` 增加第 10 件只读托管验证及结果复核要求。

## Impact

本次完成发行仓[验证入口、观察端及隔离测试](../../../docs/maintenance/106-hosted-readonly.md)的本地实施。交付前须另核后继提交、工具指纹、独立控制及托管环境。无子模块、依赖、消费项目或原发布工作流变更。第 11、12 件不扩权，原 13、14 禁发，P2 暂停，默认 `v10.5.4` 不变。未交付，未启用独立生产控制，未登录、派发或执行正式操作。
