# Tasks

## 1. 修复与构建

- [x] 1.1 在模板创建用户失败回调复用已有变更检测，更新原表单页脚。
- [x] 1.2 核对候选完整模板树及唯一源码差异，分别用两套已登记锁和实包冻结安装并新建 production，保存同次构建与来源回执。

## 2. 正式验收

- [x] 2.1 用原 ERROR-01 判定在同一公开 R5 Host 和专用 SQL 新库运行两侧 Chrome，核对编辑前独立就绪页脚、原表单、三次实发保存、SQL 与新列表。
- [x] 2.2 运行两侧实际 Angular JSON 和 Blob 夹具及移除拦截器的反例，复核生产脚本、真实回执和资源释放。

## 3. 复核与登记

- [x] 3.1 通过候选来源反例、定向与全套 Python 回归、严格 OpenSpec 和差异检查，分别登记原冻结失败与新候选实测结果。

正式运行 `9112a0f242b698a7` 双侧通过，原冻结组合的失败报告保持历史归属。执行结果、Karma 原有初始化故障和复跑入口见[修复候选验收](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选)。

## Workflow follow-up

- 模板修复提交 `c09eac5b86c7a7a75d9e731575161e2371c078bf` 和主仓实施提交 `f89c7fa6b3b3a9af28a628ae16c3afc0f96a38aa` 已按顺序推送。主仓实施 CI 回执见[验收指南](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#github-交付回执)。
