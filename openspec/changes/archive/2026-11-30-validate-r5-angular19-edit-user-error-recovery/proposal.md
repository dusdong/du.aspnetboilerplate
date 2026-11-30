# Proposal

## Why

模板 `048cb540` 的公开锁 CI 已证明新建用户时能从异步错误中恢复。编辑已有用户走独立的 `EditUserDialogComponent` 和 `User/Update`。该组件加载已有用户及角色，更新失败时只给 `saving` 赋值。当前三项组件用例没有覆盖这条路径，已有的角色编辑实跑覆盖的是更新成功。本轮要确定重名被拒绝后，用户能否保留修改、更正用户名并保存到原账号。[创建路径实测](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-ci-和改名重试) · [角色编辑实测](../../../../docs/maintenance/r5-angular-user-role-edit.md#分步结果)

## What Changes

- 在模板公开锁 Karma 套件增加编辑用户回归。先测重名失败后原表单是否仅勾选 B、页脚是否恢复，再验证手动重试只更新原用户，成功通知、关闭与保存事件均在第二次响应成功后发生。若基线实测出现偏差，保留失败证据并对已定位的原因作最小修正。
- 在主仓用固定公开依赖的 production 前端、公开 R5 Host 与专用 SQL Server 验证实际重名错误和重试。用目标用户独有且保持不变的邮箱筛选列表，将两次 PUT 的回执与 SQL 状态对应，并从保存后自动刷新的结果行重开同一用户。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加已有用户编辑失败后的恢复与落库验收，覆盖组件回归和真实页面。

## Impact

涉及免费模板的用户编辑组件测试、模板 CI 的关键用例判定及主仓复跑指南。基线为模板 `048cb540`、公开锁 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`，沿用 macOS ARM64 与 Chrome for Testing。页面验收使用公开 R5 `v10.5.2` 的 Host 和 Migrator。数据库写入限于专用测试库的普通用户与测试角色。封存双包另有其历史实测范围。[本轮输入来源](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-ci-和改名重试)
