# Proposal

## Why

10.6 统一批次提供 ASP.NET Core 宿主集成。业务集成测试另需经典 HangFire 的作业激活器和 TestBase 的模块启动能力，现有包集合不能满足这两项直接依赖。

## What Changes

- 在 aspnetboilerplate 增加独立本地制包入口，从已有工程生成 Du.Abp.HangFire 和 Du.Abp.TestBase 的主包与符号包。
- 用纯包消费者验证测试模块、会话和作业作用域。保留原批次与宿主入口。

## Capabilities

### Modified Capabilities

- abpcore-module-ownership。登记两件可选测试依赖及其独立消费边界。

## Impact

涉及经典框架仓、发行仓和独立 net10.0 测试消费者。仅在本地制备包。源码按后续授权交付，包发行和下游产品变更不在范围内。
