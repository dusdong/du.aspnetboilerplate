# Proposal

## Why

ERROR-01 的 Chrome 实跑已经证明修复模板能恢复创建弹窗的页脚。模板维护者运行自带的 `ng test` 时，原树和修复树均在加载 Karma 配置时退出，一条组件用例也未执行。恢复这个入口后，维护者可以在修改弹窗时直接发现同类回归。[ERROR-01 修复与测试记录](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选)

## What Changes

- 恢复模板已声明的 Angular 单元测试入口，使固定依赖下的 ChromeHeadless 能发现并执行现有的应用组件创建用例。
- 在同一入口加入创建用户失败后的组件回归，检查原表单中实际渲染的保存和取消按钮，并用移除页脚修复的对照证明用例能检出原偏差。
- 在模板子仓记录日常复跑命令，在主仓登记实测模板、依赖组合、执行数和反例结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 新增固定 Angular 模板在公开与封存双包依赖下执行组件回归的要求。

## Impact

变更以免费模板 `c09eac5` 为起点。模板子仓负责测试配置、组件用例及本仓说明；主仓负责两套锁和实包输入的验收记录。范围为 macOS ARM64、Node.js `22.22.0`、Yarn Classic `1.22.22`、Angular `19.2.1` 和已登记的 Chrome for Testing。两侧继续消费 `abp-ng2-module 12.1.0` 与 `abp-web-resources 6.1.0`。旧模板 `2e953687` 的 ERROR-01 第 1.3 项继续引用其原始失败记录。[旧模板任务](../../validate-r5-angular19-user-error-recovery/tasks.md) · [双侧来源](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入)
