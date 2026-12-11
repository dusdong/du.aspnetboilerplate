# 修订批次的版本决定与审计输入

## 发行版本

**2026-12-11（北京时间）确认沿用 `11.0.0-preview.1`。** 拟用协调仓 tag 为 `v11.0.0-preview.1`。后续制包和复验使用新生产提交和新摘要。旧批 `377d7acc` 的 ZIP、清单和成员摘要作为比较输入。首次获准公开写入前按发行任务 2.3 再查占用、意向、tag 和草稿。[旧批冻结回执](../2026-12-11-prepare-next-major-preview-packages/receipt.md) · [公开发行任务](../2026-12-11-publish-next-major-preview/tasks.md)

| 2026-12-11 读回范围 | 结果 |
| --- | --- |
| NuGet 公开端点 | 对清单中十一 ID 逐一读全球 Flat Container 索引，HTTP 200 且目标版本缺席。nuget.org 的十一条旧版 API 精确查询均返回 HTTP 404。主 API 域名的首次读取在本机返回区域重定向，结论采用全球索引和精确查询。[逐件 ID](../../../../docs/maintenance/next-major-preview-inventory.json) |
| NuGet 发布账号 | 在现有 Edge 的 `dusdong` 会话读 Manage Packages。十三个已发行包包含本批十一 ID，管理入口显示最新为 `10.5.1` 或 `10.5.4`，暂存组和未列出均为 0。所查账号页面未见目标版本或待处理、验证中、已受理提示。后台受理流水不在普通页面可见范围内。[账号页面](https://www.nuget.org/account/Packages) |
| 托管运行与本地意向 | 认证读取专用工作流只见 `48735614027/1`、`48739203306/1` 两次仅登录。两次上传步骤均为 `skipped`。复读两次原派发命令和本地冻结、托管准备目录内的 `ledger.json`，匹配该批身份的账目均来自演练目录，未见正式上传意向。[失败的仅登录](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48735614027) · [成功的仅登录](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48739203306) |
| tag、Release 与附件 | 协调仓本地及协调仓、框架仓的认证精确 ref 查询均未见同版 tag。协调仓认证列举含草稿可见范围的 Release，只有五条稳定版，无同版草稿或其附件。按 tag 查 Release 返回 HTTP 404。 |
| 旧批分发 | 冻结与准备回执记录本地文件源、普通克隆的本地复核及旧 ZIP 取件方法。维护者另外明确确认，旧 ZIP 和该批主包、符号包均无未登记外发、其他源分发或额外 NuGet 提交。 |

## 旧批四图及实载

以框架 `377d7accb604d5b740a4bd9389e438a7d3a207dd`、Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 为比较基线。从旧批真实 `Du.Abp.AspNetCore` 主包重读唯一 `net10.0` 依赖组，NewtonsoftJson 直接下限为 `10.0.15`。用 NuGet 全球公告索引的基础页和更新页重新匹配四份原始 `project.assets.json`，水位均为 `2026-12-11T05:33:20.636857Z`，基础页 675 个 ID，更新页 0 个 ID。[旧批审计入口](../../../../docs/maintenance/next-major-preview-inventory.md#相关依赖审计) · [NuGet 区间匹配器](../../../../eng/match_r5_nuget_consumer_graphs.py)

| 冻结入口 | 解析包数 | 实际命中及链路 | 进程实载回执 |
| --- | ---: | --- | --- |
| 最小后端 | 48 | `Du.Abp.AspNetCore → Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15` | PID 82957，CoreLib 和 `Microsoft.AspNetCore.dll` 均来自相应共享框架的 `10.0.15` 目录。 |
| 映射探针 | 46 | 零命中 | PID 78611，CoreLib 来自 `Microsoft.NETCore.App/10.0.15`。旧业务回执未记录 ASP.NET Core 实载路径。运行配置请求两个共享框架的 `10.0.0` 最低版本。 |
| Samples Web.Host | 94 | `Web.Core → Du.Abp.AspNetCore → Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15`。另一条为 `Web.Core → JwtBearer 10.0.15 → IdentityModel.Protocols.OpenIdConnect 8.19.2 → IdentityModel.Protocols 8.19.2 → IdentityModel.Tokens 8.19.2 → Microsoft.Bcl.Cryptography 10.0.2`。 | PID 93733，CoreLib、`System.Text.Json.dll`、`Microsoft.AspNetCore.Hosting.dll` 的共享目录均为 `10.0.15`。 |
| Samples Migrator | 66 | 零命中 | PID 93475，CoreLib、`System.Text.Json.dll`、`Microsoft.AspNetCore.Identity.dll` 的共享目录均为 `10.0.15`。 |

两项命中均选择了相应包的 `lib/net10.0` 运行资产。四图均无 `System.Text.Json` NuGet 包节点。Windows 还原警告另见历史回执。两个沿用映射包继续采用已验签的 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。[Windows 基线](../2026-12-11-deliver-next-major-core-source/receipt.md#windows-x64) · [映射包同 DLL 审查](../../../../docs/maintenance/r5-public-patch-review.md#逐项处置与四入口公告匹配)

## 官方修复与隔离工具链

| 公告及 GitHub 公告库记录时间（UTC） | 适用输入 | .NET 10 首个修复版本 |
| --- | --- | --- |
| [GHSA-ffhp-5cmr-mj35](https://github.com/advisories/GHSA-ffhp-5cmr-mj35)，2026-12-10 | `Microsoft.AspNetCore.Mvc.NewtonsoftJson`，`10.0.0–10.0.15` | `10.0.16` |
| [GHSA-jhxf-6qff-p2jg](https://github.com/advisories/GHSA-jhxf-6qff-p2jg)，2026-12-10 | `Microsoft.Bcl.Cryptography`、`System.Text.Json`、适用 .NET 运行时，`10.0.0–10.0.15` | `10.0.16` |
| [GHSA-mr7c-36pq-2g89](https://github.com/advisories/GHSA-mr7c-36pq-2g89)，2026-12-11 | `System.Text.Json` 和适用 .NET 运行时，`10.0.0–10.0.15` | `10.0.16` |

Microsoft 2026-12-08 发布清单列出 SDK `10.0.405`、.NET 和 ASP.NET Core 共享框架 `10.0.16`。下载 macOS ARM64 SDK 压缩包，SHA-512 与清单一致。隔离 `dotnet --info` 显示 SDK `10.0.405`、Host 和两个共享框架 `10.0.16`。以明确的 `DOTNET_ROOT` 运行无外部包源的 `net10.0` 探针，PID 32618 的 CoreLib、System.Text.Json 和 ASP.NET Core Hosting.Abstractions 三个实际加载路径均在隔离目录的 `10.0.16` 下，构建和运行分别退出 0。[官方发布清单](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json) · [12 月 8 日发布说明](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.16/10.0.16.md)

本机执行以下命令可复用已安装 SDK。执行框架或特定消费入口前核对其 `global.json`，旧文件带有 `rollForward: disable`。

```sh
repo_root="$(git rev-parse --show-toplevel)"
export DOTNET_ROOT="$repo_root/.git/preview-revision-session/a/dotnet"
export PATH="$DOTNET_ROOT:$PATH"
(
  cd "$repo_root/.git/preview-revision-session/a/runtime-probe"
  "$DOTNET_ROOT/dotnet" --version
  "$DOTNET_ROOT/dotnet" --list-runtimes
  "$DOTNET_ROOT/dotnet" bin/Debug/net10.0/Probe.dll
)
```

其他接收者可按官方清单为自己的 RID 选择 `10.0.405` SDK 归档，核对 SHA-512 后解压至专用目录。macOS ARM64 tarball 的 SHA-512 为 `4930fde3d05c805ea811953d18fdad639dc5b06d865a24a5cbfa19552ec136b5cd30795d73c9cac5df4ec7e3f8c9236df154d2edb3ee3adbee0156f674cf4543`。新入口的实载验收按 PID 记录 CoreLib 和适用的 ASP.NET Core DLL，另记录实际使用的 System.Text.Json 来源。

## 修订入口

| 入口 | 目前的固定值与后续核对 |
| --- | --- |
| 框架源码与 Windows CI | `aspnetboilerplate/src/Abp.AspNetCore/Abp.AspNetCore.csproj` 声明 NewtonsoftJson `10.0.15`。框架 `global.json` 和 `.github/workflows/build-and-test.yml` 固定 SDK `10.0.404`，工作流另检查两个共享框架 `10.0.15`。验证框架声明、成品 nuspec、无应用级覆盖的默认还原及实际 Windows x64 构建。 |
| 制包与最小后端 | 框架 `nupkg/pack-next-major.py` 从生产源码运行制包及符号、映射验证，映射 probe 显式传 SQLite `10.0.15`。协调仓 `validation/minimal-backend/global.json`、`eng/verify_next_major_consumer.py` 与其导入的 `eng/r2_packages.py` 固定 SDK 或旧线运行环境。最小项目的 SQLite 值属于包版本。旧目标正例仍需其登记的 .NET 9 共享框架。 |
| 公开映射验证 | `eng/next_major_public_consumer.py` 同时传入 `RuntimeFrameworkVersion=10.0.15` 和 `SqliteVersion=10.0.15`，并断言 `.NET 10.0.15`。修订入口需核实实际加载路径。 |
| Samples | `SimpleTaskSystem/aspnet-core/src/Directory.Build.props` 的 R5 .NET 10 入口精确引用 JwtBearer 与 EF Core `[10.0.15]`，JwtBearer 位于 Web.Core。应用在 `eng/next-major-samples/build.py` 中导出后写入固定 SDK，再分别冷还原。启动与实载核对在 `eng/next-major-samples/replay.py` 及其复用的 `eng/r5-samples-runtime/replay-net10.py`，使用 `--fx-version` 并检查共享路径。修正 Host 传递包后，独立记录 JwtBearer、EF 迁移历史的 ProductVersion 和共享框架。 |
| 托管和审计 | 协调仓 `.github/workflows/publish-next-major-preview.yml` 固定 SDK `10.0.404`，在重绑新批次时核对。历史区间分析器 `eng/r5-nuget-versioning/global.json` 仍要求 `10.0.404`，本轮用原环境运行该工具，对应的修订业务和探针使用各自登记的 SDK。 |

本机原始读数保存在 `.git/preview-revision-session/a/`，含十一包查询、账号范围回读、原运行与 tag、两页 NuGet 公告、四图输入摘要、实载、SDK 下载校验，以及命令和退出码。旧批实物与四图仍按原冻结回执取件。
