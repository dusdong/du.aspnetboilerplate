# 按消费入口复核 NuGet 公告

主仓 `473deac0` 已交付消费图匹配器。它把一轮完整 NuGet 公告与每个入口实际解析的包名、版本及维护包的上游身份匹配。2026-12-07 对 12 月 6 日快照的独立复算覆盖十个入口，12 份最终图和 18 个项目子图引用全部对账。OpenSpec 四项任务已归档，三个场景已同步到稳定规范。[交付提交与 CI](r5-maintenance-review-2026-12-07.md#交付提交与-ci) · [快照比较命令](r5-nuget-snapshot-diff.md#运行命令) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-上游修复及公告须按实际适用性判定) · [归档任务](../../openspec/changes/archive/2026-12-07-match-r5-nuget-advisories-to-consumer-graphs/tasks.md)

## 原件、独立摘要与历史结果

向维护审查材料保管人索取同批 `materials/`、`SHA256SUMS` 和 `expected/`，在任意本地目录保留相对布局。保管位置为维护机主仓 Git 目录下的 `r5-consumer-graph-review-20261207/A/`。独立摘要覆盖 65 件材料及 4 件历史对照。快照含官方全球 CDN 的索引、基础页、更新页和原始请求回执，合并后为 667 个包 ID、8,022 条有效记录。消费材料含 30 件原图、逐版本映射出处及构建条件。原图含历史机器路径，请沿保管渠道移交。历史 `expected/entry-summary.json` 和 `expected/entry-applicability.json` 用于复算后对账，`expected/spot-check.json` 与 `expected/mapper-source-lineage.json` 保留独立抽查及回补出处。[出处、原图与构建条件](r5-post-release-review-2026-12-06.md#消费证据与可复跑输入)

三项也可从同批 `closeout/r5-nuget-consumer-graphs-2026-12-06.tar.gz` 一并移交。压缩包的 SHA-256 为 `58fd2cad85b293b883e01994da81d7db24a6770a6020e68c17b4c29d8a1c46bd`。用 `shasum -a 256` 核对压缩包后，将其解压到独立目录，再按下文核对成员摘要并复算。

| 关键材料 | 独立 SHA-256 |
| --- | --- |
| `materials/snapshot/manifest.json` | `a50539c37c7449f5b7fe249810c9632f044c830da7e2dfdb4b8d3d3bca3fc585` |
| `materials/graphs/manifest.json` | `eecca266492044734baa06a1866ac5bbce307faae26d1274194b3014097976c7` |
| `materials/graphs/evidence/upstream-mappings.json` | `f768b81c406f0e04c6af9db60c2a79d4df52ab2157d97d16986e5c94bb0f75b1` |

| 消费入口 | 最终图 / 项目子图引用 | 独立复算结果 |
| --- | --- | --- |
| 直接引擎 | 3 / 0 | 基线 `14.0.1`、升级 `14.0.2`、回退 `14.0.1` 分别保留。升级图中实际 `Du.AutoMapper 14.0.2` 零命中，上游源码身份 `AutoMapper 14.0.0` 命中三项。 |
| Collection 与两版适配器 | 3 / 0 | Collection 的五包图及两版适配器的 30 包业务图各占一行。适配器 `10.5.4`、`10.5.2` 各用配套内核 `10.5.4`、`10.5.1`，两版均锁定 Collection `11.0.1` 与引擎 `14.0.1`。历史业务还原进程关闭自动验签，随后四件维护包逐件验签均通过。指定 macOS ARM64 上两版的单根和样例入口均在严格还原中退出 `1`，包侧仍暂不能判定。 |
| 固定模板两代 Web.Host / Migrator | 4 / 12 | `net9.0` Web.Host 的 Application、Core 以及 Migrator 的 Core 子图内，`System.Text.Json 6.0.0` 命中 `GHSA-8g4q-xg66-9fp4`。两个最终入口解析 `9.0.5`，均在该区间之外。 |
| SimpleTaskSystem Web.Host / Migrator | 2 / 6 | 使用固定样例 `2e7a9f6c`、`R5Sample=true` 的已登记图。启用审计观察器的 Host 有独立输入与实载依据。 |

30 个图引用、1,799 个解析包引用和 16 个维护包版本映射逐项与历史原件对账，包身份、引入路径、公告 URL、区间和严重度均一致。12 个最终图的实际包名均为零命中。三个模板子图的实际命中同为 `GHSA-8g4q-xg66-9fp4`（`[6.0.0, 6.0.9]`，严重度 `2`），经 Castle.Windsor 与 Microsoft.Extensions.DependencyModel 引入。模板维护者在子项目单独消费或构建形态变化时按实际资产重查。两个最终图中的 `9.0.5` 均在该区间之外，历史进程未观察到实载 `6.0.0`。[构建与部署归属](r5-public-patch-review.md#构建部署与范围待核实项)

`AutoMapper 14.0.0` 在 30 个图引用中各匹配三项，合计 90 条上游匹配明细。同一组三条为 `GHSA-6vhm-j9h7-f9gh`、`GHSA-gpwp-5797-mjff`（均为 `(, 15.1.4)`）及 `GHSA-rvv3-g6hj-g44x`（`(, 15.1.1)`），严重度均为 `2`。其中 `GHSA-6vhm-j9h7-f9gh` 的另一段 `[16.0.0, 16.3.0)` 未命中。直接升级图的实际包 `Du.AutoMapper 14.0.2` 命中为零，已有回补按源码继承、签后包和历史实载证据判断。六个固定应用中三份 Host 有历史引擎实载回执，三份 Migrator 有解析及 Release 输出回执。GitHub 端点、Microsoft 服务公告和实际部署分别沿原审查记录判定。[区间、回补和进程抽查](r5-post-release-review-2026-12-06.md#独立抽查与公开复跑) · [十个入口及承接方](r5-public-patch-review.md#十个入口的维护包判定) · [目标宿主分版回执](r5-adapter-strict-restore.md#指定目标的分版维护决定)

## 运行命令

准备 Python 3.12 与 `PATH` 中可用的 .NET SDK `10.0.404`。`dotnet --list-sdks` 可核对安装情况。命令在临时目录从仓内源码运行 `dotnet build Versioning.csproj --configfile NuGet.Config --disable-build-servers -o out`，引用该 SDK 自带的 `NuGet.Versioning.dll`，使用清空源的 NuGet 配置和隔离包缓存。可离线首次执行。build 及匹配结束后清理临时目录，普通克隆所需的源码均在主仓。[区间判断项目](../../eng/r5-nuget-versioning/Versioning.csproj)

以下正例从普通克隆根目录运行。在其他目录调用时，传入脚本路径和两份清单路径。清单中的内路径仍相对于各自的清单。

```sh
fixtures=eng/tests/fixtures/r5_nuget_consumer_graphs
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$fixtures/snapshot/manifest.json" \
  --graphs "$fixtures/graphs/new.json"
```

使用移交的历史材料时，先按同批独立摘要检查原件，再从普通克隆根目录传入两份清单。示例中的 `bundle` 指移交目录的绝对路径。

```sh
bundle=/path/to/r5-consumer-graph-bundle
(cd "$bundle" && shasum -a 256 -c SHA256SUMS)
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$bundle/materials/snapshot/manifest.json" \
  --graphs "$bundle/materials/graphs/manifest.json" > historical.json
```

消费图清单顶层为 `graphs` 和 `mappings` 两个数组。每张图登记 `entry`、`stage`（无阶段用 `null`）、`kind`（`final` 或 `subgraph`）、`project`（`project.restore.projectName`）、`tfm`、`rid`（无 RID 用 `null`）、`target`（实际 TFM 或 TFM/RID 目标键）、`path`、`bytes` 和 `sha256`。支持 SDK 的 3、4 版 PackageReference assets。所选 TFM 的根包和根项目引用与选定目标的依赖边共同确定每个包的一条最短路径，悬空依赖和根不可达节点会报告错误。复用同一物理图时各入口仍分别登记。

统计包引用覆盖面时，对已核验的图按 `packages` 数组长度计数。清单可省略 `packageCount`。若登记此字段，须为 JSON 非负整数，并与 assets 所选目标解析出的包数一致。实际无包的图可登记 `0`。字段无效或计数不符时，错误指出对应图、登记值及实算数，整批与该图均标为不完整并退出 `1`，其余图仍按各自的证据判定。[原问题与修复验收](r0-r5-review-findings-2026-12-07.md#消费图报告会接受错误的包数)

每条上游映射含 `id`、`version`、`upstreamId`、`upstreamVersion`、`commit`，以及 `source.path`、`source.sha256`。映射出处是包含 `mappings` 数组的 JSON，需有唯一一条五字段一致的记录。按实际包 ID 与解析版本查找映射，每个 `Du.*` 包须有可对账的出处。交接人同时保留出处文件引用的原始证据。

标准输出的 JSON 含 `snapshot` 的轮次、索引及全页摘要，`graphManifest` 的摘要，以及 `graphs` 中逐引用的 `packages`、`matches`、实际与上游命中数、完整性及错误。每个命中带匹配身份、实际包版本、引入路径、公告 URL、区间和严重度。完整时退出 `0`，无命中的完整图命中数为 `0`。错误也写入标准错误，退出 `1`。对应身份待核实时用 `null` 记录未知命中数，可保留已有依据的明细。上游出处缺失时，实际包的结果仍可完整。快照区间由 SDK 在整份快照上验证，包括消费图当前未引用的包。

仓内样本的旧图与新图共用一轮快照，传递包改变后实际命中从 3 增至 5，两套各有 1 条上游命中。每套各两个零命中最终图。同一子图在两个入口各保留一次。缺图、换图、缺映射出处和缺映射条目四个反例均报告对应位置并退出 `1`。[正例与缺件复跑](../../eng/tests/fixtures/r5_nuget_consumer_graphs/README.md) · [逐项预期](../../eng/tests/fixtures/r5_nuget_consumer_graphs/expected.md)

```sh
python3 -I -B -m unittest discover -s eng/tests -p 'test_match_r5_nuget_consumer_graphs.py' -v
python3 -I -B -m unittest discover -s eng/tests -p 'test_compare_r5_nuget_snapshots.py' -v
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
```

维护 Python 全套自动发现匹配用例，运行全套前同样准备该 SDK。[维护 Python CI](../../.github/workflows/verify-maintenance-python.yml)

## 独立复核记录

2026-12-07 在 macOS ARM64、Python `3.12.14` 和 SDK `10.0.404` 上新建普通克隆，基线为 `5c3dc13fafb0eafa5f202c8995caa1829defb42c`，覆盖验收时尚未提交的 23 件工具、工作流、说明和样本。覆盖登记 `candidate.sha256` 的 SHA-256 为 `7da2a0a3ac2100bd7073518e92f7207dd0988f638d429bd8dda3d7853a329b43`。原件移到克隆外，69 件独立摘要全部通过。历史命令首次构建和匹配均在系统禁网、禁止读取实施工作树和克隆 Git 目录的条件下完成，退出 `0`。两次独立克隆的历史输出逐字节一致，SHA-256 为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150`。

同条件下，样本两项正例、四项反例、匹配定向 5/5、原比较器定向 13/13 通过。原比较命令用两份清单复用同一组原页，新增、修订、消失均为零。维护 Python 全套 CONF-01 49/49、全套 448/448，使用克隆自身 Git 目录和本机回环，实施工作树读取及外部网络均被拒绝。原始输出、逐图对照 `per-graph.md`、逐包和逐公告明细、命令及退出值保存在同批验收机 Git 目录的 `r5-consumer-graph-review-20261207/D/`，可向材料保管人索取。[维护审查规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-上游修复及公告须按实际适用性判定)

本地归档后，严格校验覆盖 18 项全仓对象、15 项稳定规范及 121 项归档，全部通过。主仓 `473deac0` 交付后，维护工具、R5 匿名回归和 R0 固定历史基线复验三个托管作业首轮通过。用该提交和同批历史原件运行匹配器，输出摘要与上文的候选验收一致。[同提交作业与历史复算](r5-maintenance-review-2026-12-07.md#交付提交与-ci)

## 12 月 7 日现场 Samples 公告核对

**本轮 NuGet 快照下，现场两代四个固定入口没有新增维护包补丁依据。** .NET 9 的两个最终图实际包名零命中，三个项目子图引用命中 `System.Text.Json 6.0.0`。两代入口均命中 AutoMapper 的三条上游公告，按本轮实载和签后同摘要 DLL 沿用既有回补。结论限于 SimpleTaskSystem 本轮归档的隔离还原、发布和进程。[逐图包 ID／版本、路径、区间、旧图复用、处置与证据](r5-nuget-samples-evidence-2026-12-07.json) · [现场回执](r5-site-runtime-migration.md#普通克隆核对)

### 本轮完整快照

本次从 `2026-12-06T01:29:58Z` 接续，于 `2026-12-07T03:07:23Z` 请求全球索引，至 `03:08:31Z` 获得索引列出的两页。两条直列 URL 均经 HTTP 302 跳转到 `nuget.azure.cn` 后返回 404，同轮从全球 CDN 的相同路径取得两页，HTTP 均为 200。索引与当天北京时间 07:50 抽查的解压后摘要相同。两页正文与 12 月 6 日各自逐字节相同，比较器确认 667 个包 ID、8,022 条有效记录，新增、修订、消失各 0。[当天抽查](r5-maintenance-review-2026-12-07.md#公开来源抽查与处置) · [全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json)

| 全球 CDN 正文 | UTC 内容水位 | 解压后字节数 | SHA-256 |
| --- | --- | ---: | --- |
| 索引 | 以列举页的最新时间为准 | 505 | `4c5774939f124f338ab1a22d631bb5fcad761b56c0ad811b89e24591a39bac75` |
| 基础页 | `2026-12-03T23:44:28.7672802Z` | 843,012 | `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb` |
| 更新页 | `2026-12-06T23:44:47.4625503Z` | 2 | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |

下一次 NuGet 完整对照使用本轮采集起点 `2026-12-07T03:07:23Z` 及索引内容水位 `2026-12-06T23:44:47.4625503Z`。原始 HTTP 响应、压缩正文、逐请求 UTC、重定向、实际 URL、解压正文及独立摘要随材料保留。GitHub、Microsoft 服务、上游和采用方反馈沿各自原检查点接续。[来源与摘要索引](r5-nuget-samples-evidence-2026-12-07.json) · [分来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)

### 新增 .NET 9 消费图

各入口原图来自 `r5-samples-site-20261207/p1/round-1/<TFM>-<入口>/SimpleTaskSystem/aspnet-core/src/<项目>/obj/project.assets.json`。以现场基点 `ca9eb2e9` 加归档补丁、SDK `10.0.404`、独立空缓存、公开源 `https://api.nuget.org/v3/index.json`、`R5Sample=true` 和 `R5SampleNet9=true` 获取。主仓发布指针 `19de4d9f` 与现场构建输入已有文件索引对照。两入口的最终图摘要与现场回执相同。各子图按所属入口的独立目录和构建日志登记。目标键为 `net9.0`，无目标 RID，现场宿主为 `osx-arm64`。[固定源码与构建](r5-site-runtime-replay.md#固定源码) · [原回执](r5-site-runtime-evidence/receipt.json)

| 所属入口 | SimpleTaskSystem 项目 | 图 | 包引用 | 实际／上游命中 |
| --- | --- | --- | ---: | ---: |
| Web.Host | Web.Host | 最终 | 116 | 0／3 |
| Web.Host | Application | 子图 | 48 | 1／3 |
| Web.Host | Core | 子图 | 48 | 1／3 |
| Web.Host | EntityFrameworkCore | 子图 | 100 | 0／3 |
| Web.Host | Web.Core | 子图 | 97 | 0／3 |
| Migrator | Migrator | 最终 | 81 | 0／3 |
| Migrator | Core | 子图 | 48 | 1／3 |
| Migrator | EntityFrameworkCore | 子图 | 100 | 0／3 |

八图的 `graphVerified` 和 `complete` 均为真，共 638 个包引用、3 条实际匹配和 24 条上游匹配。13 个维护包版本按签后身份复用 12 月 6 日逐版本映射，五字段和出处文件摘要均通过核验，未出现新增映射需求。[逐包清单与映射出处](r5-nuget-samples-evidence-2026-12-07.json)

- **实际匹配。** Web.Host 的 Application 和 Core、Migrator 的 Core 子图各经 `Castle.Windsor.MsDependencyInjection 4.1.0 → Castle.Windsor 6.0.0 → Microsoft.Extensions.DependencyModel 6.0.0` 解析 `System.Text.Json 6.0.0`。公告区间为 `[6.0.0, 6.0.9]`，NuGet 严重度值为 `2`。两个最终图均解析 `9.0.18`。Host 发布依赖将其列为 `compileOnly`，发布目录只有 `refs/System.Text.Json.dll`。Migrator 发布依赖和目录均没有单独的 System.Text.Json 工件。源 Migrator、源 Host、升级前恢复 Host 均实载 `Microsoft.NETCore.App/9.0.10/System.Text.Json.dll`，三次实载摘要一致。Samples 维护者在任一命中子项目新增独立消费或部署时，按该入口实际解析、运行资产、输入暴露和实载复查公告。[公告](https://github.com/advisories/GHSA-8g4q-xg66-9fp4) · [最终发布和进程证据索引](r5-nuget-samples-evidence-2026-12-07.json)
- **上游匹配。** 八图均经 `Du.Abp.AutoMapper 10.5.4` 选择实际签后的 `Du.AutoMapper 14.0.1`，对应 `AutoMapper 14.0.0` 基点 `bf76a5819e1bad7af7db5382bf0f3a0178048a15`。三个区间均命中上游基点，严重度值均为 `2`。四入口的 `lib/net8.0/AutoMapper.dll` 均与签后原包及既有回补验收中的 DLL 同摘要 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。此次两个 Host 及其各自恢复读回均有同字节实载，两次 Migrator 有发布文件且各自进程采集未见实载。子图归属为还原选中资产。DLL、运行入口或映射用法变化时，AutoMapper 和 Samples 维护者按对应使用路径复验。[同摘要 DLL 回补证据](../../openspec/changes/archive/2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎) · [运行观测索引](r5-nuget-samples-evidence-2026-12-07.json)

| 上游公告 | 命中区间 | 既有回补判据 |
| --- | --- | --- |
| [GHSA-6vhm-j9h7-f9gh](https://github.com/advisories/GHSA-6vhm-j9h7-f9gh) | `(, 15.1.4)` | 同 DLL 的 `constructor-depth` 覆盖构造深度与受控异常恢复。 |
| [GHSA-gpwp-5797-mjff](https://github.com/advisories/GHSA-gpwp-5797-mjff) | `(, 15.1.4)` | `runtime-dispatch` 和 `application-exception` 覆盖运行时分派、异常传播和恢复。栈保护有同 DLL IL 证据，实际 CLR 低栈触发仍未观测。 |
| [GHSA-rvv3-g6hj-g44x](https://github.com/advisories/GHSA-rvv3-g6hj-g44x) | `(, 15.1.1)` | `reference-graph` 覆盖默认深度、引用保持和既有对象更新。 |

### .NET 10 复用与历史检查

现场 Web.Host／Migrator 最终图为 94／66 包。Web.Host 的 Application、Core、EntityFrameworkCore、Web.Core 子图分别为 43、43、83、87 包，Migrator 的 Core、EntityFrameworkCore 分别为 43、83 包。八图共 542 个包引用。现场与 12 月 6 日均为 `net10.0` 目标键、无目标 RID、`osx-arm64` 宿主、SDK `10.0.404`、`R5Sample=true`、同一配置包源。逐图核对各自原件字节数和摘要，并确认实际包键、依赖边、根包要求、项目引用、所选资产和各包归档 SHA-512 等值。现场输入与 12 月 6 日的 `2e7a9f6c` 各留原身份，观察版 Host 有独立证据。本轮以现场八图复配结果仍为 0 条实际与 24 条上游匹配，包路径及明细逐图和历史相同。签后 DLL 与本轮实载对照支持复用。[八图对照与资产摘要](r5-nuget-samples-evidence-2026-12-07.json) · [12 月 6 日原图](#原件独立摘要与历史结果)

有效公告无变化，因此没有由新增、修订或消失触发的入口。另以本轮完整集合复算历史清单的全部 30 个图引用，逐图输出与历史对账，原模板子图的三条命中及适配器各自原处置仍适用对应证据。历史两份原清单复算为十个入口、12 个最终图、18 个项目子图引用、1,799 个包引用，输出 SHA-256 为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150`。[历史证据与限制](#原件独立摘要与历史结果)

### 本轮材料与离线复算

向材料保管人取得验收机 Git 目录下的 `r5-samples-review-next-20261207/implementation-B/`，以及上述 12 月 6 日完整原件目录。保持相对布局。前者的 `snapshot/` 保留全球索引、列举页和全部请求原件，`graphs/` 保留 16 份现场原图、映射出处和两份图清单。两轮完整比较、两代匹配、历史复算、独立摘要及逐图明细均可复算。原图及原始请求按已有保管渠道移交，普通克隆可直接查看脱敏索引。[来源、明细与摘要](r5-nuget-samples-evidence-2026-12-07.json)

在主仓根目录的 `sh` 会话中执行。将 `bundle` 和 `prior` 分别设为本轮和 12 月 6 日移交目录的绝对路径，`out` 设为已创建的独立空目录，例如用 `out=$(mktemp -d)`。五份输出均写入该目录，并按仓内证据索引核对字节数和 SHA-256。[独立证据摘要](r5-nuget-samples-evidence-2026-12-07.json)

```sh
set -e
(cd "$bundle" && shasum -a 256 -c SHA256SUMS)
(cd "$prior" && shasum -a 256 -c SHA256SUMS)
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$prior/materials/snapshot/manifest.json" \
  --after "$bundle/snapshot/manifest.json" > "$out/snapshot-diff.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$bundle/snapshot/manifest.json" \
  --graphs "$bundle/graphs/manifest.json" > "$out/matches.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$bundle/snapshot/manifest.json" \
  --graphs "$bundle/graphs/net10-manifest.json" > "$out/net10-matches.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$prior/materials/snapshot/manifest.json" \
  --graphs "$prior/materials/graphs/manifest.json" > "$out/historical.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$bundle/snapshot/manifest.json" \
  --graphs "$prior/materials/graphs/manifest.json" > "$out/history-current-snapshot.json"

python3 -I -B - "$out" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys

output = Path(sys.argv[1])
index = json.loads(Path("docs/maintenance/r5-nuget-samples-evidence-2026-12-07.json").read_bytes())
current = index["replayFiles"]
history = index["historical"]
expected = [
    current["snapshot-diff.json"],
    current["matches.json"],
    current["net10-matches.json"],
    history["historicalOutput"],
    history["currentSnapshotOutput"],
]
for record in expected:
    path = output / record["path"]
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if (len(data), digest) != (record["bytes"], record["sha256"]):
        raise SystemExit(f"{path.name}: 字节数或 SHA-256 与证据索引不符")
    print(f"{path.name}: {len(data)} 字节，SHA-256 {digest} 通过")
PY
```

历史快照与历史图生成 `historical.json`。本轮快照与同一历史图生成 `history-current-snapshot.json`。两份报告保留各自的快照身份，本轮的逐图匹配结果一致。

在系统禁网的普通克隆中使用移出的两套原件，69 件历史材料与 73 件本轮材料的独立摘要均通过。重新比较、匹配两代现场图、复算原历史快照和以本轮快照复配历史图五条命令均退出 0，输出逐字节等于已登记结果。比较器定向 13/13、匹配器定向 7/7。首次匹配所需工具及回归命令见[运行命令](#运行命令)。[专项归档](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#2-samples-nuget-公告匹配) · [复算规范](../../openspec/specs/maintenance-release-review/spec.md#scenario-普通克隆离线复算两轮快照与现场图)

## 下一维护窗口的分工

各来源沿最近一次已核实的完整位置接续。现有窗口到期、收到可核实的具名新事件，或维护者明确下达一次完整人工窗口的执行指令后，按当轮授权和影响范围启动。各组证据可独立复核和移交，等待期间只核对已有材料。12 月 7 日人工窗口的 7 项任务已归档，可沿回执找到 UTC 接续点及复跑输入。[窗口归档](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md#1-登记触发和输入) · [窗口接续规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-维护窗口按各来源的完整覆盖独立接续) · [证据移交与复跑](r5-manual-window-2026-12-07.md#独立复核与交接)

| 取证组 | 起点与交付 |
| --- | --- |
| 上游 | 从三仓六分支的完整 SHA 续查提交、发行、标签、仓库公告及相关议题。记录各路实际终点和变更。 |
| 公告与部署 | 12 月 7 日人工窗口的 NuGet 完整采集为 `2026-12-07T06:06:32Z`。公告发生变化时，按实际包名和上游原名重查受影响的既有入口。新增或变化的图匹配仍适用的完整集合。GitHub NuGet、Microsoft 服务和 `CVE-2026-56158` 分别沿各自检查点续查。[人工窗口各来源位置](r5-manual-window-2026-12-07.md#来源与接续) · [Samples 初始完整快照](#本轮完整快照) · [公告变化](../../openspec/specs/maintenance-release-review/spec.md#scenario-公告发生修订或来源覆盖不足) · [消费图变化](../../openspec/specs/maintenance-release-review/spec.md#scenario-公告未变但一个入口的解析版本变化) |
| 采用方反馈 | 整窗按主仓全部状态 Issues 与仓库级评论各自最新完整水位查至末页。单条反馈按原件、关联入口及承接动作单独移交。[两路最新重叠起点](r5-manual-window-2026-12-07.md#来源与接续) |

窗口负责人合并当轮证据，逐入口登记决定、承接方和补查条件。来源缺页时保留其最近完整位置，其他组可继续。各专项在已有条件满足时沿现行计划的原任务办理。[分来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [现行条件事项](du-abp-maintenance-plan.md#下一轮-r5-工作计划)
