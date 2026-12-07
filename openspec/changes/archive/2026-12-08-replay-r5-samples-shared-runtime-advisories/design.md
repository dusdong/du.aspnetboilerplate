# 现场 Samples 共享运行时公告复核设计

## Context

历史窗口的 `deploymentOverview.entryMatrix` 同时登记共享框架、SDK 和普通包来源的服务检查。四个现场入口的 `serviceChecks` 分别为 263、264、267、265，新增复核按其中两种 runtime RID 产品取子集。留存分析由原窗口的 `verify-deployment.py` 和前轮 `historical_match.py` 等私有输入生成，这条链仅用于追溯当时的计算。公开实现从已接受原页与实际进程证据出发，留存分析用于独立对照。[动机](proposal.md) · [证据索引](../../../../docs/maintenance/r5-manual-window-2026-12-07-evidence.json) · [原件复核的既有范围](../../../../docs/maintenance/r5-window-source-replay.md)

## Goals / Non-Goals

- 两包用同一公开入口分别运行，第一包可以独立交接。第二包输出按原来源及进程定位的判定和对账状态。
- 复核只读材料并产出脱敏摘要。构建、包图、两次恢复、SQL 与业务验证引用既有回执。新增复核限定于冻结的四个现场入口和两种共享框架 RID 产品，其他部署和公告跟进从各自的现行入口承接。[范围规范](specs/maintenance-release-review/spec.md) · [现场复核](../../../../docs/maintenance/r5-site-runtime-replay.md#离线核验)

## Decisions

### 第一包 · 以相同入口对上探针、跟踪和回执

复用仓内 `receipt.json`、`receipt-supplement.json`、`SHA256SUMS` 及 `verify.py` 的回执校验和入口证据口径。只读取本包所需数据，保留既有核验入口，按已有摘要校验进程原件。回执 `builds` 和补充清单钉住入口 DLL、runtimeconfig 与发布清单身份。已有 SHA-256 足以绑定该批原件。向 Samples 现场材料保管人仅取以下四组 `*-loaded.json` 和 `*-framework.log`，路径相对其现场根。每组探针对应 `loadedEvidenceSha256`，跟踪对应 `sourceEvidenceSha256` 里的相应文件名。[Samples 回执](../../../../docs/maintenance/r5-site-runtime-evidence/receipt.json) · [补充清单](../../../../docs/maintenance/r5-site-runtime-evidence/receipt-supplement.json) · [核验器](../../../../docs/maintenance/r5-site-runtime-evidence/verify.py)

| 进程及原件路径前缀 | 构建／部署对照入口 | 历史 PID | 框架选择与实载版本 |
| --- | --- | ---: | --- |
| `p2/run-2/source-host` | `net9.0-Web.Host`／`site-net9.0-Web.Host` | 37009 | 两套 `9.0.10` |
| `p2/run-2/source-migrator` | `net9.0-Migrator`／`site-net9.0-Migrator` | 36906 | 两套 `9.0.10` |
| `p3/target/target-host` | `net10.0-Web.Host`／`site-net10.0-Web.Host` | 52326 | 两套 `10.0.15` |
| `p3/migration/target-migrator` | `net10.0-Migrator`／`site-net10.0-Migrator` | 50194 | 两套 `10.0.15` |

探针包含 `pid` 及 `assemblies`。从默认加载上下文核对入口程序集与其摘要，以及 `System.Private.CoreLib` 和相应的 `Microsoft.AspNetCore.Hosting` 或 `Microsoft.AspNetCore.Identity` 锚点。以真实实载条目的共享框架路径段和 SHA-256 对上回执，并用对应跟踪核对入口 DLL 及 runtimeconfig 基名、最终选择的两套共享框架和首选 `osx-arm64`。跟踪可重复解析同一框架，使用最终有效选择并要求与实载一致。跟踪和探针用已登记文件身份及入口关联，PID 取探针和回执，OS 与 SDK 来自现场回执。构建 SDK `10.0.404`、项目 TFM、请求框架基线 `9.0.0`／`10.0.0`、最终选择与实载版本分别陈述。报告只给证据支持的字段、必要摘要和保管相对路径。两次恢复 Host 沿原现场证据引用。[现场两代入口](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-自维护部署源端回执)

### 第二包 · 原页复算与留存分析对账

1. 从窗口材料保管人取原 `SHA256SUMS`、证据索引 `sources.deployment` 下九组 `dotnet-security-*` 的 `.run.json`、聚合 `.json`、各已接受响应 `.body` 与 `.headers`，以及 `replayEvidence['deployment/analysis.json']` 所指留存件。保持原相对布局。使用原窗口公开的清单摘要，复用 `eng/replay_r5_window_sources.py` 的索引、字节和 `WindowEvidence` 分页验读入口，核对冻结 `repos/<owner>/<repo>/security-advisories?per_page=100` 路由、历史查询边界、原页状态、页头链与末页。原页体用回执与清单核对，聚合件用索引和原页结构对照。以验过的原页计算，仓内 `deploymentOverview` 作为范围和历史对照导航。九仓实际各一页，其中零公告的来源仍需核对空末页。[窗口清单和交接](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#独立复核与交接) · [现有窗口验读器](../../../../eng/replay_r5_window_sources.py)
2. 从未撤回公告的 `vulnerabilities` 中取 `Microsoft.NETCore.App.Runtime.osx-arm64`、`Microsoft.AspNetCore.App.Runtime.osx-arm64`。产品名比较清理首尾空白并忽略大小写，报告保留原名及其来源相对引用。来源仓、GHSA、规范化产品、原范围和所在原页行共同定位证据。保留同源同公告的不同范围及跨仓出处。每个原产品范围行评估一次，正文给出的多个范围是该行的备选范围。历史盘点为 170 行，`runtime` 89、`aspnetcore` 80、`sdk` 1，其余六仓 0。`sdk` 仓的一行仍是运行时产品，SDK 自身的产品行不计入。
3. 使用第一包逐入口校验的两套实际版本计算。按原页实际格式处理关系运算、逗号连接的交集约束、边界开闭、预发行版本和现有的空区间表达。`GHSA-73j8-2gch-69rq`、`GHSA-gjf6-3w4p-7xfh`、`GHSA-jjcv-wr2g-4rv4` 的该产品字段把多个区间连在一起，原公告的同产品表格明确给出分支。以对应正文表格分别解释分支范围，保留原字段及采用依据。无法可靠解析的行和受影响合计待核实。现有 `replay_r5_window_samples.py` 的 `github_to_nuget` 仅覆盖 Core 所需的单区间形式，`match_r5_nuget_consumer_graphs.py` 的 SDK 助手用于 NuGet 区间，调用时会构建临时版本工具。此处使用 Python 标准库限定在原件支持的 GitHub 比较语义，并用定向用例锁定其边界。[现有 Core 复核](../../../../eng/replay_r5_window_samples.py) · [版本助手](../../../../eng/r5-nuget-versioning/Program.cs)
4. 另按索引与清单验证 `deployment/analysis.json` 的字节身份，对其中四个精确 `site-*` 键的宿主、框架身份及对应产品行独立投影，对照来源、GHSA、规范化产品、范围依据、所选版本及命中结果，保留行数和重复行信息。原页预期和留存预期各走自己的输入路径。验收基准是每入口 170、源端两入口各 `20+16`、目标两入口各 `0`，运行时从实得材料计算；窗口索引较广的 `serviceChecks` 仅供识别历史口径。保留入口及来源维度，命中行数对应区间记录，跨入口的同一公告仍是同一公告。

### 命令与交接

在普通克隆仓根、禁网环境用 Python 3.12 或更新版本。以下是实施后的 CLI 契约。变量使用已准备的外置原件目录和独立空输出目录的绝对路径。两个子命令共用四入口核验逻辑，`advisories` 每次按原件验读对应身份。

```sh
python3 -I -B eng/replay_r5_window_shared_runtime.py identity \
  --site-materials "$site_materials" > "$output/identity.json"
python3 -I -B eng/replay_r5_window_shared_runtime.py advisories \
  --site-materials "$site_materials" --window-materials "$window_materials" > "$output/advisories.json"
```

`0` 表示所选子命令完整通过，`1` 表示有未核实项或不一致，`2` 表示参数无效。分项报告区分入口身份、来源取证、范围判定与留存对照，必要时给出受影响的来源、入口、原件相对路径和归责。身份原件向 Samples 现场保管人补件，公告原件和留存对照向窗口保管人补件，命令环境与判定工具由复核执行者处理。缺一来源时保留其他来源所得行，标明相关入口合计尚未核实。仅缺留存分析时保留独立复算结果，标明对账待完成。普通克隆的通过和反例均以该候选的真实命令和报告登记，保留命令、工作目录、退出码、材料摘要及已核范围。

## Risks / Trade-offs

- 仅修改原件副本的摘要能验证字节拒绝路径。入口、分页、版本范围和逐行对照的语义失败需分别用独立固定预期的受控夹具到达对应层。每次只使一个输入层不符，保留同层其余证据与另一输入侧。真实材料反例使用副本并保留公开信任摘要。[分包验收](tasks.md)
- 规划期间已抽核四组八件摘要和关键探针字段、九来源的原页与已登记摘要、两产品行数及留存分析的四入口投影。普通克隆运行、新工具得出的范围判定、工具诊断和回归结果由实施期验收。原件引用与脱敏输出供复核交接，私有文件内容留在各自的保管范围。
