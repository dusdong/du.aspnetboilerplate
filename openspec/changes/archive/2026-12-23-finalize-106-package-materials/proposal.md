# Proposal

## Why

[10.6 签前原批](../2026-12-23-prepare-106-stable-packages/tasks.md#2026-12-23-正式候选签前冻结)的安装指引和发行说明仍写着“稳定版本候选”。为使消费者拿到准确的安装和组件说明，需要在签名前定稿。即使只改说明文字，52 件归档的摘要也会改变，原批演练进度与签后回执只能证明原批结果。

## What Changes

- 在原制备入口增加离线定稿，从唯一冻结原批派生新目录。仅替换 26 份 README、52 份 nuspec 和 3 份 COMPONENT.md 的指定文字，保留原归档及生产履历。独立复核后固定新摘要。
- [现有演练入口](../2026-12-23-rehearse-106-stable-release/proposal.md)保留原批默认行为，显式选择定稿批时按新摘要从零演练。两批记录互斥。
- 复用签前复验和签后消费工具的接收接口。实际测试签名与消费另行记录。托管执行、登录、正式账本和公开验收不在本变更内。

## Capabilities

### Modified Capabilities

- `release-candidate-verification` 增补定稿差异、两次复现和独立冻结要求。
- `local-release-rehearsal` 增补显式选批与跨批进度隔离要求。

## Impact

只调整发行仓两处 Python 入口，增加回归和维护说明。涉及 11 对框架 10.6.0、14 对组件 0.2.0 和 Du.AutoMapper.Collection 11.0.2 一对。已签 Du.AutoMapper 14.0.2 原样复用。映射双包保持 net8.0，其余保持 net10.0。七个子模块、消费项目、默认版本和平台支持范围均不变。定稿不产生发布许可。
