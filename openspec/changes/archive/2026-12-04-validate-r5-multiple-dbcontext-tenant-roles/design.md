# Design

## Context

主仓 `afc0004` 的 Samples gitlink 为 `d291e7af`。Probe 已引用样例 Application 和 Migrator 模块，后者通过 `IdentityRegistrar` 注册角色服务所需的 Identity 组件。`Role` 继承 `IMayHaveTenant` 语义，EF 默认按当前工作单元的租户 ID 过滤，宿主对应 NULL。`Person` 和 `Course` 都是普通实体，`Second` 由样例解析器单独路由。

## Goals / Non-Goals

通过 DI 解析的 `IRoleAppService` 实测共享库的默认角色隔离，覆盖查询及有权限的更新。适用范围限于 Default、样例的角色操作和该次公开包。Web 登录、数据库按租户拆分与跨库事务各有独立的验收条件。

## Decisions

1. **沿用公开包入口。** 使用 `R5Sample=true`、`net10.0` 和现有专用 SQL Server 双库配置，复用空库迁移、包图与实载核对。DB-07 采用独立运行模式，在专用库完成首迁和既有种子断言后增加角色数据。DB-05 的默认命令继续使用原来的种子计数，避免额外租户影响其历史断言。
2. **固定三个身份。** 使用种子宿主、默认租户 A 和通过样例租户服务新建的共享库租户 B，确认 A、B 的 ID 不同且都落在 Default。按实际宿主和两租户管理员建立 ABP 会话。每次调用在新的 DI 作用域和工作单元运行，记录会话、工作单元租户和 `MayHaveTenant` 开启状态，通过 `Pages.Roles` 的本方操作确认权限。测试数据统一用本轮前缀标识，不依赖种子 ID 或列表顺序。
3. **沿用角色服务语义。** 通过 `CreateAsync`、覆盖三条标记的列表调用及 `UpdateAsync` 行使业务路径。三个身份的列表按本轮角色集合比较。A、B 对自身的更新用不同显示名，交叉更新用另一个值。两次交叉更新均应定位到角色管理器找不到目标 ID 的路径。未取得权限、服务未启动、映射错误等异常需单列为运行失败。
4. **绑定业务结果与 SQL。** 在创建、本方更新和交叉尝试后，用独立连接在 Default 核对库名、`AbpRoles` 的 ID、`TenantId`、业务标记和显示名。用成功更新后的值作最后一次比较基准。保留脱敏后的环境、公开包身份、命令、退出码和逐场景读数。两个库仅用于本轮演练，完成后回收。

## Risks / Trade-offs

已有 DB-05 核验器对 Default 的种子角色和租户集合做精确匹配。实施时把新增租户限制在 DB-07 的独立运行内，沿用 DB-05 的原断言做回归。DB-07 的失败按实际入口与读数登记，仅在目标业务和 SQL 观察齐全时确认对应场景。[四个验收场景](specs/core-package-consumption/spec.md)

## 实施记录

首迁继续走原 Migrator。DB-07 的角色 Probe 引用样例 Application 和 EF 模块并复用 Identity 注册，启用正常 ABP 事件总线。租户服务为 B 的管理员角色写入授权后，实体变更事件使既有权限缓存失效。初次名称校验失败与第二次缓存未失效的原件均已留存。[两次失败与修复](../../../../docs/validation/samples.md#初次运行与恢复)
