# Proposal

## Why

ERROR-01 在模板 `2e953687` 的全公开和封存双包前端复现同一个页面缺陷。关闭重名提示后，原表单保留且有效，保存和取消仍禁用，直到用户修改用户名。操作者应在关闭提示后即可继续处理原表单。[旧输入实测](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-重名后的表单恢复)

## What Changes

- 创建用户请求失败时，用组件已有的变更检测机制造成一次视图更新，同步原表单的保存和取消状态。
- 从可追溯的新模板树重新构建两套 Angular `19.2.1` 前端，按原 ERROR-01 规范实跑。原输入的失败记录继续绑定原模板和产物。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 为创建用户页脚修复登记新候选来源与正式验收归属，引用现行 ERROR-01 判定标准。[原 ERROR-01 验收要求](../../validate-r5-angular19-user-error-recovery/specs/template-maintenance-package-consumption/spec.md)

## Impact

改动位于免费模板 Angular Users 创建弹窗的错误回调与主仓验收入口。实测依赖沿用全公开和封存双包的 `abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`，共用公开 R5 `v10.5.2` Host 及专用 SQL Server 新库。
