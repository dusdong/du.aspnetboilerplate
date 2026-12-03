# R5 Webhook 10.5.4 本地待发指南

本页保留冻结包完成依赖、固定模板、正常业务与受保护回退后的本地待发交接。正式发版和运行交接记录见后续公开证据。发行后增量审查与生产部署分别推进。[制备归档](../../openspec/changes/archive/2026-12-03-prepare-r5-webhook-outbound-release/tasks.md) · [公开发行归档](../../openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md) · [正式发行及运行实测](r5-public-release.md#webhook-1054-公开发行与运行验收) · [公开发行规范](../../openspec/specs/public-package-release/spec.md)

## 固定输入和接收材料

| 输入 | 固定身份 |
| --- | --- |
| 主仓协调提交 | `67833e1f5b49626b419401a46068aca3d4ed4d37` |
| 框架生产提交和树 | `4ee958b9747dbff17030aa470a15750d5b513d2c`，树 `77cd3c4491201f412e7c57e0bff5c2eb8b8aa2b7` |
| 公开签后对照 | 主仓 `v10.5.3` 解引用至 `791a6d46ff82c5de304ff132a396f456f82fd998` |
| 四入口模板 | `2e9536872673a7ff1986a19e798c51684d16afe5`，树 `b6a9e7386e3073e820eed83fe418d6c6096468bc` |
| InterceptionDemo | Samples `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f` |
| 受验 Angular production | 清单 SHA-256 `99a2520978f5917fdc98545dc043b90ff5f9f2ed83872b52dbb8e273fa71c12b` |
| 唯一正式冻结清单 | `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6` |

使用包含本指南和配套 `eng/` 入口的制备交付提交。交接材料同时保留 `webhook-10.5.4-tools.patch`，可在协调提交 `67833e1f` 的干净克隆中用 `git apply --check` 和 `git apply` 复核原始工具快照。接收者取得该快照、下列两个归档和 `delivery.sha256`。冻结清单的独立摘要固定在上表。验收归档含专用测试库备份及内部日志，仅向维护和验收人员交接。

- `webhook-10.5.4-frozen.tar.gz` 解出 `frozen-10.5.4/`，内含 66 个登记成员及 `manifest.json`。该清单定位归档、关键资产、实际 nuspec 边、原验签和实际队列。
- `webhook-10.5.4-acceptance.tar.gz` 解出按工作包组织的回执、四入口 Release、公开签后回退 Host、Angular 与 SQL Server 恢复介质。离线复跑另接收按 TFM 排列的第三方归档源及其来源清单。

在主仓克隆根目录执行。

```sh
received=/absolute/path/to/received
work="$(mktemp -d "${TMPDIR:-/tmp}/du-webhook-10.5.4.XXXXXX")"
(cd "$received" && shasum -a 256 -c delivery.sha256)
tar -xzf "$received/webhook-10.5.4-frozen.tar.gz" -C "$work"
tar -xzf "$received/webhook-10.5.4-acceptance.tar.gz" -C "$work"
batch="$work/frozen-10.5.4"
digest=6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6
python3 -E -S -B eng/r5_webhook_release_batch.py verify "$batch" --expected-manifest-sha256 "$digest"
python3 -E -S -B eng/r5_public_release.py webhook-rehearsal \
  --batch-root "$batch" --batch-sha256 "$digest" queue > "$work/rehearsal-queue.json"
```

首个核验应报告八主、两符号、五沿用。队列命令再次核验冻结文件、依赖和来源。摘要或实物不符时退出 1。替换归档、来源、版本或重建成员须登记新批次及独立核验。

## 支持的安装与升级

| 入口 | 新装和由公开旧组合升级 | 适用范围 |
| --- | --- | --- |
| 仅精确引用 `Du.Abp [10.5.4]` | 两代均通过 | 核心默认发送路径，应用的其他直接或精确反向依赖须相容。 |
| 仅精确引用 `Du.Abp.AspNetCore [10.5.4]` | 两代均通过 | 两个 TFM 均直接依赖 `Du.Abp [10.5.4]`，核查项目中额外锁定的旧包。 |
| 显式成对引用 | 两代均通过 | 两个直接引用均为 `[10.5.4]`，核查同一依赖图中其他精确反向边。 |
| 固定模板整组 | 两代 Host 各 8 个新包加 5 个沿用包，Migrator 各 6 加 4 | 保留模板项目边界。两代 Migrator 的图、输出和实载均排除 ASP.NET Core、SignalR、Web.Common。 |

新应用采用 `net10.0`。`net9.0` 是受测存量路径。保留旧显式核心 `[10.5.1]` 会产生 `NU1605`，还原可能成功却仍留下旧核心。保留旧 AutoMapper 适配器的精确反向边搭配新核心可触发 `NU1608`，旧 Castle.Log4Net 搭配新 ASP.NET Core 可触发 `NU1107`。在同次变更调整六个派生包中受影响的直接引用，核对项目图、Release 和进程实载。允许预发的范围和浮动引用曾选中历史预发。使用中央包管理时在 `Directory.Packages.props` 更新相应的 `PackageVersion`。

在主仓克隆根目录生成受控包源配置。默认只从 nuget.org 还原第三方包。离线时将 `third_party` 改为当前 TFM 的本地第三方包目录。

```sh
third_party=https://api.nuget.org/v3/index.json
python3 -E -S -B - "$batch" "$work/NuGet.Config" "$third_party" <<'PY'
import json
from pathlib import Path
import sys

sys.path.insert(0, "eng")
from r5_webhook_candidate import nuget_config

batch, config = map(Path, sys.argv[1:3])
packages = json.loads((batch / "manifest.json").read_text())["packages"]
nuget_config(config, [
    ("maintained", batch / "candidates", [n for n, p in packages.items() if p["kind"] != "public-carry"]),
    ("carry", batch / "carry", [n for n, p in packages.items() if p["kind"] == "public-carry"]),
], sys.argv[3])
PY
```

在消费项目目录执行。新装可以先用 `dotnet new console --framework net10.0 --no-restore --output app` 创建最小项目。按上表选择一条引用；成对方案执行两条。存量项目使用相同命令更新对应包。正式验证使用 SDK `10.0.404`。

```sh
dotnet add app/app.csproj package Du.Abp --version '[10.5.4]' --no-restore
dotnet add app/app.csproj package Du.Abp.AspNetCore --version '[10.5.4]' --no-restore

export NUGET_PACKAGES="$(mktemp -d "${TMPDIR:-/tmp}/du-webhook-nuget.XXXXXX")"
dotnet restore app/app.csproj --configfile "$work/NuGet.Config" --no-http-cache
dotnet build app/app.csproj --configuration Release --no-restore
```

离线复核可为 `restore` 加 `-p:NuGetAudit=false`，依赖审计按团队流程另行执行。存量项目保留旧引用与旧 `project.assets.json`，先运行旧版应用，再用空缓存还原并比较升级后的每个入口。在另一生产进程启用前核对其实际包版本、加载路径和程序集 SHA-256。

## 固定模板、业务与回退

在主仓根目录初始化构建子模块并确认固定 Git 对象。四入口工具核对 csproj 原像，按宿主和 Migrator 的项目边界生成精确根引用，检查冷还原和 Release DLL。输出目录使用新路径。若使用离线来源，追加 `--third-party /absolute/path/to/third-party`。该目录须含 `net9.0/` 和 `net10.0/` 两个平坦 NuGet 文件源。存量模板可审阅生成的 `template-package-references.patch` 和 `template-runtime-upgrade.patch` 后用于对应项目。

```sh
git submodule update --init aspnetboilerplate module-zero-core-template
git -C aspnetboilerplate rev-parse HEAD
git -C module-zero-core-template rev-parse '2e9536872673a7ff1986a19e798c51684d16afe5^{tree}'
python3 -E -S -B eng/r5_webhook_consumer.py "$batch" "$work/build" \
  --manifest-sha256 "$digest" --formal
```

回退使用已验签的公开 `v10.5.3` 组合和校验过的恢复点，先在专用恢复库验证。对实际接业务的回退宿主，**分别确认两项独立保护再恢复流量**。

1. 宿主侧为应用视图加载设置显式允许规则及 HTTP 方法检查。验证一个允许视图正常选取并渲染，另一个范围外视图被拒绝。
2. 在发送进程之外限制出站，只放行核准通知接收方和运行必需服务。用实际发送运行身份验证允许目的地可连接、拒绝目的地不可连接，同时核对代理边界。
3. 核对备份摘要和目标库。读回迁移、租户、登录授权、业务及原通知记录，再正常发布一次可关联事件。要求允许端收件 1、原正文签名通过、拒绝端收件 0、后台待处理 0。任一检查失败时保持业务暂停。

先从接收目录校验已验收的 Release、签后回退和 Angular 实物。以同批四入口的新构建复跑时可替换候选构建路径。完整业务重放使用专用 Docker、SQL Server 及 Chromium，并在下列命令去掉 `--verify-inputs-only`。[验收脚本](../../eng/r5_webhook_acceptance.py) · [专用环境及业务步骤](r5-webhook-outbound-protection.md#固定模板业务实际通知和公开回退复跑)

```sh
chrome=/absolute/path/to/chromium
python3 -E -S -B eng/r5_webhook_acceptance.py --formal --verify-inputs-only \
  --batch "$batch" --batch-sha256 "$digest" --build "$work/package-4/build-final" \
  --public-build "$work/package-4/public" \
  --angular "$work/package-4/angular/source/angular/dist/browser" \
  --angular-manifest "$work/package-4/angular/angular-production-files.json" \
  --angular-sha256 99a2520978f5917fdc98545dc043b90ff5f9f2ed83872b52dbb8e273fa71c12b \
  --chrome "$chrome" --output "$work/business"
```

### 定制客户端、代理与内网订阅

`DefaultWebhookSender` 执行核心默认发送，`AspNetCoreWebhookSender` 使用工厂中的 `WebhookSenderHttpClient`。附加请求处理或客户端配置须确认仍经过受保护主传输。替换主处理程序或发送器、覆盖实际发送方法、另建传输时，由应用维护者实施等效出站限制，并以运行配置和独立接收计数核对。代理代为连接时，应用和代理负责人共同确认最终连接及后续目的地由谁控制，并用实际代理路径核验允许送达、拒绝零交付和拒绝记录。

内网迁移先按租户清点启用订阅、接收端归属、维护权限及传输，选择满足策略的受控接收方式。保留租户归属、原正文签名及附加头。先用独立验收租户验证正常订阅和发布、允许交付、拒绝零交付、重试与停用，再分批迁移。业务必须保留内网接收时，由应用和运行环境负责人核准接管传输、实际可达范围和出口约束后验收。[传输和迁移详情](r5-webhook-outbound-protection.md#默认保护与扩展责任)

## 本地演练、待发队列与证据

演练子命令 `gate`、`upload`、`index`、`verify` 和 `recover` 使用本地替身，只在 `--work` 留存状态。符号按实际 PDB 和 DLL 调试身份核对，需 SDK `10.0.404`。回读报告中的 URL 和签名表明模拟的协议格式。下列脚本使用同批归档，在普通克隆逐个新进程运行完整场景。

```sh
python3 -E -S -B "$work/package-6/replay.py" "$PWD" "$batch" "$work/rehearsal"
```

在 `summary.json` 核对八主两符号各受理一次，另有一项受理前拒绝凭据。受理后本地记账中断在主件和符号各发生一次，均凭独立收据和匹配回读恢复。检查 `commands.json`、逐条命令日志、`gallery/transfers.json`、`progress.json` 和 `push-*.json` 可复核索引、发送、继续放行和防重次序。

| 项目 | 证据位置 |
| --- | --- |
| 八主包，均为 `10.5.4` | 拓扑为 `Du.Abp`、`Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.AutoMapper`、`Du.Abp.Castle.Log4Net`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`。冻结清单的 `upload.main` 与每包 `internalDependencies` 给出文件、实际范围和对应版本。 |
| 两个待发源码符号 | `Du.Abp` 与 `Du.Abp.AspNetCore` 同版 `10.5.4`，对应主包回读相符才放行。见冻结 `upload.symbols` 及两代 PDB。 |
| 六个公开符号去向 | SignalR、AutoMapper 适配器、Castle.Log4Net、Zero.Common、ZeroCore、ZeroCore.EntityFrameworkCore 按原 DLL 的符号调试身份取得。每包 `symbols.targets.net9.0` 登记 URL、请求头、调试标识、本地原 PDB 相对路径和 SHA-256。 |
| 五个签后沿用包 | `Du.Abp.EntityFramework.Common 10.5.1`、`Du.Abp.EntityFrameworkCore 10.5.1`、`Du.Abp.Web.Common 10.5.1`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。见冻结 `carry/` 和 `evidence/signatures/` 的原件和验签回执。 |
| 消费 | 验收归档 `package-4/` 下的 `minimal-final/terminal.json`、`diagnostics-formal/results.json`、`build-final/matrix.json`、`template-matrix-final/terminal.json` 与 `samples-final/results.json`。 |
| 业务、回退与恢复 | 验收归档 `package-4/business-final/` 下的 `report.json`、`recovery-media/`、`webhook-candidate/`、`webhook-rollback/`，以及 `package-4/public/report.json`。原始报告若记录旧机器绝对路径，按本表相对路径找对应原件。 |

实测 macOS ARM64 原生，SDK `10.0.404`，运行时 `.NET 9.0.10 / 10.0.15`。实际发送亦在隔离 Linux ARM64 宿主运行，通知容器使用 `.NET 10.0.12`，数据库为独立 Linux AMD64 容器内的 SQL Server `16.0.4236.2`。维护 Python 回归在 macOS 原生和 Linux 容器通过。Windows、其他数据库 Provider、冻结闭包以外的包组合、生产定制代理和发送器、真实公开源的本批签后闭包和业务消费均待验。
