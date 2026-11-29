# Design

## Context

固定模板在每份新主文档中先从 `/AbpUserConfiguration/GetAll` 读取配置，将响应的 `result` 合并到页面 `abp`，随后由 `/api/services/app/Session/GetCurrentLoginInformations` 初始化会话。用户菜单、路由及后端用户服务都使用 `Pages.Users`。这使同一权限可以从服务端配置、页面判断一直核对到一条真实查询。[初始化器](../../../../module-zero-core-template/angular/src/app-initializer.ts) · [Session 初始化](../../../../module-zero-core-template/angular/src/shared/session/app-session.service.ts) · [侧栏菜单](../../../../module-zero-core-template/angular/src/app/layout/sidebar-menu.component.ts) · [用户服务](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Application/Users/UserAppService.cs)

## Goals / Non-Goals

交付一条双侧可复跑的 CONF-01 正常消费路径。主题默认值仅在匿名宿主有独立预期，租户选择、登录与退出均由真实 UI 驱动。语言沿用英语基线，记录各阶段实际界面语言。角色编辑、语言切换和 R5 匿名 CI 分别沿用各自的验收入口。[固定输入与复跑](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#从普通克隆复跑)

## Decisions

### 输入和独立期望

两侧分别核验冻结 production 清单，本地双包按原准备入口核对来源和归档。两侧共用一个公开 R5 Host 和经标准 Migrator 建立的专用 SQL Server 新库，核对运行中 Host 的实际连接。匿名宿主的主题默认值来自模板设置定义；只读确认该库 `AbpSettings` 中 `Name = 'App.UiTheme'` 且 `TenantId`、`UserId` 均为 NULL 的行数为零。[双包输入](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入) · [主题定义](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Core/Configuration/AppSettingProvider.cs)

双包侧复用共享 `verify_pair`，校验通过后逐个读取 `abp-ng2-module` 和 `abp-web-resources` 的 `matchesSealedArchive`。两项均为布尔值 `true` 才创建本侧浏览器上下文。任何缺失或非 `true` 项均只阻断双包侧并记录包名及可取得的实际 SHA-256，全公开侧具备自身和共享前提时继续。此门槛用于 CONF-01，BOOT-01 与 LANG-01 沿用各自规则。[共享包核验](../../../../eng/r5_angular_anonymous_bootstrap.py) · [LANG-01 封存判定](../../../../eng/r5_angular_anonymous_language_switch.py)

复用现有 SQL 验收逻辑，在浏览器启动前读取有效的 `Default` 租户、租户 `admin` 用户 ID、其 Admin 角色和 `Pages.Users` 授权。用 `User.GetAll` 的同一有效租户、软删除及其他实际筛选条件做两次只读核对，按用户名、姓名或邮箱的包含匹配选定一个零命中词，并确认 `admin` 仅命中已知 ID 和用户名。页面未设置 `IsActive` 时，查询预期也采用未设置的口径。同名宿主账号可通过 ID 区分。库身份、授权、种子或任一关键字预期无法核实记为输入受阻。[租户种子](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.EntityFrameworkCore/EntityFrameworkCore/Seed/Tenants/TenantRoleAndUserBuilder.cs) · [SQL 验收入口](../../../../eng/r3_template_sql.py)

### 四次初始化和用户列表筛选

每侧各用一个全新 Chrome 上下文和同一页面连续操作。双侧独立使用自己的前端服务地址和会话，保留各阶段的主文档标识。每份文档绑定其真实 GetAll、Session、实际发送的身份标记和页面采样。先核对本次请求及业务响应成功，再比较字段。应用内用户列表属于已登录文档的路由，按点击、查询请求和渲染结果关联。[租户弹窗](../../../../module-zero-core-template/angular/src/account/tenant/tenant-change-dialog.component.ts) · [既有浏览器操作](../../../../eng/r3_template_browser.py)

| 阶段 | 动作 | 核对结果 |
| --- | --- | --- |
| 匿名宿主 | 根路径进入可见的空登录表单 | 无租户和用户身份；GetAll 与页面权限表有定义、无授予，`abp.auth.isGranted("Pages.Users")` 为布尔值 `false`；响应、页面设置表和 `abp.setting.get("App.UiTheme")` 均为字符串 `"red"`。 |
| 匿名租户 | 在弹窗选择 `Default`，观察一次成功的 `POST /api/services/app/Account/IsTenantAvailable` 和随后的整页重载 | 返回的租户 ID、租户 Cookie、页面显示、GetAll 和 Session 对应 SQL 种子。用户为空，权限仍未授予。 |
| 已登录租户 | 提交模板表单，观察 `POST /api/TokenAuth/Authenticate` 成功及随后的主文档导航 | 新 GetAll、Session 与 SQL 租户和用户 ID 一致，登录后的初始化请求有 Bearer 认证。GetAll 和页面均有权限定义及授予，页面函数为布尔值 `true`。 |
| 已登录租户业务 | 点击侧栏 Users 进入 `/app/users`，依次搜索零命中词和 `admin` | 两次独立筛选均核对实际 `Keyword` 和成功响应。第一条回包总数为 0、`items` 为空，页面零条数据行。第二条回包总数为 1、唯一行匹配 SQL 的 ID 和用户名，页面同处从零条变为一条并显示正确用户名。 |
| 退出后匿名租户 | 在用户页面打开顶部用户菜单并选择退出 | 新主文档回到登录表单，`Default` 仍被选中，Session 无用户，GetAll 和页面均无授予，页面函数恢复为 `false`。同时核对浏览器和实际发出的初始化请求中的认证状态。 |

四次初始化均检查 GetAll 与页面权限定义表、授予表为对象，自有键与类型符合各阶段期望。固定构建器对定义及实授权限均写入字符串 `"true"`。页面函数依据授予键有值作判断，丢失整个权限定义表时也可能得到 `false`。[配置构建器](../../../../aspnetboilerplate/src/Abp.Web.Common/Web/Configuration/AbpUserConfigurationBuilder.cs) · [页面权限和设置 API](../../../../aspnetboilerplate/src/Abp.Web.Resources/Abp/Framework/scripts/abp.js)

观察初始自动列表请求后，按提交动作和请求标识分别关联两次筛选及各自渲染结果。依据表格实际用户数据行计数，空态占位行排除在外。两步的 SQL 预期适用于标准种子，无需额外种子或初始至少两行。回包正确而页面仍停在旧结果时，筛选失败。[用户列表](../../../../module-zero-core-template/angular/src/app/users/users.component.html) · [既有浏览器操作](../../../../eng/r3_template_browser.py)

### 退出判定

模板的 `logout()` 调用 `abp.auth.clearToken()` 和 `deleteCookie`，再导航至应用根地址。租户 Cookie 由租户选择入口写入。清空主令牌时可能留下空值，加密令牌写入时指定路径，退出删除时调用点省略路径。在实际列表路由点击退出前，从该上下文的 Cookie 存储确认 `Abp.AuthToken`、`enc_auth_token` 均非空。退出后从同一存储按名称和作用路径复核，包括退出前已见的作用路径及退出后存储中的同名项。前后仅记录名称、路径和缺失、空或非空状态。[模板登录与退出](../../../../module-zero-core-template/angular/src/shared/auth/app-auth.service.ts) · [退出菜单](../../../../module-zero-core-template/angular/src/app/layout/header-user-menu.component.html) · [Cookie 实现](../../../../aspnetboilerplate/src/Abp.Web.Resources/Abp/Framework/scripts/abp.js)

分别从退出后新文档的 GetAll、Session 实际发出事件读取 Bearer 和非空认证 Cookie 的存在状态，结合登录页、`Default`、匿名身份及权限判断。两种 Cookie 缺失或为空均可符合退出预期。退出前基线缺失或为空、退出后有非空残留、实际请求仍发送认证、缺少必需观测或新文档条件不成立时，该侧记为已执行失败。判定覆盖本浏览器的正常会话生命周期。

实发请求证据使用 Chrome 正常请求事件的关联 Cookie 元数据。退出前取打开 Users 后、点击退出前的最新第一方脚本请求；退出后取新主文档和两条初始化请求。Chrome 的大小元数据在边界转换为空或非空，报告只保留状态。请求关联结果描述相应请求可见的路径；存储判定另需同一浏览器上下文的退出前后完整状态清单，覆盖请求未访问的路径。只读复核按请求 ID 重建实发证据，分别核对存储清单的上下文、完整性及状态。原版 Chrome 历史实跑的全上下文存储状态保持为缺项。[Chrome 请求与 Cookie 定义](https://raw.githubusercontent.com/ChromeDevTools/devtools-protocol/master/pdl/domains/Network.pdl) · [Chrome 全上下文枚举定义](https://raw.githubusercontent.com/ChromeDevTools/devtools-protocol/master/pdl/domains/Storage.pdl)

正式补验使用 Google 发布的 Chrome for Testing `158.0.8127.88`。验收工具从该次临时测试浏览器的本地管道载入访问环回 Cookie 的收集器，两侧各用新隐私上下文。收集器只从同一临时应用标签页的 Cookie 存储，按固定测试域和两种认证名称枚举各作用路径及分区。它在浏览器内投影空或非空，返回状态及原生标签页、存储和文档标识。验收工具再绑定实际主文档和运行侧，独立核对 GetAll、Session 的实发状态。浏览器身份与包摘要随补验报告记录，原版 Chrome 历史证据单独保留。[Chrome for Testing 发行清单](https://googlechromelabs.github.io/chrome-for-testing/158.0.8127.88.json) · [Chrome Cookie 存储接口](https://developer.chrome.com/docs/extensions/reference/api/cookies)

## Risks / Trade-offs

两侧共用 Host 和库，可能同时返回同一错误身份或权限。每侧先按源码和 SQL 期望独立判定，再比较身份、权限、主题、业务行及退出结果。请求与页面证据按侧、阶段、主文档和请求标识归属，跨侧比较使用业务值。输入受阻与已执行失败分别记录首个原因及未执行步骤，另一侧具备前提时继续。只有必要观测齐全且各项符合期望才记为通过。报告仅写必要 ID、白名单字段、状态和凭据是否存在，登录表单内容、原始认证报文、令牌及 Cookie 值均不落盘。记录本次资源终态和复跑方式。[增量验收场景](specs/template-maintenance-package-consumption/spec.md)
