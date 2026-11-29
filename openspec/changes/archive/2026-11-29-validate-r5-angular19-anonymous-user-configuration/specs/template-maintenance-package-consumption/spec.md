## ADDED Requirements

### Requirement: 固定 Angular 19 模板可从匿名宿主进入租户用户列表并退出

验收 SHALL 在本地双包与全公开冻结 production 前端各使用一个全新的 Chrome 上下文，独立从匿名宿主进入 `Default`、登录、查询用户并退出。两侧共用同一公开 R5 Web.Host 与专用 SQL Server 新库。每次初始化均 SHALL 用当前主文档的 GetAll 和 Session 核对身份，并分别从 GetAll 和页面核对权限，逐侧对照独立期望。两侧完整通过且业务观测一致时方可确认此固定组合通过 CONF-01。

#### Scenario: 专用库给出可独立核对的预期

- **WHEN** 标准迁移完成，准备在两侧启动浏览器
- **THEN** 验收 SHALL 核实两侧前端输入和运行中 Host 的实际库身份，从该库确认应用级主题覆盖为零、`Default` 及其有效的测试账号、角色与 `Pages.Users` 授权。用与 `User.GetAll` 相同的有效租户及过滤条件只读核对两个关键字，确认一个零命中、`admin` 唯一命中本租户已知 ID 和用户名
- **AND** 在创建双包侧浏览器上下文前，共享 `verify_pair` 对 `abp-ng2-module` 和 `abp-web-resources` 各自返回的 `matchesSealedArchive` 均须为布尔值 `true`。任一项缺失或非布尔值 `true` 时，双包侧记为输入受阻，具备自身和共享前提的全公开侧继续

#### Scenario: 匿名宿主读到权限定义和主题默认值

- **WHEN** 从本侧根路径首次进入匿名宿主的空登录表单
- **THEN** GetAll 和 Session 须显示无租户、无用户，两项请求均无有效认证。GetAll 的 `auth.allPermissions` 与页面 `abp.auth.allPermissions` 均须有自有键 `Pages.Users`，值为字符串 `"true"`。两处授予表须为对象且无该自有键，页面 `abp.auth.isGranted("Pages.Users")` 须为布尔值 `false`
- **AND** GetAll 的 `setting.values` 与页面 `abp.setting.values` 均须有自有键 `App.UiTheme`，两处及页面 `abp.setting.get("App.UiTheme")` 的值均为字符串 `"red"`

#### Scenario: 选择租户后仍为匿名用户

- **WHEN** 在同一页面的租户弹窗选择 `Default`，应用成功发送一次租户可用性 POST 并重载
- **THEN** 验收 SHALL 核对本次响应返回的租户 ID、重载后的租户 Cookie、登录页租户显示以及新 GetAll 和 Session 均对应 SQL 中的 `Default`，用户为空，初始化请求无有效认证。新 GetAll 与页面仍有相同的权限定义，两处授予表均无 `Pages.Users`，页面权限函数为布尔值 `false`

#### Scenario: 真实登录后加载该租户用户的权限

- **WHEN** 通过模板登录表单提交已核对授权的 `Default` 用户，认证 POST 成功并发生主文档导航
- **THEN** 验收 SHALL 在新文档确认初始化请求携带 Bearer 认证，新 GetAll 与 Session 的租户 ID、用户 ID 匹配 SQL 种子，Session 用户名匹配登录账号。GetAll 与页面的权限定义表、授予表均须有自有键 `Pages.Users` 且值为字符串 `"true"`，页面权限函数须为布尔值 `true`

#### Scenario: 授权菜单查询到本租户的已知用户

- **WHEN** 登录用户点击可见的 Users 菜单进入 `/app/users`，先提交已核对的零命中词，确认空结果后在同页搜索 `admin`
- **THEN** 验收 SHALL 将初始自动请求与两次独立筛选分开，逐次核对当前操作实际发出的 `GET /api/services/app/User/GetAll` 携带正确的 `Keyword` 并获得成功业务响应
- **AND** 零命中词须返回 `totalCount=0` 及空 `items`，页面须有零条真实数据行，空态占位行不计。随后 `admin` 须返回 `totalCount=1` 及一个与 SQL 目标的 ID、用户名一致的结果，同页由零条数据行变为一条且用户名正确

#### Scenario: 从用户列表退出后恢复匿名租户权限

- **WHEN** 完成正常登录和列表查询，从用户列表的顶部用户菜单真实退出
- **THEN** 退出前 SHALL 在同一浏览器上下文确认 `Abp.AuthToken`、`enc_auth_token` 均非空。退出前后仅记录各 Cookie 的名称、作用路径和缺失、空或非空状态
- **AND** 退出后在同一上下文再次检查这两种 Cookie，均须为空或缺失。分别核对新文档的 GetAll 和 Session 实际发送的认证状态，两项请求均不得携带 Bearer 或非空认证 Cookie
- **AND** 新文档须回到登录表单，`Default` 租户 Cookie 和租户显示仍在，GetAll 和 Session 仍对应该租户且无用户。GetAll 与页面权限定义仍在，授予表为对象且不含 `Pages.Users`，页面权限函数恢复为布尔值 `false`

#### Scenario: 独立判定两侧且保留失败位置

- **WHEN** 前提缺失，或实际执行中出现字段错误、响应归属错误、查询数据或页面不符、退出验证不成立等偏离
- **THEN** 验收 SHALL 区分输入受阻、已执行失败和通过，标明侧、阶段、原因及未执行步骤。启动前必需输入无法核实记为受阻，实际路径上的断言偏离或必需观测缺失记为已执行失败，包括退出前基线未成立、退出后非空残留或新文档验证不成立。具备前提的另一侧须独立运行并留证
- **AND** 报告只保留必要业务字段和状态，不记录凭据或 Cookie 值。报告须给出各侧结果、跨侧比较和本轮资源终态。两侧完整通过且业务观测一致方可归档
