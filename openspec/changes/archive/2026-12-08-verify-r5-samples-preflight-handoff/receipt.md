# SimpleTaskSystem 两代发布的四入口接收回执

**2026-12-08 四入口接收 4/4，整批退出 `0`。** 46 次维护成员核对全部吻合，包括包 ID、版本、精确 ZIP 成员、发布相对路径及 SHA-256。构建侧直接重读 54 个清单条目，接收侧四行的目录来源均为 `not-provided`，留存来源均为 `verified`。[接收示例](../../../../docs/maintenance/r5-site-runtime-migration.md#两代四入口接收复核) · [维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#两代-webhost-与-migrator-的发布交接)

## 输入与执行命令

构建侧在主仓 `2a7ca2ec3bc482e52225a5f7c094cba8e1ac6357` 上，分别从 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 导出四份 `SimpleTaskSystem` 源码。环境为 macOS 27.2.1 ARM64、.NET SDK `10.0.404`、Python `3.14.7`。以 Release、框架依赖方式发布，未指定 RID。两代均设置 `R5Sample=true`，源端设置 `R5SampleNet9=true`，目标端设置 `R5SampleNet9=false`。每个入口使用独立源码、中间目录、空缓存、发布目录、交接目录和另存记录。

每份源码在 `SimpleTaskSystem/aspnet-core` 对各自的 `src/<project>/<project>.csproj` 执行 `dotnet restore` 和 `dotnet publish`。下面按代际给出实际命令，路径已替换为变量。配置将 `Du.*` 映射到本轮冻结的 13 个签后包，其他包来自 NuGet 公共源。两代的 13 份维护原包重验签均通过。还原有 SDK 工作负载验证提示，未出现 NuGet 编号诊断。两代 Host 发布各有 337 条编译警告（`CS1570`、`CS1591`、`CS0162`），两代 Migrator 各有 1 条 `CS0162`。[固定签后发行与表摘要](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

```sh
# .NET 9 源端，package_cache 取该行独立目录
dotnet restore "$project_file" -p:R5Sample=true -p:R5SampleNet9=true \
  -p:Configuration=Release --configfile "$nuget_config" --packages "$package_cache" \
  --no-http-cache --disable-build-servers -p:RestoreFallbackFolders= \
  -p:RestoreAdditionalProjectFallbackFolders= -p:DisableImplicitNuGetFallbackFolder=true
dotnet publish "$project_file" -p:R5Sample=true -p:R5SampleNet9=true \
  -c Release --framework net9.0 --no-restore --disable-build-servers --self-contained false \
  -p:UseSharedCompilation=false -o "$publish_dir"

# .NET 10 目标端，NUGET_PACKAGES 预先指向该行独立目录
dotnet restore "$project_file" -p:R5Sample=true -p:R5SampleNet9=false \
  --configfile "$nuget_config" --no-http-cache --disable-build-servers --verbosity normal \
  -p:Configuration=Release -p:NuGetAudit=false
dotnet publish "$project_file" -p:R5Sample=true -p:R5SampleNet9=false \
  -c Release --no-restore --self-contained false --disable-build-servers --verbosity normal \
  -o "$publish_dir"
```

回到主仓根目录，以同轮 assets 和实际发布目录先运行 `python3 -B eng/verify_r5_consumer_package_preflight.py publish --assets "$assets" --project "$project" --assembly "$assembly" --target "$target" --publish-dir "$publish_dir"`，再用相同输入运行 `capture`，追加 `--output "$handoff"` 并另存标准输出。构建侧 CLI 的 SHA-256 为 `b9af96ddf29946285a88809aa7f6f6cf5fe54bcbb0309f4edc1b2a3fe46a6f63`。交接的 assets 与 deps 各自和原始文件逐字节相同。完整清单含选中 DLL、入口 deps 和入口 DLL。[采集命令](../../../../docs/maintenance/r5-site-runtime-migration.md#构建侧采集与交接)

接收侧以 `git clone --no-local --no-recurse-submodules <维护仓> <新目录>` 创建普通克隆，并以 `git checkout --detach aee291bc658a787a6c5bbce17334e800897527ec` 固定版本。接收 CLI 的 SHA-256 为 `8ef25c687fa4d15ed97eabc0093a2ad6107b75919c9f39653965bb4f5febf9f6`。首次验收用 macOS `sandbox-exec -f <隔离策略> /bin/bash -s` 运行当时的四行代码块，其 SHA-256 为 `95e651f2b26b1c9ab6fa893a6fae51d335674d22ad863cdac8ce90e31b13c75e`。收件目录与独立记录目录分别供给。探针能读克隆中的脚本和固定表，读取四行构建 assets、发布 DLL、各自 NuGet 包缓存和全局 NuGet 缓存均被拒绝。网络探针的回环与非回环连接及回环绑定均被拒绝。[修订后复验](#接收示例修订后复验)

## 四行读数

每个位置的根项目与程序集均为表中名称。四行的维护成员数量与历史 13／10 参照一致，本回执以下面的本轮摘要识别材料。

| 接收位置 | 项目与程序集 | 完整 target | 还原／发布／目录预检／采集退出码 | assets 包数 | 发布 DLL／清单条目 | 接收退出码 |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `net9.0-Web.Host` | `SimpleTaskSystem.Web.Host` | `net9.0` | 0／0／0／0 | 116 | 13／15 | 0 |
| `net9.0-Migrator` | `SimpleTaskSystem.Migrator` | `net9.0` | 0／0／0／0 | 81 | 10／12 | 0 |
| `net10.0-Web.Host` | `SimpleTaskSystem.Web.Host` | `net10.0` | 0／0／0／0 | 94 | 13／15 | 0 |
| `net10.0-Migrator` | `SimpleTaskSystem.Migrator` | `net10.0` | 0／0／0／0 | 66 | 10／12 | 0 |

### 同轮独立摘要

三个交接文件的 SHA-256 由接收方从另行取得的构建记录读取。表中也列出完整清单内的入口 DLL 摘要。

| 接收位置 | assets SHA-256 | deps SHA-256 | 清单 SHA-256 | 入口 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| `net9.0-Web.Host` | `23513688e3ef026858b85ff870c6895111ddc4b1b7df59cebfb935c1d5bebbc5` | `d382d6f4fa359c0a2662e9dab6b6a608bd2fc7f54509688266e74c32bbd39bd4` | `abbd3fb63809680a9c7ac7ad7a0d6043bdb54672a99304e99098dfb190a9aadb` | `d329db7c60d534d5c040623870ed3d45e2b6baf85b5bdeb735dd629e3bf7852e` |
| `net9.0-Migrator` | `676977ac8ef05e038c1be4e7f3f01b649b45ebbdf4647c03c2b7a200f2144218` | `28978ca191e20d995349c3c5d578de35885e231fbbf082bed76f8427f9f36eda` | `7c146dde53300b0a8dc1ff3b018b5652f18ce9f8743eb6df3bb56e5bf80c9190` | `163a515d09b0e2a96e05c64248e03fb6ffc3c80b96ca188e3594cae9f3b214b1` |
| `net10.0-Web.Host` | `1571674a34fb84b47f795eddb8b68b08360d602b9d60dff0df14504a101aa865` | `8a6cf100ff52132330ac9b86cffdb67ff1660c4bf28f38c290b9502e9131da64` | `4feff85701e89a997fabe31f22c3d85ed5c63776de1dfef0658e6f6010b7301f` | `a7c2637fb02e5ae2f7869eced068cc3186dbca9f3175116fc08c3f9905a7fe27` |
| `net10.0-Migrator` | `b7ad0426d82b0568311332dc3737809417b02601912b70b68ad88df1d4a3fcde` | `627b07837e41d6624df603046d8e2bde5751e1f9636b0778f84c269d0c52902c` | `b2a210375d0c039ef1c5d5698fa05ecc28b4a6ac8b7a0d4b21f3bf3e9e4eb30a` | `1245bc57b38095af6d3ab8b92d6f9e01b16048502643a19e8d4ba2a3b8901411` |

### 签后成员与发布相对路径

相同五字段合在一行，按列出的入口分别计入 46 次核对。

| 包 ID | 版本 | 包内精确成员 | 发布相对路径 | SHA-256 | 接收位置 |
| --- | --- | --- | --- | --- | --- |
| `Du.Abp` | `10.5.4` | `lib/net10.0/Abp.dll` | `Abp.dll` | `0a022e3afeb761df0009356d29ed9c45cccb341eca5fe916f503ea999c47f02a` | `net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp` | `10.5.4` | `lib/net9.0/Abp.dll` | `Abp.dll` | `d99357f34bbe87a004de7614b52a50ee6cc6975509fede6c8db4e4e2c555e32f` | `net9.0-Web.Host`、`net9.0-Migrator` |
| `Du.Abp.AspNetCore` | `10.5.4` | `lib/net10.0/Abp.AspNetCore.dll` | `Abp.AspNetCore.dll` | `caa2cdbb2d77492fd395251481ad45ad0775b6dc5a8aa56c82c42c1f6d2bcbfb` | `net10.0-Web.Host` |
| `Du.Abp.AspNetCore` | `10.5.4` | `lib/net9.0/Abp.AspNetCore.dll` | `Abp.AspNetCore.dll` | `3cc13fcadb9f3559944838d0e4bbdb3bf0715ca973e1ab9801d52d61d6e1b0dc` | `net9.0-Web.Host` |
| `Du.Abp.AspNetCore.SignalR` | `10.5.4` | `lib/net9.0/Abp.AspNetCore.SignalR.dll` | `Abp.AspNetCore.SignalR.dll` | `150176e872fe421dd97c053fa4c397c34309e6610be8e8d376e756fdf52af5f8` | `net9.0-Web.Host`、`net10.0-Web.Host` |
| `Du.Abp.AutoMapper` | `10.5.4` | `lib/net9.0/Abp.AutoMapper.dll` | `Abp.AutoMapper.dll` | `82bb376e405ba42dbbe2bd7caab4590691a0374bb4e0772797cbf3e24cb95137` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.Castle.Log4Net` | `10.5.4` | `lib/net9.0/Abp.Castle.Log4Net.dll` | `Abp.Castle.Log4Net.dll` | `e45715f76b0bf1f16c52974c0ad1b99a9335dc030285527f1f8db4c7b9bb9f3b` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.EntityFramework.Common` | `10.5.1` | `lib/net10.0/Abp.EntityFramework.Common.dll` | `Abp.EntityFramework.Common.dll` | `05d102580d604dc3adc5b8f6ca5d89465d9cb38e8a3639838cbc82f5196a79e8` | `net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.EntityFramework.Common` | `10.5.1` | `lib/net9.0/Abp.EntityFramework.Common.dll` | `Abp.EntityFramework.Common.dll` | `d1051357ff09fced83fe01ebe123f9daf55c49a53d84cdfca126998bc763e01f` | `net9.0-Web.Host`、`net9.0-Migrator` |
| `Du.Abp.EntityFrameworkCore` | `10.5.1` | `lib/net10.0/Abp.EntityFrameworkCore.dll` | `Abp.EntityFrameworkCore.dll` | `30ac025205e10c2127be5cb9c48f9de0d7a7dc136a8854ff3019e3b2bc987e8e` | `net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.EntityFrameworkCore` | `10.5.1` | `lib/net9.0/Abp.EntityFrameworkCore.dll` | `Abp.EntityFrameworkCore.dll` | `7c6d1568b19573d9bbcda90f66245cfff0e71795abdecbf3d868a0a48fcc7dcd` | `net9.0-Web.Host`、`net9.0-Migrator` |
| `Du.Abp.Web.Common` | `10.5.1` | `lib/net10.0/Abp.Web.Common.dll` | `Abp.Web.Common.dll` | `65f7441d334cf41d9b099b08ced789ff1b099cab5669b74adc414588d3f35f28` | `net10.0-Web.Host` |
| `Du.Abp.Web.Common` | `10.5.1` | `lib/net9.0/Abp.Web.Common.dll` | `Abp.Web.Common.dll` | `c342b0f7241b2de1005c0e4066477335a5646982c5c3a3d04943d831011bf4b0` | `net9.0-Web.Host` |
| `Du.Abp.Zero.Common` | `10.5.4` | `lib/net9.0/Abp.Zero.Common.dll` | `Abp.Zero.Common.dll` | `68d0c8fb1a0eed7dbd1a35654725c1c6ee310f4315d7123451ebb76ee416be7d` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.ZeroCore` | `10.5.4` | `lib/net9.0/Abp.ZeroCore.dll` | `Abp.ZeroCore.dll` | `3d566e1141c213caf43e5e059fcb82c3c2edc33eefb876102a4e9e17b6271cc2` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.5.4` | `lib/net9.0/Abp.ZeroCore.EntityFrameworkCore.dll` | `Abp.ZeroCore.EntityFrameworkCore.dll` | `785e5ba89a523783b05df48d76ce7dd47cab2453a8c23ef016e1f558f4f36c35` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.AutoMapper` | `14.0.1` | `lib/net8.0/AutoMapper.dll` | `AutoMapper.dll` | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |
| `Du.AutoMapper.Collection` | `11.0.1` | `lib/net8.0/AutoMapper.Collection.dll` | `AutoMapper.Collection.dll` | `0d942343005bb358f381fb9d09543a04d66affd7a90029cb4a8ef33ad457ca2e` | `net9.0-Web.Host`、`net9.0-Migrator`、`net10.0-Web.Host`、`net10.0-Migrator` |

## 异常与恢复

四列顺序与接收示例一致。“构建记录”表示示例先行判定该行，`cliExit` 为 `null`。通过行的成员及摘要均与正常轮次相同。

| 场景 | .NET 9 Host | .NET 9 Migrator | .NET 10 Host | .NET 10 Migrator | 整批退出 | 出错层与回执 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 正常收到四套材料及记录 | 0 | 0 | 0 | 0 | 0 | 四行留存来源均通过。 |
| .NET 9 Host 的三件材料及有效记录全套放到 .NET 9 Migrator | 0 | 1 | 0 | 0 | 1 | 构建记录。预期项目和程序集均为 `SimpleTaskSystem.Migrator`，实际均为 `SimpleTaskSystem.Web.Host`。 |
| 同一收件位置补回 .NET 9 Migrator 的原材料及记录 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |
| .NET 9 Host 的三件材料及有效记录全套放到 .NET 10 Host | 0 | 0 | 1 | 0 | 1 | 构建记录。项目和程序集匹配，预期 target `net10.0`，实际 `net9.0`。 |
| 同一收件位置补回 .NET 10 Host 的原材料及记录 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |
| .NET 10 Migrator 的清单仅追加一个换行，仍用原记录 | 0 | 0 | 0 | 1 | 1 | 原 `publish` 退出 1，包图通过，留存清单 SHA-256 不符，实算 `483832060a54de6912c0389c8e677f02f6b12d30ffdd8214f5a27510db5c13dd`。独立预期值见上表。 |
| 同一收件位置补回原清单 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |
| .NET 10 Host 的发布副本缺 `Abp.dll` | 0 | 0 | 1 | 0 | 1 | 构建侧 `capture` 退出 1，目录层报告缺 `Abp.dll`，仍核实 12 件。该行未生成交接目录或成功记录。接收端报告缺构建记录。 |
| 发布副本补回 `Abp.dll` 后重新采集，接收重采材料 | 0 | 0 | 0 | 0 | 0 | `capture` 退出 0，三件材料和新位置的记录与该行同轮原件逐字节相同。 |
| .NET 9 Migrator 仅缺收件 deps | 0 | 1 | 0 | 0 | 1 | 原 `publish` 退出 1，留存 deps 报缺件。 |
| .NET 9 Host 的独立记录含截断的 JSON | 1 | 0 | 0 | 0 | 1 | 构建记录，报告 JSON 第 2 行第 1 列无法解析。 |
| 再以齐备输入复跑 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |

## 接收示例修订后复验

2026-12-08 另建固定 `aee291bc` 的断网普通克隆，用四套同轮原件和含中文的克隆、收件、记录与报告路径，再次运行采用方指南的原样四行代码块。修订后的代码块 SHA-256 为 `d2d85ce52e5bd6a59246c4c2d9e903dfd005f263eeeb1000b1d4fbf1cf3bd675`。两轮复验使用相同的接收 CLI 和构建记录身份。[修订后的原样代码块](../../../../docs/maintenance/r5-site-runtime-migration.md#两代四入口接收复核)

旧代码块在外部 `PYTHONIOENCODING=ascii:strict` 时遇到中文输出并提前退出，在 `utf-16` 时退出 0 但产生 UTF-16 输出。修订后分别从外部设置 `ascii:strict`、`utf-16`、`utf-16-le` 和 `utf-8`，每轮均为 `0 / 0 / 0 / 0`，整批退出 0。四行及整批的五条 JSONL、四份子进程报告均按 UTF-8 读取并保留中文路径，46 个成员与独立摘要再次吻合。清单不符和 deps 缺件的诊断也按 UTF-8 读取。另用隔离策略拒绝子进程读取脚本，四行均保留子进程实际退出 2 和含中文路径的 UTF-8 标准错误，整批退出 1。

| 场景 | .NET 9 Host | .NET 9 Migrator | .NET 10 Host | .NET 10 Migrator | 整批退出 | 出错层与回执 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| .NET 9 Host 构建记录的两个 `target` 值冲突，末值正确 | 1 | 0 | 0 | 0 | 1 | `build-record` 报告 `JSON 属性重复 'target'`，该行 `cliExit` 为 `null`。 |
| 同位置补回 .NET 9 Host 原记录 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |
| .NET 10 Migrator 构建记录的两个 `manifestSha256` 值冲突，末值正确 | 0 | 0 | 0 | 1 | 1 | `build-record` 报告 `JSON 属性重复 'manifestSha256'`，该行 `cliExit` 为 `null`。 |
| 同位置补回 .NET 10 Migrator 原记录 | 0 | 0 | 0 | 0 | 0 | 四行恢复。 |

旧代码块曾接受末值正确的重复 `target`，整批退出 0。修订后的示例也复跑了整套角色和代际错放、清单多一个换行、只缺收件 deps、记录 JSON 截断、发布副本缺 `Abp.dll`，各行与整批结果均与首次验收一致。额外用含 `NaN` 的记录验证严格 JSON 解析，受影响行在 `build-record` 层退出 1，另外三行通过。各错误位置补回同轮原件后，整批再次退出 0。

## 验证与保管边界

既有单入口包图、发布和采集定向回归通过 55 项。两种单入口接收示例分别用完整材料与多一个换行的清单实跑，退出均为 `0 / 1`。缺 DLL 与补回后的构建采集使用指南的采集命令实跑，退出 `1 / 0`。

保管人从本轮交接索引分别提供四组三件材料、四份独立构建记录及目录实读证据。构建日志和原件留在构建证据区，接收命令、逐行输出和复算结果留在接收证据区。本回执覆盖本轮构建和留存摘要，现场进程实载、数据库、业务及部署结果须按演练取证。[现场演练](../../../../docs/maintenance/r5-site-runtime-migration.md#实际采用方的演练回执)
