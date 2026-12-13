# 10.6 预发布的公开安装与核验

**仅在满足公开发行条件后试用 `10.6.0-preview.1`。** 核对本批 tag、预发布说明、十一份签后主包和对应的公开 PDB，并确认发行回执已记录四个入口的公开冷还原、业务验证及升级回切通过。若实物或回执不齐，请暂停试用。[本地冻结记录](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md)仅供核对签前输入。预发布不替代稳定 Latest，本指南的生产回切基线见 [v10.5.4 安装指南](r5-public-install.md#webhook-出站保护安装)。

在隔离环境中，公开新装只需下列工具、公开源码和官方服务。升级回切演练还需封存的稳定版 Migrator、Web.Host 发布物及取件索引。

## 选定版本

十一款框架包仅提供 `net10.0`。最小后端的项目文件使用以下精确引用。

```xml
<PropertyGroup>
  <TargetFramework>net10.0</TargetFramework>
</PropertyGroup>
<ItemGroup>
  <PackageReference Include="Du.Abp.AspNetCore" Version="[10.6.0-preview.1]" />
  <PackageReference Include="Du.Abp.EntityFrameworkCore" Version="[10.6.0-preview.1]" />
</ItemGroup>
```

只修改应用实际使用的直接引用。若用中央版本管理，将同样的精确范围写入生效的 `Directory.Packages.props`。从已撤回的 `11.0.0-preview.1` 切换时，显式降版整组框架引用，重新核对锁文件和实际还原图。旧目标继续固定稳定组合。

| 包 ID | 本批精确版本 | 稳定回切版本 |
| --- | --- | --- |
| Du.Abp、Du.Abp.AspNetCore、Du.Abp.AutoMapper、Du.Abp.Castle.Log4Net、Du.Abp.AspNetCore.SignalR、Du.Abp.Zero.Common、Du.Abp.ZeroCore、Du.Abp.ZeroCore.EntityFrameworkCore | `[10.6.0-preview.1]` | `[10.5.4]` |
| Du.Abp.Web.Common、Du.Abp.EntityFramework.Common、Du.Abp.EntityFrameworkCore | `[10.6.0-preview.1]` | `[10.5.1]` |
| Du.AutoMapper | `[14.0.1]` | `[14.0.1]` |
| Du.AutoMapper.Collection | `[11.0.1]` | `[11.0.1]` |

## 从固定 tag 验证公开件

按预发布说明核对 tag 的目标提交，从同一检出使用本页和工具。准备 Git、Python 3.11+、macOS ARM64、SDK `10.0.405`、.NET 与 ASP.NET Core `10.0.16`，将此安装根放在 PATH 首位。使用全新目录。省略 `--release-version` 会按历史 11 批复算。

```sh
set -eu
v=10.6.0-preview.1
git -c core.autocrlf=false clone --branch "v$v" https://github.com/dusdong/du.aspnetboilerplate.git
cd du.aspnetboilerplate
git rev-parse HEAD
git -c core.autocrlf=false submodule update --init aspnetboilerplate aspnetboilerplate-samples module-zero-core-template
e="$PWD/preview-evidence"
mkdir -m 700 "$e"
for id in Du.Abp Du.Abp.AspNetCore Du.Abp.Web.Common Du.Abp.EntityFramework.Common Du.Abp.EntityFrameworkCore \
          Du.Abp.AutoMapper Du.Abp.Castle.Log4Net Du.Abp.AspNetCore.SignalR Du.Abp.Zero.Common Du.Abp.ZeroCore \
          Du.Abp.ZeroCore.EntityFrameworkCore
do
  python3 -B eng/next_major_public.py --release-version "$v" verify --package "$id" --symbols --work "$e/$id"
done
for id in Du.AutoMapper Du.AutoMapper.Collection
do
  python3 -B eng/next_major_public.py --release-version "$v" verify-reuse --package "$id" --work "$e/$id"
done
```

逐件查看 `receipt.json` 和验签日志。核对 [库存](framework-10.6-preview/inventory.json)、[交接清单](framework-10.6-preview/manifest.json)、[签前成员](framework-10.6-preview/members.json)、[源码取件汇总](framework-10.6-preview/source-link-summary.json) 以及[生产映射](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/candidate-mapping.json)。生产提交为 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`。签后包须通过 nuget.org 仓库验签，仅增加签名成员，PDB 须匹配 DLL 调试标识、冻结摘要及 Source Link。逐件工具退出 2 表示取件待查，退出 1 表示失败。复核时使用新目录，例如

```sh
python3 -B eng/next_major_public.py --release-version "$v" check-receipt --package Du.Abp --symbols \
  --receipt "$e/Du.Abp/receipt.json" --work "$e/recheck"
```

## 公开冷还原与新装

每个入口独立取件、验签，使用空缓存和仅含 `https://api.nuget.org/v3/index.json` 的配置。按包对账缓存签后摘要、编译和运行资产、发布或构建目录、实载 DLL。保留各入口报告、还原日志及实际共享框架路径，按实测日期复核依赖与运行时公告。

```sh
python3 -B eng/next_major_public_consumer.py backend --release-version "$v" --work "$e/backend"
python3 -B eng/next_major_public_consumer.py mapping --release-version "$v" --work "$e/mapping"
```

后端应实载五个核心 DLL，HTTP 写入 201，跨作用域查询 200 且 SQLite 唯一读回。另用同一 `net9.0` 项目核对旧组合成功、新版两个直接包均下载后报 `NU1202`，下载失败不计入目标反例。仅跑旧组合可把 `backend` 换成 `old-backend` 并另选目录。映射应通过配置启动、对象与集合更新和 SQLite 查询投影。

Samples 固定 `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 的 SimpleTaskSystem。准备能运行 Linux/amd64 容器的 Docker，确认适用 SQL Server Developer 许可，工具会接受许可并创建专属容器、卷与空库。

```sh
docker pull --platform linux/amd64 mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c
mkdir -m 700 "$e/install"
python3 -B eng/next-major-samples/replay.py install-public --run "$e/install" --release-version "$v"
```

Migrator 和 Web.Host 应分别解析 8 和 11 个框架包，各沿用两个映射包。核对 `install-public/build/candidate.json`、各入口包图、发布和加载记录。Migrator 退出 0，SQL 读到 29 条迁移，Host 的 Swagger 返回 200，匿名查询 401、授权查询 200，同租户唯一业务键与 SQL 一致。检查 `install-public/cleanup/resources.json`。

## 升级和稳定回切

仅升级演练另需[稳定版两入口原件和索引](../../eng/r5-samples-runtime/README.md)。令 `old_pickup_index` 指向核准的取件索引，`baseline_dotnet` 指向独立 SDK `10.0.404` 的 dotnet 可执行文件，两套旧共享框架均为 `10.0.15`。候选继续使用 PATH 首位的 SDK。

```sh
mkdir -m 700 "$e/upgrade"
python3 -B eng/next-major-samples/replay.py baseline --run "$e/upgrade" --dotnet "$baseline_dotnet" --old-index "$old_pickup_index"
python3 -B eng/next-major-samples/replay.py upgrade --run "$e/upgrade" --public --release-version "$v"
```

先以旧 Host 写入 K1，从备份另库恢复并读回。候选接续原隔离库，读回 K1 并写入 K2。使用封存旧 Host 回切原库，核对 `upgrade-1/result.json`、租户、两键、迁移历史与独立 SQL。真实应用须另验自身迁移和写入兼容性。若恢复升级前备份，恢复点只含 K1，须另行保存、对账及处理 K2 等后续写入。若取件失败保留基线，确认原库未被候选接管后可用 `--attempt 2` 重试，放弃时执行 `python3 -B eng/next-major-samples/replay.py cleanup --run "$e/upgrade"`。
