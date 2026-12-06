# Du.AutoMapper 14.0.2 发行说明

`Du.AutoMapper 14.0.2` 修复可空成员的运行时对象映射。用同一 `MapperConfiguration` 和同一 Mapper 执行两次映射，两个输入都应创建目的实例。字符串 `"1"` 对应的可空整数成员值为 `1`，空输入对应的成员值为 `null`。[上游修复 #4604](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604)

## 直接引用者升级

从 nuget.org 还原精确版本。先留存可启动的旧映射配置、项目依赖、`NuGet.Config`、已有的 `packages.lock.json` 和可部署的旧版本。将现有直接引用改为下列版本。采用中央包管理时，在 `Directory.Packages.props` 的 `PackageVersion` 中填写相同版本范围，并沿用项目中的无版本 `PackageReference`。

```xml
<PackageReference Include="Du.AutoMapper" Version="[14.0.2]" />
```

`DU_MAPPER_PROJECT` 指向项目文件，`DU_MAPPER_NUGET_CONFIG` 指向此次使用的 NuGet 配置。用 `https://api.nuget.org/v3/index.json` 提供 `Du.AutoMapper`。实际项目若有专用源，为其余包保留原来的来源和映射。用独立缓存进行签名验证、还原及 Release 构建。

```sh
(
  mapper_cache="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-cache.XXXXXX")"
  export NUGET_PACKAGES="$mapper_cache/packages"
  export NUGET_HTTP_CACHE_PATH="$mapper_cache/http"
  export DOTNET_NUGET_SIGNATURE_VERIFICATION=true
  dotnet restore "$DU_MAPPER_PROJECT" --configfile "$DU_MAPPER_NUGET_CONFIG" \
    --force --no-http-cache --disable-build-servers &&
  dotnet build "$DU_MAPPER_PROJECT" -c Release --no-restore
)
```

使用锁文件的项目更新并核对锁定包图。核对 `obj/project.assets.json` 实际解析到 `Du.AutoMapper/14.0.2`，在新进程中验证两例映射、既有对象的原地更新和持久化业务读回。公开源验收的代表性直接消费者以 `net10.0`、macOS ARM64、SDK `10.0.404` 和运行时 `10.0.15` 验收，选用包中的 `lib/net8.0/AutoMapper.dll`。在三段共用的订单上，签后版原地更新订单 `4604`，数量由 `1` 更新为 `2`，状态为 `dispatch-confirmed`。

## 恢复旧版

1. 停止新版进程。恢复升级前的可启动映射配置、`Du.AutoMapper [14.0.1]` 精确引用、包源和原锁文件。曾为冻结包加过专用源的项目移除该源，并把引擎映射恢复到 nuget.org。
2. 重新执行上面的还原和 Release 构建命令，每次创建独立空缓存。恢复了原锁文件时，在 `dotnet restore` 加 `--locked-mode`。核对完整旧闭包及来源。公开源验收的直接消费者从 nuget.org 恢复 `Du.AutoMapper 14.0.1`、`Microsoft.Extensions.Options 8.0.0`、`Microsoft.Extensions.DependencyInjection.Abstractions 8.0.0` 和 `Microsoft.Extensions.Primitives 8.0.0`。
3. 启动旧版本新进程，从同一数据源读回升级期间更新的同一业务记录。公开源验收用可启动旧配置读回订单 `4604 / 2 / dispatch-confirmed`，订单文件与升级阶段字节一致。
4. 在 `14.0.1` 上重新启用 #4604 配置，两个输入均在构造 `MapperConfiguration` 时抛出 `System.ArgumentException`。依赖该配置的应用须先备有已经验证可启动的旧配置或业务替代，再执行回退。

## Collection 和经典 ABP 适配器

| 公开直接引用 | 对应版本的精确依赖 | 实际引擎 |
| --- | --- | --- |
| `Du.AutoMapper.Collection [11.0.1]` | `net8.0` 组依赖 `Du.AutoMapper [14.0.1]` | `14.0.1` |
| `Du.Abp.AutoMapper [10.5.4]` | `net9.0` 组依赖 `Du.Abp [10.5.4]`、`Du.AutoMapper.Collection [11.0.1]` 和 `Du.AutoMapper [14.0.1]` | `14.0.1` |
| `Du.Abp.AutoMapper [10.5.2]` | `net9.0` 组依赖 `Du.Abp [10.5.1]`、`Du.AutoMapper.Collection [11.0.1]` 和 `Du.AutoMapper [14.0.1]` | `14.0.1` |

本轮修复验收覆盖直接引用引擎的入口。Collection 和两版适配器各自继续使用表中的旧版闭包。[四个入口的包图与实载](https://github.com/dusdong/du.aspnetboilerplate/blob/dbde3ccc2438bc69be512fc902fd2c501db20feb/docs/maintenance/r5-mapper-4604-release-scope.md#各入口能取得什么)

## 下载与校验

GitHub Release 保存上传 NuGet 前的冻结主包和符号包。安装请使用 nuget.org 的签后主包。签后主包通过 nuget.org 仓库验签，9 个冻结成员的字节逐一相同，仓库新增 `.signature.p7s`。校验附件列出每个成员、仓库证书指纹和实际上传回执。[NuGet 版本页](https://www.nuget.org/packages/Du.AutoMapper/14.0.2) · [校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/r5-mapper-4604-release-checksums.json)

| 实物 | 字节 | SHA-256 |
| --- | ---: | --- |
| [GitHub 冻结主包](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/Du.AutoMapper.14.0.2.nupkg) | 136,524 | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| [GitHub 冻结符号包](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/Du.AutoMapper.14.0.2.snupkg) | 148,606 | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |
| [nuget.org 签后主包](https://www.nuget.org/api/v2/package/Du.AutoMapper/14.0.2) | 149,609 | `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180` |
| nuget.org 官方 Portable PDB | 202,080 | `fff1f3b8265ee1553034ff40aab19d5269d29cc004d66069c5fb25f0716ce603` |

以启用签名验证的 .NET 宿主运行 `dotnet nuget verify --all <签后主包>`。官方 Portable PDB 由签后 `lib/net8.0/AutoMapper.dll` 的 CodeView 标识定位，GUID 为 `CB5D2B07C3D842CD91359E72B0A2E25F`，stamp 为 `3731786340`，age 为 `1`。可按校验附件 `nuget.symbols.portablePdb` 的官方地址及两个请求头查询符号服务，下载后复算表中的字节数和 SHA-256。符号服务的缓存节点可能短暂返回 404，可对同一地址附加一次性 `verify` 查询值后重试。也可解压已校验的 GitHub 冻结符号包，对 `lib/net8.0/AutoMapper.pdb` 复算同一摘要。

## 独立复跑公开包

在普通克隆中使用下列固定提交。复跑需要 Python 3、.NET SDK `10.0.404`、`Microsoft.NETCore.App 10.0.15`、系统证书信任和 nuget.org 访问。每段使用独立空缓存及精确引用，核对实际包图、仓库签名、两个 Release 输出和两个新进程在 `Default` 中唯一实载的引擎 DLL。[固定消费脚本](https://github.com/dusdong/du.aspnetboilerplate/blob/dbde3ccc2438bc69be512fc902fd2c501db20feb/eng/r5-mapper-nullable-runtime/verify_standalone.py) · [生产源码](https://github.com/dusdong/AutoMapper/commit/c83883c944a898cbaca4a86f1da5a9312dbadddf)

```sh
git clone --branch v10.5.5 https://github.com/dusdong/du.aspnetboilerplate.git
cd du.aspnetboilerplate
git rev-parse HEAD
git ls-tree HEAD AutoMapper

mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-public.XXXXXX")"
python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
  --public --version 14.0.2 \
  --signed-package-sha256 1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180 \
  --output "$mapper_evidence/upgrade"
```

`HEAD` 应为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`，其 AutoMapper gitlink 应为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。验收入口退出 `0` 并生成 `report.json`，`stage` 为「签后稳定版三段验收」。升级段映射探针退出 `0`。基线和回退段的映射探针按预期退出 `1`，订单探针三段均退出 `0`。对照附件的 `publicConsumption.stages` 核对稳定字段，重点核对两例映射、各段包图、DLL 摘要和回退订单。完整报告含本次运行的路径和进程信息，每次复跑会重新生成。
