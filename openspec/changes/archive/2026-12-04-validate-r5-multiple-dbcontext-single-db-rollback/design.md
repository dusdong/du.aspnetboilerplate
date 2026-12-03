# Design

## Context

现有 Probe 的 `Write<TEntity>` 通过普通仓储、`RequiresNew` 工作单元和 `InsertAndGetId` 提交写入。`ObserveRoute` 用实际 EF 连接与事务查询 `DB_NAME()`。现有 Python 入口核对两条 `write` 回执、两库独立 SQL 快照及同库重跑 Migrator 的结果，已经能为每库提供一条持久化的成功对照。[Probe](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/aspnet-core/validation/Probe/Program.cs) · [验收入口](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify-r5.py)

## Goals / Non-Goals

每次 Probe 运行覆盖两库各一次成功提交和一次异常回滚。每个工作单元只访问一库，结论限定于公开 R5 实包和本次 SQL Server 组合。历史原版的 Course 路由差异继续由原固定提交复跑。跨库事务、租户隔离与扩展 Provider 另按各自需求验收。

## Decisions

1. **固定消费输入。** 沿用样例指南的 SDK `10.0.404`、`net10.0`、EF Core SQL Server `10.0.15`、签后清单与真实 Migrator。两个入口继续按现有规则冷还原并核对所选包与实载程序集。使用独立回执目录和彼此可区分的两个专用空库，在回执中登记实际提交、SDK、运行时、Provider 和 SQL Server 版本。[样例指南](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/README.md#r5-双库验收)
2. **复用成功对照。** 保留每库现有成功路径、原有两个 `write` 记录和新作用域读回。对照记录由成功 ID、库名和本轮标记识别。给两次回滚尝试另设唯一标记和独立工作单元，按实体与场景关联回执。
3. **把故障放在已证实的 SQL 写入之后。** 经普通仓储和 ABP 工作单元把写入送到数据库；需要时调用工作单元的 `SaveChanges`，在事务内用 EF 正在使用的连接和 `DbTransaction` 执行参数化 SQL，核对库、表及对应 ID 与标记恰有一行。直接 SQL 能排除实体跟踪缓存造成的假阳性。核对成功后才抛出可识别的探针异常。让它离开工作单元作用域，只在作用域外识别该次预期异常。事务由 ABP 在释放期间处理。连接、SQL、断言异常及意外正常完成均应使验收失败。
4. **用独立连接对账。** Probe 结束后可沿用 Python 入口的分库 SQL 快照。按本轮标记分别查出成功一行、回滚零行并核对成功 ID，保留原有库名、表归属、种子和迁移历史检查。把事务内读数、预期异常及终读数写入同一场景的回执。核验器逐项检查四个场景齐全且唯一；进程退出成功但缺少事务内观察也应判失败。
5. **跨仓交付。** Samples 维护 Probe、核验逻辑和复跑说明。主仓维护 DB-05 结论和规范。核对候选与交付的样例内容，确认 Samples 提交可从登记远端取得后，主仓固定该 gitlink。报告现场运行所用输入与回执，GitHub 的维护工具检查独立登记。

## Risks / Trade-offs

- 若插入尚未送达 SQL Server，或探针误把 SQL 异常认作受控故障，仅凭零行终态会误判。要求先取得事务内一行，再识别指定故障，最后取得独立 SQL 终态。
- 若检查器继续只读原有两个成功事件，整批可能漏跑回滚仍报绿。用一份缺少单侧事务内观察的回执做定向反例，确认核验失败。现场保留真实正例，回执省略连接凭据。
