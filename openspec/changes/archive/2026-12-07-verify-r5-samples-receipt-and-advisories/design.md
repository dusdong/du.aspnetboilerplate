# Design

## Context

[现场迁移归档](../2026-12-07-verify-r5-site-runtime-migration/tasks.md)保留真实运行结果。[公告匹配归档](../2026-12-07-match-r5-nuget-advisories-to-consumer-graphs/tasks.md)保留 12 月 6 日十个入口的核验。主仓 `e11013dc7cca549011b1ca82ef9f238797bfcdf7` 已交付消费图计数校验，`de397d3374c8a9e66a51bf0f0d37b8db7ad5e4b0` 固定 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。两条工作线可各自验收，公告应用范围以各自已取得的证据判定。

## Goals / Non-Goals

- 普通克隆可离线重放现场回执，并从已登记的包图、进程、独立 SQL 和恢复读数核对结论。
- Samples 的 NuGet 适用性可用官方单轮快照和隔离还原原图复算。各入口保留自己的范围、命中、处置和缺口。
- 范围限于公开 `v10.5.4` 的固定 Samples 与受公告变化影响的既有图。重新现场部署、生产切流、完整维护窗口、变更维护包及关闭既有暂停事项均在本变更范围之外。

## Decisions

### A · 用原回执建立两条独立证据链

