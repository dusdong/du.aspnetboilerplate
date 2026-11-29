# Tasks

## 1. 主仓输入与浏览器路径

- [x] 1.1 复用既有准备入口，核验双侧 production 输入、公开 R5 Host 与实际 SQL 库。浏览器启动前核对双包侧两项 `matchesSealedArchive` 均为布尔值 `true`，任一不符只阻断该侧。只读核对主题覆盖数、`Default/admin` 身份及授权，按 `User.GetAll` 的有效过滤条件取得两个关键字的零命中、唯一命中预期。记录复跑方式和输入受阻的判定。[输入与设计](design.md)
- [x] 1.2 实现每侧独立的连续浏览器路径。先从根路径核对匿名宿主的权限、主题及空表单，再用真实弹窗选择 `Default`，关联租户 POST 与重载后的 GetAll、Session、Cookie 和页面。
- [x] 1.3 用模板表单登录已核对的租户账号，核对新文档中的两份身份回包、页面权限与实际请求身份。点击 Users 菜单，分别关联初始自动请求、零命中词和 `admin` 两次筛选，核对各次回包及同页真实数据行从零到一的变化。
- [x] 1.4 从用户菜单真实退出前采集 `Abp.AuthToken`、`enc_auth_token` 均非空的状态。退出后在同一上下文检查两种 Cookie 和新 GetAll、Session 各自实发的 Bearer 与非空认证 Cookie 状态，核对 `Default`、匿名会话及权限恢复。输出分侧和跨侧判定、失败阶段与资源终态，核对报告仅含指定字段且无凭据值。[验收场景](specs/template-maintenance-package-consumption/spec.md)

## 2. 回归、实跑与交付

- [x] 2.1 增加 CONF-01 定向 Python 回归。覆盖完整通过、适配器或资源包单独不匹配时的单侧受阻、错库或授权种子缺失、缺权限定义但函数仍为 false、主题缺失或类型错误、登录身份错配、同名错误用户行、回包正确但 DOM 仍是旧结果、借用初始请求或其他阶段和侧的回执、两侧同错。退出覆盖任一 Cookie 的前置基线缺失或为空、空值清理可接受、非空残留、任一新请求仍携带认证及过期页面证据。运行定向回归、既有 R5 匿名分组和全套 Python，各自登记实跑数量和结果。
- [x] 2.2 在 macOS ARM64 使用 Chrome 和 SQL Server 正式实跑双侧完整路径。登记固定输入与摘要、逐阶段判定、业务查询、退出与资源收尾以及复跑命令，更新维护指南和 Angular 矩阵。逐侧标记输入受阻、已执行失败或通过。两侧完整通过且业务观测一致后严格校验、同步稳定规范并归档，按实际 Git 交付登记适用 CI 回执。

本地验收使用 macOS ARM64、Chrome for Testing `158.0.8127.88` 和 SQL Server `16.0.4236.2`。运行 `0776d2107a1f968d` 的双侧正式验收及只读复核均退出 `0`，已同步一项要求和七个场景。[实测与复跑](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置) · [GitHub CI 回执](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-github-ci-回执)
