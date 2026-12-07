# 2026-12-07 R5 人工维护窗口回执

本轮逐入口判定为 **12 个无需维护包补丁、2 个暂不能判定**。两个待定入口仍是两版适配器，缺指定 macOS ARM64 宿主的严格还原通过证据。四个已验 .NET 9 应用入口各有 36 条共享框架范围命中，部署行动沿向 .NET 10 LTS 迁移的原条件。CVE-2026-56158 的现代 .NET 产品范围仍待官方补齐。[证据索引与逐入口记录](r5-manual-window-2026-12-07-evidence.json) · [回执字段](r5-maintenance-window-receipt-template.md)

## 触发与范围

| 项目 | 实际覆盖 |
| --- | --- |
| 触发与凭据 | 维护者明确要求执行一次完整人工窗口。按 `1.1 → 2.1 → 3.1 → 3.2 → 4.1 → 5.1` 逐组取证。主对话开窗为 `2026-12-07T06:01:50Z`，最后一次远端响应为 `06:12:24Z`。[任务和复核条件](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md) |
| 发行与输入 | 主仓 `7dac67f7fb962690188a57d2eaa19f81b4ceee71` 和 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。框架标签 `v10.5.4` 解引用为 `777277030de32d2de02d9d71642cc1b8c957fc31`，独立引擎 `v10.5.5` 为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。依发行树复核三个生产 gitlink，现场四入口的 13 件同身份签后包及独立引擎包逐件复算 SHA-256。[框架签后实物](r5-webhook-public-evidence/README.md) · [独立引擎签后实物](r5-mapper-4604-release-checksums.json) |
| 消费范围 | 12 月 6 日十入口的 30 图引用与现场两代各八图，共 16 最终图、30 子图、2,979 包引用。历史 Samples .NET 10 与现场 .NET 10 分别保留源图、运行输入和证据归属。实载判据仅覆盖已记录的 macOS ARM64／`osx-arm64` 框架依赖型运行及相应 SDK，适配器参考机和观察版组合沿各自原证据。[历史图](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) · [现场图及复算](r5-nuget-consumer-graph-review.md#本轮材料与离线复算) |

## 来源与接续

本轮同时保留 12 月 6 日完整水位、12 月 7 日局部抽查和其后完整 NuGet 快照。每条端点的实际起止、请求页数、末页证据、所保留响应及独立摘要见证据索引。下面时间均为 UTC，未展开日期的时段为 2026-12-07。

| 来源 | 本轮实际覆盖与结果 | 下次起点和缺项 |
| --- | --- | --- |
| 三仓上游 | `06:05:01–06:05:15Z`。84 个端点、88 页均 HTTP 200 并核验分页。六分支固定 ref、commit 和 Compare 均为原 SHA、0 个新提交。经典 ABP／AutoMapper／Collection 分别有 252／58／15 件 Release、256／72／29 个标签和 0／3／0 条仓库公告。核对 17 个附注标签对象及解引用。另复查原八个议题或 PR、各自会话及五个 PR 的评审和行评论，比较所得无实质变化。[上游各端点](r5-manual-window-2026-12-07-evidence.json) | 六分支沿各自完整 SHA，列表按各端点登记的查询起点前一秒重叠，整组最早 `2026-12-07T06:05:00Z`。 |
| NuGet VulnerabilityInfo | 全球索引 `06:06:32–06:06:33Z`，同路径全球 CDN 两页于 `06:06:36–06:06:39Z` 全部 HTTP 200。索引直列两页经区域重定向后各返回 404。完整快照 667 个包 ID、8,022 条有效记录，较上次新增、修订、移除各 0。索引与全页均保留实际 URL 和摘要。[全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json) · [前轮完整快照](r5-nuget-consumer-graph-review.md#本轮完整快照) | 从本次完整采集 `2026-12-07T06:06:32Z` 接续，最新列举页仍为 `2026-12-06T23:44:47.4625503Z`。 |
| GitHub NuGet | `06:06:39–06:06:54Z`，141 个实际或上游包名覆盖历史及现场图。三类公告的存量、前后 modified、含撤回和原条共 120 页至末。36 条原条含原 35 条及 AjaxPro.2 对照，名单内 33 条有效公告及 68 个区间。有效区间无新增或消失，原条适用元数据无变化，无新增撤回。[全局公告查询](https://docs.github.com/en/rest/security-advisories/global-advisories) | modified 重叠 `2026-12-07T06:06:38Z`。现场 .NET 9 的解析版本已按实际图匹配，后续新增包名补查存量。 |
| Microsoft 正式发行与组件 | `06:09:01–06:11:50Z` 含独立 CVE 取证和 CVRF 复跑。正式发行 JSON 与两代合并 CVE 索引均无变化。服务 Issues 和仓库级评论各一页 HTTP 200 空数组，110 条历史原条复核无变化。九组件仓各完整至末，runtime／aspnetcore／sdk／efcore／wpf／winforms／docker／powershell／nuget 为 96／56／14／0／24／0／0／3／5 条，适用公告无变化。[发行元数据](https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json) · [服务公告](https://github.com/dotnet/announcements) | 正式发行与合并源起点 `2026-12-07T06:09:03Z`，服务 Issues／评论分为 `06:09:35Z`／`06:09:36Z`，组件仓各自为 `06:09:31–06:09:32Z`。逐端点起点见证据索引。 |
| CVE-2026-56158 | 正式发布说明及发行索引仍列出 `8.0.29`、`9.0.18`、`10.0.10`。MSRC／CVE Program 单条及官方 CVE List 文件 HTTP 404，MSRC 列表与产品过滤、NVD 和 GitHub 精确公告均为 0，MSRC 正对照为 6。7／11／12 月 CVRF 成功解析，分别有 2,226／3,062／481 条，均无目标。Windows .NET Framework 的文档更正已对到合并提交与当前文档，个别本地化 KB 页面仍 HTTP 404。[MSRC](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2026-56158) · [CVE Program](https://www.cve.org/CVERecord?id=CVE-2026-56158) · [Windows Framework 文档更正](https://github.com/dotnet/docs/pull/55445) | 保留 `2026-11-30T23:05:28Z` 单项参考。部署负责人取得现代 .NET 的组件、受影响及修复版本、OS／RID 与框架依赖、自包含或容器范围后，再按实际宿主及资产判断。 |
| 主仓全部状态 Issues | `06:12:22–06:12:23Z`，从 `2026-12-06T01:40:13Z` 开始，HTTP 200，第一页空数组，无下一页 link，Issue 和 PR 会话均为 0。[Issues API](https://docs.github.com/en/rest/issues/issues#list-repository-issues) | 本路下一重叠起点 `2026-12-07T06:12:21Z`。 |
| 主仓仓库级 Issue 评论 | `06:12:22–06:12:24Z`，从 `2026-12-06T01:40:13Z` 开始，HTTP 200，第一页空数组，无下一页 link。评论为 0，本轮无父项需读回。[整仓评论 API](https://docs.github.com/en/rest/issues/comments#list-issue-comments-for-a-repository) | 本路下一重叠起点 `2026-12-07T06:12:21Z`。两路继续各自验末页。 |

## 入口、决定与承接

NuGet 与 GitHub NuGet 均复配全部 46 图引用，每源的 16 个最终图实际包名均为零命中。每源的六个 .NET 9 子图引用命中 `System.Text.Json 6.0.0`，区间 `[6.0.0, 6.0.9]`。固定模板两最终入口解析 `9.0.5`，现场 Samples 两最终入口解析 `9.0.18` 且运行时 DLL 来自共享框架。上游原名 `AutoMapper 14.0.0` 在所有图引用各命中三条，按对应签后资产的源码继承与回补证据继续处置。实际包名、上游提交、适用范围、引入路径及公告记录分别保存在 `packages/analysis.json` 中，仓内索引登记逐图身份和摘要。[子图及签后实载证据](r5-nuget-consumer-graph-review.md#新增-net-9-消费图) · [历史模板和引擎回补边界](r5-public-patch-review.md#十个入口的维护包判定)

| 入口 | 判断 | 证据边界和承接 |
| --- | --- | --- |
| 直接引擎 | 无需补丁 | 签后 `Du.AutoMapper 14.0.2` 已修复所验 #4604 配置，三阶段各用原闭包。引擎、配置或宿主有变化时由 AutoMapper 维护者复验。 |
| Collection | 无需补丁 | 原按键集合业务已验，仍解析签后旧引擎。取得实际 #4604 下游配置及业务影响后，由 Collection 维护者评估联动和回退。 |
| 当前适配器 `10.5.4` | 暂不能判定 | 旧业务图有签后包和实载，目标宿主严格还原签名阶段退出 1。宿主、SDK、信任链、签名件或依赖变化时，当前版维护者按原策略复验单根与常规样例。 |
| 历史适配器 `10.5.2` | 暂不能判定 | 原业务图和签后实载限于对应版本。目标宿主严格还原签名阶段退出 1。历史版维护者按实际内核和采用方输入复验单根及 InterceptionProbe。 |
| 模板 .NET 9 Web.Host | 无需补丁 | Application、Core 两子图有上述存量命中。模板维护者复查独立消费或工具变更，部署方按实际 Host 迁向 .NET 10 LTS。 |
| 模板 .NET 9 Migrator | 无需补丁 | Core 子图有上述存量命中，部署方复验同库迁移和读回。 |
| 模板 .NET 10 Web.Host | 无需补丁 | 两套实载 `10.0.15` 的已知正式服务范围匹配为 0。模板维护者在图、映射或宿主变化时复验。 |
| 模板 .NET 10 Migrator | 无需补丁 | 同运行时服务对照，迁移工具、依赖闭包或数据库变化时复验。 |
| 历史 Samples .NET 10 Web.Host | 无需补丁 | 只按原固定样例 `2e7a9f6c`、图与同摘要实载判断。启用审计观察器的组合使用独立证据。 |
| 历史 Samples .NET 10 Migrator | 无需补丁 | 同一历史源码，按真实迁移入口范围和 Release 输出判断。 |
| 现场 Samples .NET 9 Web.Host | 无需补丁 | 116 包，Application 和 Core 子图命中，最终运行资产按现场实载。Samples 维护者核对子图独立复用，部署方按实际目标迁移。 |
| 现场 Samples .NET 9 Migrator | 无需补丁 | 81 包，Core 子图命中，迁移与恢复按已验范围。 |
| 现场 Samples .NET 10 Web.Host | 无需补丁 | 94 包，当前正式服务范围匹配为 0。继续保留现场图及恢复 Host 证据。 |
| 现场 Samples .NET 10 Migrator | 无需补丁 | 66 包，同正式服务结果。Provider、工具或依赖闭包变化时复验。 |

部署核对基于实载而非仅 TFM。四个 .NET 9 入口实载 `Microsoft.NETCore.App 9.0.10` 与 `Microsoft.AspNetCore.App 9.0.10`。已记录的 .NET 10 应用实载两套 `10.0.15`，引擎、Collection 和适配器的独立业务进程读数仅登记 .NET runtime。所验工具为 SDK `10.0.404`。微软正式索引仍列 .NET 9 于 2026-11-10 退出支持，最后补丁 `9.0.23`，.NET 10 LTS 当前 `10.0.15`。其他 OS、RID、发行方式和采用方业务按对应回执验证。CVE 单项尚缺官方组件与平台范围，无法据发行编号推定本机适用性或维护包补丁需求。[微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [现场环境与业务读数](r5-site-runtime-migration.md)

## 独立复核与交接

仓内证据索引记录查询范围、各来源接续点、保管相对路径和逐件 SHA-256。完整原件由材料保管人移交。普通克隆取得下列三套材料后即可用仓内工具离线复算 NuGet，当轮结果保留在各自的移交目录。六分支、两路反馈和现场 Core 子图的原件对账也可按仓内指南离线重放。[公开原件复核指南](r5-window-source-replay.md) · [证据索引](r5-manual-window-2026-12-07-evidence.json) · [独立复核任务](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md#5-逐入口决定和独立复核)

| 参数 | 保管人移交的目录 |
| --- | --- |
| `window_materials` | 当轮 `r5-manual-window-20261207/`，含 `SHA256SUMS`、`packages/snapshot/manifest.json`、四份已验复算输出及各来源原件。 |
| `samples_materials` | 12 月 7 日现场 Samples 的 `implementation-B/`，含 `SHA256SUMS`、前轮 `snapshot/manifest.json` 和两代现场图清单。[现场材料移交](r5-nuget-consumer-graph-review.md#本轮材料与离线复算) |
| `history_materials` | 12 月 6 日历史消费图材料，含 `SHA256SUMS`、`expected/` 及 `materials/graphs/manifest.json`。[历史图材料移交](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) |

在普通克隆根目录按上述三套目录设置绝对路径，`output` 指向已建的独立空目录。SDK 准备见消费图指南。以下命令校验三套输入，用前轮与本轮完整快照比较公告，再以本轮快照匹配历史和两代现场图，各与留存输出逐字节对账。[消费图工具与 SDK](r5-nuget-consumer-graph-review.md#运行命令)

```sh
(
    set -eu
    (cd "$window_materials" && shasum -a 256 -c SHA256SUMS)
    (cd "$samples_materials" && shasum -a 256 -c SHA256SUMS)
    (cd "$history_materials" && shasum -a 256 -c SHA256SUMS)

    snapshot="$window_materials/packages/snapshot/manifest.json"
    python3 -I -B eng/compare_r5_nuget_snapshots.py \
        --before "$samples_materials/snapshot/manifest.json" \
        --after "$snapshot" > "$output/nuget-diff.json"
    cmp "$output/nuget-diff.json" "$window_materials/packages/nuget-diff.json"
    for graph in old field9 field10; do
        case "$graph" in
            old) manifest="$history_materials/materials/graphs/manifest.json" ;;
            field9) manifest="$samples_materials/graphs/manifest.json" ;;
            field10) manifest="$samples_materials/graphs/net10-manifest.json" ;;
        esac
        python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
            --snapshot "$snapshot" --graphs "$manifest" > "$output/nuget-$graph.json"
        cmp "$output/nuget-$graph.json" "$window_materials/packages/nuget-$graph.json"
    done
)
```

主对话于 `2026-12-07T06:28:46Z` 完成独立复核，七项任务均已验收。断网从两轮完整 NuGet 快照及三份图清单重算公告差异和三个图组，四份输出与留存结果逐字节相同。本轮 1,957 件材料通过摘要校验，`SHA256SUMS` 的 SHA-256 为 `66b0d2a89d4560f10e184d2ab945f4a89d0d52142d13ff7f7da8ae0e5ec1e76d`。

六分支的 ref、提交对象和固定 Compare 均对上上轮终点。主仓 Issues 与仓库级评论各自的查询参数、HTTP 200 空末页和下一次重叠时间均已核对。现场 .NET 9 Web.Host 的 Core 子图经原图依赖边、NuGet 区间和 GitHub 公告原条复核，重现一条实际包名命中与三条上游名命中。上游、反馈及运行时范围可按证据索引抽核。保管的 `commands/parent-review.py` 及同目录日志可追溯当时的独立交叉校验。复跑时按仓内指南向保管人索取 12 月 6 日上游基线 `B/upstream-delta.json` 和现场 `p1/round-1/` 原图等所需材料。[外置材料与可执行步骤](r5-window-source-replay.md)

本轮七项任务已归档，维护窗口接续要求已同步稳定规范。归档提交的 Git 交付与同提交 CI 结果见归档回执。新补丁、包发布及生产部署仍按原授权范围分别承接。AUTH-02、冻结 ERROR-01、两版适配器专项、跨实例恢复 D、R1 原件交接和其他采用方事项沿原条件。[Git 交付与托管验证回执](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md#git-交付与托管验证) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-维护窗口按各来源的完整覆盖独立接续) · [各专项条件](du-abp-maintenance-plan.md#下一轮-r5-工作计划)
