# 10.6.0-preview.1 SimpleTaskSystem 验收回执

2026-12-11 在 macOS 27.2.1（26B131）ARM64 完成正式候选的空库新装、从 `v10.5.4` 直接升级、实际恢复及原库回切。应用使用专属 SQL Server 2022 Developer `16.0.4236.2`（Linux/amd64），镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`，每轮分别创建回环端口、新容器和新数据卷。

## 固定输入和命令

- 主仓 `ef66ec799d781da95ec3df5d47bc9f77dadde6a3` 的当前工具工作树。框架生产提交 `1d0df7d39cabdf131855e11c8a4301a1eb687016`，正式归档位于本机数据卷 `/Volumes/程序开发/Framework_abp/.duabp-10.6-packages.1YCvMa/official`。两轮分别核对生产清单及十一对实际归档，`modules/manifest.json` SHA-256 为 `5b876c1e0182b8c72bed9935a59d61c719b42dcaf2ad3a35a94a7d2686e39fd0`。[制包回执](package-build.md#正式归档及复算证据)
- Samples 源码 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。正式制包映射提供 `10.6.0-preview.1` 包身份（SHA-256 `8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf`）。从固定历史拓扑取得引用位置及两入口包集合（SHA-256 `1f7ce6b060d3abfc32f5b05bb25f253482b2bf5cf5ec23bb4e0f6486c13701ae`），用正式版号写入本轮导出副本。
- 旧版两入口来自主仓 Git 目录的 `r5-samples-preflight-handoff-20261208/C/取件索引.json`，索引 SHA-256 为 `f726ed891b534300dfee4a06471152df332215396cefe215ec997773a57d1ea0`。固定的旧版 `project.assets.json`、发布清单、包和入口 DLL 对照独立摘要。按原发布物生成单独封存的回切 Host 副本。[旧发布物取件与独立摘要](../archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要)
- 隔离的旧 SDK 根只提供 `10.0.404`、.NET 和 ASP.NET Core `10.0.15`。隔离的候选 SDK 根只提供 `10.0.405`、.NET 和 ASP.NET Core `10.0.16`。实际 `--list-sdks` 和 `--list-runtimes` 在 `dotnet-inputs.log` 中。

以下从主仓根运行。`evidence` 为本机数据卷 `/Volumes/程序开发/Framework_abp/.duabp-10.6-samples.vwgRvT`，`official` 为上列正式归档，`old_pickup_index` 为已核实地址的旧发布物索引。实际用的隔离宿主路径分别为主仓 Git 目录的 `preview-publish-session/c/old-dotnet/dotnet` 和 `preview-revision-session/a/dotnet/dotnet`。在新的证据目录复跑时先建权限为 700 的 `install-final` 和 `upgrade` 目录。

```sh
python3 -B eng/next-major-samples/replay.py install --run "$evidence/install-final" \
  --dotnet "$candidate_dotnet" --production-candidate "$official"
python3 -B eng/next-major-samples/replay.py baseline --run "$evidence/upgrade" \
  --dotnet "$baseline_dotnet" --old-index "$old_pickup_index"
python3 -B eng/next-major-samples/replay.py upgrade --run "$evidence/upgrade" \
  --dotnet "$candidate_dotnet" --production-candidate "$official" --attempt 2
