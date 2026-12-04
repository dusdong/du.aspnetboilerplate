# Proposal

## Why

公开 R5 在历史审计列上的两笔落库回执使用 ASCII 参数。维护者需要知道含常用汉字的业务值经实际审计序列化器处理后，在相同列宽边界能读回什么。

## What Changes

- C1 在项目维护的双库样例中采集两笔中文调用的返回值、序列化原文和独立 SQL 读数。
- C2 在 C1 的实际结果符合规范后，用同一轮原件补入审计参数组的正常与等长错文两例，并将这两例接入现有推送 CI。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `core-package-consumption` 扩展历史列的审计参数实测，覆盖中文业务值在两个 UTF-16 长度边界的持久化行为。
- `maintenance-baseline` 扩展历史列回执的离线判定和四组 CI 的具名用例清单。

## Impact

Samples 的 `MultipleDbContextEfCoreDemo` 提供调用、SQL 核验及离线输入。主仓维护 gitlink、离线总入口、工作流与验收记录。发行输入沿用 .NET 10 / 公开 R5 v10.5.4，数据库限 SQL Server 2022 的 Default 历史列。
