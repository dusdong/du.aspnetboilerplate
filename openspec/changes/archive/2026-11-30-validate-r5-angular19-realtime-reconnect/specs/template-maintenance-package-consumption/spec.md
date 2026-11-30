# Spec Delta

## ADDED Requirements

### Requirement: 固定 Angular 19 公开依赖模板能在实时连接恢复后继续接收租户用户通知

使用固定公开组合的租户用户 SHALL 能在已登录的 Angular 页面接收发给自己的通知，并在连接短暂中断后于原页面自动恢复接收。验收须以真实浏览器、公开 R5 Host 及该次运行的租户和用户为依据。

#### Scenario: 登录后的原页面收到首条通知

- **WHEN** 操作者通过模板页面登录专用库中的 Default 租户，进入应用，模板自行建立实时连接
- **THEN** 浏览器连接 ID 须与同一 Host 的首条在线登记对应，登记的租户 ID 和用户 ID 须与实际 Session、专用库中的目标一致。首条发送前，在模板自行建立的 `abp.signalr.hubs.common` 上一次性注册只读的 `onreconnecting`、`onreconnected` 回调，持有原 `document` 与该 HubConnection 的对象引用，并开始观测 Host 发送、页面通知事件和可见提示。
- **AND** 专用 Host 的真实 `IRealTimeNotifier` 须发送 `UserNotification`，在该对象上显式填写本次 Default Session 的 `TenantId` 和 `UserId`，以 `MessageNotificationData` 的可见 `message` 正文携带本条的唯一标记。Host 的实际发送、原页面的 `abp.notifications.received` 事件及实际可见的站内提示须按该标记对应。

#### Scenario: 原页面自动重连并收到第二条通知

- **WHEN** 首条送达后，测试短暂中断该页面已建立的传输，再恢复连通，保持页面和登录会话打开
- **THEN** 须在原 `document` 和同一 HubConnection 对象上观察到中断触发 `onreconnecting`、恢复连通后触发 `onreconnected` 的顺序。客户端的新旧连接 ID 须不同，分别与同一 Host 的对应登记匹配，两条登记的租户与用户须一致。期间页面重载、再次登录和手动启连均为零次。初连传输回退和首次 `abp.signalr.connected` 只属于首次建连。
- **AND** 新连接登记后，由同一 Host 使用相同投递方式向同一租户用户发送第二条正文带不同标记的通知，原页面须收到对应事件并显示实际可见的站内提示。

#### Scenario: 页面关闭后在线登记释放

- **WHEN** 第二条提示已可见，观测持续到关页前最后一次采样
- **THEN** 从首条发送前至最后一次采样，每个标记须各有一次 Host 实际发送、一次页面通知事件和一次可见站内提示。同一提示持续可见期间反复采样只计一次。最后一次采样须确认原页面与 HubConnection 引用仍相同，端到端租户和用户身份一致，旧登记已移除、新登记仍在。
- **AND** 完成上述核对后关闭唯一的测试页面，在同一仍运行的 Host 中有界等待，确认该用户的两条连接登记均不存在。验收报告关联各阶段的连接代号、租户与用户 ID、各标记的三处计数及关页前后的登记状态。
