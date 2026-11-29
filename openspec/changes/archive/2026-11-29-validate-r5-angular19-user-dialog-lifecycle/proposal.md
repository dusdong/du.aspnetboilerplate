# Proposal

## Why

PROXY-01 已验证 Users 的登录、查询和分页。UI-01 要回答另一个消费者问题：维护版前端在创建用户、取消删除和确认删除时，页面提示与实际写入是否一致？模板通过适配器显示保存通知，通过全局 Web Resources 和模板的 SweetAlert2 脚本处理确认与删除通知，适合用同一条业务路径核对。[Users 查询实测](../../../../docs/maintenance/r5-angular19-service-proxies.md) · [Angular 验收矩阵](../../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)

## What Changes

- 在全公开冻结前端和本地双包前端分别走完创建一次性用户、取消删除、确认删除和查询终态。两侧使用独立 Chrome 上下文、各自的目标账号，共用同一公开 R5 Host 和专用 SQL Server 新库。
- 核对创建页脚在空表单、填妥待提交和真实请求待完成时的按钮状态，用英语资源核对保存通知、确认框和删除通知。每侧全程统计写请求并配对业务回执，用创建与筛选响应、登录 Session 和页面结果核对 SQL 中的本轮用户。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定 Angular 模板的用户创建、确认和删除反馈验收。

## Impact

主仓交付验收入口、Python 回归和复跑说明。输入沿用免费模板 `2e953687`、Angular `19.2.1`、公开及本地封存的 `abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`、公开 R5 `v10.5.2` 后端组合。首轮实测目标为 macOS ARM64、Chrome 和 SQL Server；业务写入限于本轮专用库内新建的测试用户。[两套固定前端](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入) · [共享环境](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#固定输入与共享环境)
