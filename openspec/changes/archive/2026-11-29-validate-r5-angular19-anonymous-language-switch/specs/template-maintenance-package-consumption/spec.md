## ADDED Requirements

### Requirement: 固定 Angular 19 模板可对照双包候选的匿名宿主语言切换

验收 SHALL 使用已核验的固定 Angular `19.2.1` 双包候选与全公开冻结 production 前端，共用登记的公开 `v10.5.2` Web.Host 和一个专用 SQL Server 新库。每侧 SHALL 从独立新 Chrome 上下文出发，在同一上下文内通过真实登录页语言入口完成 `en → fr → en`。

#### Scenario: 正式双包对照需要两份封存原件

- **WHEN** 共享校验器 `verify_pair` 已核对实际归档、包内文件、实装、冻结锁及同次构建，并返回两包各自的 `matchesSealedArchive`
- **THEN** LANG-01 SHALL 仅在两项均为 `true` 时放行双包侧。任一项为 `false` 时，在创建双包侧浏览器上下文前将该侧判为输入受阻，报告封存摘要不匹配的包名及其实际 SHA-256。具备共享前提的全公开侧独立运行
- **AND** 单独重包装适配器、单独重包装资源包时，各自更新对应的锁摘要。两组输入均须先通过 `verify_pair`。按适配器、资源包顺序，两组标记分别为 `(false, true)`、`(true, false)`。BOOT-01 按既有规则接受这两组合规输入

#### Scenario: 首次打开匿名宿主登录页

- **WHEN** 浏览器首选语言为 `en-US`，新上下文没有语言、租户或认证 Cookie，并从该侧前端根路径取得 HTTP 200 和 production 主文档
- **THEN** 根路径直接加载，Angular 在同一文档进入该侧 `/account/login`。空登录表单可见，实际 GetAll 的当前语言为 `en`。语言入口显示其他启用的语言，其中有 `Français`，当前语言 `English` 无可点击入口

#### Scenario: 从英语切换到法语并返回英语

- **WHEN** 在同一页面依次点击可见的 `Français`、再在重载后的登录页点击可见的 `English`
- **THEN** 每次点击触发一次真实的主文档重载并回到该侧 `/account/login`。三个主文档的实读 Navigation Timing 类型依次为 `navigate → reload → reload`，分别关联当前独立的文档身份
- **AND** 重载后前端作用域的语言 Cookie 分别为 `fr` 和显式的 `en`。GetAll 当前语言相应为 `fr` 和 `en`，语言入口各自只显示该文档中其他启用的语言。法语阶段可选英语，返回英语后可选法语
- **AND** 三阶段登录标题和提交按钮均按固定模板语言资源依次显示 `Log in → Se connecter → Log in`。实际 GetAll 的 `AbpProjectName.LogIn` 也分别匹配这些独立期望，登录表单始终为空且占位文本与本阶段响应对应

#### Scenario: 每个主文档的实发请求和实收回执对应本阶段

- **WHEN** 该侧分别初始化首次导航和两次重载所得的文档
- **THEN** 按请求发出时所属的主文档关联请求身份及其唯一成功响应。每个文档取得本侧实收 production index、入口、全局脚本和应用配置，双包侧核对候选 chunk。应用配置、登记 Host 的 `GET /AbpUserConfiguration/GetAll` 和 `GET /api/services/app/Session/GetCurrentLoginInformations` 各有一次，按实际请求及响应顺序衔接。跨文档借用回执即失败，包含用首次英语 GetAll 替代返回英语的回执
- **AND** 实发 GetAll 在无语言 Cookie 的首文档保留模板的复合文化头 `c=null|uic=null`。当 Cookie 分别为 `fr` 和 `en` 时，该头为 `c=fr|uic=fr` 和 `c=en|uic=en`，其他两条初始化 GET 的 `.AspNetCore.Culture` 由适配器条件补为单一的 `fr` 和 `en`。首文档这两条 GET 的自定义文化头缺省。三条 GET 在有 Cookie 的两阶段均实际发送对应的 `Accept-Language`，首文档浏览器默认的 `Accept-Language` 单独记录
- **AND** 各阶段 GetAll 持续为宿主（2），无租户、用户及模拟身份，Session 无租户及用户。登录页作用域内没有 `Abp-TenantId` Cookie，初始化头无有效租户值，浏览器及网络持续无认证标记。从首次导航前观测到返回英语所需回执和空表单齐备，期间无登录提交、租户选择、`User/ChangeLanguage` POST、SignalR 连接或未捕获的页面异常

#### Scenario: 按实发请求核对租户 Cookie

- **WHEN** 任一阶段发出应用配置、GetAll 或 Session 的初始化 GET
- **THEN** 验收 SHALL 按该请求的 `requestId` 取得实发头证据，仅记录其中的 `Cookie` 头是否含名为 `Abp-TenantId` 的条目。三条 GET 各自均须确认缺省，任一请求缺少实发头证据也判该侧失败
- **AND** 即使 `/account/login` 的 Cookie 快照干净、GetAll 和 Session 均返回匿名宿主，只要其中一条 GET 实际携带该 Cookie，该侧即失败

#### Scenario: 单侧失败或共享证据不足

- **WHEN** 输入或共享运行身份无法核实、任一侧阶段缺失或偏离、两侧对应语义不同，或资源收尾无法核验
- **THEN** 报告记录受影响侧、阶段、原因、各阶段已有白名单证据及未执行项。具备自身及共享前提的另一侧独立运行。整体通过须两侧独立通过、对应语义一致，且本轮浏览器、环回服务、Host、Migrator 和专用 SQL 资源终态及原始输入读回通过。证据只记录语言 Cookie 的相关状态和预期文化值、租户 Cookie 及认证标记有无等所需字段，禁止落盘完整 Cookie、认证值、令牌和连接字符串
