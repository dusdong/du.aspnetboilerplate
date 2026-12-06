# Du.AutoMapper 14.0.2 发行说明底稿

**待发布。** 冻结实物已通过 D 批本地验收，公开证据待读回。[校验附件底稿](r5-mapper-4604-release-checksums.draft.json)

`Du.AutoMapper 14.0.2` 修复 [#4604](https://github.com/AutoMapper/AutoMapper/issues/4604) 的运行时对象映射。用同一 `MapperConfiguration` 和同一 Mapper 执行两次映射，两个输入都应创建目的实例。字符串 `"1"` 对应的可空整数成员值为 `1`，空输入对应的成员值为 `null`。

## 直接引用者升级

公开签后验收完成后，从 nuget.org 还原精确版本。先留存可启动的旧映射配置、项目依赖、`NuGet.Config`、已有的 `packages.lock.json` 和可部署的旧版本。将现有直接引用改为下列版本。采用中央包管理时，在 `Directory.Packages.props` 的 `PackageVersion` 中填写相同版本范围，并沿用项目中的无版本 `PackageReference`。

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

使用锁文件的项目更新并核对锁定包图。核对 `obj/project.assets.json` 实际解析到 `Du.AutoMapper/14.0.2`，在新进程中验证两例映射、既有对象的原地更新和持久化业务读回。D 批的代表性直接消费者以 `net10.0`、macOS ARM64、SDK `10.0.404` 和运行时 `10.0.15` 验收，选用包中的 `lib/net8.0/AutoMapper.dll`。在三段共用的订单上，冻结版原地更新订单 `4604`，数量由 `1` 更新为 `2`，状态为 `dispatch-confirmed`。[本地验收与安装细节](r5-mapper-4604-standalone-release-plan.md#直接消费者安装与回退)

## 恢复旧版

1. 停止新版进程。恢复升级前的可启动映射配置、`Du.AutoMapper [14.0.1]` 精确引用、包源和原锁文件。曾为冻结包加过专用源的项目移除该源，并把引擎映射恢复到 nuget.org。
2. 重新执行上面的还原和 Release 构建命令，每次创建独立空缓存。恢复了原锁文件时，在 `dotnet restore` 加 `--locked-mode`。核对完整旧闭包及来源。D 批直接消费者从 nuget.org 恢复 `Du.AutoMapper 14.0.1`、`Microsoft.Extensions.Options 8.0.0`、`Microsoft.Extensions.DependencyInjection.Abstractions 8.0.0` 和 `Microsoft.Extensions.Primitives 8.0.0`。
3. 启动旧版本新进程，从同一数据源读回升级期间更新的同一业务记录。D 批用可启动旧配置读回订单 `4604 / 2 / dispatch-confirmed`，订单文件与升级阶段字节一致。
4. 在 `14.0.1` 上重新启用 #4604 配置，两个输入均在构造 `MapperConfiguration` 时抛出 `System.ArgumentException`。依赖该配置的应用须先备有已经验证可启动的旧配置或业务替代，再执行回退。

## Collection 和经典 ABP 适配器

| 公开直接引用 | 对应版本的精确依赖 | 实际引擎 |
| --- | --- | --- |
| `Du.AutoMapper.Collection [11.0.1]` | `net8.0` 组依赖 `Du.AutoMapper [14.0.1]` | `14.0.1` |
| `Du.Abp.AutoMapper [10.5.4]` | `net9.0` 组依赖 `Du.Abp [10.5.4]`、`Du.AutoMapper.Collection [11.0.1]` 和 `Du.AutoMapper [14.0.1]` | `14.0.1` |
| `Du.Abp.AutoMapper [10.5.2]` | `net9.0` 组依赖 `Du.Abp [10.5.1]`、`Du.AutoMapper.Collection [11.0.1]` 和 `Du.AutoMapper [14.0.1]` | `14.0.1` |

本轮修复验收覆盖直接引用引擎的入口。Collection 和两版适配器各自继续使用表中的旧版闭包。[四个入口的包图与实载](r5-mapper-4604-release-scope.md#各入口能取得什么)

## 公开验收待读回

| 正式任务 | 应纳入发行说明和校验记录的结果 |
| --- | --- |
| 2.3 主包 | 待填。匿名下载 `Du.AutoMapper 14.0.2` 的地址、整件签后 SHA-256、nuget.org 仓库验签和冻结成员对账回执。 |
| 2.4 调试符号 | 待填。符号归档受理回执、按签后 DLL 的 CodeView 查询的官方 `net8.0` Portable PDB 地址、调试标识及读回 SHA-256。 |
| 3.1 直接消费 | 待填。普通克隆的实际提交和该提交的生产 gitlink、仅 nuget.org 严格冷还原三段回执、各段包图和唯一实载、两例映射、订单原地更新、完整旧闭包回退及旧引擎配置异常。 |
| 3.2 公开 Release | 待填。实际标签对象和解引用提交、公开 Release 地址和 ID、匿名读回的正文与校验附件字节、实际验证环境。 |

正式复跑从普通克隆检出验收指定提交，记录 `git rev-parse HEAD` 和 `git ls-tree HEAD AutoMapper`。从正式 2.3 的独立验签与成员对账回执填入 `SIGNED_MAPPER_SHA256`。入口以三个独立空缓存完成 `14.0.1 → 14.0.2 → 14.0.1`，核对归档、实际来源、还原资产、各阶段两个 Release 输出及新进程在 `Default` 上下文中的唯一实载 DLL。

```sh
mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/du-mapper-public.XXXXXX")"
python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py \
  --public --version 14.0.2 \
  --signed-package-sha256 "${SIGNED_MAPPER_SHA256:?请填入正式 2.3 的签后 SHA-256}" \
  --output "$mapper_evidence/upgrade"
```

验收退出 `0` 并写出「签后稳定版三段验收」的 `report.json` 后登记公开消费结果。[公开消费入口](../../eng/r5-mapper-nullable-runtime/README.standalone.md#仅用-nugetorg-验收公开签后包) · [正式发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)
