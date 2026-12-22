# 10.6 本机源码验证

从发行仓根目录运行。需要 Python 3.11+、Git、.NET SDK `10.0.405`（含 .NET 与 ASP.NET Core `10.0.16`）及工程声明的公开包源。映射引擎在 Unix 上保留 API 兼容性检查，需提供 `curl`、`shasum` 和 `unzip`。按[子模块说明](../../README.md)准备 `aspnetboilerplate`、`AutoMapper`、`AutoMapper.Collection`，核对各自 HEAD 与当前发行仓提交记录的 gitlink 一致。第二种命令允许带入已核对的工作副本差异，仍要求各仓 HEAD 与 gitlink 一致。

```sh
# 普通干净检出
python3 -B eng/verify_local_106.py --output ../check-106

# 已核对三仓工作树差异，包括未跟踪且未被忽略的文件
python3 -B eng/verify_local_106.py --include-changes --output ../check-106-dev
```

每次指定一个不存在的目录。工具打包所选子仓源码，排除 `bin`、`obj`，在副本中执行还原、Release 构建和回归。默认使用独立 HOME 和新包缓存。复跑可加 `--package-cache <本次验证专属目录>`，使用已有缓存时报告会注明。快照含本地源码，报告和日志可能含本机路径，按本地材料保管。

## 核对结果

入口退出零表示以下必需检查通过。查看 `report.json` 中的源码提交与差异、实际 SDK 与运行时、命令、退出码、耗时、程序集摘要和测试明细。失败时查看 `error`、`commands` 最后一步的日志及 `tests_not_run`。保留原目录，修正后换新目录重跑。

| 入口 | 覆盖范围 |
| --- | --- |
| `aspnetboilerplate/Abp.sln` | 41 个生产工程，其中 Web.Resources 为 `net9.0`，其余为 `net10.0`。运行 Abp.Tests、Abp.AspNetCore.Tests、Abp.EntityFrameworkCore.Tests，核 TRX 明细、计数及两项已知跳过 |
| 解外五项 | 分别还原、构建 Infrastructure、SqlSugar、Web.Extension、Serilog、OpenTelemetry。前三项用 `DuMaintenanceSource=true`，核同树 Abp.Extension 项目和 SqlSugar 的 NoDrive、显式驱动及 Oscar 排除。观测两项沿用默认 Source 引用 |
| `AutoMapper/maintenance/Check.csproj` | `net10.0` 探针直接引用本仓 `net8.0` 引擎源码，核配置、对象原位更新及查询投影 |
| `AutoMapper.Collection/maintenance/Check.csproj` | 同样直接引用集合源码，沿用该工程的默认引擎包依赖，核按键增删改及保留实例。两探针都核生产 DLL 与执行目录副本摘要 |

三个解外扩展默认引用旧包 `Du.Abp.Extension [0.1.0-preview.2]`，公开源单独还原会报 `NU1102`。从经典仓根可用以下命令单查。其中 `Abp.Web.Extension` 可替换为 `Abp.Infrastructure` 或 `Abp.SqlSugar`。该选项仅供构建，不能与统一、候选或制包开关混用。

```sh
dotnet build src/Abp.Web.Extension/Abp.Web.Extension.csproj -c Release -p:DuMaintenanceSource=true -p:GeneratePackageOnBuild=false
```

## 在独立环境复跑

只传递受信任的同一版验证脚本和 `input.zip`，从首轮 `report.json` 另取 `snapshot_sha256`。在新环境的独立目录执行下列命令。脚本会检查输入摘要和工具版本，实际构建与测试在目标环境完成。

```sh
python3 -B verify_local_106.py --snapshot input.zip "$SHA256" --output check-106
```

按平台分别比较输入摘要、项目目标、退出状态和 TRX。两台机器各自构建的 DLL 摘要用于定位实际产物。遗留 `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore`、其余测试套件、SQL Server、签后包及消费应用不在该命令范围。详见[运行时要求](../../openspec/specs/runtime-migration/spec.md)。

本入口覆盖默认源码图。另按 [Mit14 候选指南](../../aspnetboilerplate/nupkg/README.source106.md)在隔离导出中验证依赖选项。需要自动 Hangfire 作业跨度时沿用原 Mit14 或显式选择 `HangfirePreview`。`Stable` 可执行作业，不提供自动作业跨度，验收时分开记录作业执行与跨度采集。

## 托管检查和回退

两映射仓的只读 CI 分别覆盖向 `maintenance/v14`、`maintenance/v11` 推送和以其为目标的 PR。手工复跑 CI 的构建和行为检查时，在相应映射仓根运行以下命令。

```sh
test "$(dotnet --version)" = 10.0.405 &&
dotnet build maintenance/Check.csproj -c Release -p:GeneratePackageOnBuild=false &&
dotnet maintenance/bin/Release/net10.0/Check.dll
```

两仓维护工作流不再自动推包，版本标签也不触发遗留发布作业。原经典仓 Windows PR 检查、发行仓必需检查及发行授权沿用既有规则。退回原工作方式时直接使用原默认解和分仓检查，不传源码开关。固定历史输入仍按历史提交和原工具复核，不重放发布操作。

[验证工具](../../eng/verify_local_106.py) · [入口回归](../../eng/tests/test_verify_local_106.py) · [验收记录](../../openspec/changes/archive/2026-12-23-enable-local-106-validation/evidence.md)
