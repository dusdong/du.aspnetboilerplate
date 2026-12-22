# Proposal

## Why

[基础工具](../2026-12-17-automate-npm-package-publishing/tasks.md)已交付。首发复核与当批验收都要求 `latest` 指向目标，一旦标签前移，旧版即使仍可安装也无法复验。托管机回收后，现有工作流只保留准备成功的候选，无法独立下载验证报告和失败明细。下个版本准备前须补齐两项能力。

## What Changes

- 为发行仓的手动首发和后续许可各增加显式、本地只读的历史入口。保留原指纹、精确版本和六组消费检查，禁止当批验证降级。
- 组件仓的 prepare 和 verify 分别上传最少量的脱敏证据。按运行与尝试核验，失败不能被上传成功掩盖，缺证不能晋升候选。在暂存预检及环境放行后复核同次 prepare 报告和候选，保持三件候选、五件许可记录与暂存权限不变。
- 按[原编号 3.6–3.9](tasks.md)先做工具回归和本地实包复验，再按授权交付。实际取回托管证据和真实发行另见[4.2–4.4](../../validate-trusted-npm-release/tasks.md)。

## Capabilities

### New Capabilities

- `npm-publishing-verification` 定义精确历史复核和逐次托管留证的判定规则。

### Modified Capabilities

无。沿用[独立发行规范](../../../specs/npm-package-release/spec.md)和[基础自动化契约](../../../specs/npm-publishing-automation/spec.md)。

## Impact

涉及 `dusdong/du.aspnetboilerplate` 的批次、回读工具和测试，以及 `dusdong/abp-ng2-module` 的调度脚本、工作流、测试和手册。消费夹具覆盖 Angular 21.2.4、22.0.0、22.3.3 的全名和别名。本轮限本地工具、合成场景、工作流静态检查和首发只读核验。分仓交付、托管调度和真实发行另行授权。工具变更不选定新版本，不调整依赖、Web Resources 或任何应用。旧批是否可复跑取决于原输入与原工具。实际托管结果待逐批验证。