```

上列三次均退出 0。候选两轮分别保存于 `install-final/install/` 和 `upgrade/upgrade-2/`。结果、命令参数、工作目录和实际退出码分别见 `result.json`、`commands.jsonl`、`build/commands.jsonl`、`exit`。首次新装与升级均退出 1，诊断为 `'baseSamplesCommit'`。正式制包映射仅登记包身份，接入后从已校验拓扑读取 Samples 身份、项目路径和包集合。两次首次失败均发生在候选还原与迁移之前，新装清理工作副本，升级按原基线用 `--attempt 2` 重试。首次失败点见 `install/install/failure.txt` 和 `upgrade/upgrade-1/failure.txt`。[采用方复跑](../../../docs/maintenance/next-major-samples.md#1060-preview1-正式候选)

## 两入口还原及实载

两轮共四个独立空缓存，所有还原和 Release 发布均退出 0。NuGet 源映射将十一款框架 ID 精确限定到候选文件源，其他依赖从 nuget.org 还原。新装与升级的两个入口各自包图相同。核对缓存主包、包内选定成员、发布文件和探针实际加载的 DLL，宿主共享框架来自指定的 `10.0.16` 目录。

| 入口 | 实际包图 | 实载／仅发布 | PID（新装／升级） |
| --- | --- | --- | --- |
| Migrator | 66 包，含 8 个框架包及独立的 `Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1`。 | 7 个框架 DLL 实载。适配器及两个独立映射 DLL 仅发布。SqlClient `6.1.7` 实载 Unix 成员。 | `79804`／`78775` |
| Web.Host | 94 包，含 11 个框架包及同样两个独立映射包。框架传递解析 NewtonsoftJson `10.0.16`。入口直接声明 Bcl.Cryptography 下限 `[10.0.16, )`，实际选择 `10.0.16`。 | 11 个框架 DLL、独立映射引擎、SqlClient `6.1.7` 的 Unix 成员及 JwtBearer `10.0.15` 实载。Collection 和 Bcl.Cryptography 在该探针仅发布。Bcl.Cryptography 发布 DLL 摘要为 `09ecb24ecbdb6c9a4cb27961661d2618e653b5f8324200c1b5b1067ec0af8ad8`，Migrator 图无该包。 | `79996`／`79025` |

框架包均为 `10.6.0-preview.1`，所选 DLL 均来自 `lib/net10.0/`。逐件摘要、源、资产及发布路径见各轮 `build/<入口>/package-identity.json` 与 `published/`。实际加载与共享框架来源见各轮 `<入口>/loaded.json` 和 `load-reconciliation.json`。

## 数据库与回切

| 阶段 | 独立 SQL 与应用核对结果 |
| --- | --- |
| 候选新装 | 新库 GUID `20258a3b-e48e-4f59-b957-a152c2b04fa9` 的初始用户表数为 0。Migrator 退出 0，记录 32 条指向该库的迁移 SQL 事件，独立 SQL 查得 29 条有序历史。Swagger 200，租户 `Default`（ID 1）成功登录，创建用户 ID 3。同一业务键查询匿名 401、Bearer 200，唯一业务行与独立 SQL 相同。 |
| 稳定起点与验证恢复 | 旧 Migrator PID `72415` 及旧 Host PID `72545` 实载 `10.0.15`，在原隔离库 GUID `2dec7a33-01c6-4df9-86a3-033fbb122ee9` 迁移并写入键 `next11k1d2fedbe9e1ba`（K1，ID 3，租户 ID 1）。对该库的 `COPY_ONLY, CHECKSUM` 备份执行 `RESTORE VERIFYONLY` 并恢复至不同 GUID 的库 `232912f9-5fb2-4d9f-8c28-8563dea7d937`。旧 Host PID `73112` 及独立 SQL 均读回 K1。 |
| 候选接续 | 候选 Migrator 在原隔离库退出 0，三条迁移 SQL 事件证明实连同库。29 条迁移、目录结构四类摘要及 K1 逐项相同。候选 Host 对 K1 的匿名请求返回 401，授权返回 200 且唯一命中 ID 3。创建并读回 `next11k2d2fedbe9e1ba`（K2，ID 4，租户 ID 1），两步均返回 200。授权读数与同库独立 SQL 一致。 |
| 旧版原库回切 | 候选 Host 退出后，以封存副本启动旧 Host PID `79387`，实载 `10.0.15`。原库的 K1、K2 查询各返回 200，独立 SQL 同库核对两键及租户均一致。29 条迁移和列、键、索引、外键摘要保持一致。K2 留在原库，升级前备份的恢复库只有 K1。若采用升级前恢复点，K2 需要从保留的原库另行处置。 |

备份文件 `upgrade/baseline/pre-upgrade.bak` 的 SHA-256 为 `98e7c96f71892b7dcca887b8f3198edb7418a2ae04dc0e6adccdb22b88bc9255`，在权限受限目录留存。原库、恢复库、升级后和回切的独立 SQL 快照分别保留在 `upgrade/baseline/`、`upgrade/restored/`、`upgrade/upgrade-2/`、`upgrade/upgrade-2/rollback/`。新装和升级的 `cleanup/resources.json` 均确认本轮专属进程和工作副本退出、容器和数据卷删除。八个应用 PID 经独立回查均已退出。

## 后续审计取件

下一轮的 Samples 两图使用 `upgrade/upgrade-2/build/Web.Host/project.assets.json`（SHA-256 `78ecef67174ac0bfa5a2e376569b5e89ce9f2f4f6a1f161094e91b71303c9a31`）与 `upgrade/upgrade-2/build/Migrator/project.assets.json`（SHA-256 `896d54c0cf16b0d9e2fb31bb8733d1ef46fc9efb15d406992ada59baaf3e8d90`）。两份新装对照图随 `install-final/install/build/` 一并留存。

从主仓根运行 `python3 -B "$evidence/reconcile.py" "$official" "$old_pickup_index"` 可重新读取实物、包图、发布目录、实载和库快照，并检查进程、容器和卷的终态。首次退出 1，只因容器缺失的检查预期了通用 `docker inspect` 的诊断，而 `docker container inspect` 返回 `No such container`；按实际命令诊断修正后退出 0。摘要 `reconciled.json` 的 SHA-256 为 `7c7574f1afd99f3ad10a9be69384b038ca0838369f966704c810be671998dad1`。

在主仓运行 `python3 -B -m unittest discover -s eng/tests -p 'test_next_major*.py' -v`，21 项通过，包含 Samples 的正式目录缺清单、参数冲突、新旧版本取件及实载与回切反例。按同一命令运行 `test_r5_samples_net10_runtime.py`，14 项通过。OpenSpec 严格校验 18/18，`git diff --check` 退出 0。当前结果覆盖固定样例、macOS ARM64 应用进程及上述 SQL Server 镜像。公开源上的 10.6 签后消费、其他平台和实际应用迁移分别验收。
