# Design

## Context

固定模板的 `AccountLanguagesComponent` 读取 GetAll 的本地化语言列表，过滤停用语言。HTML 跳过当前项，用链接内 `span[title]` 显示各语言名。点击链接在 `abp.appPath` 写入 `Abp.Localization.CultureName`，调用 `location.reload()`。登录标题和按钮都使用模板的 `LogIn` 键。[语言组件](../../../../module-zero-core-template/angular/src/account/layout/account-languages.component.ts) · [语言模板](../../../../module-zero-core-template/angular/src/account/layout/account-languages.component.html) · [登录模板](../../../../module-zero-core-template/angular/src/account/login/login.component.html) · [提案](proposal.md)

## Goals / Non-Goals

用主仓独立入口完成固定组合的匿名宿主语言往返。登录提交、已鉴权用户的语言设置、租户语言配置、其他文化和平台各有独立验收范围。BOOT-01 与 TENANT-01 各自保留原场景入口和验收判据。

## Decisions

### 1. 沿用输入并固定宿主语言起点

复用 BOOT-01 的 `verify_pair`、公开前端原始清单及 R5 后端准备报告核验。共享校验器核对冻结锁、实装、同次构建和 production 文件清单，并按实际 tarball 摘要返回各自的 `matchesSealedArchive`。LANG-01 正式入口在创建双包侧浏览器上下文前读取这两个标记，适配器和资源包均为 `true` 才放行。任一包与登记原件不匹配时记录该包名称、实际 SHA-256 及封存摘要不匹配的原因，双包侧输入受阻，全公开侧具备前提即可继续。普通克隆复跑本场景须取得匹配登记摘要的两份归档。BOOT-01 继续按[重包装验收规则](../../../specs/template-maintenance-package-consumption/spec.md#scenario-仅适配器重包装时按实际归档校验冻结锁)核对包内容、实装、冻结锁和构建。两组回归分别只重包装适配器或资源包，并更新该包的锁摘要。先断言 `verify_pair` 成功，按适配器、资源包顺序分别得到 `(false, true)`、`(true, false)`，再核对 LANG-01 的拒绝原因。沿用旧锁会在共享校验阶段失败。

全公开侧按既有原始清单核对完整 production 字节。涉及本轮服务地址的差异只出现在两份临时服务副本的 `appBaseUrl` 和 `remoteServiceBaseUrl`。两侧用等价的环回 SPA 回退和缓存设置，沿用 Host 的来源级 CORS。核对同一个实际 Web.Host 的 PID、入口和已加载组件、运行时及 SQL 连接目标。使用标准 Migrator 在本轮独占的 SQL Server 实例建立专用新库，记录实例、库名、数据库 ID、GUID 和标准迁移。前端环回地址不带租户子域名或租户查询参数。[双包准备](../../../../docs/maintenance/r5-angular19-package-pair.md#从普通克隆复跑) · [公开准备](../../../../docs/maintenance/r5-public-angular-rebuild.md#准备和离线核验) · [后端准备](../../../../docs/maintenance/r5-template-user-role-update-plan.md#复跑公开模板准备) · [既有启动入口](../../../../eng/r5_angular_anonymous_bootstrap.py)

`DefaultLanguagesCreator` 在宿主种入 `en`（`English`）及 `fr`（`Français`）。用本轮的同库只读 SQL 在浏览器前后确认两个唯一、已启用、未删除的宿主语言及库身份。Chrome 新上下文沿用 `en-US` 与相同时区，从未设置语言 Cookie 开始。TENANT-01 的固定组合报告已观察到初始及返回宿主的 ABP 当前语言为 `en`，本轮将对各侧首个 GetAll 独立再验。切回英语时 Cookie 应保留显式 `en`。独立于实收 GetAll，从模板固定提交的两个字典核对 `AbpProjectName.LogIn`，英语期望 `Log in`，法语期望 `Se connecter`。[种子](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.EntityFrameworkCore/EntityFrameworkCore/Seed/Host/DefaultLanguagesCreator.cs) · [英语字典](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Core/Localization/SourceFiles/AbpProjectName.xml) · [法语字典](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Core/Localization/SourceFiles/AbpProjectName-fr.xml)

### 2. 用真实点击关联三个主文档及实发文化头

每侧只做首次根路径导航。进入同文档登录页后，通过 `account-languages` 中以种子显示名标识的唯一可见链接点击法语，重载后点英语。按该文档的 GetAll 语言列表核对可见入口与启用且非当前的语言一致，同时固定核对法语和英语入口的轮换。观察空表单、标题及提交按钮，先对照固定字典，再与实收 GetAll 的文案对账。占位文本按各阶段响应核对。页面可正常进入登录路由即可确认初始化完成，所加载脚本按该侧 production 实收路径和摘要核对，locale chunk 文件名以该侧产物为准。

复用 TENANT-01 已验证的主框架 `loaderId`、`requestId`、实发头及 Navigation Timing 观测。两个点击分别先于新主框架文档请求。记录主框架提交、三个不同文档和对应的 `PerformanceNavigationTiming.type`，首轮为 `navigate`，随后均为 `reload`。重载可复用同一 URL。每次在相应文档的 production 静态证据、空表单和两条 Host 成功 GET 齐备后采样。匹配请求身份及所属文档，校验应用配置 → GetAll → Session 各一次，实收响应成功、顺序与 CORS 正确。响应只可供发出它的文档使用。[既有逐文档观测](../../../../eng/r5_angular_anonymous_tenant_switch.py)

初始化器对 GetAll 始终设置 `.AspNetCore.Culture` 为复合值。资源的 `getCookieValue` 在 Cookie 缺省时返回 `null`，模板插值形成 `c=null|uic=null`。应用配置初始化与 Session 代理本身没有显式文化头。候选适配器固定生产输入为 `a8ca4b37800565357f201e83d19333a9a7008887`，拦截器只在语言 Cookie 有值且各自的头缺省时，用单一语言值补 `.AspNetCore.Culture`、`Accept-Language`。将这一条件逐条对照两侧的实发请求。下表的应用请求范围为三条初始化 GET。[模板初始化器](../../../../module-zero-core-template/angular/src/app-initializer.ts) · [Session 代理](../../../../module-zero-core-template/angular/src/shared/service-proxies/service-proxies.ts) · [双包生产来源](../../../../docs/maintenance/r5-angular19-package-pair.md#固定输入)

| 观测 | 初始英语 | 切至法语 | 返回英语 |
| --- | --- | --- | --- |
| 前端作用域的语言 Cookie | 缺省 | `fr` | `en` |
| GetAll 的 `.AspNetCore.Culture` | `c=null\|uic=null` | `c=fr\|uic=fr` | `c=en\|uic=en` |
| 应用配置、Session 的 `.AspNetCore.Culture` | 缺省 | `fr` | `en` |
| 三条 GET 的 `Accept-Language` | 记录 Chrome 实发默认值状态，浏览器偏好独立核对 | `fr` | `en` |
| GetAll 的当前语言和固定登录译文 | `en`，`Log in` | `fr`，`Se connecter` | `en`，`Log in` |

连续观测从首次导航前到返回英语所需回执及表单齐备。每阶段的前端与请求均无租户 Cookie 和认证标记，租户头沿用匿名宿主判据，同时核对 GetAll 与 Session 的宿主及匿名状态。核对 `/account/login` 的 Cookie 快照后，另按 `requestId` 关联应用配置、GetAll、Session 各自的 `Network.requestWillBeSentExtraInfo`。从实发 `Cookie` 头只提取是否含名为 `Abp-TenantId` 的条目。已取得实发头且条目缺省才通过。条目存在或缺少实发头证据均判该侧失败。路径只覆盖应用配置的 Cookie 可以随该 GET 发出，同时在登录页快照中缺省。

匿名入口只有 Cookie 与重载，业务网络仍限于初始化 GET，预检 OPTIONS 单列。发出登录提交、租户选择或 `User/ChangeLanguage` 等业务请求即失败，含已取消或无响应的请求。

### 3. 双侧独立判定、比较及收尾

各侧从独立 Chrome 上下文开始，核对自身的资产、三个阶段与应有的网络和界面证据。任一侧失败时保存到失败点，依赖阶段标为未执行。共享 Host 或库身份无法核实时两侧均输入受阻。两侧均独立通过后比较对应阶段的文档语义、有效语言和 Cookie 状态、文化头语义、登录译文及可选语言、匿名宿主和应用元数据。地址与原始构建摘要按各侧输入核对，预检数量受 Chrome 缓存影响。

成功和失败均按本轮资源归属关闭两侧上下文、Chrome、静态服务、Web.Host 及 Migrator，并移除专用容器、数据库和本轮卷。读回进程、监听、卷、临时服务目录终态及原始输入摘要。沿用既有报告和准备入口，记录命令、版本、退出码、实物及 SQL 前后读回、各侧及比较结论。证据按白名单，仅保留文档与请求标识、顺序、来源与路径、状态、指定文化头及语言 Cookie 状态和预期值、租户 Cookie 及认证标记有无、种子语言、文案及摘要。禁止留存整份 Cookie、认证值、浏览器存储、连接串及原始网络转储。[场景判据](specs/template-maintenance-package-consumption/spec.md)

## Risks / Trade-offs

- 同一 URL 的普通导航也会产生新主文档。以点击顺序、独立主文档和实读 Navigation Timing 共同核对重载。
- 语言名称与译文可以分别出错。以固定字典同时核对实收本地化值和可见译文，防止两者共同停留在英文而通过。
- 两个环回端口可能共享 Cookie 主机作用域。各用新上下文，并在各自上下文连续完成真实 Cookie 往返。
