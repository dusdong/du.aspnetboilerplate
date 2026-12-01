# Design

## Context

Samples `e53d6089` 上已验收的 Angular 19 消费入口通过样例 Identity 登录签发 JWT。业务 HTTP 和 SignalR 分别使用访问令牌及其加密值。固定适配器从 Angular DI 读取公开的 `RefreshTokenService`。样例以 .NET 8、上游 `Abp.* 9.1.0` 和 SQL Server 实测。

## Goals / Non-Goals

可选地在签入同一份 Identity 账号后恢复普通单请求。固定适配器的并发失败契约由 AUTH-02 的活动变更负责。

## Decisions

1. Host 的 `Authentication:IdentitySession:IsEnabled` 和 Angular 配置的 `identitySessionRefreshEnabled` 默认关闭。启用时由原登录端点签发专用 Cookie Authentication 票据，业务接口保留默认 Bearer 方案。Cookie 采用 HttpOnly、Secure、SameSite=Strict，限制到认证路径。会话票据由单进程样例的 ASP.NET Core 内存票据存储管理，进程退出会失效。会话不滑动。默认浏览器会话 8 小时，记住登录 7 天，可独立配置。访问令牌登录沿用 24 小时。建立会话时签发和续期的访问令牌默认 15 分钟，可配置。
2. 会话请求使用 HTTPS、明确列入 Host CORS 配置的前端来源和非简单请求标记。服务端要求同时满足这些条件。Angular 使用专用 HttpBackend 客户端发送续期与退出请求，不发送 Authorization。服务端以会话保存的用户、租户和安全戳重新检查 Identity，刷新当前角色声明。退出移除对应票据，其他会话仍独立。
3. Angular 续期后复用存储访问令牌及 SignalR 加密凭据的代码。Remember 控制重开浏览器后的会话。启用续期后，初始化先读取 Host 的用户配置。Host 将当前请求判为匿名时，Angular 尝试使用浏览器 Identity 会话续期一次。成功后用新令牌重新获取用户配置，再初始化路由。普通会话更新的客户端凭据仍只保留在浏览器会话内。
4. 公开侧沿用样例冻结锁，封存侧只在独立构建目录切换两个归档定位。两个组合分别从实际构建启动浏览器，通过隔离的样例 Host 和 SQL 记录真实续期和退出。包身份沿用登记的公开锁及封存摘要，均为 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`。

5. Host 单侧关闭续期时，退出接口的 HTTP 404 表示续期入口不可用。Angular 据此清理本地凭据并记录仅本地退出。网络故障、超时和其他 HTTP 失败保留本地凭据，界面仍提示退出失败。只有续期服务确认的退出响应才能确认后端退出。
6. 续期请求的 HTTP 401 清理失效凭据。HTTP 404 表示续期入口不可用。HTTP 失败、传输异常或凭据保存异常按固定扩展接口交付 `false`，意外分支记录状态或失败阶段，日志不含请求、响应、异常原文或凭据。这些分支覆盖消费者的 `false` 语义，不能补足 AUTH-02 的 Observable 报错输入或双请求跨轮回执。

## Risks / Trade-offs

受保护会话服务于单进程样例，重启后需要重新登录。退出撤销后端续期票据，已签发的自包含 JWT 仍按自己的短时有效期处理。关闭开关即可回到原登录流程。
