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

## 下一主版本候选

从已核准的制包批次取得五个 `11.0.0-preview.1` 核心主包、独立提供的五项 SHA-256 清单和包内登记的框架生产提交。清单使用 `sha256sum` 格式。普通主仓克隆随附固定的 API 基线及五份 API 文件，工具先核对基线和各文件的摘要，再用候选源取件。候选包另行提供。在主仓根目录执行，证据根目录需能容纳独立缓存、还原资产、构建输出与运行日志。[归档基线](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json) · [C3 取件说明](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md#取件与复核)

```sh
python3 -B eng/verify_next_major_consumer.py \
  --candidate-feed "$NEXT_MAJOR_FEED" \
  --candidate-sha256 "$NEXT_MAJOR_SHA256" \
  --candidate-commit "$NEXT_MAJOR_COMMIT" \
  --evidence-root "$NEXT_MAJOR_EVIDENCE"
```

macOS ARM64 使用 SDK `10.0.404`，运行正例还需 .NET 与 ASP.NET Core 共享框架 `10.0.15`。运行阶段仍复用上文同一个 SQLite 验证项目。五个核心按逐 ID 映射从候选源取件，第三方从 nuget.org 还原。验收分别核对 nuspec、还原图中五条同批精确边、两个直接入口、包内及编译与运行 DLL、构建输出和进程实载。HTTP 证据应显示写入事务完成、另一作用域内读取唯一业务记录，以及五个框架 DLL 的进程实载来源。

同一项目从单一 nuget.org 源冷还原 `net9.0`，精确请求 `Du.Abp.AspNetCore [10.5.4]` 和 `Du.Abp.EntityFrameworkCore [10.5.1]`，逐件核对实际选出的五份签后旧包。再从独立缓存以 `net9.0` 精确引用同批候选，要求两个直接包均报 `NU1202`。另在隔离副本移除 `Du.Abp.AspNetCore → Du.Abp`，验证仍可还原到五个包，但包图检查退出 1 并定位缺边。整轮验收仅在上述检查均符合预期时退出 0。 [公开旧线包证据](../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json)

使用 `--old-only --evidence-root "$NEXT_MAJOR_EVIDENCE"` 可独立复核旧线还原。完整报告在各次新建的 `next-major-*/report.json`，其中保留阶段、实际命令和退出码。还原原图、程序集、产物、HTTP 及反例原件位于同一轮目录。
