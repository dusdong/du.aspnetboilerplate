# Design

## Context

12 月 7 日窗口以主仓 `7dac67f7fb962690188a57d2eaa19f81b4ceee71` 为采集输入，归档 `8951d0c136d09c473bc487304db43eff0a3812e8`，交付回执 `11bd0ff92529baef11ab6fa5674dd479fb61803f`。14 个入口的历史状态为 12 个无需维护包补丁、2 个暂不能判定、0 个确认需补丁。适配器两个待定各有原验收边界。下文只覆盖主对话实际抽核的六分支、主仓两路反馈和一张现场子图，以及已经公开的四份 NuGet 复算对照。[归档任务与交付回执](../2026-12-07-review-r5-next-maintenance-window/tasks.md#git-交付与托管验证) · [原人工窗口](../../../../docs/maintenance/r5-manual-window-2026-12-07.md)

## Goals / Non-Goals

**Goals**

- 从普通克隆和使用者自行指定的保管材料位置复核同一轮原件。两个实施包可串行交付，第一包只需要 Python 标准库，第二包沿现有 NuGet 复算环境。
- 从原件重新得出各自覆盖结论，再与仓内摘要及当轮结果对账。每个不可核项定位到具体引用，保留其他可独立交付的结果。

**Non-Goals**

- 同一历史窗口的其他上游列表、相关议题、Microsoft 产品范围、运行时部署矩阵和各入口补丁处置继续使用当轮回执。
- 新窗口、业务或包兼容性变化、发包、生产运行、子仓变更及补丁决定另按各自任务条件处理。

## Decisions

### 复用仓内索引和保管材料

| 输入 | 向谁取得及可选的外部位置 | 可从仓内核对的身份 |
| --- | --- | --- |
| `window_materials` | 12 月 7 日维护窗口材料保管人交付 `r5-manual-window-20261207/` 的 `SHA256SUMS`、所需 `upstream/raw`、`feedback/raw`、`packages` 及相关原响应。接手者可放在任意可读目录。 | 窗口回执登记该套 `SHA256SUMS` 的 SHA-256。证据索引的 `sources` 登记端点的 payload 与 receipt 的相对路径、字节数和摘要。原页体摘要取自经对应索引验证的 receipt。页头沿保管清单验读。`replayEvidence` 登记四份窗口输出、窗口快照清单和辅助分析等。 |
| `upstream_baseline` | 12 月 6 日维护审查材料保管人交付上次 B 批 `upstream-delta.json` 和它的清单项或独立摘要，可传文件的绝对路径。 | 该批完整 SHA 和分支名可与 12 月 6 日公开分支表及窗口索引 `upstreamOverview.repos.*.branches` 交叉核对。基线文件本身使用保管方提供的摘要。 |
| `samples_materials`，可选单独指定 `core_assets` | Samples 现场及维护审查材料保管人交付 12 月 7 日 `implementation-B/` 的 `SHA256SUMS`、`snapshot`、`graphs` 和映射出处。若仅核对该子图，可另从现场保管人取得 `p1/round-1/` 中原 Core 图或图包中的同字节副本。保留原清单的相对引用。 | 现场公告索引的 `replayFiles` 登记前轮快照清单与两份现场图清单的摘要。`sourceNet9.graphs` 登记指定图及原件、字节数、摘要和入口身份。两份 Core 原件在保管处同为 83,619 字节，SHA-256 为 `749e7fc9a0622e397e888454f34144709c42dd2b3f424f40de64d4383fa3e76c`。 |
| `history_materials` | 12 月 6 日历史消费图材料保管人交付带 `SHA256SUMS`、`materials/graphs/manifest.json` 和 `expected/` 的原件目录，供四输出中的历史组匹配。 | 历史消费图指南、现场索引 `historical` 登记历史与现场专项输出。12 月 7 日窗口的新快照重配历史图，输出身份以窗口索引的 `packages/nuget-old.json` 为准。历史原件清单按移交摘要和既有图清单中的逐件摘要验读。 |

这些名字用于说明可配的输入。`output` 由接手者指定为独立空目录。原清单内相对引用按其所属材料目录解析。公开索引只能校验各自实际登记的文件或摘要。`samples_materials`、`history_materials` 的 `SHA256SUMS` 本身由保管渠道交接。完整目录按原指南校验整份清单，局部目录逐项登记所验摘要和来源。保管的 `parent-review.py`、`parent-review.log` 和 `portable-replay.log` 仅用于对照当时的抽核方法和结果。采用现有索引并登记缺项可避免另建一套原件或搬入机器路径。[窗口材料与四份复算](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#独立复核与交接) · [窗口证据索引](../../../../docs/maintenance/r5-manual-window-2026-12-07-evidence.json) · [12 月 6 日分支终点](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [现场证据索引](../../../../docs/maintenance/r5-nuget-samples-evidence-2026-12-07.json) · [历史原件交接](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

### 第一包 · 六分支和两路反馈

拟在主仓交付一个面向此窗口的小型 Python 核验入口，或等效可执行的仓内步骤。按公开索引逐端点定位已接受的请求与响应，核对路径、UTC、HTTP 状态、逐页体摘要和页链。实际对象取原 `.body`。端点的聚合 `.json` 独立按索引验读，单对象端点的聚合表示也可能是数组。保留的页头用于确认 HTTP 与实际 `Link`，逐页核对 `next` 跟随关系和末页，不以聚合计数单独推断完整。页尾无 `rel="next"` 是判据，历史两路的空页都无 `Link`。只读取核验所需请求字段，输出不复述凭据或私有路径。

- **六分支。** 以 12 月 6 日基线 `repositories.<repo>.branches.<branch>.nextStart` 起算，核对经典 ABP 的 `dev`、`master`，AutoMapper 的 `main`、`release/15.x`、`release/16.x`，Collection 的 `master`。对账 ref 所属仓和分支、指向提交对象的完整 SHA、原提交请求及对象内 SHA、Compare 请求中的两个固定 SHA。原结果应有 `identical`、`ahead_by=0`、`behind_by=0`、`total_commits=0`、空提交明细及对应 base 与 merge-base SHA。重现六行上轮终点、本轮终点及固定比较结果，并报告对应端点的时间和页尾。
- **两路反馈。** 分别核对 `repos/dusdong/du.aspnetboilerplate/issues`、`repos/dusdong/du.aspnetboilerplate/issues/comments` 的请求。两路均为 `sort=updated`、`direction=asc`、`per_page=100`、`since=2026-12-06T01:40:13Z`，Issues 另含 `state=all`。两路都在 `06:12:22Z` 开始，分别在 `06:12:23Z`、`06:12:24Z` 结束。各自重现 HTTP 200 单个空页、无下一页及起点减一秒的下次重叠位置 `2026-12-07T06:12:21Z`。相同的两个位置仍分别归属各自路由。
- **断网复核。** 从包含实施候选的普通克隆根目录开始，传窗口索引所用材料根、前轮基线文件和输出位置，并限制外网与验收原工作树读取。运行实施时随仓交付的入口或公开步骤。按分支读出 6 行、按反馈读出 2 行，逐项核对摘要、末页、上下界和下一位置。`parent-review.log` 仅用于确认历史期望。无需安装版本区间组件或初始化子模块。
- **单点反例。** 各用一份独立候选材料副本。去掉一个 Compare 原页，预期指出分支与缺件。另用合成夹具把某个 Compare 请求的一个 SHA 换掉，且夹具摘要自洽，预期指出该分支的固定起止不符。把 Issues 的 `state` 单独改错，预期指出 Issues 的查询参数。把评论末页单独改成含下一页的页头，预期指出评论页链未闭合。对原材料损坏和合成输入语义不符分别直接断言原因，保留另一路的独立结果。

### 第二包 · 指定 Core 子图和四份窗口输出

复用 [比较器](../../../../eng/compare_r5_nuget_snapshots.py) 的 `--before/--after`、[匹配器](../../../../eng/match_r5_nuget_consumer_graphs.py) 的 `--snapshot/--graphs`，以及其现有 SDK `10.0.404` 自带的 `NuGet.Versioning`。现有匹配器已验证原图、目标、根项目与直接及传递边、包数、源码映射五字段和区间。它当前的输出没有 GitHub 原条对账。增量只读指定子图的结果和当轮 GitHub 原条，核对公告所归属的项目、包及路径，并保留完整性诊断。可以复用第一包已写的最小请求回执读取逻辑。原 `packages/analysis.json` 只作历史对照，不能作为四条新结果的唯一输入。

- **图身份。** 从 `site-net9.0-Web.Host / round-1 / SimpleTaskSystem.Core / net9.0 / rid=null` 唯一选出指定 `subgraph`，按现场证据索引核对原图大小及摘要，并以解析出的 `packages` 长度确认 48 个包。核对每个命中从根要求到 `targets.net9.0` 全部实际依赖边和解析版本。实际名路径为 `SimpleTaskSystem.Core → Castle.Windsor.MsDependencyInjection/4.1.0 → Castle.Windsor/6.0.0 → Microsoft.Extensions.DependencyModel/6.0.0 → System.Text.Json/6.0.0`。上游名路径为 `SimpleTaskSystem.Core → Du.Abp.AutoMapper/10.5.4 → Du.AutoMapper/14.0.1`。映射将实际包 `Du.AutoMapper 14.0.1` 对到 `AutoMapper 14.0.0` 和源码提交 `bf76a5819e1bad7af7db5382bf0f3a0178048a15`，从图清单和已有出处 `evidence/upstream-mappings.json` 独立校验。
- **两源核对。** 对每项从窗口索引 `sources.packages` 定位 `global-advisory-<GHSA>` 响应、回执及原页。对账请求与对象 GHSA、原条 URL、NuGet 包名、未撤回状态、原区间与匹配器给出的 NuGet 版本区间。确认上下界包含关系和实际解析版本。`GHSA-8g4q-xg66-9fp4` 对应 `System.Text.Json`、`[6.0.0, 6.0.9]`。`GHSA-6vhm-j9h7-f9gh` 和 `GHSA-gpwp-5797-mjff` 对应上游 `automapper`、`(, 15.1.4)`，`GHSA-rvv3-g6hj-g44x` 对应 `(, 15.1.1)`。原条若含其他版本区间，按此版本实际判断。输出逐项注明实际 ID、解析及匹配版本、来源、路径、区间和映射出处。
- **断网复核。** 使用普通克隆、Python 3.12、SDK `10.0.404`，按[窗口公开命令](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#独立复核与交接)设置 `window_materials`、`samples_materials`、`history_materials` 与 `output`。断网运行原命令得到 `nuget-diff.json`、`nuget-old.json`、`nuget-field9.json`、`nuget-field10.json`。按原命令 `cmp` 留存输出，并逐件核对仓内 `replayEvidence`。历史原快照的输出和现场专项另有留存身份。然后按实施交付的可执行步骤，在同样隔离条件下用已复算的 `nuget-field9.json`、指定 Core 原 assets、经核验的映射出处与四条 GitHub 原文对账。材料只到一部分时，可单独复核相应的快照、图组或可验证公告。
- **单点反例。** 每次只改一项。用同轮 Migrator 的 Core 图替换指定 Web.Host Core 图，预期指出入口图摘要或身份不符。合成图单独断开一个必要依赖边并保持摘要自洽，预期指向具体路径失效。合成 GitHub 原条单独改变区间或撤回字段，预期按 GHSA 报区间不符或撤回。单独缺该引擎映射出处，预期上游未核实并保留一项实际包命中。单独替换一份对照输出，预期指出该组文件身份不符。夹具用于分别验证摘要和语义检查。

## Risks / Trade-offs

- 同名 Core 图可存在于不同入口或轮次。以组合键及已登记的原件摘要定位，原件路径和图包副本仅用于找材料。
- GitHub 原条与 NuGet 使用不同区间表示。沿版本组件核对同一公告的区间与边界，不根据文本相近或包名猜测命中。
- 缺件时每包记录拟覆盖、已确认、失败或未执行范围，附材料来源、保管人、摘要、实际命令、退出码和待补条件。可以先交付独立通过的分支、反馈路由、实际包名或复算输出。部分交付不得将缺项记作零反馈或零命中，也不推进历史水位。
- 历史复核重现原查询、原图和原决定的证据边界。新的触发、覆盖量或部署组合继续走总计划中的维护和采用方入口。
