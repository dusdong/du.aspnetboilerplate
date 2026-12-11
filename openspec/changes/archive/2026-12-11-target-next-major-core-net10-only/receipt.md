# 11.0.0-preview.1 本地候选验收

2026-12-11 在开发分支 `codex/net10-next11` 验证下一主版本。主仓开工基点为 `1b470dd823cc10b1dd905abc63fbf953ea56a86f`，框架 gitlink 为 `4ee958b9747dbff17030aa470a15750d5b513d2c`，Samples 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。主仓保留开工时的规划修改，1.1–1.2 的[历史输入](inventory.md)不变。

**本轮取件以框架提交 `5bdb422883a63aed919891085c4962d29868be1c`、树 `89228ba17dc188a37c2c6159df55cb201d9eaec1` 为准。** 主仓 gitlink 仍指向原发行线。候选源码、包源和完整现场日志仅存本机。包内 Source Link 指向该提交，已对本地文件复算，尚无远端可取证明。公开框架组合维持 `v10.5.4`，其中各包版本见[签后基线](core-baseline.json)。

[逐项目输出](candidate-projects.json) · [两端测试和跳过明细](candidate-tests.json) · [包、符号和依赖摘要](candidate-packages.json) · [任务表](tasks.md)

## 源码及契约

- 在 63 个已求值项目中，五个双目标核心及 50 个旧单目标、4 个双目标调用方改为 `net10.0`。另外两个测试项目原本就使用 `net10.0`，已重建。默认 `Abp.sln` 共 61 个项目。解外 `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 沿 `Abp.ZeroCore.EntityFrameworkCore` 进入核心，单独还原和 Release 构建通过。解内独立 `Abp.Web.Resources` 仍为 `net9.0`，随默认解构建。解外独立的 `Abp.EntityFrameworkCore.EFPlus.Tests` 保留 `netcoreapp2.2`，仅核引用图。
- 清理 EF 查询编译、批量更新的旧目标分支和旧目标专属依赖组。保留 .NET 10 的两参数查询编译签名与 `Action<UpdateSettersBuilder<TEntity>>` 批量更新接口。Demo 插件路径随目标更新。Redis 的 `Deserialize` 首次构建出现 `CS0121`，显式使用原有字符串转换后解除歧义。
- 普通核心包、程序集和根命名空间按原 `Abp` / `Abp.*` 身份求值。仅显式制包时使用 `Du.*`。普通 Release 输出和实包成员分别对照签后 `net10.0` 契约，五份程序集身份、1,054 个可见类型、8,216 条公共及受保护 API、39 份嵌入资源一致。程序集版本为 `10.5.1.0`，制包版本为 `11.0.0-preview.1`。同一 `net9.0` 直接源码引用在 `4ee958b9` 还原成功，在单目标源码仅报 `NU1201`。
- 初版 `de0009d7` 的 macOS 整解中，六个文件名用例假定宿主始终为 Windows，另一个缓存用例依赖 800 毫秒墙钟。第二版 `12771994` 仅修改两份测试。按实际系统核对文件名规则，并区分 Blob 与容器 API。缓存以可控时钟核对过期前一刻和边界，连续三代对象均受检。定向 6+4 通过。再次核实两提交间的产品源码、项目文件和制包输入均相同，沿用未受影响的解外构建和旧目标源码对照。最终提交仅调整 Windows 工作流的测试环境和复跑说明。尽管产品源码未变，生产提交身份仍会改变包字节。三次本地构建各用独立目录，同版本不同批次的包不可混用。

## 默认解与 Windows

在 macOS 27.2.1 ARM64 及 Windows 11 Pro 10.0.26300 ARM64 分别使用候选 Git 归档、独立空缓存、SDK `10.0.404`、.NET 与 ASP.NET Core `10.0.15`。两端均完成还原、Release 构建、五个实际单目标 DLL 检查和整解测试。Windows 为本机 UTM 来宾，最终采到的 39 个任务进程全部原生运行，其中识别出 17 个 testhost。结果覆盖按 18 份 TRX 单独确认。本轮未运行远端 Windows x64 工作流。

从框架候选检出根目录按 `doc/next-major-build.md` 执行。为独立缓存设置 `NUGET_PACKAGES`、`NUGET_HTTP_CACHE_PATH`、`DOTNET_CLI_HOME`，配置文件只登记 nuget.org。

```sh
dotnet restore Abp.sln --configfile "$config" -p:Configuration=Release -p:GeneratePackageOnBuild=false --disable-build-servers
dotnet build Abp.sln -c Release --no-restore -p:GeneratePackageOnBuild=false --disable-build-servers
dotnet test Abp.sln -c Release --no-build --no-restore -p:GeneratePackageOnBuild=false --logger 'trx;LogFilePrefix=results' --verbosity normal --disable-build-servers
```

第二版候选的 Windows 首次测试为 1,734 通过、2 失败、7 跳过。两项本机回环测试先收到要求代理的拒绝，测试要求的是地址策略拒绝。保留失败报告后，在相同产物上仅对测试子进程设 `HTTP_PROXY=http://127.0.0.1:9` 和 `NO_PROXY=127.0.0.1,localhost,::1`，把本机测试端点明确列为直连，再运行整解。未修改系统代理、应用策略或用例预期。首次旁路采样的 PowerShell 类型别名也未在 Windows PowerShell 5.1 解析，复跑按 `System.UInt16` 采集。最终提交将实测条件固定在工作流的测试步骤和框架子仓构建说明。还原与构建不使用这组测试环境变量。

