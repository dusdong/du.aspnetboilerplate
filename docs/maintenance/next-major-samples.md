# SimpleTaskSystem 候选新装、升级与回切

## 10.6.0-preview.1 正式候选

以下命令用于文件源。复核 nuget.org 实物请用[公开安装与回切](framework-10.6-preview-public.md#公开冷还原与新装)，结果见[本批回执](framework-10.6-preview-release.md)。

固定样例为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。准备两套独立宿主和固定摘要的 SQL Server 镜像。旧宿主使用 SDK `10.0.404` 及两套 `10.0.15` 共享框架，候选使用 SDK `10.0.405` 及两套 `10.0.16` 共享框架。升级起点使用已登记的 `v10.5.4` 两份 .NET 10 发布原件。[复跑环境和旧发布物取件](#固定组合复跑)

使用经典仓 `d557e857` 的[正式批次](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-packages.md)，同号首轮 `1d0df7d3` 仅供追溯。从候选保管方取得正式归档根目录 `official`，其中包含 `modules/manifest.json`、`modules/candidate-mapping.json`、`feed/`、`symbols/` 及两份逐件摘要。在已初始化固定 Samples 子模块的主仓根目录运行以下命令。`install_run` 和 `upgrade_run` 分别指向执行者控制的、尚不存在的绝对路径。

```sh
mkdir -m 700 "$install_run"
python3 -B eng/next-major-samples/replay.py install --run "$install_run" \
  --dotnet "$candidate_dotnet" --production-candidate "$official"

mkdir -m 700 "$upgrade_run"
python3 -B eng/next-major-samples/replay.py baseline --run "$upgrade_run" \
  --dotnet "$baseline_dotnet" --old-index "$old_pickup_index"
python3 -B eng/next-major-samples/replay.py upgrade --run "$upgrade_run" \
  --dotnet "$candidate_dotnet" --production-candidate "$official"
```

两个候选命令均复核正式制包清单和十一对归档，再按固定 Samples 拓扑导出源码。从正式批文件源还原精确的框架包，其余依赖通过 nuget.org 还原。每轮的 Migrator 与 Web.Host 各用独立空缓存发布。Host 项目声明 `Microsoft.Bcl.Cryptography` 下限 `10.0.16`。升级过程在原隔离库验证新入口读回 K1、写入 K2，以及旧 Host 接回原库后的读数。升级前备份恢复到另库，核对其时间点可读的 K1。

若升级在候选 Migrator 启动前失败，可修正原因，在同一基线目录用新的 `--attempt` 值重试。取消升级时，在原基线目录执行 `replay.py cleanup --run "$upgrade_run"`。候选新装或执行后的升级会清理本轮专属进程、容器、卷及私有工作副本，留存业务、包图、发布资产和合成库备份。[本批命令与实测回执](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-consumption.md)

制备 10.6 交接时，将 `upgrade_run` 设为本轮证据根下的 `upgrade/`，将同根 `reconciled.json` 传给 `make_preview_handoff.py --samples`。保留全部尝试及备份。工具要求恰有一次退出 0 的 `upgrade-*`，并核对生产清单、基线、备份和两入口的还原图、实载及结果摘要。

## 历史 11.0.0-preview.1 演练

本演练使用固定的 SimpleTaskSystem `19de4d9f0c2caaeb69af31a52fe3633d37750c15`，起点为 R5 `v10.5.4` 组合中的两份 .NET 10 发布物。本轮沿用 `11.0.0-preview.1`，修订框架生产提交为 `42f4ecca481971d0d76009064ab235b77ed48ee2`。历史 B2 与 C3 可按固定输入复跑。 [起点发布物与独立摘要](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [C3 历史回执](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md)

## 固定组合复跑

准备 Python 3.11 或以上，以及两个明确的宿主路径。将 `baseline_dotnet` 指向具有 SDK `10.0.404`、.NET 和 ASP.NET Core `10.0.15` 的旧宿主，将 `candidate_dotnet` 指向具有 SDK `10.0.405`、两套共享框架 `10.0.16` 的候选宿主。另需可运行 Linux/amd64 容器的 Docker，以及复跑工具固定摘要的 SQL Server 2022 Developer 镜像。Docker 须能绑定本轮权限受限的工作目录。命令为专属容器接受 Developer 版许可。两入口冷还原还需要访问已登记的 NuGet 第三方源。[旧发布取件格式](../../eng/r5-samples-runtime/README.md) · [复跑工具](../../eng/next-major-samples/replay.py)

从普通主仓克隆复跑时，初始化 `aspnetboilerplate-samples` 子模块，确认固定提交 `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 可按 Git 对象导出。构建阶段使用主仓随附的归档映射。向保管方取得修订批同一提交生成的十一份主包及独立 `nupkg.sha256`，在包目录中用 `shasum -a 256 -c "$candidate_checksums"` 逐件核对。复跑 B2 原件使用协调仓 `e927ee9511411fc95e780aef9c7958cba392aef2` 的工具和原清单。构建需要 Samples 源码及 NuGet 依赖，后续业务升级和回切另需两份旧版发布原件及专属 SQL 实例。[B2 批次证据](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md)

从主仓根目录运行。先把旧取件索引中的原件地址指向收到的两个旧版 `net10.0` 发布目录。把 `run` 设为本轮新目录，其父目录应由执行者控制。旧应用会在本机新建的专属 SQL 实例中写入 K1，备份后恢复到另一个库，分别用旧应用及独立 SQL 核对 K1。SQL 实例与源库留到候选步骤，恢复库用不同库名和 GUID 存在于同一专属实例。

```sh
mkdir -m 700 "$run"
python3 -B eng/next-major-samples/replay.py baseline --run "$run" --dotnet "$baseline_dotnet" --old-index "$old_pickup_index"
```

从保管方分别取得十一份候选包和独立的 SHA-256 清单。将 `candidate_feed` 指向只含十一份候选 `.nupkg` 的目录，将 `candidate_commit` 设为该批签收的完整框架提交。工具会检查每份包的 `.nuspec repository.commit`，再将 Migrator 和 Host 从固定 Samples 源码导出到两个独立目录，各用自己的空缓存还原并发布。NuGet 精确映射十一项框架 ID 到本地候选源，其余依赖走 nuget.org。候选 Host 与 Migrator 分别解析 11 和 8 个框架包，各另有 `Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1`。候选 Web.Host 的导出副本声明 `Microsoft.Bcl.Cryptography` 下限 `10.0.16`，候选 Migrator 的图中应无此包。工具核对选定资产及发布字节。[候选构建入口](../../eng/next-major-samples/build.py)

```sh
python3 -B eng/next-major-samples/replay.py upgrade --run "$run" \
  --dotnet "$candidate_dotnet" --feed "$candidate_feed" --checksums "$candidate_checksums" \
  --candidate-commit "$candidate_commit"
```

候选 Migrator 接续原隔离库，之后候选 Host 对同租户、同分页和同 K1 发匿名及 Bearer 请求，用独立 SQL 核对业务用户。候选应用再提交 K2 并从新请求读回。工具随后停止候选 Host，用同一原库启动基线时独立封存的旧 Host 副本，验读 K1、K2、29 条迁移及目录结构。回切副本在候选开始前和回切启动前各核验一次完整发布摘要。候选验证 CoreLib、System.Text.Json 及对应 ASP.NET Core DLL 的实载目录，回切沿用基线记录的宿主和 `10.0.15`。发布文件与 PID 实载各有记录，未由该业务路径实载的程序集以 `published-only` 登记。

如果候选在启动 Migrator 前失败，可按诊断修正并用同一原库及新的 `--attempt` 重试。完成或候选已开始执行后的失败会回收专属进程、容器、卷及私有工作副本。取消候选操作时，可在旧版基线成功后运行 `cleanup`。保留备份及独立摘要时按合成测试数据库保管。[候选和回切脚本](../../eng/next-major-samples/replay.py)

## 2026-12-11 实测结果

B2 批次在 macOS 27.2.1 ARM64、.NET 和 ASP.NET Core `10.0.15`、Linux/amd64 SQL Server Developer `16.0.4236.2` 上以新的隔离实例完成整轮演练，两入口冷还原、发布和候选升级均退出 0。旧版写入的 K1 在不同 GUID 的实际恢复库中由旧 Host 和独立 SQL 读回。候选迁移原库后，同一 Host 的 K1 查询返回匿名 401、Bearer 200 且唯一命中租户 `Default` 的用户 ID 3。候选应用写入 K2，读回用户 ID 4。候选 Host 退出后，旧版 `10.5.x` Host 接回原库，应用和独立 SQL 均读回 K1、K2，29 条有序迁移及列、键、索引、外键的摘要一致。升级前备份经实际恢复验证，只包含 K1。同库回切保留 K2，若恢复该备份需另行处理之后的写入。

Migrator 还原 66 包，八个候选框架包中七个实载，`Du.Abp.AutoMapper` 和两个独立映射包在该路径为 `published-only`。Web.Host 还原 94 包，十一份候选框架包和独立 `Du.AutoMapper` 均实载，`Du.AutoMapper.Collection` 为 `published-only`。两入口均实载 SqlClient `6.1.7` 的 Unix 成员，Host 实载 JwtBearer `10.0.15`。本轮专属 SQL 容器、卷、六个应用进程和私密工作目录均已回收。保管方可分别提供实际归档与 `.nuspec`、两个入口的 `build/<入口>/package-identity.json` 和发布资产、进程的 `loaded.json` 与 `load-reconciliation.json`、各阶段 SQL 和 HTTP 原始读数，以及受限保管的测试备份及独立摘要。

## 采用方的回切条件

为拟升级的真实应用冻结当前 Host、Migrator、包图、配置和通过实际恢复验证的恢复点。从实际迁移清单和业务模型确认候选迁移差异，并在应用自己的隔离副本执行同租户读写及旧版回切。现场可用同库回切的条件包括旧入口仍兼容迁移后的结构，能从目标库核对升级前及候选期间的写入。若只能恢复升级前备份，要在独立库实际读回，并记录该恢复点以后写入的处置。生产实例、其他 Provider、其他迁移集合及部署支持补丁分别验收。[运行时支持政策](r5-runtime-support-policy.md) · [旧版同库接续与恢复实例](r5-site-runtime-migration.md#samples-目标接续与恢复回执)
