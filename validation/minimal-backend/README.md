# 最小后端候选包消费者

此项目用 Kestrel、ABP 模块与仓储、SQLite 验证同一批 `Du.Abp*` 候选包。项目仅直接引用 `Du.Abp.AspNetCore`、`Du.Abp.EntityFrameworkCore` 及对应目标的 `Microsoft.EntityFrameworkCore.Sqlite`。两个目标各在新的项目副本、空 NuGet 缓存和独立进程中运行。

## R2 冻结候选

在主仓根目录执行。将变量设为本机的候选、R1 原始证据和工件目录。其中候选目录含 `feed/`、`symbols/`、`manifest.json` 和 `source.patch`。R1 原始证据目录为 `final-v2`。

```sh
python3 eng/verify.py --profile r2 \
  --dotnet "$R2_DOTNET" \
  --candidate-feed "$R2_CANDIDATE/feed" \
  --candidate-manifest "$R2_CANDIDATE/manifest.json" \
  --r1-evidence "$R1_EVIDENCE" \
  --evidence-root "$R2_EVIDENCE"
```

验收使用 macOS ARM64 SDK `10.0.404`。同一个 `dotnet` 须能找到 `Microsoft.NETCore.App` 和 `Microsoft.AspNetCore.App` 的 `9.0.23` 与 `10.0.15`。每轮生成一个新的 `r2-*` 目录，保留命令、NuGet 配置、还原图、Release 输出、SQLite 文件、HTTP 响应和负例报告。两目标及全部必需检查通过时返回 0。

启动时由 `UseAbp` 初始化模块。通用 Host 使用 Windsor 服务容器工厂和 `AddAbpWithoutCreatingServiceProvider`。验证器从宿主日志取得回环动态端口，先向 `POST /records` 写入固定记录，再从 `GET /records` 读取。两次请求使用不同的 DI 作用域、工作单元与仓储 DbContext。验收检查写入时仓储使用的 SQLite 事务、同一个 ABP 工作单元的 `Completed` 事件，以及新请求中的唯一读回。验证器收集已加载的五个框架 DLL 和 dyld 实际选中的原生 SQLite 库，再关闭宿主。

本机已验组合、精确输入和原始证据位置见 [R2 核心候选包消费验收](../../docs/maintenance/r2-core-package-consumption.md)。

## 10.6 正式制包批次