| 每个系统的 TRX 明细 | 通过 | 失败 | 跳过 |
| --- | ---: | ---: | ---: |
| Abp.Tests | 1121 | 0 | 2 |
| Abp.AspNetCore.Tests | 171 | 0 | 0 |
| Abp.EntityFrameworkCore.Tests | 85 | 0 | 0 |
| 其余受影响测试 | 359 | 0 | 5 |
| **整解** | **1736** | **0** | **7** |

两端各 18 份 TRX，按全名、参数、次数、结果及跳过原因逐行一致。沿用 [R1](../../../../docs/maintenance/r1-dotnet10-runtime-migration.md#本地行为结果) 中每个项目一份基线，双目标的 Abp.Tests 取 .NET 10 那份。无缺项或新增跳过。多出的 36 项为 AppView 14 项、Webhook 命名客户端 6 项和出站策略 16 项。22 项查询过滤增量、12 项名称含 tenant 的 EF Core 测试和 Module Zero 4 项批量更新都通过，各组可能重叠。macOS 另按批量更新过滤器确认 4/4。既有跳过为 Castle Unicode 注册、资源本地化及五项 OData。MailKit 四处 Fact 均被注释，报告为零项，不计为通过。普通 Git 归档构建存在源控信息缺失、重复 SourceLink 引用及裁剪相关警告，正式制包另用独立 Git 检出验证 PDB 与源文件。

## 制包及独立消费

在候选 Git 检出中按 `nupkg/README.next-major.md` 依次运行 `python3 -B nupkg/pack-next-major.py` 的 `core`、`modules`、`mapping` 子命令。用本页完整提交、`refs/heads/codex/net10-next11`、[固定映射](candidate-mapping.json)和同一个新输出目录。映射验证另传主仓绝对路径。五个核心和六个配套包仅含 `net10.0` 目标，主包和符号包各 11 件，已逐件核对来源提交、许可、图标、包成员、编译与运行资产、PDB、程序集与资源。Portable PDB 仍包含本机制包路径，对外分发前需复查路径映射及远端取件。六件配套为 AutoMapper 适配器、Castle.Log4Net、AspNetCore.SignalR、Zero.Common、ZeroCore 和 ZeroCore.EntityFrameworkCore。

五条核心边均为精确版本 `[11.0.0-preview.1]`。除两条经 Common 进入核心的链外，还验证了 `Du.Abp.AspNetCore → Du.Abp`。独立的 `Du.AutoMapper 14.0.1` 与 `Du.AutoMapper.Collection 11.0.1` 从 nuget.org 还原并核对签后包。配置初始化、原用户对象与角色保留、按键更新及增删集合元素、真实 SQLite 查询投影均通过。

按[最小后端命令](../../../../validation/minimal-backend/README.md#下一主版本候选)从主仓根目录执行。三个还原场景及缺边副本分别使用新缓存。最终报告的 14 个阶段均通过。

| 输入 | 实测结果 |
| --- | --- |
| `net10.0` 直接引用两个候选入口 | 解析 48 包。PID 1844 实载的五个 DLL 与包成员一致。POST 201，活动 SQLite 事务与完成事件的事务 ID 相同。GET 200 使用另一请求、作用域、工作单元和上下文，只读回 `8df27508-4dd1-45f5-b9c6-927f43e5fd1b` 一条记录。独立 SQLite 3.53.3 只读查询一致 |
| `net9.0` 选用现行公开组合 | 还原退出 0，66 包，五个签后旧包及对应 DLL 摘要一致 |
| `net9.0` 选用新候选 | 还原退出 1，两个直接候选均报 `NU1202`，只支持 `net10.0` |
| 移除 ASP.NET Core 到核心的直连 | 副本还原退出 0，五包仍可达。包图核对器退出 1，定位 `Du.Abp.AspNetCore → Du.Abp`。首轮夹具改写 XML 命名空间造成的无效包已修正 |

冻结 R2 双目标和四条边仍按原始输入复核。新消费入口按发行线核对，未将新规则套入历史验收。

## 两入口升级与回切

[采用方操作指南](../../../../docs/maintenance/next-major-samples.md) · [逐包、PID、业务键、结构与迁移历史](candidate-samples.json)

从指定 Samples 提交导出两个独立副本，按入口替换精确包引用。原应用使用 12 月 8 日封存的 .NET 10 Migrator 89 件、Web.Host 463 件发布原件，逐件核对[独立摘要入口](../../../../eng/r5-samples-runtime/net10-input.json)。最终在 macOS ARM64、隔离 SQL Server 2022 Developer `16.0.4236.2` 上，以同一轮 `b32d311ade94` 完成以下步骤。

1. 旧应用在原库 `sts_next11_b32d311ade94` 的 Default 租户写入 K1（ID 3）。备份实际恢复到另一库，原库 GUID 为 `764959e0-7035-4f71-a69e-c8c756b9e1ce`，恢复库 GUID 为 `5894af02-c032-4899-98f5-a22264b643d5`。恢复库的旧 Host 和独立 SQL 均读回 K1。
2. 以两个新缓存分别还原和发布，Migrator 解析 66 包，Web.Host 解析 94 包。核对实际依赖图、包源及字节、发布成员、实载路径与摘要。Migrator 发布 8 件框架候选及两个独立映射包，其中 7 件框架程序集实载，适配器、引擎和 Collection 仅发布。Web.Host 发布 11 件框架候选及两个独立映射包，11 件框架程序集和引擎均实载，Collection 仅发布。独立映射探针另有 Collection 的实载与业务证据。
3. 在原库先运行候选 Migrator（PID 95614，退出 0），再运行 Web.Host（PID 95821）。两进程实载 SqlClient `6.1.7`，Host 实载 JwtBearer `10.0.15`。同一租户、K1 与分页参数访问 `User/GetAll`，独立标记的匿名请求为 401 且无业务结果，合法会话为 200 且唯一读回 K1。候选应用随后写入并读回 K2（ID 4）。连接事件、应用响应和独立 SQL 的库身份与读数一致。
4. 随即切回预先封存的旧版 .NET 10 Host（PID 96143），从原库逐键读回 K1 和 K2，SQL 读数一致。29 条有序迁移历史与实写 `ProductVersion=10.0.15`、列、键、索引及外键摘要均未变。回切没有用备份覆盖原库，K2 完整保留。恢复点只含 K1，若改用该备份必须另行处理 K2。

先前尝试曾因缓存目录尾部分隔符误判，以及运行后的旧 Host 副本新增文件而未完成回切。现按解析后的目录对账，另存从未启动的旧 Host 副本并在回切前重验。最终结论只采用最后一轮完整证据。未接触生产实例，其他 Provider、架构和实际业务迁移需另验。

## 取件与复核

本机证据根为主仓 `.git/next11-20261211/`。普通克隆可以读取本页相邻的四份候选清单。复算原始日志、包和数据库取证需另取以下本机材料。不同批次之间禁止仅按版本号取件。

归档后，仓内消费输入使用本目录的 [API 基线](core-baseline.json)、五份 `api-net10/` 文件和 [Samples 包映射](candidate-mapping.json)。保管方可分别交付 C3 主包、符号包及独立摘要。按所选入口准备公开依赖源、Samples 源码或旧版发布及数据库演练材料。[归档接续复验](../2026-12-11-deliver-next-major-core-source/receipt.md)

| 范围 | 证据根下的路径 |
| --- | --- |
| 源码、解外和负例 | `A/交接.md`、`review/source-v3.json`、`review/final-source-v3.py` |
| macOS 与 Windows | `B/mac4/commands.jsonl`、`B/win3/evidence/commands.log`、两端的 `trx-audit.json`、`review/crosscheck-v3.py`。初次失败与环境复跑记录在 `B/mac2`、`B/win2`、`B/winretry` |
| 11 主包和 11 符号包 | `C3/feed`、`C3/symbols`、`C3/nupkg.sha256`、`C3/snupkg.sha256`。在各自目录从上一层用 `shasum -a 256 -c` 核对。最小后端使用 `C3/core-nupkg.sha256` |
| 映射与最小后端 | `C3/mapping/business.json`、`D/final-c3/next-major-46lvtd9o/report.json`、`review/check-consumer-v3.py` |
| 应用实测 | `E/run-4/baseline`、`E/run-4/restored`、`E/run-4/upgrade-1` 及其 `rollback` 和 `cleanup`。原件索引为 `E/run-4-final-evidence.sha256` |
| 主仓 | `任务记录.md`、`review/python.log`、`review/peer-final/` 和 `review/gates/` |

在主仓执行 `python3 -B eng/tests/run_verify_maintenance_python_tests.py`，维护 Python 全套 611/611，零跳过。最小后端与 Samples 的定向测试分别为 6/6、7/7。主仓使用当前工作树保留实现、规划与回执，未更新 gitlink。框架开发树另留一行 README 既有许可链接修正（`LICENSE.md`），不属于制包输入。复跑制包请从上列提交的干净副本启动。没有推送、合并、公开发包、部署或 OpenSpec 归档。

独立复审对照实际 Git 对象、两端 TRX、22 个主包及符号文件、871 条非嵌入源码记录、两类消费者和同库回切。制包、最小后端及 Samples 的证据摘要分别复算 309/309、94/94、308/308。Windows 来宾保持开工时的运行状态，任务目录和临时传输服务已撤销。演练进程均退出，专属 SQL 实例、卷和私密工作副本已回收。

`openspec-cn validate target-next-major-core-net10-only --strict --no-interactive` 通过。`openspec-cn validate --all --strict --no-interactive` 通过 18/18。对 22 份关联文档核实 826 个本地链接、406 个锚点，未发现缺失。主仓、候选提交和工作树的 `git diff --check` 以及主仓新增文件检查均通过。
