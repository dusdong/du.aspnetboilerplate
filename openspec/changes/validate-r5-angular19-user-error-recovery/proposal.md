# Proposal

## Why

UI-01 已证实创建成功时页面、通知和数据库一致。ERROR-01 要回答用户遇到重名时最关心的问题：能否看到具体原因、保留已填内容，并在同一个弹窗改名后只保存一个新用户。生成代理和普通 Angular `HttpClient` 对错误正文采用不同的读取方式，两条路径都关系到消费者如何处理同一个业务错误。[UI-01 验收](../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md) · [Angular 验收矩阵](../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)

## What Changes

- 在全公开和本地双包冻结前端中，用真实 Users 创建弹窗分别走完同租户用户名冲突、关闭错误提示、更正用户名和保存。用实发请求、页面、列表及 SQL 判断失败和重试各自的结果。
- 用两套对应的实际适配器包驱动一个最小 Angular 调用方，将同侧 Host 返回的重复用户名错误分别按普通 JSON 和 Blob 重放。核对订阅者如何收到错误、适配器何时显示提示以及是否触发重定向。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定 Angular 消费者在重复用户名错误后的恢复验收，涵盖页面实跑与适配器错误传播对照。

## Impact

主仓交付验收入口、定向回归和复跑说明。输入沿用免费模板 `2e953687`、Angular `19.2.1`、公开 R5 `v10.5.2` 后端，以及全公开和本地封存的 `abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0` 组合。首轮环境为 macOS ARM64、Chrome for Testing 和专用 SQL Server 新库。固定组件出现偏差时记录受影响的组合与步骤，供维护者决定是否需要组件修正。[双包输入](../../../docs/maintenance/r5-angular19-package-pair.md#固定输入)