从 nuget.org 验证 `10.6.0-preview.1` 时，按[固定指南](../../docs/maintenance/framework-10.6-preview-public.md#公开冷还原与新装)运行 `backend` 冷还原，结果见[公开验收回执](../../docs/maintenance/framework-10.6-preview-release.md)。以下命令用于文件源。

从[正式制包回执](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-packages.md)取得 `10.6.0-preview.1` 的 `feed/`、`symbols/`、`modules/manifest.json`、`modules/candidate-mapping.json` 和两类归档摘要清单。用含 SDK `10.0.405` 和两套 `10.0.16` 共享框架的 dotnet 在主仓根目录运行。

```sh
python3 -B eng/verify_next_major_consumer.py \
  --dotnet "$candidate_dotnet" \
  --production-candidate "$official" \
  --evidence-root "$consumer_evidence"
```

当前工具锁定经典仓 `d557e857` 的正式清单，拒绝同号首轮 `1d0df7d3`。工具核对生产模式、候选映射、十一对归档及清单，然后用独立空缓存跑同一最小后端、同一 `net9.0` 项目的新旧包对照及候选五条精确边。分开核对已还原的包图时，用 `--check-candidate-graph <project.assets.json> --candidate-version 10.6.0-preview.1`。映射探针的复算命令、真实 HTTP 和 SQLite 读数见[正式消费回执](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-consumption.md)。

## 下一主版本候选

从已核准的制包批次取得五个 `11.0.0-preview.1` 核心主包、独立提供的五项 SHA-256 清单和包内登记的框架生产提交。清单使用 `sha256sum` 格式。普通主仓克隆随附固定的 API 基线及五份 API 文件，工具先核对基线和各文件的摘要，再用候选源取件。候选包另行提供。在主仓根目录执行，证据根目录需能容纳独立缓存、还原资产、构建输出与运行日志。[归档基线](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json) · [C3 取件说明](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md#取件与复核)

```sh
python3 -B eng/verify_next_major_consumer.py \
  --candidate-feed "$NEXT_MAJOR_FEED" \
  --candidate-sha256 "$NEXT_MAJOR_SHA256" \
  --candidate-commit "$NEXT_MAJOR_COMMIT" \
  --evidence-root "$NEXT_MAJOR_EVIDENCE"
```

修订候选在 macOS ARM64 使用 SDK `10.0.405` 和 .NET 与 ASP.NET Core 共享框架 `10.0.16`。指定该 SDK 目录下的 `--dotnet`，工具在导出的消费项目和元数据工具中生成该线的 SDK 固定值。运行阶段仍复用上文同一个 SQLite 验证项目。五个核心按逐 ID 映射从候选源取件，第三方从 nuget.org 还原。验收分别核对 nuspec、还原图中五条同批精确边、两个直接入口、包内及编译与运行 DLL、构建输出和进程实载。HTTP 证据应显示写入事务完成、另一作用域内读取唯一业务记录，以及五个框架 DLL 与三份共享框架 DLL 的进程实载来源。最低 NewtonsoftJson 版本由框架包声明，独立消费者默认解析 `10.0.16`。

同一项目从单一 nuget.org 源冷还原 `net9.0`，精确请求 `Du.Abp.AspNetCore [10.5.4]` 和 `Du.Abp.EntityFrameworkCore [10.5.1]`，逐件核对实际选出的五份签后旧包。再从独立缓存以 `net9.0` 精确引用同批候选，要求两个直接包均报 `NU1202`。另在隔离副本移除 `Du.Abp.AspNetCore → Du.Abp`，验证仍可还原到五个包，但包图检查退出 1 并定位缺边。整轮验收仅在上述检查均符合预期时退出 0。 [公开旧线包证据](../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json)

使用 `--old-only --evidence-root "$NEXT_MAJOR_EVIDENCE"` 可独立复核旧线还原。完整报告在各次新建的 `next-major-*/report.json`，其中保留阶段、实际命令和退出码。还原原图、程序集、产物、HTTP 及反例原件位于同一轮目录。

### 依赖修订后的冻结候选

按[修订批次取件回执](../../docs/maintenance/next-major-preview-inventory.md#取件和复算)核对 ZIP，将 `NEXT_MAJOR_FEED` 指向 `preview-42f4ecca/feed`，`NEXT_MAJOR_SHA256` 指向 `checksums/core-nupkg.sha256`。使用 SDK `10.0.405` 及两套 `10.0.16` 共享框架。

```sh
python3 -B eng/verify_next_major_consumer.py --dotnet "$candidate_dotnet" \
  --candidate-feed "$NEXT_MAJOR_FEED" --candidate-sha256 "$NEXT_MAJOR_SHA256" \
  --candidate-commit 42f4ecca481971d0d76009064ab235b77ed48ee2 --evidence-root "$NEXT_MAJOR_EVIDENCE"
```

空缓存解析 48 包，默认 NewtonsoftJson 为 `10.0.16`。HTTP 写入和查询返回 201 与 200，独立 SQLite 读回相同记录，五个框架 DLL 实载摘要与新实物逐件一致。.NET 9 精确引用两个候选入口均报 `NU1202`。[四入口验收](../../docs/maintenance/next-major-preview-revision/receipt.md)

### 2026-12-11 原冻结候选复验

使用主仓 `e927ee9511411fc95e780aef9c7958cba392aef2` 的历史工具、SDK `10.0.404` 与共享框架 `10.0.15` 复跑原件。该提交记录的框架候选为 `377d7accb604d5b740a4bd9389e438a7d3a207dd`，源码树为 `10d7ade134382e12d07187c7901708cacdebca46`。沿用版本 `11.0.0-preview.1`。从保管方取得本轮五个主包及 `core-nupkg.sha256`。将 `NEXT_MAJOR_FEED` 指向五包目录，`NEXT_MAJOR_SHA256` 设为独立清单的绝对路径，`NEXT_MAJOR_EVIDENCE` 设为新的证据根目录。清单本身的 SHA-256 为 `5df412d2716035243443e8b0e385467d91a5dbcd1236a7c71f73e581528588f8`。

```sh
shasum -a 256 "$NEXT_MAJOR_SHA256"
(cd "$NEXT_MAJOR_FEED" && shasum -a 256 -c "$NEXT_MAJOR_SHA256")
NEXT_MAJOR_COMMIT=377d7accb604d5b740a4bd9389e438a7d3a207dd
python3 -B eng/verify_next_major_consumer.py \
  --candidate-feed "$NEXT_MAJOR_FEED" \
  --candidate-sha256 "$NEXT_MAJOR_SHA256" \
  --candidate-commit "$NEXT_MAJOR_COMMIT" \
  --evidence-root "$NEXT_MAJOR_EVIDENCE"
```

| 主包 ID | `11.0.0-preview.1` 主包 SHA-256 |
| --- | --- |
| `Du.Abp` | `489d23267703a4ada112333ced5be4fb1e31e6caf0f3e229ef98175e93b620c4` |
| `Du.Abp.Web.Common` | `427001233b7d7423d8b2f30fef974b6d84da010889a55d20c450baaa1a0dc914` |
| `Du.Abp.AspNetCore` | `1ea06787bd019fae6161d15785b333cc042dedd32567254dd53e79a7ba0bdf1a` |
| `Du.Abp.EntityFramework.Common` | `c30747705de4b00ff5e320d3b844f6d74fca04a37ada3054fb2d60a3c2b24a69` |
| `Du.Abp.EntityFrameworkCore` | `da3ad94bfa8c74739fdb6a475b546f6fb73b347cd4e1eb8952e24ef94922f83b` |

macOS 27.2.1 ARM64 上，SDK `10.0.404` 与 .NET、ASP.NET Core `10.0.15` 完成全部 14 个阶段，退出 0。`net10.0` 从空缓存解析 48 包，实载五份框架 DLL，与制包清单、归档成员、还原缓存及构建输出逐件一致。HTTP 写入返回 201，活动 SQLite 事务与提交事件对应。另一请求使用新的 DI 作用域、工作单元和 DbContext，返回 200，独立只读 SQLite 查询核对到同一条记录。旧目标从公开源解析 66 包并通过签后对照，从候选源还原时两个直接包均报 `NU1202`。删去 ASP.NET Core 到核心的直连后五包仍可还原，包图校验退出 1 并定位缺边。

交接包含 `independent.json`、同轮 `net10.0-http.json` 及 `next-major-*/report.json` 指向的原始证据。独立回执登记生产提交、源码树、五包及实载摘要和 SQLite 查询结果。本节结论对应本地最小后端验收。整套预发布候选的其他验证见 [预发布包准备任务](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/tasks.md)。

## 本地服务补丁候选

本地验收使用经典仓 `nupkg/README.next-major.md` 的专用制包结果。旧签后对照源仅含原五包，第三方离线源含已验归档和两件独立映射库。以下参数都使用无链接的绝对路径，`modules_sha` 来自已验 `modules/manifest.json`。

```sh
python3 -B eng/verify_servicing_consumer.py --result "$result" --manifest-sha256 "$modules_sha" \
  --old-feed "$old_feed" --mirror "$mirror" --evidence "$new_directory"
```

入口在独立空缓存核对旧线 net9.0 正例、本地 net10.0 正例、旧目标 NU1202 与缺失直连负例。仅本地 net10.0 带 `LocalServicing=true`，SQLite 锁在 10.0.16。回环随机端口运行写入与重读，记录宿主进程、实载及退出。另核同批映射报告与程序集，保留原公开回放的 SQLite 10.0.15。检查 `report.json` 全阶段及 `mapping.json` 后再核对实包索引、签后 API 对照与下游子集。此入口不产生公开发布证明。
