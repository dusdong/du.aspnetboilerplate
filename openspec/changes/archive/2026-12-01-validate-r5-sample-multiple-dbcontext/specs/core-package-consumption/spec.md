# Spec Delta

## ADDED Requirements

### Requirement: R5 多 DbContext 样例使用可追溯的公开包

主仓 SHALL 提供原版对照和公开包消费的复验记录，固定样例源码、包输入及实际运行环境。兼容结论限定于 `net10.0`、EF Core SQL Server `10.0.15` 与该次实跑环境。

#### Scenario: 固定原样例复现行为

- **WHEN** 从登记的 Samples 原样例还原并运行 `net8.0`、ABP `9.3.0` 对照
- **THEN** 记录所用 SDK、运行时、实际依赖、命令和退出码，以及两库迁移、种子、仓储路由和连接的观察结果，包括原版已有的差异或失败

#### Scenario: 从空缓存运行公开 R5 消费入口

- **WHEN** `net10.0` 样例从独立空缓存按 R5 `v10.5.2` 公开清单还原、构建并运行
- **THEN** 所需公开包的版本、来源与归档摘要可核对。映射三包解析到 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1`，实际使用的沿用 Du 框架包解析到 `10.5.1`
- **AND** 定向消费入口与 Migrator 的依赖图、所选资产和实际加载的框架及 Provider 程序集可互相追溯。每个框架程序集来源唯一，所加载的框架程序集保留既有身份
- **AND** 包输入、依赖或加载证据有冲突或缺失时，验收记录定位失败并保留实际得到的结果和未执行事项

### Requirement: 多 DbContext 样例按仓储路由到对应 SQL Server 库

首轮 R5 样例 SHALL 在正常 ABP 模块和工作单元内使用 `Default` 处理 `Person`、使用 `Second` 处理 `Course`，并保留各自的 SQL Server 连接归属。

#### Scenario: 两个仓储提交并从各自数据库读回

- **WHEN** 正常 DI 解析的两个仓储分别在工作单元中写入带有本轮唯一标记的 `Person` 和 `Course`，工作单元完成后用新作用域读回
- **THEN** 两个仓储分别返回预期 ID 和标记，实际使用对应的上下文类型和目标库
- **AND** 对两个 SQL 库独立核对 `DB_NAME()`、表归属和业务行。`Persons` 及其记录只出现在 `Default`，`Courses` 及其记录只出现在 `Second`，并保留反向查询的结果

#### Scenario: 在两个上下文分别传入调用方拥有的现有连接

- **WHEN** 在各自的已迁移库中，通过正常上下文解析向两个注册分支分别传入调用方已打开的 `DbConnection`
- **THEN** 各上下文在正确的数据库使用原连接对象。释放上下文后，调用方仍能在原连接上执行查询，并能自行关闭和释放连接
- **AND** 通过连接字符串建立连接的独立对照也命中对应库，结束作用域后由上下文或工作单元释放自身管理的连接资源

### Requirement: 多 DbContext 样例按各自迁移历史初始化并重跑

样例 Migrator SHALL 在专用 SQL Server 数据库应用两套既有迁移，并在同一对库上可重复运行。主仓 SHALL 保存按库核对的迁移、种子及业务行证据。

#### Scenario: 首次运行实际 Migrator

- **WHEN** `Default` 与 `Second` 配置指向两个名称可区分的专用空库，运行样例 Migrator 的正常入口
- **THEN** 两库的 `__EFMigrationsHistory` 各自匹配对应的历史迁移 ID，`Persons` 和 `Courses` 在各自库中创建
- **AND** `Default` 生成样例的宿主和默认租户种子，`Second` 只应用自身迁移并保持 `Courses` 初始为空

#### Scenario: 业务数据写入后重跑 Migrator

- **WHEN** 两个样例仓储完成业务写入后，在同一对数据库再次运行 Migrator
- **THEN** 两库历史迁移 ID 无新增或重复，约定的种子记录及归属无新增或变化，两条业务记录的 ID、内容与数据库归属保持一致
- **AND** 验收将真实进程退出码与分库 SQL 结果对账，并登记原版与 R5 实际观察到的差异
