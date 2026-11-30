# Proposal

## Why

REALTIME-01 关注已登录的模板页面短暂断线后，用户能否继续收到发给自己的通知。现有 R5 记录验证了两个 SignalR 静态脚本的内容，R3 记录验证了独立 .NET 客户端的通知收发。公开 Angular 模板在真实浏览器中连接、重连与接收通知的整条路径仍待验收。[兼容清单](../../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例) · [R3 独立消费者](../../../../docs/maintenance/r3-signalr-log4net-candidates.md)

## What Changes

- 在主仓为同一真实登录页面建立一次连续验收。通过模板原有 HubConnection 的重连事件及同一 Host 的新旧连接登记，核对原页面为同一租户用户自动恢复连接。
- 由同一 Host 向本次 Default 会话对应的租户用户发送两条正文带不同标记的通知。到关页前最后一次采样为止，每个标记的发送、页面通知事件及可见站内提示各出现一次。关页前核对旧登记已移除、新登记仍在，关页后确认两条登记均已移除。将输入、观测结果和复跑入口登记在 Angular 兼容指南。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定公开依赖模板在已登录页面恢复实时通知的验收要求。

## Impact

以主仓 `9b769e3`、免费模板 `870828ac` 的公开锁 production、公开 R5 `v10.5.2` 组合及专用 SQL Server 为基线，使用 macOS ARM64 Chrome for Testing。实施集中在主仓的消费验收工具与文档；源码修正由实际失败及定位结果决定。[已验收的前后端输入](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后取消并重开)
