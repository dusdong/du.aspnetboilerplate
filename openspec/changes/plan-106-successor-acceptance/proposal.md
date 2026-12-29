# 10.6 修订关联后的普通组件准入规划

## Why

[第 10–12 件限定续接](../continue-106-approved-items/design.md)止于 MailKit，原第 13、14 件禁发。两份独立修订引用即使完整，也没有第 15 件的审批索引、工作流过渡和消费规则。按包逐一放宽旧读者会让追加后的整账无法重启复读。

## What Changes

- 按[冻结序列](../../../eng/stable_106_inventory.json)盘点剩余 19 对的前置、消费及证据要求。用隔离反例固定现行拒绝行为，补充第 10 件恢复后普通前缀的设计约束。
- 将第 15 件准入和各组消费能力作为分离的验收项。先审后继身份与可复读的全账，保留未定义规则时的阻断。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 补充修订关联后普通件准入评估与能力缺口的检查条件。

## Impact

本次仅规划、指南及离线拒绝测试。经典框架和 AutoMapper.Collection 沿用原定稿，Du.AutoMapper 14.0.2 只验不发。跨组件纯包消费者及其传递依赖采用实际还原图。七个子模块、包身份、依赖、工作流、命令、读者、原账和生产默认值保持不变。不授权外查、审批、发布或生产操作。