**实载与包资产。** 从各进程登记的入口与 TFM 取得期望组件集合，逐一核对角色、入口 DLL、发布清单及共享框架。三个必需包为 `Microsoft.EntityFrameworkCore`、`Microsoft.EntityFrameworkCore.SqlServer` 和 `Microsoft.Data.SqlClient`。本次源端分别解析 `9.0.18`、`9.0.18`、`5.1.6`，目标分别解析 `10.0.15`、`10.0.15`、`6.1.7`。实载行须匹配对应入口的已解析包键、程序集名、运行资产路径与 SHA-256，再与该发布文件的相对路径和摘要对账。用预期集合检查缺项及错版本，诊断落到具体进程和组件。[核验器与原回执](../../../../docs/maintenance/r5-site-runtime-evidence/verify.py) · [四入口构建与产物](../../../../docs/maintenance/r5-site-runtime-replay.md#构建四入口)

EF Core 与 SQL Server Provider 可用 `builds.<entry>.selected` 中的运行资产摘要。SqlClient 的实载为 `runtimes/unix/lib/<TFM>/Microsoft.Data.SqlClient.dll`，回执的 `selected.runtime` 只登记通用 `lib/` 文件。用对应正式入口的原 `project.assets.json`、发布 `.deps.json` 中的 `runtimeTargets` 及缓存包里的精确成员建立归属与独立摘要。参考或通用 DLL 的摘要无法证明进程加载了该 unix 资产。需带入普通克隆的额外信息收敛为带来源、轮次、入口、路径和校验摘要的脱敏补充清单。原件由保管人提供，见现场验收机 Git 目录 `r5-samples-site-20261207/p1/` 的 `handoff.md`、`candidates.json` 与 `round-1/<TFM>-<入口>/`。四入口的包资产各按这轮冷还原和发布取证。

**实际连接与独立查询。** 逐进程对账 PID、实际 SQL 命令及所连库的服务器名、库名、数据库 ID 和 GUID，保留可核对的家族 GUID。用 `sql.sourceBaseline.identity`、`sql.targetMigrator.identity`、`sql.retained.candidate.identity` 将源 Migrator、源 Host、目标 Migrator、目标 Host 各自归到候选库。升级前恢复 Host 对应 `sql.retained.preProbe` 的实际复验库 ID 9，升级后恢复 Host 对应 `postRestore` 库 ID 8。另将升级前控制库 `preControl`（ID 7）绑定至同一升级前备份及该控制库自己的独立查询。其身份与 ID 9 分别核对。共享家族 GUID 只能佐证恢复关系。每个恢复读数保留独立库身份及介质来源，继续验证原有的迁移、授权查询、保留写入和复验自身新增写入。[目标与恢复回执](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执)

**验收方式。** 保留 `receipt.json` 和 `samples-build-input.patch` 原字节及摘要，修订 `verify.py` 后更新其 `SHA256SUMS` 条目。回归在独立临时目录运行语义核验，两处反例各从原回执生成，不改生产回执或登记摘要。保留默认调用与 `--sample-source` 的使用方式。核验时先校验原件摘要，再验证分析判据，摘要拒绝本身无法证明语义反例有效。

**整段实载观测的缺失诊断。** 复审副本仅移除 `processes.target-host.provider` 对象，修复前的语义核验退出 `1` 并抛出 `KeyError: 'provider'`。先核对该进程的实载观测对象，再执行包级检查。对象缺失时走既有可读的校验失败路径，诊断指出完整的 `processes.target-host.provider`。对象存在但缺少单个包时，沿用字段加所缺包键的诊断。语义回归用由完整原件单独派生的缺段副本，复验原正例与单项缺包反例。[离线核验](../../../../docs/maintenance/r5-site-runtime-replay.md#离线核验)

### B · 用完整快照匹配新增图，用变化复查旧图

**快照与检查点。** 从 NuGet 的 12 月 6 日完整水位 `2026-12-06T01:29:58Z` 接续，登记 12 月 7 日抽查的来源与覆盖。实施时从官方全球 CDN 索引获取当前轮次及其全部页面，按仓内快照格式保存原文和独立摘要。登记索引列明的 URL、实际取得的 URL、HTTP 状态、索引 `@updated`、请求与采集 UTC 时间、重定向及各页字节 SHA-256。用该轮完整有效集合匹配新增图，即使两轮差异为零。较早区域缓存或缺页时保留最后可核对水位及需补的具体来源和时间。[历史水位](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [快照清单格式](../../../../docs/maintenance/r5-nuget-snapshot-diff.md#运行命令)

**隔离还原图。** 读取现场原件 `r5-samples-site-20261207/p1/round-1/<TFM>-<入口>/SimpleTaskSystem/aspnet-core/src/<项目>/obj/project.assets.json`。原始最终图的 SHA-256 可与 `receipt.json` 中各入口的 `assetsSha256` 对账。子图按各入口各自保存的还原原件和同轮构建日志登记。Web.Host 的子图为 Application、Core、EntityFrameworkCore、Web.Core，Migrator 的子图为 Core、EntityFrameworkCore。共用项目在两个入口各保留一条引用。原图缺件时可按固定源码、SDK `10.0.404`、`R5Sample=true` 和源端 `R5SampleNet9=true`、观察器关闭及每入口的空缓存和公开源重建。保留重建与现场图各自的来源、摘要和差异，缺少历史原件的部分继续标注。[四入口隔离命令](../../../../docs/maintenance/r5-site-runtime-replay.md#构建四入口)

**历史复用。** 已对照现场与 12 月 6 日 `net10.0` 两入口及六个各自子图的实际包 ID、版本和依赖边。最终图包数为 Web.Host 94、Migrator 66。两次还原的路径和原图摘要可不同，复用时逐图记录摘要、目标键、请求条件、依赖及相关运行资产是否相同。公告范围、实际包及有出处的上游版本、适用资产和对应实载或回补依据都相符时，沿用相关处置。变化触及的旧包名、上游原名及其他既有入口也用本轮快照复核，追加本轮结果并保留历史报告。既有样例观察器和固定模板各沿原证据归属。

**匹配和处置。** 复用现有比较器及匹配器。逐入口及子图报告实际包与上游映射，覆盖行按已核验 `packages` 长度计数。映射以 12 月 6 日 `A/materials/graphs/evidence/upstream-mappings.json` 为起点，新增或变化项核对具体维护包、原包名、源码版本和完整基点。每个命中保留引入路径、公告 URL、区间、严重度及处置。分别登记签后实物、回补和实际加载依据，明确最终图、子项目、构建工具或运行环境的影响与承接人。缺少快照页、原图、映射或运行适用证据时，保留现有观测并报告阻塞。匹配完整与补丁判断各自给出结果。[图清单及运行命令](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#运行命令)

**公开离线复算。** 比较两轮快照，分别匹配本轮 .NET 9 和 .NET 10 图，并用历史图分别配对历史快照与本轮快照。第五份输出 `history-current-snapshot.json` 保留本轮快照身份。五份输出写入独立目录，由 Python 标准库按仓内证据索引核对字节数与 SHA-256，原件和既有结果保留在各自位置。[本轮离线命令](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮材料与离线复算)

## Risks / Trade-offs

- 用包数或相同家族 GUID 代替身份对账会漏掉同数异图或跨库数据。逐图比较依赖和选中资产，逐阶段连接独立 SQL 读数。
- 离线验收覆盖已采集的运行组合。原始包图可能含机器路径，移交原件沿既有保管渠道，仓内说明保留脱敏索引与复算命令。
- NuGet 快照能支持本轮包侧结论，完整上游、GitHub 及 Microsoft 服务范围各有独立水位。待定项继续按原条件复查。
