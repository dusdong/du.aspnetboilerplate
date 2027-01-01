# Du.Abp 10.6.0 正式版指南

**[v10.6.0](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0) 已正式发布，52 件实物及六项联合验收通过。** 自 2027-01-01 起为[生产默认组合](#生产默认组合)。参见[正式发行回读](#正式发行回读)与[安装示例](#最小安装复核)。包名链接只定位目标版本，能否使用取决于当次签后实物和消费结果。正式进度另查[当前结果](106-next-release-preparation.md)。MailKit 主符均已关闭，修订符号 14 已获本次豁免，**原 13、14 禁发**。

## 生产默认组合

新建 .NET 10 应用和明确升级的项目默认采用 `v10.6.0`。直接引用的框架包固定为 `[10.6.0]`，映射引擎为 `14.0.2`、集合为 `11.0.2`，独立组件按需选 `0.2.0`。按[精确版本表](#精确版本)核对实际依赖。固定模板用[下方新装步骤](#固定模板新装)。现有应用的锁文件、数据库和部署不自动变更。

暂不能迁移至 .NET 10 的应用保留原锁。若还原图、签后摘要、迁移、登录、租户隔离或关键业务校验失败，停止切换。已写入数据时先停写、保全增量，再按[升级和回切演练](#升级和回切演练)恢复匹配的程序、配置和数据。上一生产默认为 [v10.5.4 完整组合](r5-public-install.md#webhook-出站保护安装)，其中三个框架包仍为 `10.5.1`。

## 精确版本

[定稿依据](106-final-materials.md)与[冻结索引](../../eng/stable_106_inventory.json)给出 27 个身份、40 条受控直接依赖。下表按主包、符号位置列出目标版本和 [Mit14 预览起点](../../eng/mit14-preview/inventory.json)。最后一列指向直接前置的主包位置，不含第三方依赖。按需引用入口包，无须安装全部 27 个包或直接引用符号包。

| 位置 | NuGet 目标 | 预览组合 | 正式目标 | 受控前置 |
| --- | --- | --- | --- | --- |
| 1–2 | [Du.Abp](https://www.nuget.org/packages/Du.Abp/10.6.0) | 10.6.0-preview.2 | 10.6.0 | — |
| 3–4 | [Du.Abp.AspNetCore.SignalR](https://www.nuget.org/packages/Du.Abp.AspNetCore.SignalR/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 5–6 | [Du.Abp.Castle.Log4Net](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 7–8 | [Du.Abp.EntityFramework.Common](https://www.nuget.org/packages/Du.Abp.EntityFramework.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 9–10 | [Du.Abp.HangFire.AspNetCore](https://www.nuget.org/packages/Du.Abp.HangFire.AspNetCore/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 11–12 | [Du.Abp.MailKit](https://www.nuget.org/packages/Du.Abp.MailKit/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 13–14 | [Du.Abp.OpenTelemetry](https://www.nuget.org/packages/Du.Abp.OpenTelemetry/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 15–16 | [Du.Abp.RedisCache](https://www.nuget.org/packages/Du.Abp.RedisCache/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1 |
| 17–18 | [Du.Abp.Web.Common](https://www.nuget.org/packages/Du.Abp.Web.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 19–20 | [Du.Abp.Zero.Common](https://www.nuget.org/packages/Du.Abp.Zero.Common/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1 |
| 21–22 | [Du.AutoMapper.Collection](https://www.nuget.org/packages/Du.AutoMapper.Collection/11.0.2) | 11.0.2-preview.1 | 11.0.2 | 复用 |
| 23–24 | [Du.Abp.AspNetCore](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1、17 |
| 25–26 | [Du.Abp.AutoMapper](https://www.nuget.org/packages/Du.Abp.AutoMapper/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 1、复用、21 |
| 27–28 | [Du.Abp.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.EntityFrameworkCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 7 |
| 29–30 | [Du.Abp.Zero.Ldap](https://www.nuget.org/packages/Du.Abp.Zero.Ldap/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 19 |
| 31–32 | [Du.Abp.ZeroCore](https://www.nuget.org/packages/Du.Abp.ZeroCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 19 |
| 33–34 | [Du.Abp.Extension](https://www.nuget.org/packages/Du.Abp.Extension/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 25、19 |
| 35–36 | [Du.Abp.HtmlSanitizer](https://www.nuget.org/packages/Du.Abp.HtmlSanitizer/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 1、23 |
| 37–38 | [Du.Abp.Serilog](https://www.nuget.org/packages/Du.Abp.Serilog/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 23 |
| 39–40 | [Du.Abp.ZeroCore.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.ZeroCore.EntityFrameworkCore/10.6.0) | 10.6.0-preview.2 | 10.6.0 | 27、31 |
| 41–42 | [Du.Abp.ZeroCore.OpenIddict](https://www.nuget.org/packages/Du.Abp.ZeroCore.OpenIddict/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 31 |
| 43–44 | [Du.Abp.AspNetCore.OpenIddict](https://www.nuget.org/packages/Du.Abp.AspNetCore.OpenIddict/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 23、31、41 |
| 45–46 | [Du.Abp.SqlSugar](https://www.nuget.org/packages/Du.Abp.SqlSugar/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 1、33 |
| 47–48 | [Du.Abp.Web.Extension](https://www.nuget.org/packages/Du.Abp.Web.Extension/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 23、33 |
| 49–50 | [Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore/0.2.0) | 0.2.0-preview.1 | 0.2.0 | 19、39、41 |
| 51–52 | [Du.Abp.Infrastructure](https://www.nuget.org/packages/Du.Abp.Infrastructure/0.2.0) | 0.2.0-preview.2 | 0.2.0 | 23、27、33、45 |
| 复用 | [Du.AutoMapper](https://www.nuget.org/packages/Du.AutoMapper/14.0.2) | 14.0.2 | 14.0.2 | — |

**观测包按[独立修订](106-open-telemetry-revision-batch.md#选择正确的材料)核实。** 表中 13–14 只标位置。修订清单 SHA-256 为 `1fa3f456226e3dd3f65dfc2cda59e22affe184128f7bdf58baef6d44d04466ae`。同名原件、内置演练批和草案均不可替用。仅按有效修订 `otel-main` 和 `otel-symbols` 的实际结果判断，旧账关联不作为条件。其余 50 件按原定稿，复用引擎及原符号只复核。已公开的修订主包只续验，符号的历史 404 无法证明从未发送。

## 最小安装复核

[2026-12-27 SignalR 实测](106-release-readiness.md#signalr-单库验收)使用 SDK 10.0.405、仅 nuget.org、空缓存，直引 `Du.Abp.AspNetCore.SignalR [10.6.0]` 与 `Du.Abp.Castle.Log4Net [10.6.0]`，传递解析同版核心。工作单元、日志和两次独立连接 Echo 通过，未验并发与异常重连。该记录只覆盖当时的组合。

**2026-12-29 单核心示例离线复验通过。** 仅把下方配置的 nuget.org 替换为本地镜像，在禁网、全新目录和空缓存中用 SDK 10.0.405 还原 32 个包，Release 构建及运行退出码均为 0。SDK 另提示“验证工作负载时遇到问题”，未更新工作负载，未确认提示原因。

- 资产图中的唯一受控包与锁文件均指向 Du.Abp 10.6.0。缓存主包与[历史签后归档](106-standard-batch-plan.md)的 SHA-256 均为 `c3bc37010cd45379d2000c2d64b5cf04b63748a5fc65d3859c4f327d17d3ed19`。其余 31 个还原归档逐个匹配定稿清单的外部依赖摘要。
- 进程加载的是 Release 输出目录中的 Abp.dll。实载、输出文件和缓存包内 DLL 的 SHA-256 均匹配下方冻结值。本轮未重新验签，未验证当前公开可用性。

**2026-12-30 第二批复核。** 仅替换下例的源地址，使用已验签后核心归档和本地第三方镜像。SDK 10.0.405 在禁网环境中以空缓存还原 32 包、Release 构建及运行通过，另以 `--locked-mode` 还原通过。归档、锁定的第三方输入和实载 DLL 摘要一致。SDK 仍提示工作负载核验问题，未更新工作负载。未访问公开源、数据库或远端服务。

**2026-12-31 公开源复跑通过。** macOS Arm64、SDK 10.0.405、运行时 10.0.16。下例从 nuget.org 冷还原 32 包，核仓库签名、签后核心包、31 个外部归档、锁定还原、Release 构建和实载 DLL。摘要与上次相同。SDK 仍有工作负载验证提示，未更新工作负载。结论限本例。

另从同源冷还原 36 包的核心、SignalR、Log4Net、EntityFramework.Common 组合，验证工作单元、租户、日志、上下文匹配和两次回环连接。HangFire、MailKit 分别以已核公开归档离线重建，验证作业成功和内存 MIME 转换，未外发邮件。

调试复验时按精确版本取公开 DLL 和符号，按 CodeView 和校验和匹配服务 PDB。将匹配的 PDB 放在输出 DLL 旁，按 Source Link 固定提交取源码并核摘要，再由调试器启动相应调用。六个组件共核 546 条文档映射，联网抽取六个断点文件，`netcoredbg` 命中 10 次并可继续退出。未验证 IDE 自动下载，未包含观测修订符号。

复跑时先确认公开主包可匿名取得、验签及冻结成员匹配。在不继承仓库构建配置的全新空目录，用 POSIX shell 和 .NET SDK 10.0.405 执行。按次新建目录，禁止复用其他试验的缓存。

```sh
set -eu
test "$(dotnet --version)" = 10.0.405
export NUGET_PACKAGES="$PWD/packages" DOTNET_CLI_HOME="$PWD/home"
unset NUGET_FALLBACK_PACKAGES
cat > NuGet.Config <<'CONFIG'
<configuration>
  <packageSources><clear/><add key="nuget.org" value="https://api.nuget.org/v3/index.json"/></packageSources>
  <fallbackPackageFolders><clear/></fallbackPackageFolders>
</configuration>
CONFIG
cat > Probe.csproj <<'PROJECT'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <OutputType>Exe</OutputType>
    <DisableImplicitNuGetFallbackFolder>true</DisableImplicitNuGetFallbackFolder>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Du.Abp" Version="[10.6.0]" />
  </ItemGroup>
</Project>
PROJECT
cat > Program.cs <<'CS'
var assembly = typeof(Abp.AbpException).Assembly;
System.Console.WriteLine(assembly.Location);
var hash = System.Security.Cryptography.SHA256.HashData(System.IO.File.ReadAllBytes(assembly.Location));
System.Console.WriteLine(System.Convert.ToHexString(hash));
CS
dotnet restore Probe.csproj --configfile NuGet.Config --no-http-cache --use-lock-file
dotnet restore Probe.csproj --configfile NuGet.Config --locked-mode
dotnet build Probe.csproj -c Release --no-restore
dotnet run --project Probe.csproj -c Release --no-build
```

对照 `packages.lock.json`、`obj/project.assets.json` 和还原日志，受控包应仅有 Du.Abp 10.6.0。将缓存主包与独立验签的公开下载比对 SHA-256。编译引用、输出与打印的实载 Abp.dll 均应匹配索引 `packages.Du.Abp.dll` 的 SHA-256（忽略大小写）`45874e6c9244b6ce8ac57b6ab66530136d7ee0703e4ebc629d8555ad953867b7`。失败保留日志并停止。此例只检查核心还原与加载。最小 Web 后端可另测 `Du.Abp.AspNetCore [10.6.0]` 和 `Du.Abp.EntityFrameworkCore [10.6.0]`，应同时解析同版核心、Web.Common 和 EntityFramework.Common。

## 固定模板新装

在已检出 `module-zero-core-template` 子模块的发行仓根运行。以下 Bash 命令从[固定提交](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5/aspnet-core)导出干净副本，为六个项目选择 .NET 10，将七处框架直引固定为 `[10.6.0]`。无需先安装 10.5.x。SDK 和 Microsoft 依赖版本用于复现本次验证，实际部署按[运行时支持政策](r5-runtime-support-policy.md)复核。

```bash
(
set -euo pipefail
work=$(mktemp -d "${TMPDIR:-/tmp}/du-106.XXXXXXXX")
printf '新装目录 %s\n' "$work"
git -C module-zero-core-template archive 2e9536872673a7ff1986a19e798c51684d16afe5 aspnet-core | tar -x -C "$work"
cd "$work/aspnet-core"
echo '{"sdk":{"version":"10.0.405","rollForward":"disable"}}' > "$work/global.json"
test "$(dotnet --version)" = 10.0.405
python3 - <<'INSTALL'
from pathlib import Path
import re

for role in ("Core", "Application", "EntityFrameworkCore", "Web.Core", "Web.Host", "Migrator"):
    project = "AbpCompanyName.AbpProjectName." + role
    path = Path("src") / project / (project + ".csproj")
    text = path.read_text().replace("<TargetFramework>net9.0</TargetFramework>",
                                    "<TargetFramework>net10.0</TargetFramework>")
    text = re.sub(r'Include="(Abp[.][^"]+)" Version="10[.]2[.]0"',
                  r'Include="Du.\1" Version="[10.6.0]"', text)
    path.write_text(text.replace('Version="9.0.5"', 'Version="10.0.16"'))
INSTALL

cat > "$work/NuGet.Config" <<'CONFIG'
<configuration>
  <packageSources><clear/><add key="nuget.org" value="https://api.nuget.org/v3/index.json"/></packageSources>
  <fallbackPackageFolders><clear/></fallbackPackageFolders>
</configuration>
CONFIG
for role in Migrator Web.Host; do
  name="AbpCompanyName.AbpProjectName.$role"
  project="src/$name/$name.csproj"
  cache="$work/$role"
  export NUGET_PACKAGES="$cache/packages" NUGET_HTTP_CACHE_PATH="$cache/http"
  restore=(dotnet restore "$project" --configfile "$work/NuGet.Config" --disable-build-servers
           -p:Configuration=Release -p:RestoreAdditionalProjectSources= -p:RestoreFallbackFolders=
           -p:RestoreAdditionalProjectFallbackFolders= -p:DisableImplicitNuGetFallbackFolder=true)
  "${restore[@]}" --no-http-cache --use-lock-file
  "${restore[@]}" --locked-mode
  dotnet build "$project" -c Release --no-restore --disable-build-servers
  dotnet publish "$project" -c Release --no-restore --no-build --disable-build-servers -o "$cache/publish"
  cp "src/$name/obj/project.assets.json" "$cache/project.assets.json"
done
)
```

按本页[实测包图](#公开固定模板实测)和[正式校验清单](#正式发行回读)核对每个入口的包、发布目录与运行时加载情况。迁移和启动前先检查数据库、认证和外部服务配置。

**2027-01-01 新旧入口复验。** macOS Arm64 上以 SDK 10.0.405 和 10.0.404 分别复跑 10.6.0 和 10.5.4。四次 nuget.org 空缓存还原、锁定复验、Release 构建和发布均通过。两版 Web.Host 的 13 件和 Migrator 的 10 件逐一匹配相应签后摘要和输出 DLL，包图与各自原验收一致。保留模板编译警告和 SDK 工作负载校验提示。数据库、宿主和回切结果沿用[原实测](#公开固定模板实测)。

## 升级和回切演练

已验范围见[公开固定模板实测](#公开固定模板实测)和[预览组合升级实测](#预览组合升级实测)。每条路径用独立副本，先跑通旧版，保存提交、SDK、精确包图和来源、锁文件、程序与迁移器、配置、迁移历史及可恢复的数据快照。记录租户、权限、关键读写与登录请求的预期结果，先验证备份可以还原。旧宿主使用不同映射实现或依赖组合时单列验证，不能覆盖标准组合。

- **从 10.5.x 出发。** 先测 v10.5.4 的八个 10.5.4、三个 10.5.1 及映射 14.0.1、11.0.1。逐项目将宿主、迁移器及引用链对齐到 `net10.0`，按表升级十一款框架包和映射两包，按需引入独立组件。逐项核配置来源、连接目标和 Provider、认证地址与回调、租户、缓存前缀、后台任务及观测出口，替换为隔离目标。核迁移差异后先跑迁移器，再启动宿主。其他 10.5.x 补丁需分别取证。
- **从 [10.6.0-preview.2 组合](mit14-preview-release.md#安装与回退)出发。** 按表替换项目或生效的集中版本文件中的所有直接引用。保留 14.0.2 引擎，分别替换集合与两组不同后缀的组件。撤出本地源、预览映射和维护包源码引用，在新目录冷还原并重建锁，审查差异后再以 `--locked-mode` 复核。任何受控包残留预览、旧版或其他来源即停止。其他预览逐批另验。

两路都核新图、实载、迁移历史、原数据及同组请求，再主动演练正常回切和迁移中断恢复。停新进程与写入，隔离新增数据并核对去向，恢复匹配的数据点、旧配置、旧应用和迁移器、原源与锁，用旧工具核历史、读写和请求。预览回切仅回到隔离试用环境。记录失败步骤与恢复耗时，未恢复一致性前保持停写，禁止仅降包连接已迁移库。

对每路使用两条可区分的合成记录。旧版写入 K1，重启读回后停写并备份 B1。用 B1 的副本升级，复迁不能重复写入，必须能读 K1、写读 K2，留升级后备份 B2。另库还原 B1 后旧版必须能读 K1 且查不到 K2。再从独立副本中断迁移，按同一路恢复。若升级后已有写入，先保全 B2 和增量，决定补偿或前向修复。B1 恢复本身会丢失后续增量。

## 公开固定模板实测

2026-12-31 UTC，普通用户从 [module-zero-core-template 固定提交](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5/aspnet-core) 分入口导出。沿用[六个工程的替换步骤](r5-public-install.md#webhook-出站保护安装)，将七处框架直引改为对应 `Du.` 包的 `[10.6.0]`，目标为 `net10.0`，EF Core、JWT 相关引用用 10.0.16。未执行旧版的二次替换。macOS Arm64、SDK 10.0.405，分别从 nuget.org 空缓存还原、锁定复验、Release 构建与发布。按签后摘要、依赖图、输出与实际进程核对。

| 入口 | 工程数 | 入口包数 / 各工程合并包数 | 受控包 | 进程实载 |
| --- | ---: | ---: | ---: | ---: |
| Web.Host | 5 | 106 / 122 | 13 | 12 |
| Migrator | 3 | 71 / 91 | 10 | 7 |

两入口均未加载集合程序集，迁移器还未加载映射适配器与引擎。保留原模板注释、可空性和不可达代码警告及 SDK 工作负载验证提示。未验 Web.Mvc。

- **新装与双进程。** Linux x64、.NET 和 ASP.NET Core 10.0.16、SQL Server Developer 16.0.4236.2。空库首迁、复迁均为 30 条历史，管理员与授权一致。创建用户，两个同时在线的宿主独立登录并读回同一记录，重启重登通过。核宿主与 Default 租户隔离、未登录和缺权拒绝，49 次 HTTP 符合预期。未验跨进程广播及故障切换。
- **授权码与刷新。** 固定模板使用 JWT 登录。另复核第 43 件 `Du.Abp.AspNetCore.OpenIddict 0.2.0` 的公开签后消费，在 macOS Arm64 上以回环、合成身份完成 PKCE 授权、兑换、刷新，分别返回 302、200、200。未验外部身份提供方。
- **标准 v10.5.4 升级。** 从原 13 件组合升级后读回 K1，写读 K2，重启后保留两条并备份 B2。正常回退及独立中断恢复都在新实例还原 B1，使用旧应用重登，K1 存在、K2 不存在。86 次 HTTP 符合预期。两版均为同一组 30 条迁移，实际中断点为迁移器等待读取迁移历史。未验证执行到一半的结构变更，新增数据需另作补偿。

## 预览组合升级实测

另一个隔离宿主从 10.6.0-preview.2 对应的 27 包签后组合升级，双入口用同一份独立稳定锁。SQL Server 升级前后 53 条迁移历史一致。重启后能读回旧数据 K1 和新增数据 K2，已保留升级后备份 B2。正常回退和迁移历史查询等待时中断恢复均从原备份 B1 重建，在旧程序重登后只读回 K1。此结论仅及该组合，未覆盖部分 DDL 或新增数据合并。公开固定模板及整线消费分别验收。

## Release Notes

Du.Abp 10.6.0 的十一款框架包仅提供 `net10.0`，保留 `Abp` / `Abp.*` 命名空间、程序集名称和公共类型全名。`Du.` 用于 NuGet 包名。相较 v10.5.4，旧目标宿主需先完成 .NET 10 迁移。十四款组件独立编号 0.2.0，集合更新至 11.0.2，引擎沿用预览组合的 14.0.2。两款映射包的冻结 DLL 位于 `lib/net8.0`，不能据此扩大框架支持范围。按[映射指南](../compatibility/automapper.md)核配置、原对象更新、集合和查询投影。

观测修订恢复 Hangfire 自动跨度及许可说明，仍依赖 `OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1`。须复核实际依赖锁、许可、插桩输出及采用方对 beta 的限制。不能删依赖后声称通过。现有[分项实证](106-release-readiness.md)不能推及整线、任意平台、数据库、浏览器或升级路径。安装与回切见上文。

当前 [v10.6.0 目标提交](https://github.com/dusdong/du.aspnetboilerplate/commit/c4cad97d4135b82da2eafc8b6e5f55027754e58d) 的[精确版本表](#精确版本)含 27 个主包。25 个符号包已验，`Du.Abp.OpenTelemetry 0.2.0` 主包不含 PDB，公开调试符号未核验。已验证公开固定模板新装，分别验证了标准 v10.5.4 和上述预览组合在 SQL Server 上的升级回退。保留升级后的备份及增量，回切旧库后按业务决定如何补偿。其他补丁、数据库及生产环境的兼容性未由这次演练确认。

[正文生成器](../../eng/release_scope.py)已引用[安装与升级实测指南的固定快照](https://github.com/dusdong/du.aspnetboilerplate/blob/a1219678d4e918ada243eeb725522484e92544f2/docs/maintenance/106-stable-guide.md#最小安装复核)，并说明两路中断恢复和数据补偿的边界。六项回执已齐，候选仅附 52 条公开下载摘要。实际发布时间以发布后匿名回读的 `published_at` 为准。

## 正式发行回读

2026-12-31 22:59:45 UTC 正式发布 [Du.Abp 10.6.0](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0)（Release ID `505532391`）。匿名按 ID、标签和 Latest 读取均为同一正式版。附注标签 `ff34460d` 仍指向 `c4cad97d`，七个组件指针与制包提交 `5b5ff94e` 一致。原执行草稿及其 52 件附件、11 个标记未变，未对外公开。

公开正文与候选逐字节一致。27 个 NuGet 精确版本链接、指南及目标提交均可匿名访问。唯一上传附件 [SHA256SUMS.txt](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.6.0/SHA256SUMS.txt) 共 52 行、5249 字节，匿名下载与候选一致，SHA-256 为 `cda787d67339f338c421855bbaf09baf35b2f016ae912ce800f8c90704fabdde`。发布当时未重新上传 NuGet 包、切换默认版本或部署生产。[生产默认组合](#生产默认组合)随后单独核准。

## 公开附件隔离方案

原草稿的 52 件用于核定历史及逐件执行，含禁止公开的原第 13、14 件。保持原草稿、附件、标记、附注标签及目标不动。本次仅豁免[修订符号 14](106-next-release-preparation.md#第-14-位的条件分支)，其余 52 件已逐件核验。

| 清单范围 | 取值依据 | 隔离检查 |
| --- | --- | --- |
| 1–12、15–52 共 50 位 | 冻结件键、生产提交和逐件公开验收 | 主包分列签前与公开签后摘要。符号引用同版主包、符号归档及服务 PDB 证据 |
| 13、14 两位 | 复用已验 `otel-main`。报告以 `waivedSymbol14` 绑定 `otel-symbols` 的修订摘要，保留其原始 `unknown` 行 | 不按同名或同版选件。原附件 ID、原件摘要及指向原件的链接均不得进入公开候选。缺行、错绑或冲突即停 |
| 复用引擎、说明与校验文件 | 复用引擎只链接已验版本。正文和校验文件从同一有效清单准备 | 不把复用件计入 52 位，不附私有原件和运行路径。逐份核文件名、来源、字节数及摘要 |

[交付汇总](../../eng/release_delivery.py)只生成说明正文和一份 `SHA256SUMS.txt`，不重复上传二进制。本次 52 条校验值覆盖 27 个主包（含复用引擎）和 25 个符号包，豁免件不计入。主包取已验签后下载摘要，符号取实际公开归档摘要。同版主包和服务 PDB 另核，PDB 摘要不能代替符号归档摘要。

- `prepare(audit, report, *, target=None, acceptance=None)` 复用实物核验及进度报告，按包源、包 ID、精确版本和种类合并。结果必须匹配位置、来源和候选摘要。只计入有证据的 `verified` 或 `reuse`。缺件、未关、未核或隔离结果只列缺口，重复键、同键异物、误用签前值和符号错配均停止。
- `verified` 和 `missing` 是本地核对明细。缺证时仍可预览说明，状态为 `draft`，`checksums` 为空，无公开附件。证据齐备才返回 `candidate`、正文和校验文件内容及其长度、SHA-256。任何情况下 `releaseReady` 都为假。发布权限单独核准，禁止将整份运行报告作为公开附件。
- `target` 来自另获准的只读观察，含 `tagObject`、`tagCommit`、既有绑定的 `draftId` 和 `assetsSha256`，以及两份带完整附件清单的 Release 对象 `original` 和 `public`。核原草稿的 52 个附件及 ID 摘要。新目标须在同仓、同固定标签与提交，ID 不同，仍为正式版的空草稿。不可隔离只暂停 GitHub Release，保留已验逐包结果。
- 2026-12-31 公开隔离仓已验证同一附注标签下可保留原草稿，按第二个 ID 发布合成校验文件并匿名下载。该仓首次发布显式指定 `make_latest=false` 后仍成为 Latest。该实验未覆盖已有 Latest 的情形。
- 2026-12-31 15:02 UTC，只读核对正式仓的附注标签、目标和七个生产 gitlink。该标签下仅见原草稿，52 件附件的 ID、大小和 SHA-256 一致，尚无独立空目标。GitHub Latest 仍为 `v10.5.4`。已接受 `v10.6.0` 正式发布后成为 Latest。当时未操作远端草稿。
- 2026-12-31 15:35 UTC，正式仓获准创建独立空草稿。按两个 ID 复核，原草稿、52 个附件及标记未变，标签与目标提交未变，新目标正文和附件均空。按本次授权，须在 52 件、整线公开消费等六项验收和发布前隔离检查全部通过后，才可向新 ID 写入正文和唯一校验附件并发布。
- 发布后匿名核对标签目标、新 Release、逐包链接和 52 条下载摘要。用 `readback` 比对公开正文、唯一附件 `SHA256SUMS.txt` 的元数据及匿名下载字节。另核原草稿、附件及标记不变，记录新 Release ID、发布时间和实际 Latest。响应不明先查原操作。

## 余件执行和说明生成

[共用执行器](../../eng/release_scope.py)只接收[离线核对](../../eng/release_readiness.py)通过的定稿、独立修订和复用件。按目标源、包 ID、精确版本、主符种类查进度。`report` 的 `remaining` 仅统计 15–52。第 11、12 件复用关闭结果，第 14 位只核独立修订。原 13、14 不进入待发范围。

维护者只核准具体范围、执行提交、实物、来源、允许动作和 UTC 到期时间。先确认旧入口停止、无相交写入和未决意向，使用同一个持久目录。原入口的 10–12 许可不能替代本次核准。出现 `STOP`、到期或冲突时停止新增写入。已受理的主包暂不可见时，仅阻塞依赖该件的目标。已经放行的托管作业须另查结果，本地停止不能撤回已发请求。

- [批量发行](106-batch-publishing.md)按核准范围一次派发，就绪目标串行推送，已受理目标并行续验。直接依赖与符号对应的主包须先取得签后核验结果。未知发送停写。新普通件无需逐件等待凭据到期。[原托管通道](106-stable-publishing.md#第-12-件与第-1552-件托管通道)的旧意向沿用原关闭判据。
- `draft` 用同一清单生成精确版本表、安装和升级回切提示、限制与 53 条候选校验值。`candidateChecksums` 对应实际候选字节，其中主包签前值不能用来校验公开签后下载。`signedMainSha256` 仅来自实际核验。说明草稿没有公开附件，禁止上传旧草稿或据此宣布整线完成。

### 已受理普通件的公开续验

[验证端](../../eng/release_public_verify.py)只做匿名读取。每个 SDK 检查和消费使用独立目录及环境，不把上传凭据传给样例。最多并行查验四件。按公开源、执行提交、定稿、SDK 和系统环境区分证据，在原范围目录共享同一主包的签后核验结果。各件 `checks` 保留每轮结果，每次尝试单独留存。重启复用时核实绑定、摘要和原件。异物、未列出、错误签名、错版依赖、行为失败或源码不符立即停止。

| 待验原因 | 在有效读取许可内的下一步 |
| --- | --- |
| `public-index` | 补查确切返回 404 的登记或归档。主包须核精确 Listed、仓库签名、时间戳、所有者、生产来源、冻结成员和 DLL。逐包消费前核齐直接及传递依赖 |
| `restore-index` | 仅在唯一正式源明确报目标精确版本的 NU1102 时，换新空缓存重试消费。核还原图、缓存归档、编译与实载 DLL 和场景调用 |
| `pdb-index` | 同版公开 DLL 与符号归档的调试标识、校验和、嵌源和 Source Link 已核，服务 PDB 各地址均为 404 时只补查 PDB |
| `source-timeout`、`source-unavailable` | 服务 PDB 已核，按文档地址及嵌源摘要补取超时、404 和尚未核验的文档，保留首败 |

本批 15–52 匿名读取源码时，若系统为 HTTPS 配置了不需认证的 HTTP 代理且未排除 `raw.githubusercontent.com`，按系统设置建立到该主机的 HTTPS 隧道。否则沿用直连。只请求原路径，不跟随重定向。保留请求结果、源码原件和逐文件摘要比对。发行仓执行提交变化会重验未完成件的相关缓存。此设置不涉及上传、NuGet 取件或旧单件读者。

默认每轮 900 秒，整批 3600 秒，均受核准期限和停止条件约束。单轮耗尽后自动续查，总预算耗尽保留待验，另批只读。报告的 `waiting` 按件列出最近一轮待验原因，`indexWaitSeconds` 为范围退避等待。每次查验的 `verification` 分列起止时间、耗时、执行和复用项。并发耗时有重叠，不能相加作为总历时。

在发行仓运行 `python3 -ESB -m unittest eng.tests.test_release_public_verify eng.tests.test_release_consumption eng.tests.test_release_delivery eng.tests.test_release_scope -v`。虚拟时钟覆盖 39 分钟服务 PDB 延迟及单次源码超时。另按[逐件隔离消费](106-next-release-preparation.md#逐件隔离消费)运行真实候选，区分传输替身和实物验收。

### G6 整线消费与升级证据

交付汇总从调用方已验证的同一有效组合取 `acceptance`，记录六项回执的 SHA-256。每项来源和实物在对应验收入口确认，不能自行填写摘要代替实测。

| 回执 | 验收入口与范围 |
| --- | --- |
| `install` | [最小安装复核](#最小安装复核)，仅用公开源、空缓存、精确版本、锁、构建与实载 |
| `consumer` | 下节第 1 项的整线公开消费，覆盖签后主包、同版主符、40 条受控边、第三方闭包及代表行为。缺整线实证即列缺口，即使逐件已齐也不能关闭 |
| `upgrade1054`、`rollback1054` | 从 [v10.5.4](#升级和回切演练) 升级并恢复原组合 |
| `upgradePreview`、`rollbackPreview` | 从 [10.6.0-preview.2 组合](#升级和回切演练) 升级并恢复隔离试用环境 |

[单项消费](../../eng/release_consumption.py)在无上传凭据的验证端执行。齐件后按[公开源整线消费](../../eng/ready-106/README.md#公开源整线消费)运行 `public`，独立复核报告。`run` 和 `replay` 只覆盖本地候选。模板、业务宿主和生产支持结论单列。

2026-12-31 UTC，六项回执已核齐。复核最小安装、标准版和预览版两路升级及回退五项回执，受测版本与本次交付一致。正式范围含 27 个签后主包、25 个独立符号包。修订符号 14 未核验，按本次豁免排除。

`consumer` 在 macOS 27.2.1 Arm64、SDK 10.0.405、.NET 10.0.16 上使用 nuget.org 空缓存还原 187 包。40 条受控依赖及 27 个主包的签后下载摘要全部相符，Release 构建零警告、零错误，27 个程序集均在默认上下文自然加载。SQLite 内存事务、两租户过滤、映射、日志、Hangfire 单次插桩、两次 SignalR 连接及 OpenIddict 回环授权码、兑换和刷新通过。未测外部身份提供方或生产服务。公开消费报告 SHA-256 为 `9c11231e72bb2505f81e3c3b6a8afebfad33bb5b4c36f43d02043c156aaf9ca2`。

实际交接时，`install` 保存本节对应的公开安装日志、锁、签名和实载比对结果。`consumer` 使用公开组合的 `report.json`。两路各将升级前后和回退前后的实测结果分开，关联同一路的版本、数据点、请求断言、迁移历史和恢复结果，中断恢复归相应回退项。逐项核原件后按表中六个键传入摘要。`prepare` 只检查摘要形式，不能证明测试执行过。仅完成旧版 B1 恢复不能填写升级或回退结果。

## 正式收尾条件

**发行与框架生产默认切换已完成。** 四项已按本次范围复核，见[六项联合验收](#g6-整线消费与升级证据)与[正式发行回读](#正式发行回读)。已归档[余件验收](../../openspec/changes/archive/2027-01-01-plan-106-successor-acceptance/tasks.md)和[独立符号专项](../../openspec/changes/archive/2027-01-01-prepare-106-independent-symbol-release/tasks.md)。维护优先级见[下版维护手册](#下版维护手册)，[任务 10.3](../../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md#2027-01-01-手册复验与归档)已完成并归档，生产部署另决。

1. **整线公开消费。** 按有效清单确认所有必需结果、适用关闭和复用依据，零冲突、零未决。取消旧账必须连续写满 52 行的条件。按[逐件场景](106-next-release-preparation.md#剩余组件准入与场景)核 27 个主包和 25 个符号包。逐件核来源、签前摘要、签后匿名下载摘要、签名与时间戳、冻结成员，对交付的符号按同版 DLL 的 CodeView、校验和核符号归档、服务 PDB、Source Link 和源码。分入口空缓存仅用 nuget.org，合并覆盖 40 条受控边及第三方闭包。核锁、缓存主包、编译、发布与实际加载，记录平台、SDK、运行时和 Provider。复跑安装示例和两路升级回切。另以普通用户身份从公开固定模板新装，核空测试库迁移、宿主 HTTP、租户与授权、授权码和刷新、双进程及真实业务。模板、单包与整线分列，缺项停止。
2. **标签、附件与 Release。** 按[原定稿规则](106-stable-publishing.md)核附注 `v10.6.0` 对象 `ff34460deb454d4f17b9b98e0a43a156269de783`、目标 `c4cad97d4135b82da2eafc8b6e5f55027754e58d`、生产提交和七个 gitlink，另记执行提交。草稿应为 `draft=true`、`prerelease=false`，`target_commitish` 与目标完整 SHA 相同。核原 52 件 ID、名称、字节、摘要、状态和标记。**不得直接公开含原 13、14 的草稿。** 保留原件，按[公开附件隔离方案](#公开附件隔离方案)，逐项核有效修订、校验清单及说明，禁止同名覆盖、移动标签或拿签前包冒充公开下载。无法隔离即停。标签、附件、Release 分别获准后才执行相应动作。发布后匿名回读标签目标、正文、链接、附件清单及下载摘要，记录 Release ID 和时间。响应不明先查原操作。
3. **默认版与维护线。** 公开回读及兼容、升级、恢复证据齐备后，分别决定框架与模板默认组合、维护线和支持范围。记录生效版本、回退触发条件和原入口，复跑新旧指南。未决时保留原默认，生产切换独立决定。
4. **归档。** 逐项对照任务和[公开发行规范](../../openspec/specs/public-package-release/spec.md)，依规范依赖顺序严格校验。保留本版的来源、工具、标签对象及目标、结果和附件摘要。旧原件不动，异常按需查证。仅公开脱敏结论，修订另增记录。缺证项保持活动，归档另决。

<a id="下版维护手册待本轮复盘"></a>

## 下版维护手册

**框架生产默认已切换，存量应用沿用原锁。** GitHub Release、框架默认选版和应用生产部署分别决定。发布成功不触发存量迁移。

### 支持与回退

- **10.6** 用于 .NET 10 新装、明确升级和新增功能。十一款框架包只提供 `net10.0`。本轮[公开固定模板](#公开固定模板实测)的构建环境为 macOS Arm64，宿主与迁移器运行于 Linux x64、.NET 10.0.16 与 SQL Server 16.x。其他平台与数据库按[维护目标](fork-roadmap.md)分别登记实测范围。
- **10.5.x** 保留 [`v10.5.4` 存量安装](r5-public-install.md#webhook-出站保护安装)和配套恢复路径。沿用[既有目标承诺](r5-runtime-support-policy.md#框架版本怎么选)，优先处理安全修复及阻断存量应用的回归，按影响复验后决定补丁发布。未设停维日期。
- **存量升级** 先在隔离副本复核 Web.Host 和 Migrator 的锁、迁移、登录、租户隔离及关键业务。失败即停，按[原组合演练](#升级和回切演练)回切。两路已验升级均无新增迁移，不能外推部分 DDL 执行后的恢复。已写数据先停写并保全增量。

### 从本次失败到下次操作

[本次普通批](106-batch-publishing.md#正式恢复与公开验收)最后成功的一轮共 38 次受理，上传跨度 39 分 06 秒，其中约 34 分钟在等依赖。随后仅续验 589 份远端源码等缺项，新增上传为零。人工时间未测。独立修订符号 14 仍为未知，本次豁免不适用于新版本。

1. **选版与制备。** 先查[当前覆盖范围](nuget-batch-policy.md#先判断本批能否使用)。核准各包生产来源、精确依赖与联动版本，未变前置只验不传。对新制主包核随包 PDB、Source Link、断点登记和消费，冻结通过的字节。批末另核真实命中。
2. **核准与推送。** 仅对明确采用第三版的未冻结新批，核实工作流与发布身份，一次核准冻结范围。按依赖推送，前置明确受理即可继续。409、未知或失败只阻相关下游，全局失权即停。
3. **失败处理。** 缺运行绑定、初始化失败和已启动但结果不明分别记录。按[原轮次取证](release-contract.md#第三版外部检查接口)，原许可过期时另核检查范围和期限。证据不足保留未知。已受理只补验，已验复用，仍需发送时先核在途与原许可，再按[失败清单](nuget-batch-policy.md#失败清单与重跑)处理。不得迁移 10.6 的旧授权或一次性裁决。
4. **验收与交接。** 批末按[现场清单](nuget-batch-policy.md#下一次真实发行验收清单)核签后载荷、源码、空缓存安装、实载与回退。分别记录包请求、等待、人工用时、首败和补验。另获授权后发布 Release 并匿名回读。缺少现场证据时保留未测。

2027-01-01，按以上四步[复核隔离演练与原发布依据](../../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md#2027-01-01-手册复验与归档)。[三组独立换版](release-symbols.md#三组独立换版)已完成隔离验收，无需为关闭本版再发一批。
