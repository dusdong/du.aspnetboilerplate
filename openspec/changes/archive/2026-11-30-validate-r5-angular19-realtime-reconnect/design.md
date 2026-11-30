# Design

## Context

模板应用初始化时调用 `SignalRAspNetCoreHelper`，加载公开资源包的 `abp.signalr-client.js` 并连接 Host 的 `/signalr`。固定 production 实装 `@microsoft/signalr 8.0.7`。资源脚本启用自动重连，将 `getNotification` 转成 `abp.notifications.received`；模板订阅该事件并显示站内提示。服务端从 Hub 上下文取得租户与用户，将连接加入在线客户端管理器。[模板入口](../../../../module-zero-core-template/angular/src/app/app.component.ts) · [模板连接配置](../../../../module-zero-core-template/angular/src/shared/helpers/SignalRAspNetCoreHelper.ts) · [服务端身份来源](../../../../aspnetboilerplate/src/Abp.AspNetCore.SignalR/RealTime/OnlineClientInfoProvider.cs)

## Goals / Non-Goals

本轮采用模板 `870828ac` 的公开锁 Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`，以及 macOS ARM64 Chrome for Testing `158.0.8127.88`、公开 R5 Host/Migrator 和专用 SQL 库。验收对象是用户在站内看到的两条消息及其服务端投递依据。桌面推送权限、离线消息补发、各传输方式逐项兼容和封存双包属于各自独立的验证范围。

## Decisions

1. **复用已验收的真实页面。** 复核公开前端清单及浏览器实收的实时脚本，按原流程选择 Default 并登录，使用单页、单浏览器上下文。用专用库读数、实际 Session 和 Host 在线登记核对目标租户与用户。首条发送前，持有原 `document` 和模板已建立的 `abp.signalr.hubs.common` 对象引用，在该对象上一次性注册只读的 `onreconnecting` 和 `onreconnected` 回调，记录初始连接 ID 和实际传输。[公开组合及复跑入口](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#复跑重名后取消)
2. **由 Host 发送可见的测试消息。** 在专用 Host 内用已注册的 `IOnlineClientManager` 查登记，用实际配置的 `IRealTimeNotifier` 发送。沿用 R3 的按用户投递入口，身份取本次实测 Default Session。两次都在 `UserNotification` 上显式填写该会话的 `TenantId` 和 `UserId`，各将独立标记写入 `MessageNotificationData` 经模板格式化后可见的 `message` 正文。按标记关联 Host 实际发送、原页面 `abp.notifications.received` 事件及 DOM 中确实可见的站内提示。首条发送前开启三处观测，持续到关页前最后一次采样。每个标记在三处各计一次，同一提示持续可见只计一次。连接 ID 在报告中使用可跨端比对的本轮代号，输出只取路径、时序和业务证据，滤除 Cookie、认证头和连接查询串。[独立消费者的发送与在线登记](../../../../validation/signalr-log4net/Program.cs)
3. **只中断本轮连接的传输。** 首条送达后，在专用回环环境短暂切断正在使用的传输，保留同一 Host、页面和会话。确认中断触发 `onreconnecting`，恢复连通后由同一 HubConnection 触发 `onreconnected`，客户端新旧 ID 不同，且分别对应同一 Host 的登记。期间页面不重载、不再登录，也不手动启连。新连接登记后发送第二条。关页前完成最后一次采样，确认原 `document` 和 HubConnection 引用仍相同、租户与用户未变、旧登记已移除且新登记仍在，再关闭唯一页面。在同一 Host 仍运行时用有界等待读回两条登记均已移除，再释放环境。

## Risks / Trade-offs

- 初连传输回退和首次 `abp.signalr.connected` 属于首次建连。自动重连以首条送达后的传输中断和两次生命周期回调为依据。
- 服务端清除失联记录可能晚于新连接登记。为重连和移除各设与实际超时配置相符的等待上限，保留事件先后与截止时的登记状态。超时、身份不符、提示缺失或重复送达均保留为该输入的实测偏差，包括第二条首次可见后至关页前的迟到重复。
