# R5 运行时支持政策

自 **2026-12-08** 起，经典 ASP.NET Boilerplate 维护版以 **.NET 10 LTS** 作为新生产部署和常规维护的最低运行时。新装模板的 Web.Host 和 Migrator 均以 `net10.0` 为目标。部署时采用微软当前支持的 .NET 10 服务补丁。更高主版本按项目实际验过的宿主、依赖和业务路径登记支持。

微软已于 2026-11-10 结束 .NET 8 和 .NET 9 支持，.NET 10 LTS 的支持截止日为 2028-11-14。历史回执中的 SDK、共享框架补丁和平台版本用于复现当次结果。例如，SDK `10.0.404` 与共享框架 `10.0.15` 是固定发布物的验收输入。部署其他补丁时记录实际版本，按影响复验。[微软运行时支持周期和补丁政策](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [固定发布物的实测环境](r5-site-runtime-migration.md#实际采用方的准备记录)

2026-12-08，维护者确认其当前维护的应用中已无 .NET 9 部署。公开包使用者的宿主版本没有完整统计。常规维护以 .NET 10 应用为验收对象，旧版材料用于已登记的迁移和恢复。

## 框架版本怎么选

| 版本线 | 状态与适用范围 |
| --- | --- |
| `10.5.x` | 最后一个保留既有 `net9.0` 资产的系列，各包继续履行原目标承诺。当前完整框架稳定组合是 `v10.5.4`。[逐包安装版本](r5-public-install.md#webhook-出站保护安装) |
| 从 `10.6.0` 系列起的 10.x | 只支持 .NET 10。当前预发布 [`10.6.0-preview.2`](mit14-preview-release.md#安装与回退) 仅供隔离试用。五个核心和六个配套框架包都只提供 `net10.0`。[上一预览的候选实物与四入口核对](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md) |
| 11.x | 预留给未来的 .NET 11。短期无 .NET 11 版本发布计划。曾公开的 `11.0.0-preview.1` 实际仅面向 .NET 10，已撤回，仍可按精确版本还原。[撤回结果与历史材料](framework-preview-withdrawal.md) |

此编号规则适用于随框架发行的十一款 `Du.Abp*` 包，包括经典适配器 `Du.Abp.AutoMapper`。独立引擎 `Du.AutoMapper`、`Du.AutoMapper.Collection` 和 npm 包使用各自的版本。

## 新装、迁移和回退

| 场景 | 采用方和维护者的做法 |
| --- | --- |
| 新应用或新生产部署 | 固定模板 `2e953687` 的原始项目声明为 `net9.0`。在工作副本中将两个入口及其引用的应用项目切到 `net10.0`，再还原和发布。使用框架依赖部署时，在部署机器核对进程实际加载的共享框架版本。[固定模板安装](r5-public-install.md#webhook-出站保护安装) |
| 运行 SimpleTaskSystem 样例 | 源码默认以 `net8.0` 运行原版对照。维护版双入口构建命令设置 `R5Sample=true` 选择 `net10.0`。复现 .NET 9 迁移源端时，在该模式上再设置 `R5SampleNet9=true`。[R5 双入口构建](../validation/samples.md#simpletasksystem-r5-双入口构建) · [两代构建命令](r5-site-runtime-replay.md#构建四入口) |
| 外部采用方从 .NET 9 迁移 | 封存现有 Host、Migrator、包版本、锁定的依赖组合、assets、deps、发布清单及独立摘要。预检和交接工具继续读取源端材料，可在隔离环境复现旧版，再与目标端按同一角色比较。[两代包图比较](r5-site-runtime-migration.md#比较同一入口的两代还原图) |
| 恢复服务 | 根据已验证的数据库结构和业务写入决定能否重新启用封存的旧应用。需要恢复数据库时，从经实测可读的恢复点启动，并说明会舍弃哪些后续写入。[同库接续与两份恢复点](r5-site-runtime-migration.md#samples-目标接续与恢复回执) |
| 外部采用方报告旧宿主问题 | 当前没有具名 .NET 9 应用需要补丁。实际收到需求时，单独登记具名应用、受影响业务和包、过渡截止日，再决定是否提供该范围的修复。常规新功能和补丁的生产验收以 .NET 10 为准。 |

## 维护包的兼容承诺

`v10.5.4` 组合的 13 个签后主包中，5 个同时提供 `net9.0`、`net10.0` 的 DLL，6 个只提供 `net9.0`，另外 2 个映射包只提供 `net8.0`。采用方在 .NET 10 上可能选中这些已有资产，实际成员由入口的还原图、发布文件和进程证据确定。`v10.5.5` 单独发行的 `Du.AutoMapper 14.0.2` 按其直接消费者、适配器和 Collection 的依赖约束独立评估。[13 包签后成员](r5-webhook-public-evidence/package-evidence.json) · [独立引擎发行](r5-public-release.md#automapper-4604-独立引擎公开发行)

移除已承诺的 TFM 属于破坏性变更。10.x 在 **10.6.0 系列**做一次明确切换，从首个预发布起对全部十一款框架包生效。10.5.x 后续补丁仍履行逐包原承诺。其他移除已承诺 TFM 的变更沿用新主版本立项、逐包评估及迁移验证规则。[维护审查规范](../../openspec/specs/maintenance-release-review/spec.md) · [版本线归档提案](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/proposal.md) · [发行检查](fork-roadmap.md#52-发布审查清单)

## 从已有组合迁移到 10.6

- **应用仍须运行 .NET 9。** 在项目文件或生效的 `Directory.Packages.props` 中对实际直接引用使用确切范围。以 `v10.5.4` 完整组合作例，`Du.Abp.AspNetCore` 为 `[10.5.4]`，`Du.Abp.EntityFrameworkCore` 为 `[10.5.1]`。保留锁文件、两入口的还原图及可恢复发布物；允许跨次版本更新的引用可能选到缺少兼容资产的 10.6。[稳定组合安装指南](r5-public-install.md#固定模板及引用) · [离线预检](r5-site-runtime-migration.md#预检一个入口的还原图)
- **应用已经运行 .NET 10。** 当前生产使用稳定组合。试用时，在隔离副本按[精确版本表](mit14-preview-release.md#先核对版本与生产来源)将经典框架直接引用固定到 `[10.6.0-preview.2]`，分别核对中间模块、引擎、集合和增量包。若曾采用历史 11.x 编号的预发布，需显式切到较低的 10.6 版本。用新还原图核实全部可达包没有混批。
- **现场验收与回切。** 保存旧 Host、Migrator 及可实际恢复的备份。候选升级前后各核对一个同租户业务键，用旧 Host 回切原隔离库，以独立 SQL 读回两次写入。恢复升级前备份时单列恢复点以后的写入及保全方式。发布号、签后包和业务结果须属于同一批。[本批公开验收](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公开验收) · [上一预览的升级和稳定回切](framework-10.6-preview-public.md#升级和稳定回切)

### 复核本地候选

2026-12-14 的 [.NET 10 NuGet 服务补丁](../validation/dotnet10-nuget-servicing.md#组合复核与下游试用)已通过限定范围的本地验收，供下一阶段授权隔离试用。生产仍沿用 `v10.5.4`，10.5.x 的目标框架承诺不变。以下命令仅对应原归档组合。

经典仓 `nupkg/README.next-major.md` 的映射路径对应归档前的协调仓。当前在主仓根目录按下列命令核对归档副本与接入提交的原件。交接工具按冻结清单的 `mainCommit` 和 `gitPath` 取件，保留历史路径。复算须有该提交的 Git 对象。

```sh
set -eu
candidate_mapping="$PWD/openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/candidate-mapping.json"
git show bd0fea6cd4ec4724dc45858b3192003f613a4986:openspec/changes/align-framework-runtime-version-lines/candidate-mapping.json | cmp - "$candidate_mapping"
shasum -a 256 "$candidate_mapping"
```

映射 SHA-256 应为 `8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf`。

向保管方分别领取 `Du.Abp-10.6.0-preview.1-d557e857.zip` 与外置摘要，先对照[冻结回执](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md)确认来源。核对使用含接入提交 `bd0fea6c` 和父提交的主仓、含 `d557e857` 的经典子仓及[四份核验文件](framework-10.6-preview/)。同版本首轮 `1d0df7d3` 不可替代本批。在主仓根目录执行，`zip` 为收到的 ZIP 路径。

```sh
set -eu
pins=docs/maintenance/framework-10.6-preview
out=$(mktemp -d)
python3 -B eng/inventory_next_major_preview.py --repo "$PWD" --version 10.6.0-preview.1 \
  --zip "$zip" --manifest "$pins/manifest.json" \
  --manifest-sha256 88c7935e0fb9578d2c0d409d3830caeda11816f883482c71d1f1d51e29f1cc99 \
  --zip-sha256 2bb259a4a8c0bd675fe04b68bf5189185f2d4afdb607255581bb1455348be20d > "$out/inventory.json"
cmp "$out/inventory.json" "$pins/inventory.json"
python3 -B - "$pins" <<'CHECK'
import hashlib, json, sys
from pathlib import Path
pins = Path(sys.argv[1])
inventory = json.loads((pins / "inventory.json").read_bytes())
for file, key in (("members.json", "membersSha256"), ("source-link-summary.json", "sourceLinkSummarySha256")):
    if hashlib.sha256((pins / file).read_bytes()).hexdigest() != inventory[key]:
        raise SystemExit(file + " 摘要不符")
CHECK
```

2026-12-13 在 macOS ARM64 用 SDK `10.0.405`、共享框架 `10.0.16` 验过 SQLite 最小后端、映射探针和 SQL Server 2022 Samples 双入口。旧目标精确引用候选报 `NU1202`，旧组合成功。ZIP 用于核验签前包和回执。重跑消费还需取同批 `official` 生产目录、旧版发布物及隔离数据库。[最小后端与映射结果、失败和复跑命令](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-consumption.md) · [Samples 复跑](next-major-samples.md#1060-preview1-正式候选) · [四图公告](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-audit.md)

Windows x64 仅有[源码验收](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/source-integration.md)。Windows 和 Linux 未执行本批完整消费。macOS ARM64 已通过 [4.1 公开源签后消费](framework-10.6-preview-release.md)。[4.2 私有 AbpZeroTemplate 试用](zero-framework-10.6-trial.md)在 macOS ARM64 隔离环境通过。见[应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)。[父变更 4.2](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定) 选择进入下一预发布验收，生产组合不变。

## 回归怎样选入口

本次已优先完成 B，用现行公开包在 .NET 10 上验证数据库连接和受保护查询。A 对同轮 .NET 9 发布物取证一次，供历史迁移交接。C 已对两代实测原件完成离线对账。常规维护可单独复跑受影响的 .NET 10 入口。[Samples 复验安排](du-abp-maintenance-plan.md#samples-的-sqlclient-连接与-jwtbearer-认证复验)

后续常规 CI 与发行验收优先覆盖 .NET 10。改动涉及源端材料读取、迁移或回退路径，或具名旧应用需要复验时，再运行相应的 .NET 9 入口。仅调整离线解析时可先用固定旧图回归，涉及旧进程行为时重跑受影响的 Host 或 Migrator。已发布包的目标框架、依赖、源码与程序集兼容检查按各自原有门禁执行。[采用方预检与现场证据](r5-site-runtime-migration.md#预检一个入口的还原图)
