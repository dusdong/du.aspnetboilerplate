# Proposal

## Why

[手动首发](../../../docs/maintenance/npm-13.1.0.md)、[CI、合成演练和仅暂存配置](../archive/2026-12-17-automate-npm-package-publishing/tasks.md)都无法证明后续版本通过了托管发行。维护者需要按同一批次核对真实运行、受信身份、待审原件、人工批准和公开消费，并能在中断后区分已完成与待查步骤。

## What Changes

- 在[验证工具改进](../improve-npm-publishing-verification/tasks.md)交付且取得逐批授权后，仅对获准的更高 13 系稳定版核验 prepare、两代代表性应用试装与恢复、一次许可和 OIDC 仅暂存结果。
- 将本人 2FA 批准、显式 verify、逐次下载的脱敏报告及原 P 历史复核分别登记。依[任务 4.2–4.4](tasks.md)核对失败、复跑与恢复输入。
- 本提案不指定新版本，不授权操作任何远端，不启动工作流，不改变工具权限或消费项目。

## Capabilities

### New Capabilities

- `trusted-npm-release` 规定真实批次的审计材料、归属和验收结论。

### Modified Capabilities

无。复用[发行规则](../../specs/npm-package-release/spec.md)、[自动化入口](../../specs/npm-publishing-automation/spec.md)和[验证工具要求](../improve-npm-publishing-verification/specs/npm-publishing-verification/spec.md)。

## Impact

涉及 `dusdong/abp-ng2-module` 的生产清单、CI 与受控工作流，`dusdong/du.aspnetboilerplate` 的批次指针、许可和公开记录，以及 npmjs 上的 `@du-abp/abp-ng2-module`。仅验 Angular 21.2.4、22.0.0、22.3.3 两种导入和两代代表性应用的实测范围。后续版本、正式 A/R/P、信任有效性、应用范围和实测结果待逐批确认。资源 6.1.0、Angular 19 模板与 .NET 发行线保持不变。
