# 复核 12 月 7 日 R5 人工窗口原件

本次离线复核覆盖三仓六分支、主仓 Issues、仓库级 Issue 评论，以及现场 .NET 9 Web.Host 指定 Core 子图与四份 NuGet 输出。复核沿用历史查询与接续点。窗口整体结果及逐入口判断见原回执。[原窗口回执](r5-manual-window-2026-12-07.md#独立复核与交接) · [两包归档验收](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#实施验收与原件交接) · [维护审查规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-普通克隆可离线复核指定人工窗口已抽查的来源原件)

现场 Samples 四入口的共享运行时历史复核有两个离线入口，可分别核验实载身份和复算适用公告。后续窗口与具名事件按各自条件和检查点接续。[四入口实载](#现场-samples-四入口的共享运行时身份) · [公告复算](#现场-samples-共享运行时公告复算与对账) · [总计划](du-abp-maintenance-plan.md#现场-samples-共享运行时公告复核)

## 准备材料

| 参数 | 保管人和所需材料 |
| --- | --- |
| `--window-materials` | 12 月 7 日维护窗口材料保管人交付的目录。保留根下的 `SHA256SUMS`，以及索引 `sources.upstream` 的六组 `branch`、`commit`、`compare` 和 `sources.feedback` 的 `issues`、`comments`。每个端点须有聚合 `.json`、回执 `.run.json`、回执中每个已接受响应的 `.body` 和 `.headers`，相对路径依原索引和回执。[窗口证据索引](r5-manual-window-2026-12-07-evidence.json) |
| `--upstream-baseline` | 12 月 6 日维护审查 B 批材料保管人交付的 `upstream-delta.json`。仓库与六条 `nextStart` 对照当时公开分支表。[12 月 6 日分支表](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) |
| `--baseline-sha256` | 由 12 月 6 日 B 批材料保管人交接的独立文件摘要或原清单中该文件的摘要。本轮留存值为 `67fae5cf88744b0ddf573f25b27da1a74f47e1b071d88c3b937626e9b387b906`。 |

目录和文件可放在普通克隆外的任意可读位置。局部移交仍使用原窗口 `SHA256SUMS`，保留已有文件的相对路径。完整移交可先按原回执校验全套清单。此命令逐项复核所列 20 个端点，按公开索引校验聚合件和回执，用回执核对原页体、用窗口回执登记的清单摘要校验原页头。[窗口材料和原清单摘要](r5-manual-window-2026-12-07.md#独立复核与交接)

## 普通克隆断网运行

准备包含核验入口的普通克隆和 Python 3.12 或更新版本。从克隆根目录断网运行，仅使用 Python 标准库。`window_materials`、`upstream_baseline` 指向移交材料，`baseline_sha256` 为独立摘要，`output` 为事先准备的独立空目录。子模块、.NET SDK 和原验收机私有脚本均无需准备。

```sh
python3 -I -B eng/replay_r5_window_sources.py \
  --window-materials "$window_materials" \
  --upstream-baseline "$upstream_baseline" \
  --baseline-sha256 "$baseline_sha256" > "$output/window-sources.json"
```

核对返回码和 `window-sources.json`。`0` 表示六个分支和两个反馈端点均已核对，`1` 表示至少一项原件缺失或不符，`2` 表示命令参数有误。报告按仓库、分支和反馈路由分别列出状态，并记录查验过的原请求来自 `gh api` 向 `github.com` 发起的 `GET`。完整结果应包含六条 `identical`、完整起止 SHA 和零新增提交。两路均应为一页 HTTP 200 空末页，从 `2026-12-06T01:40:13Z` 开始查，实际请求起于 `2026-12-07T06:12:22Z`，Issues 和评论分别止于 `06:12:23Z` 和 `06:12:24Z`。两路下次重叠点各为 `2026-12-07T06:12:21Z`。

部分移交也会生成报告。`unverified` 行给出具体路径、失败类别和材料保管人。将报告中的 `reference` 发给对应保管人，补齐或换回同一批次原件后复跑。前轮基线缺失时，两路反馈仍可独立核对。保留报告里的 `verified` 行作为本次已核范围，以窗口原回执作为历史接续点。[历史接续点](r5-manual-window-2026-12-07.md#来源与接续)

## 定向回归

同一克隆中运行 `python3 -I -B eng/tests/test_replay_r5_window_sources.py -v`。回归在各自临时目录生成独立夹具，覆盖完整正例、原请求的客户端、主机、方法与选项失配、缺 Compare 页、固定 SHA 不符、Issues 参数不符、评论仍有下一页、原件摘要损坏及前轮基线缺失。[定向测试](../../eng/tests/test_replay_r5_window_sources.py)

## 现场 Core 子图与四份 NuGet 输出

使用 Python 3.12、`cmp` 和已安装的 .NET SDK `10.0.404`。从普通克隆核对 `dotnet --list-sdks`，确认 `PATH` 能找到 `dotnet`。区间判断项目使用 SDK 自带的 `NuGet.Versioning`，在独立临时目录用清空源的配置构建。可在断网时首次执行，临时目录需有足够空间。克隆无需初始化子模块。[SDK 与匹配器准备](r5-nuget-consumer-graph-review.md#运行命令)

| 参数 | 保管人和所需材料 |
| --- | --- |
| `--window-materials` | 12 月 7 日维护窗口材料保管人移交 `r5-manual-window-20261207/`。保留原 `SHA256SUMS`、`packages/snapshot/` 的完整快照、四份 `packages/nuget-*.json` 和 `packages/analysis.json`。各 `global-advisory-<GHSA>` 须有索引所列聚合件、回执和已接受的原页体、页头。[窗口证据索引](r5-manual-window-2026-12-07-evidence.json) |
| `--samples-materials` | 12 月 7 日现场 Samples 公告审查材料保管人移交 `implementation-B/`，保留 `snapshot/` 前轮完整快照、`graphs/` 的两份清单、两代图件和 `graphs/evidence/upstream-mappings.json`。[现场证据索引](r5-nuget-samples-evidence-2026-12-07.json) · [现场材料移交](r5-nuget-consumer-graph-review.md#本轮材料与离线复算) |
| `--history-materials` | 12 月 6 日历史消费图 A 批材料保管人移交 `r5-consumer-graph-review-20261207/A/`，保留 `materials/graphs/manifest.json`、其引用的原图和映射出处，以及原 `SHA256SUMS` 和 `expected/`。[历史原件及独立摘要](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) |
| `--site-materials` | 12 月 7 日现场 Samples 构建原件保管人移交含 `p1/` 的目录。只需现场索引 `sourceNet9.graphs` 指定 `site-net9.0-Web.Host / round-1 / SimpleTaskSystem.Core / net9.0 / rid=null` 的 `originalPath` 文件，83,619 字节，SHA-256 为 `749e7fc9a0622e397e888454f34144709c42dd2b3f424f40de64d4383fa3e76c`。[现场原图来源](r5-nuget-consumer-graph-review.md#新增-net-9-消费图) |

三套完整材料先按原回执执行原清单校验。部分移交时保留各原清单，按保管人给出的摘要校验已到件，继续复核可用范围。目录可放在克隆外，路径沿各自原件布局。四份窗口对照均使用窗口索引 `replayEvidence` 中的身份，历史原快照和现场专项另有留存输出。[原命令和清单校验](r5-manual-window-2026-12-07.md#独立复核与交接)

从含这两包核验入口的普通克隆根目录断网运行。为变量赋值后，`output` 指向克隆外预先建立的独立空目录，报告写入其同级文件。

```sh
python3 -I -B eng/replay_r5_window_samples.py \
  --window-materials "$window_materials" \
  --samples-materials "$samples_materials" \
  --history-materials "$history_materials" \
  --site-materials "$site_materials" \
  --output "$output" > "$output.samples-replay.json"
```

入口按窗口原命令调用比较器和匹配器，分别核对 `nuget-diff.json`、`nuget-old.json`、`nuget-field9.json`、`nuget-field10.json` 的 `cmp`、字节数和 SHA-256。报告记录每组命令与退出码。四组数据齐备时，四次复算及四次 `cmp` 均应退出 `0`。

历史组在启动 `old` 匹配前，按 A 批独立摘要表核对 `$history_materials/materials/graphs/manifest.json` 的 SHA-256。可用 `shasum -a 256 "$history_materials/materials/graphs/manifest.json"` 对照公开摘要。即使 JSON 解析结果相同，末尾新增一个换行也会改变文件摘要。这个检查在窗口留存件不可读时仍可执行。[A 批独立摘要](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

`core.graph` 登记实算 48 个包、76 条根要求及解析依赖边，并列出两条命中路径的逐边要求和解析版本。公告逐条核对原请求、GitHub 对象、未撤回状态、完整 NuGet 快照区间和命中版本，再与本次现场匹配和历史分析对账。上游原名条目带映射原件摘要及源码提交。

| 公告 | 历史图内实际包 / 匹配版本 | 适用区间 |
| --- | --- | --- |
| `GHSA-8g4q-xg66-9fp4` | `System.Text.Json 6.0.0` | `[6.0.0, 6.0.9]` |
| `GHSA-6vhm-j9h7-f9gh`、`GHSA-gpwp-5797-mjff` | `Du.AutoMapper 14.0.1` / `AutoMapper 14.0.0` | `(, 15.1.4)` |
| `GHSA-rvv3-g6hj-g44x` | `Du.AutoMapper 14.0.1` / `AutoMapper 14.0.0` | `(, 15.1.1)` |

返回 `0` 表示四份输出和指定原图的四条公告均通过。返回 `1` 时，保留所有 `verified` 条目。原件问题按 `reference` 和 `custodian` 向对应保管人补件。输出行的 `stage=input` 表示复算输入缺失或失配，`stage=replay` 表示复算命令失败，`stage=comparison` 表示留存输出对照待核实。退出码为 `null` 的步骤尚未执行。窗口快照缺页时，四组输出指向同一快照页及窗口材料保管人。单个图组缺件时可保留其他输出。

- `old` 报告 `stage=input`、`reference=materials/graphs/manifest.json` 和摘要不符时，向历史 A 批保管人从 `r5-consumer-graph-review-20261207/A/` 补取原清单。该行的 `commandExit` 和 `cmpExit` 均为 `null`。
- `old` 报告 `stage=comparison`、`reference=packages/nuget-old.json` 和摘要不符时，向窗口保管人从 `r5-manual-window-20261207/` 补取留存对照件。复算成功时 `commandExit=0`，`cmpExit` 记录字节对照的实际退出码。

缺引擎映射出处时，三项上游名保留为待核实，证据齐备的实际名仍可对账。四条公告均待核实时，`core.history.status` 为 `unverified`，原因见 `core.advisories` 和 `core.history.diagnostic`。有已核事项时，历史对账按 `historicalMatches` 列出已核公告。退出 `2` 表示用法或输出目录不符。当前维护判断和各来源水位按原窗口回执接续。[原窗口结论与接续点](r5-manual-window-2026-12-07.md#来源与接续)

定向回归使用 `python3 -I -B eng/tests/test_replay_r5_window_samples.py -v`，测试使用临时夹具。真实材料的普通克隆验收按上述公开命令执行。[定向回归](../../eng/tests/test_replay_r5_window_samples.py)

### 本机工具缺失

报告带 `tool` 和 `custodian=本次复核执行者` 时，恢复复核进程 `PATH` 上的对应命令。用 `command -v dotnet` 与 `dotnet --list-sdks` 确认能调用 `dotnet` 且列出 `10.0.404`，用 `command -v cmp` 确认能找到 `cmp`。恢复后用同批原件和新建空输出目录重新运行上述公开命令。

| 本机情况 | 输出行 | Core |
| --- | --- | --- |
| 仅缺 `dotnet` | `old`、`field9`、`field10` 为 `stage=replay`、`tool=dotnet`。匹配器实际退出 `1`，`cmpExit=null`。`diff` 独立通过，两码均为 `0`。 | `stage=versioning`，依赖要求和两源公告的版本区间待核实。保留已查的图、映射、快照及公告原件信息，命中数待核实。 |
| 仅缺 `cmp` | 四行均为 `stage=comparison`、`tool=cmp`、`commandExit=0`、`cmpExit=null`。可查新复算文件及其摘要，逐字节对照待核实。 | 可独立核对实际名 1 项、上游名 3 项及历史分析。`recomputedField9Matches=null` 表示本次 Field9 对账待核实。 |

已配置四个材料变量时，可在普通克隆根目录断网执行以下局部对照。每次只隐藏一个命令，报告及复算文件留在打印的临时目录。若 Python 3.12 的命令名不同，先将 `R5_REPLAY_PYTHON` 设为其可执行文件的绝对路径。

```sh
(
  python=${R5_REPLAY_PYTHON:-$(command -v python3.12)}
  scratch=$(mktemp -d "${TMPDIR:-/tmp}/r5-window-replay.XXXXXX") || exit
  "$python" -I -B - "$scratch" <<'PY' || exit
import os
from pathlib import Path
import shutil
import sys

scratch = Path(sys.argv[1])
for hidden, retained in (("dotnet", "cmp"), ("cmp", "dotnet")):
    assert shutil.which(hidden) and shutil.which(retained)
    target = scratch / f"no-{hidden}"
    target.mkdir()
    for directory in map(Path, os.get_exec_path()):
        if not directory.is_dir():
            continue
        for source in directory.absolute().iterdir():
            link = target / source.name
            if (source.name != hidden and os.access(source, os.X_OK) and source.is_file()
                    and not link.is_symlink()):
                link.symlink_to(source)
    assert shutil.which(hidden, path=str(target)) is None
    assert shutil.which(retained, path=str(target))
PY
  for tool in dotnet cmp; do
    output="$scratch/output-no-$tool"
    mkdir "$output" || exit
    status=0
    PATH="$scratch/no-$tool" "$python" -I -B eng/replay_r5_window_samples.py \
      --window-materials "$window_materials" \
      --samples-materials "$samples_materials" \
      --history-materials "$history_materials" \
      --site-materials "$site_materials" \
      --output "$output" > "$output.samples-replay.json" || status=$?
    printf 'exit=%s %s\n' "$status" "$output.samples-replay.json"
    [ "$status" -eq 1 ] || exit 1
  done
)
```

### 普通克隆验收记录

两包在 Darwin arm64、Python 3.12.14、SDK `10.0.404` 的普通克隆使用外置原件断网复核。读取验收原工作树和建立 TCP 连接均被拒绝。第一包重现六分支 `identical` 与两路 HTTP 200 空末页。第二包的四次复算和 `cmp` 均退出 `0`，48 个解析包和 76 条依赖边通过检查，四条公告与本次匹配及历史分析一致。原始报告、单点反例诊断与命令退出码随该次验收记录由维护者保管。原件对应的整体维护决定与逐来源接续点见窗口回执。[原窗口回执](r5-manual-window-2026-12-07.md#独立复核与交接)

交付提交及同提交的三项托管结果见[归档回执](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#git-交付与托管验证)。

## 现场 Samples 四入口的共享运行时身份

向 **12 月 7 日 Samples 现场材料保管人** 取得以下八件原始文件，保留相对于 `--site-materials` 根目录的布局。每组的 `*-loaded.json` 摘要来自冻结回执的 `processes.<进程>.loadedEvidenceSha256`。每组的 `*-framework.log` 摘要来自同一进程的 `sourceEvidenceSha256` 对应文件名。入口 DLL、运行配置和发布清单的登记摘要由 `builds` 与补充清单对应记录交叉核对。[冻结回执](r5-site-runtime-evidence/receipt.json) · [补充清单](r5-site-runtime-evidence/receipt-supplement.json) · [仓内校验清单](r5-site-runtime-evidence/SHA256SUMS)

| 进程 | 实载探针 | 宿主跟踪 |
| --- | --- | --- |
| 源端 Web.Host | `p2/run-2/source-host-loaded.json` | `p2/run-2/source-host-framework.log` |
| 源端 Migrator | `p2/run-2/source-migrator-loaded.json` | `p2/run-2/source-migrator-framework.log` |
| 目标端 Web.Host | `p3/target/target-host-loaded.json` | `p3/target/target-host-framework.log` |
| 目标端 Migrator | `p3/migration/target-migrator-loaded.json` | `p3/migration/target-migrator-framework.log` |

从包含此入口的普通克隆仓根用 Python 3.12 或更新版断网运行。该命令仅使用 Python 标准库、仓内冻结回执和外置的八件原件。将 `site_materials` 指向只读移交目录，`output` 指向已创建的独立空目录。定向用例由程序构造夹具，可以单独运行。[身份命令](../../eng/replay_r5_window_shared_runtime.py) · [定向用例](../../eng/tests/test_replay_r5_window_shared_runtime.py)

```sh
python3 -I -B eng/replay_r5_window_shared_runtime.py identity \
  --site-materials "$site_materials" > "$output/identity.json"
python3 -I -B eng/tests/test_replay_r5_window_shared_runtime.py R5SharedRuntimeIdentityTests -v
```

环境字段 `environment` 取自现场回执，记录 macOS 27.2.1 ARM64 和构建 SDK `10.0.404`。在 `entries` 中按进程查看 `build` 的 TFM、入口 DLL、运行配置、发布摘要和请求基线，`pid` 由原探针对照冻结回执，`rid` 由宿主跟踪的首选项对照 `osx-arm64`。每个 `shared` 框架下的 `requestedVersion`、`selected` 与 `loaded` 分别记录请求、最终选择和默认上下文实载锚点，`binding` 给出跟踪与探针的路径对应结果。字段中的 `references` 标记现场文件片段或仓内回执字段，报告使用必要的摘要、基名和相对引用。两套框架在源端两入口的请求基线为 `9.0.0`、最终选择和实载为 `9.0.10`，在目标端两入口对应为 `10.0.0` 与 `10.0.15`。

退出 `0` 表示四入口完整通过，`1` 表示有待核实项，`2` 表示参数无效。某个输入失败时，以 `entries.<进程>.status` 判断该入口整体状态，`issues` 提供失败层、`field`、`reference` 和 `custodian`。随报告所列相对路径向现场材料保管人补取同批原件，对照 `materials` 下的登记摘要后复跑。仓内回执校验问题由本次复核执行者核对候选克隆。其余入口和受影响入口已独立确认的分项保留在报告中。测试材料的摘要同步由夹具生成，用于单独验证入口、PID、RID、框架选择、默认上下文和实载等语义失配。

本节覆盖 2026 年 12 月 7 日现场的这四个 macOS ARM64 框架依赖进程。两次恢复 Host、签后包、包图和业务验证沿现场迁移回执复核，原窗口决定及下次接续点见窗口回执。[现场迁移与恢复](r5-site-runtime-migration.md#普通克隆核对) · [原窗口接续](r5-manual-window-2026-12-07.md#入口决定与承接)

## 现场 Samples 共享运行时公告复算与对账

本节适用于当轮 macOS ARM64、`osx-arm64` 框架依赖部署的 .NET 9 源端和 .NET 10 目标端 Web.Host 与 Migrator。通过原页复算这四个进程的 `Microsoft.NETCore.App.Runtime.osx-arm64` 与 `Microsoft.AspNetCore.App.Runtime.osx-arm64` 产品范围。原窗口结论、补丁决定及 CVE-2026-56158 单项继续查阅当轮回执。新窗口按各来源的检查点接续。[原窗口决定](r5-manual-window-2026-12-07.md#入口决定与承接) · [来源与接续](r5-manual-window-2026-12-07.md#来源与接续)

| 参数 | 保管人和最小移交范围 |
| --- | --- |
| `--site-materials` | 向 12 月 7 日 Samples 现场材料保管人取得上述八件探针与宿主跟踪。每次复跑都重新核对实载。[八件相对路径](#现场-samples-四入口的共享运行时身份) |
| `--window-materials` | 向 12 月 7 日维护窗口材料保管人取得原 `SHA256SUMS`、索引 `sources.deployment` 下 `dotnet-security-*` 的九组原件，以及 `replayEvidence` 登记的 `deployment/analysis.json`。每组保留 `deployment/raw/` 下的聚合 `.json`、回执 `.run.json` 和该回执每个已接受响应的 `.body` 与 `.headers`。该批九仓各一页，含零公告的原页。保持相对于材料根的原布局。[窗口证据索引](r5-manual-window-2026-12-07-evidence.json) · [原清单摘要](r5-manual-window-2026-12-07.md#独立复核与交接) |

使用 Python 3.12 或更新版在普通克隆仓根断网执行。将 `site_materials` 与 `window_materials` 设为各自只读移交目录的绝对路径，`output` 指向独立的空输出目录。命令与用例均使用标准库。[公告命令](../../eng/replay_r5_window_shared_runtime.py) · [定向用例](../../eng/tests/test_replay_r5_window_shared_runtime.py)

```sh
python3 -I -B eng/replay_r5_window_shared_runtime.py advisories \
  --site-materials "$site_materials" --window-materials "$window_materials" > "$output/advisories.json"
python3 -I -B eng/tests/test_replay_r5_window_shared_runtime.py R5SharedRuntimeAdvisoryTests -v
```

- `identity` 保存四进程的实载核验。 `sources` 逐仓列路由、查询时间、原页引用、HTTP 状态、末页和产品行数。每个 `entries.<进程>.replay.rows` 按来源、GHSA、原产品名、原区间及原页位置保留一行。多个正文备选区间仍对应同一产品行。 `descriptionReferences` 指向采用的原正文行。
- `rangeRows` 是从已验原页取得的区间行数，`evaluatedRows` 和 `observedMatches` 是逐入口实得。只有该入口实载、九来源和范围判定均完整时，`totalMatches` 才有值。完整正例每入口 170 行，.NET 9 每入口命中 36 行，其中 runtime 仓 20 行、aspnetcore 仓 16 行，.NET 10 每入口命中 0 行。
- `retainedAnalysis` 记录对照件校验。各入口的 `comparison` 用 `agreedRows` 列出逐行对上留存的数量，包含命中和未命中行。语义失配时按 `replayOnly` 与 `retainedOnly` 列差异及重复数量。

退出 `0` 代表复算和对账完整，`1` 表示有待核或差异，`2` 表示参数无效。保留报告已核分项，按 `reference` 与 `custodian` 补取同批原件后复跑。缺现场探针时向现场保管人补件，对应入口的实载及合计待核。缺公告原页时向窗口保管人补取原页，保留其他来源独立算出的范围。仅缺 `deployment/analysis.json` 或其摘要不符时也向窗口保管人补件，独立复算合计仍保留，留存对照待核。范围判定或逐行语义失配由本次复核执行者沿原页与留存引用排查。
