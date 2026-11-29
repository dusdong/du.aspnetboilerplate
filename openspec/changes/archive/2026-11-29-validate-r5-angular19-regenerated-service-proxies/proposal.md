# Proposal

## Why

固定免费模板已用随源码提交的 Angular 服务代理完成租户登录和用户查询，公开 R5 Web.Host 也已返回 Swagger v1 文档。仍需回答消费者升级后会遇到的问题：按模板工具重新生成代理，现有页面还能否编译，并查到同一租户的同一行数据？[公开后端安装](../../../../docs/maintenance/r5-public-install.md) · [已提交代理的消费记录](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置)

## What Changes

- 完成 Angular 兼容矩阵中的 PROXY-01。在隔离的模板副本，用锁定的 NSwag 从本轮 R5 Host 实际返回的 Swagger 文档生成 TypeScript 代理，保留生成输入、输出及与已提交文件的差异。
- 以固定模板 Git 树和相同公开依赖构建两份前端，候选的唯一允许差异是本轮生成的代理。两侧各自核对从登录到 Users 两次搜索期间实际加载的应用脚本及其本轮构建来源，并在同一 Host 和专用库上核对 HTTP 响应、数据行和分页器显示的总记录数。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定 Angular 模板重新生成服务代理后的构建和业务消费验收。

## Impact

验收工具、回归和记录归主仓。消费者固定为 `module-zero-core-template@2e953687`、Angular `19.2.1`、公开 `abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`，后端采用公开 R5 `v10.5.2` 版本组合。首轮范围为 macOS ARM64、Chrome 和专用 SQL Server。模板 Yarn 锁选定 NSwag `14.2.0`，正式报告须登记其实际使用的生成器运行时及当次输入摘要。[模板生成配置](../../../../module-zero-core-template/angular/nswag/service.config.nswag) · [公开前端基线](../../../../docs/maintenance/r5-public-angular-rebuild.md)
