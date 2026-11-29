# Proposal

## Why

CONF-01 关注消费者在身份切换时能否读到正确的配置、以获授权的租户账号查到本租户的数据，并在退出后恢复匿名权限。BOOT-01 和 TENANT-01 已分别验证匿名启动和租户往返。已有租户登录与查询证据也可复用其操作方法。本轮在两份固定前端上各走完一次连续会话，覆盖身份变化之间的衔接。[匿名启动及租户切换](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md) · [既有租户查询验收入口](../../../../eng/r3_template_browser.py)

## What Changes

- 扩展 CONF-01。每侧从匿名宿主根路径启动，先读权限和主题，再用真实弹窗选择 `Default`、提交登录表单、从侧栏 Users 查询本租户账号，最后从顶部用户菜单退出，回到 `Default` 匿名登录页。
- 双包侧在创建浏览器上下文前逐包确认两份封存原件。具备前提的全公开侧独立运行。
- 四个身份阶段分别对照该主文档的配置回包、Session 和页面权限 API。列表先搜零命中词，再搜唯一命中的 `admin`，用 SQL 独立期望核对两次回包和同页数据行变化。
- 在正常登录后、真实退出前确认两种认证 Cookie 均非空，退出后核对同一上下文与新初始化请求的认证状态。两侧独立判定后比较，记录反例、复跑命令及实际结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定模板从匿名宿主进入租户业务并退出的双侧消费验收。

## Impact

改动集中在主仓验收入口、Python 回归及消费者指南。输入固定为免费模板 `2e953687`、Angular `19.2.1`、同名同版的本地双包与全公开冻结前端（`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`）、公开 R5 `v10.5.2` Web.Host 和专用 SQL Server 新库。全上下文存储补验固定使用 macOS ARM64 的 Chrome for Testing `158.0.8127.88`，实跑报告独立标识测试浏览器及其摘要。原版 Chrome 报告保留已有业务和请求证据。范围聚焦正常登录、只读查询与退出，其他 Angular 矩阵项独立排期。[固定前端组合](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入) · [Angular 消费者矩阵](../../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)
