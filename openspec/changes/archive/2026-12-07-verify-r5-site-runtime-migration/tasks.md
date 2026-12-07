# Tasks

## 1. 部署输入与隔离基线

- [x] 1.1 维护方已按[现场记录](../../../../docs/maintenance/r5-site-runtime-migration.md)登记 Samples 自维护部署、两代两入口的构建与公开包、宿主、专用 SQL Server、恢复介质和同租户业务键。
- [x] 1.2 已在选定隔离候选库从源端备份恢复，并用源版本两个实载进程核对实际数据库、29 条迁移和同租户授权查询。升级前恢复点已在另一个独立库读回。[源端回执](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-自维护部署源端回执)

## 2. 同库演练与交接

- [x] 2.1 已核对公开包、目标 Release 构建和依赖图。目标 Migrator 实载 `.NET 10.0.15`、`ASP.NET Core 10.0.15` 和 EF Core／SQL Server Provider `10.0.15`，在同一隔离候选库接续，迁移历史、数据库目录及业务基线一致。
- [x] 2.2 目标 Host 新会话以同一租户和业务键读回，并与独立 SQL 一致。已核对目标实载、目标新增业务、升级后备份的独立恢复及两代 Host 的恢复读回，分别登记介质保留的登录与审计写入、以及恢复复验新增的记录。
- [x] 2.3 已将两代两入口、隔离库及恢复点的脱敏实测结果交回主仓，登记偏差、复跑入口和部署边界。普通克隆核对源码补丁与现场回执通过，文档链接、定向和全仓严格 OpenSpec 校验通过。[权威记录](../../../../docs/maintenance/r5-site-runtime-migration.md) · [复跑说明](../../../../docs/maintenance/r5-site-runtime-replay.md)
