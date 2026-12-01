# R5 应用视图保护本地候选消费指南

公开 R4 `v10.5.1` 和 R5 `v10.5.2` 共用 `Du.Abp.AspNetCore 10.5.1`。该公开包仍需由宿主保护旧 AngularJS 应用视图入口。应用视图保护已回补到本地预发行包 `Du.Abp.AspNetCore 10.5.1-appview.20261201.7933e71`，在固定模板上通过两代 Host 验收。冻结候选实包用于隔离消费验证。正式版本号、公开包交付和部署由后续决定，部署方需另行核实实际入口暴露和 Razor 运行时编译设置。[18:16 增量复核](r5-public-patch-review.md#1816-增量复核) · [OpenSpec 任务](../../openspec/changes/archive/2026-12-01-backport-r5-aspnetcore-app-view-protection/tasks.md)

## 安装候选与核对四入口

1. 准备独立消费副本。固定模板使用 `module-zero-core-template@2e9536872673a7ff1986a19e798c51684d16afe5`。新装按公开 R5 安装指南执行「取得模板并固定引用」，得到 `net10.0` R5 副本。需要从 .NET 9 接续时，另取一份冻结副本并执行同一节中的 `framework_refs` 换包，保留全部 `net9.0` 目标和原 Microsoft 直接引用版本。已有应用从各自正在运行的源码和依赖清单创建独立副本，沿用与实际项目相符的 .NET 10 迁移步骤。[固定模板和 R5 换包](r5-public-install.md#取得模板并固定引用) · [构建存量应用的两代源码](r5-r4-net10-migration.md#修改并构建两代源码)
2. 取得维护者交接的实际候选归档，将它单独放入本地 NuGet 源。对归档执行 `shasum -a 256`，核对下表摘要。已有带回补的框架源码可在框架根目录用 `dotnet pack src/Abp.AspNetCore/Abp.AspNetCore.csproj -c Release -p:DuR5AppViewPack=true -p:DuR5AppViewPackageVersion=<预发行版本> -o <独立输出目录>` 另制验证包。把占位符替换为实际值，提供已核对的沿用包和第三方包源，并记录实际产物摘要。重建 ZIP 的时间戳可使归档摘要改变，复核本轮证据时使用本轮冻结的原归档。[候选设计](../../openspec/changes/archive/2026-12-01-backport-r5-aspnetcore-app-view-protection/design.md#单独制包并使用沿用依赖)
3. 在固定模板的 `aspnet-core/src/AbpCompanyName.AbpProjectName.Web.Core/AbpCompanyName.AbpProjectName.Web.Core.csproj`，将 R5 换包得到的 `Du.Abp.AspNetCore [10.5.1]` 替换为下列直接引用。派生项目如果集中管理版本，在它实际使用的 `Directory.Packages.props` 更新对应版本。保留其他 R5 引用，包括 `Du.Abp.AutoMapper 10.5.2` 及传递的 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。候选自身对 `Du.Abp.Web.Common` 仍声明裸版本 `10.5.1`，Web.Common 对 `Du.Abp` 也使用裸版本 `10.5.1`，两者均为最低版本约束。下表登记的是本轮实际解析的版本及签后归档。[公开 R5 依赖和签后实物](r5-public-patch-review.md#主包与签后实物)

```xml
<PackageReference Include="Du.Abp.AspNetCore" Version="[10.5.1-appview.20261201.7933e71]" />
```

| 归档 | SHA-256 |
| --- | --- |
| `Du.Abp.AspNetCore.10.5.1-appview.20261201.7933e71.nupkg` | `36a902fc9adce0b0569b404e2a29ab15dd22bfbf4628bb0f2f3c160afc29daef` |
| `Du.Abp.Web.Common 10.5.1` | `355b22c605d4cc425a3971286e210885d46a2f581e6f9b64d6cd0e49c915f587` |
| `Du.Abp 10.5.1` | `25f28a24f254242062dd2f3832137fc32c4196237a22e693afb987af578d3141` |

每次从一个无还原输出的 `aspnet-core` 消费副本运行以下 Bash 脚本。将 `candidate_feed` 改为候选所在的绝对路径，`entry` 选 `Web.Host` 或 `Migrator`。要分别核对两代四入口，给每个入口准备单独的副本并各运行一次。示例将候选包 ID 映射到本地源，沿用包使用 nuget.org。用已核对的本地沿用包复验时，把相应维护包 ID 映射到登记的独立源。派生项目另有依赖源时按其实包目录和包 ID 增加映射。使用锁文件的项目先审查换包后的锁文件差异，再以锁定模式复核。

```bash
set -euo pipefail
candidate_feed='/absolute/path/to/appview-feed'
entry=Web.Host
prefix=AbpCompanyName.AbpProjectName
run_dir="$(mktemp -d "${TMPDIR:-/tmp}/du-appview.XXXXXXXX")"
printf '还原记录目录 %s\n' "$run_dir"
archive="$candidate_feed/Du.Abp.AspNetCore.10.5.1-appview.20261201.7933e71.nupkg"
printf '%s  %s\n' 36a902fc9adce0b0569b404e2a29ab15dd22bfbf4628bb0f2f3c160afc29daef "$archive" |
  shasum -a 256 -c
python3 - "$candidate_feed" "$run_dir/NuGet.Config" <<'PY'
from pathlib import Path
from sys import argv
from xml.sax.saxutils import quoteattr

Path(argv[2]).write_text(f'''<configuration>
  <packageSources>
    <clear />
    <add key="appview" value={quoteattr(argv[1])} />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <clear />
    <packageSource key="appview"><package pattern="Du.Abp.AspNetCore" /></packageSource>
    <packageSource key="nuget.org"><package pattern="*" /></packageSource>
  </packageSourceMapping>
  <fallbackPackageFolders><clear /></fallbackPackageFolders>
</configuration>
''', encoding='utf-8')
PY
mkdir "$run_dir"/{packages,http,plugins,scratch}
export NUGET_PACKAGES="$run_dir/packages" NUGET_HTTP_CACHE_PATH="$run_dir/http"
export NUGET_PLUGINS_CACHE_PATH="$run_dir/plugins" NUGET_SCRATCH="$run_dir/scratch"
project="src/$prefix.$entry/$prefix.$entry.csproj"
dotnet restore "$project" --configfile "$run_dir/NuGet.Config" --packages "$NUGET_PACKAGES" \
  --no-http-cache --force --disable-build-servers -p:Configuration=Release \
  -p:RestoreAdditionalProjectSources= -p:RestoreFallbackFolders= \
  -p:RestoreAdditionalProjectFallbackFolders= -p:DisableImplicitNuGetFallbackFolder=true
dotnet build "$project" -c Release --no-restore --disable-build-servers
```

保存入口的 `obj/project.assets.json`，核对实际包源、归档、所选 TFM 和编译、运行资产。两个 Web.Host 图都应显示 Web.Core 到精确候选版本的依赖边，`Du.Abp.Web.Common` 和 `Du.Abp` 应与已核对的沿用包相符。固定模板的两份 Migrator 图、Release 输出及进程均无 `Abp.AspNetCore` 组件。用进程 PID、程序集 `Location` 和实际文件 SHA-256 对账，确保两个 Host 加载各自 TFM 的候选 DLL，且分别与包成员及 Release 输出一致。记录 `.NET`、ASP.NET Core、EF Core Provider 实际版本及路径。[从运行进程核对加载](r5-r4-net10-migration.md#创建恢复点并用目标版回读)

## 默认关闭与按目录启用

候选默认关闭 `/AbpAppView/Load`，缺省或明确关闭时，对已有正规本地视图返回 HTTP 404，视图选取和渲染均为零。无需旧 AngularJS 应用视图加载的宿主保持缺省。需要该功能的宿主先在隔离副本的 `Startup.ConfigureServices` 或等同的服务注册入口配置，使用实际登记的视图目录。

```csharp
using Abp.AspNetCore.Configuration;
using Microsoft.Extensions.DependencyInjection;

// 添加到宿主的 ConfigureServices。
services.Configure<AbpAppViewOptions>(options =>
{
    options.IsAppViewLoadingEnabled = true;
    options.AppViewAllowedPathPrefixes.Add("~/Views/LegacyApp");
});
```

`AbpAppViewController` 从当前请求的服务容器取 `IOptions<AbpAppViewOptions>`。`IsAppViewLoadingEnabled = false` 明确关闭。启用后仍须符合本地 Razor 视图规则，允许正规 `~/Views/...`、`/Views/...`、`Views/...` 路径形式。缺少值或普通非 `.cshtml` 资源返回 404。目录前缀以目录边界、区分大小写匹配，例如 `~/Views/LegacyApp` 允许该目录及其下级，`~/Views/LegacyAppOther` 和 `~/Views/legacyapp` 均不会命中。配置前缀会修剪周围空白并规范化斜杠。列表为空时只有本地 Razor 规则生效。有效条目夹杂空白项时忽略空白，非空列表仅含空白项时拒绝所有目录。把 `AppViewAllowedPathPrefixes` 当宿主启动选项配置，应用中的 `appsettings.json` 若需控制此选项，须由宿主显式绑定。

在绑定环回地址的隔离 Host，先把两个普通 `.cshtml` 视图登记在测试项目的允许目录和另一个目录内，用应用已有的 AngularJS 请求或以下请求格式验证。示例路径须替换为该副本中的已登记视图。观察同一进程的视图选取与渲染，默认关闭时应读到 404 且零选取、零渲染。启用并设置允许目录后，允许视图应读到已知页面内容和真实选取、渲染，另一正规视图应为 404 且零选取、零渲染。

```bash
curl --noproxy '*' --get --data-urlencode 'viewUrl=~/Views/LegacyApp/Index.cshtml' \
  --include 'http://127.0.0.1:5008/AbpAppView/Load'
```

## 新装、原库升级与同库回退

1. **新装**。完成 `net10.0` 候选还原与 Release 后，使用专用 SQL Server 空库和上一步输出，按公开安装指南的空库阶段运行 `Migrator -q`、核对实际库与迁移历史、启动 Host 并检查 Swagger。配置与该 Host 对应的 Angular 客户端，在新会话登录测试租户，用唯一关键词完成一次有权限的 Users 查询。核对浏览器请求、响应行、页面和同一数据库中的实际记录。[空库创建、迁移与启动命令](r5-public-install.md#创建空库并验证迁移和-http) · [从公开模板准备 Angular 客户端](r5-public-angular-rebuild.md#准备和离线核验)
2. **原库升级**。将当前应用的完整备份恢复到隔离实例，给两代 Migrator、Host 明确指定同一测试库并核对实际连接。先建立源端迁移历史、授权查询和可辨认业务行的基线，停止源端写入并保存升级前恢复点。执行目标 `net10.0` Migrator，检查迁移历史和基线数据，再由目标 Host 在新浏览器会话重复登录和授权查询。固化目标端恢复点，核对备份集和摘要并实际恢复至独立测试库。两代均在各自候选 Host 下验证默认视图保护。共享运行时、Provider 或应用数据与实测不同的组合，按该组合重新验收。[隔离恢复与连接核对](r5-r4-net10-migration.md#恢复到隔离库并建立源端基线) · [恢复点和读回命令](r5-r4-net10-migration.md#创建恢复点并用目标版回读)
3. **分别回退公开 R4 或 R5**。预先保留并验证对应公开包组合的整套 Host 输出、配置和客户端。两个公开组合都恢复 `Du.Abp.AspNetCore [10.5.1]`，R4 另用其对应公开映射版本。先在每条路径各自已恢复的测试库中留下可识别的候选数据、暂停写入并核对实际回退目标。在启动公开 Host 前配置宿主保护。无业务需求时封闭此 MVC action，例如在 `UseRouting()` 之后、MVC 端点执行之前按实际路由值识别 `AbpAppView` 控制器与 `Load` action，返回 404 且不继续执行。也可在反向代理封闭入口，同时保证直接到 Host 和其他路由映射同受保护。旧应用必须保留该入口时，在宿主或代理实施所需访问限制，验收已授权正常视图和被拒绝访问。检查旧组合启动时保护实际生效，用已有的正常视图请求读取回执，再用公开 Host 在新会话登录、授权查询并读回候选阶段的数据。若旧程序不能读取目标库，按已核验的恢复点恢复对应应用和数据库，并核对该恢复点之后的写入差异。[公开版本包组回退](r5-consumer-package-rollback.md) · [恢复点和写入边界](r5-r4-net10-migration.md#创建恢复点并用目标版回读)

## 本轮实测范围

2026-12-01 在 macOS `27.2.1` ARM64、SDK `10.0.404`、Chrome `158.0.8127.37`、专用 SQL Server Developer `16.0.4236.2` 完成。两套共享框架在 `net9.0` 均为 `9.0.10`，SQL Server Provider 为 `9.0.5`。在 `net10.0` 两套共享框架和 Provider 均为 `10.0.15`。

| 层 | 本轮通过的证据 |
| --- | --- |
| 框架 | 在 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 上回补。框架交付提交 `24eabea21ad51a7393a02d15ad3fa2218a727545` 的树与候选有效源码树 `818ee8d5d65f9f77db169f1278443de728f72cea` 一致。表中的候选证据使用验收时冻结的本地实包。`Abp.AspNetCore.Tests` 的 `net10.0` 定向 14/14、完整 165/165。已基于公开包编译的调用方仅换 DLL 后，旧配置、构造及继承仍可用，缺省 action 行为改为 404。 |
| 实包与四入口 | 两代 Web.Host、Migrator 均各自从独立空缓存完成还原和 Release，并对账沿用实包。两代 Host 实载 `Abp.AspNetCore.dll`，`net9.0` SHA-256 为 `5e4eb275fad09d46a8cd9bfbc2545bfbba0c6b75e16e51ecbe5925dc9c0b7553`，`net10.0` 为 `21104ece3ce544f931bf80dffe7bb6bbdb52489acfe4deae0998ebc507364e07`。 |
| 视图与业务 | 运行 `16155b2ccb7ea998`。两代候选缺省均为 404。两代隔离启用后，允许视图各为 200、选取与渲染各一次，另一合法视图均为 404 且零选取、零渲染。空库新装与两代同库接续共三次候选迁移，接续库保留 30 条迁移历史。固定 Angular 的七个新会话与 12 次授权查询均通过。 |
| 两条公开回退 | 各自恢复测试库再原库切换。公开 R4、R5 的正常视图请求各两次命中宿主路由保护，均为 404 且零选取、零渲染。两侧均新登录并查回两条候选数据。 |

已使用核验过的冻结 Angular production 实物。本轮未重新构建该前端，也未在公开回退阶段重新迁移。其他运行平台、Provider、消费入口和派生 AngularJS 应用需各自验收。CI、正式发布、部署以及部署上实际入口暴露与 Razor 运行时编译均未验。CVE-2026-56158 的现代 .NET 精确产品范围继续按公告记录核实。[服务公告核查范围](r5-public-patch-review.md#共享运行时与-cve-2026-56158)

## 验收机原件与复跑

以下命令依赖验收机私有目录。普通克隆可按前述步骤使用自己取得的候选和测试环境。原件保存在验收机主仓 `.git/backport-r5-aspnetcore-app-view-protection/`。`package-1/verification.md` 关联 TRX 与旧调用方探针，`package-2/source-identity.json`、`candidate.json` 关联源码、归档、依赖和双目标 DLL。最终第三包回执从 `package-3/final-receipt.json` 进入，指向 `revision-01/cold-graph-comparison-archive.json`、`release-archive-index.json`、`runtime/report.json` 和 `cleanup.json`。首次第三包中每代两入口共用缓存，四入口独立还原以 `revision-01` 为准。最终运行报告 SHA-256 为 `81c93a4047ca78422ab79d7bc435f3f063136251cdc591d9f13dd292e5a775e1`。

在验收机的主仓根目录，保留上述证据布局、`eng/` 校验模块、本机候选包和公开对照图。离线核验以 `package-3/final-evidence.sha256`、四入口回执、运行回执及拒绝探针为输入。在交付后的主仓也可读取旧回执，校验其中登记的历史提交。此命令无需启动业务、容器或数据库。既有公开图来自该机 `.git/publish-r5-mapping-patch/publisher-consumption/runs/r5-template-upgrade-h1h2hp6e/net9-build` 和 `package-3/builds/r5-net10.0-04`。

```bash
proof="$PWD/.git/backport-r5-aspnetcore-app-view-protection/package-3"
bash "$proof/revision-01/verify-final.sh"
```

按原条件重新实跑时，冻结脚本会检查当前检出的主仓 HEAD。使用验收机上检出 `153d1a26b81a25a899ff2468009ba63f7a19cbce` 的独立副本，并按脚本要求提供该副本的私有证据目录及原件。若直接在新交付提交执行，脚本会在构建前拒绝不同的 `executionCommit`。实跑还需要模板子仓中可读取的 `2e9536872673a7ff1986a19e798c51684d16afe5` 对象、登记的 R4/R5 签后归档与发行清单、冻结 Angular 的 1193 个文件、可访问的第三方 NuGet 源、上述 SDK 与两代共享框架、Chrome、Playwright 和 pymssql，以及 Docker 中可运行的专用 SQL Server 镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`。实包路径见 `package-3/build.py`，冻结前端及运行输入见 `revision-01/run-acceptance.py`。默认浏览器 Python 环境为 `.git/plan-r5-angular19-anonymous/implementation/tools/bin/python`，可用 `APPVIEW_BROWSER_PYTHON` 指定同等环境。

```bash
bash "$proof/revision-01/replay.sh"
```

重跑启动新专用 SQL 实例，使用隔离库和本轮生成的备份。脚本打印新临时目录，记录各入口、运行报告及清理回执供复核。本轮原件已封存，两代宿主与浏览器进程均退出，SQL 临时容器及其五个测试库、三份临时备份和构建临时目录均已清理。原运行记录的环回端口在清理时已释放。重跑的临时构建目录可在保留新回执后清理。
