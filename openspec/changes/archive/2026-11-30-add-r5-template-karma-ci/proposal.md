# Proposal

## Why

模板 `13687f3` 的标准 `ng test` 已能在本机检出 ERROR-01 页脚回归。该模板提交当时没有 GitHub Actions 检查，主仓实施与归档作业执行的是 Python 维护工具。下一次修改模板时，维护者需要直接从模板提交或 PR 看到真实组件套件的结果。[本地实测与主仓回执](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-组件回归)

## What Changes

- 在免费模板子仓为影响 Angular 和本检查的改动配置 GitHub Actions。对推送至 `master` 和以 `master` 为目标的 PR，从当次检出的公开锁安装依赖，调用模板标准入口运行 ChromeHeadless 完整套件。
- 在公开锁组合的同一套件增加独立用例，验证用户能在首次创建失败后留在原弹窗，只改用户名，手动重试一次并收到成功反馈。复用 Jasmine 明细和 Karma 汇总，按全名核对应用创建、页脚恢复、改名重试三项及同次全套结果。
- 在一个真实模板 PR 中先撤回错误回调的刷新行，等远端作业因页脚 DOM 断言失败，再恢复该行，验证同一 PR 通过。最终合入恢复版本，在 `master` 再跑完整套件。
- 模板说明提供本地复跑命令，主仓登记同一 PR 的两次检查及合入后 `master` 的回执。封存双包继续沿用独立实物与本地复跑入口。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 规定公开依赖组件 CI 的三项关键用例，以及同一 PR 先失败后恢复、最终合入 `master` 的交付条件。
- `template-maintenance-package-consumption` 增加创建失败后在原表单改名重试的组件验收，核对两次服务调用的实参和成功后的通知、关闭与保存事件。

## Impact

实现位于 `module-zero-core-template`，基线为 `13687f3`。首轮范围为 macOS ARM64、Node.js `22.22.0`、Yarn Classic `1.22.22`、Chrome for Testing `158.0.8127.88` 与模板公开锁中的 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`。主仓维护规范、路线和交付后的模板指针。适配器、资源包与 NuGet 的发行继续按原路线维护。[组件验收范围](../../../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可从标准测试入口检出创建用户页脚回归)
