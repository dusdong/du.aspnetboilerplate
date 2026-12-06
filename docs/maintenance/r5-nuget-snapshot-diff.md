# 两轮 NuGet 公告差异的离线复算

使用 `eng/compare_r5_nuget_snapshots.py` 比较两轮已采集的 NuGet 公告。普通克隆只需 Python 标准库及保管人移交的两套材料，比较过程只读本地文件。2026-12-06 专项 **4/4 已归档并交付**，两条离线场景已同步到维护审查规范。命令、样本与 13 个回归用例随主仓 `5c3dc13f` 进入 `main`。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/5c3dc13fafb0eafa5f202c8995caa1829defb42c) · [归档任务](../../openspec/changes/archive/2026-12-06-review-r5-nuget-snapshot-diff/tasks.md) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-后续审查可从上一轮查询截止点接续)

## 运行命令

在普通克隆的根目录执行。把保管人移交的 `materials` 目录复制到任意本地位置，传入两份清单。索引及数据页路径均相对于各自的清单。

```sh
materials=/path/to/materials
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$materials/2026-12-03/manifest.json" \
  --after "$materials/2026-12-05/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$materials/2026-12-05/manifest.json" \
  --after "$materials/2026-12-06/manifest.json"
```

清单顶层提供 `round`、`collectedUtc`、`index` 和 `pages`。索引及各页均登记资源 URL `url`、实际取得的 URL `fetchedUrl`、HTTP 整数状态 `status`、本地相对路径 `path` 和独立留存的 `sha256`。`pages` 中的 `name`、`url`、`updated` 逐项对应本轮索引的 `@name`、`@id`、`@updated`。同轮通过官方 CDN 的同路径取得原件时，保留索引直列 URL 和实际 CDN URL，并在采集回执中保留对应请求。交接时可随清单保存原回执与独立摘要记录，供需要回溯历史请求的人查核。

成功时退出 `0`，标准输出为 JSON。`before` 和 `after` 显示轮次、采集时间、清单摘要、索引与页的来源及摘要、包 ID 数 `packageIds`、去重记录数 `records`。`counts` 统计三类变化的公告身份数。`added`、`revised` 和 `removed` 按包 ID、公告 URL 排序，逐项列出两轮的 `[版本区间, 严重度]` 数组。某轮中无该公告时用 `[]` 表示。输入有误时退出非零，标准错误指出轮次及索引、页或时间问题。采集时间须有明确的前后顺序，内容时点取本轮索引中最新的 `@updated`。采集时间推进时可以复用水位及摘要经核对的原件。

## 三份历史快照，两组实测

2026-12-06 的独立复核从本地新克隆检出 `35df12bf4c7e491071644cad5af693d51c453420`，覆盖本批尚未提交的比较命令、测试、样本和规划。macOS ARM64、Python 3.12.14 下，将三轮实物复制到克隆外的新位置。两次比较均在系统禁网且原仓与克隆的 Git 目录均禁止读取的条件下执行。两轮都退出 `0`，标准输出为完整 JSON，标准错误均为空。

| 快照清单（相对于 `materials/`） | 原验收机存放目录（相对于主仓 Git 目录） | 本轮快照 HTTP 窗口（UTC） | 包 ID／去重记录 |
| --- | --- | --- | ---: |
| `2026-12-03/manifest.json` | `verify-r5-simpletasksystem-consumer-and-maintenance-review/c/raw/` | 12 月 3 日 11:31:51–11:31:53 | 666／8,021 |
| `2026-12-05/manifest.json` | `r5-window-1205-session/p2/raw/` | 12 月 5 日 01:18:02–01:18:08 | 667／8,022 |
| `2026-12-06/manifest.json` | `r5-postrelease-20261206/C/raw/` | 12 月 6 日 01:29:58–01:30:04 | 667／8,022 |

| 对照 | 新增 | 修订 | 消失 | 完整明细 |
| --- | ---: | ---: | ---: | --- |
| 12 月 3 日 → 5 日 | 1 | 0 | 0 | `ajaxpro.2`，前轮无记录，后轮版本区间 `(, 6.10.6.2]`、严重度 `3`。[GHSA-6r7c-6w96-8pvw](https://github.com/advisories/GHSA-6r7c-6w96-8pvw) |
| 12 月 5 日 → 6 日 | 0 | 0 | 0 | 两轮基础页和更新页正文逐件相同。更新页 URL 与 `@updated` 随索引变化，两个有效公告集合逐条一致。 |

三轮均由全球 CDN 索引返回 200。两页的索引直列地址请求均从 `api.nuget.org` 经 HTTP 302 到 `nuget.azure.cn` 并返回 404。同轮从 `apiprod-mscdn.azureedge.net` 的相同官方路径取得两页，均返回 200。12 月 6 日两路请求的秒级回执同在 `01:30:03Z–01:30:04Z`，无法确定先后。采集时点取全球索引请求起点。12 月 3 日来源预登记从 `11:29:40Z` 起，快照请求从 `11:31:51Z` 起。三轮更新页正文均为空对象。12 月 5 日的更新页 `@updated` 为 `2026-12-04T23:44:34.922811Z`，12 月 6 日为 `2026-12-05T23:44:41.148337Z`。[12 月 6 日来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)

### 获取原件与复核摘要

请向维护审查材料保管人索取本次的整个 `materials/` 和同批 `manifest.sha256`。验收机归档位置相对于主仓 Git 目录为 `r5-nuget-snapshot-diff-20261206/B/`。每轮目录含清单、三件下载正文、`provenance.json` 与 `evidence/`。其中 `provenance.json` 记录原预登记文件及摘要，`evidence/` 保留对应摘录和原请求回执。移交后可在 `materials/` 中执行 `shasum -a 256 -c /path/to/manifest.sha256` 核对三份清单，再执行上面的两个比较命令。保管端独立验收的原始 JSON、标准错误、命令及退出值位于同批 `E/raw/` 的 `history-03-05.*` 和 `history-05-06.*`。

| 轮次 | 清单 SHA-256 | 索引正文 SHA-256 | 基础页正文 SHA-256 | 更新页正文 SHA-256 |
| --- | --- | --- | --- | --- |
| 12 月 3 日 | `0b8abe239b93bb204a56eba9c26f92971a817d459ad5b7d248cfc53700439dff` | `77322a41f0449021911ed215e024ebe7c7a8793d6710943993912781f9e247c3` | `58a2402857b69c9032e26fb75dcac4ee6d7cbeb06c6fca5c9d4e5bfd6115dce6` | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |
| 12 月 5 日 | `82f1ea4c361bc83c46d07f355f829e3d9c29c31cc7bd959adecba2cd6e0e6838` | `c8c8a46976e315ef516a35b7597421f6dd6a7b479f77ab7d47bab947ed255a31` | `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb` | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |
| 12 月 6 日 | `a50539c37c7449f5b7fe249810c9632f044c830da7e2dfdb4b8d3d3bca3fc585` | `980d0d161f44721f72df47704c0c266f3bc2de0cd3849428214f6972a3bbc254` | `32668daca7db933a1d566ebf21d4c131287f64886ffb22d75dd837620f1405eb` | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |

索引、基础页和更新页的文件名分别为 `nuget-official-global-index.download`、`nuget-official-global-index-base-cdn.download`、`nuget-official-global-index-update-cdn.download`。复核时重算了三份清单和九件正文。清单摘要均与移交时的 `manifest.sha256` 一致。正文摘要逐件与保管原件和两份既有记录对账。12 月 3 日取 `next-checkpoints.json` 的 `.nuget` 与 `official-sources.json`，12 月 5 日取 `summary.json` 的 `.nuget` 与 `SHA256SUMS`，12 月 6 日取 `next-checkpoints.json` 的 `.nuget` 与 `SHA256SUMS`。原件和回执复核覆盖留存字节与历史采集条件。

## 仓内人工样本与回归

以下命令与三份历史材料使用同一候选。五项反例可按样本说明构造。[人工样本与反例](../../eng/tests/fixtures/r5_nuget_snapshots/README.md)

```sh
fixtures=eng/tests/fixtures/r5_nuget_snapshots
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/before/manifest.json" --after "$fixtures/after/manifest.json"
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$fixtures/after/manifest.json" --after "$fixtures/reordered/manifest.json"
python3 -I -B -m unittest discover -s eng/tests -p 'test_compare_r5_nuget_snapshots.py' -v
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
```

系统禁网并禁止读取两处 Git 目录时，人工样本两次比较均退出 `0`。每轮均为 2 包、3 条去重记录，新增／修订／消失分别为 `1/1/1` 和 `0/0/0`。第三页独有新增、多区间修订和消失的明细全部与样本说明一致。缺页、改件、错轮、内容过旧和倒序五项反例均退出 `1`，标准输出为空，标准错误各自定位相应问题。定向测试 13/13 通过。

同一普通克隆按 CI 命令执行本地维护回归，CONF-01 49/49、全套 443/443，失败、错误、跳过和加载错误均为零。全套实际执行该变更新增的 13 项，各通过一次。归档前严格 OpenSpec 全仓 19/19、既有归档 119/119。归档后严格复核稳定规范 15/15、全仓 18/18、归档 120/120。[维护回归入口](../../.github/workflows/verify-maintenance-python.yml)

随后推送的 `5c3dc13f` 含 25 个路径，唯一父提交为 `35df12bf`。三个推送作业首轮通过。维护工具日志第 252–264 行记录新增 13 例各执行一次，CONF-01 49/49、全套 443/443。R0 的 12 阶段全部通过，.NET 测试 1,313 通过、2 项历史跳过。R5 匿名回归 54/54。前述两组历史原件的断网复算取自本地独立验收。[维护工具 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47660323837/job/146116133596) · [R0 基线](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47660323825/job/146116133633) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47660324137/job/146116134489)

## 结果怎样用于维护窗口

每次采集后保留本轮索引列出的全部页、原请求回执与独立登记的正文 SHA-256，再用上一完整轮和本轮制作两份可搬移的清单。比较时按页内容相加去重，保留同一公告的所有版本区间。缺件、来源错配或内容过旧时，登记对应页和补查条件，沿用该来源最后一次完整检查点。比对中的「消失」记录的是 NuGet 来源变化，公告撤回由发布方记录核实。[NuGet 页格式与合并规则](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info)

下一维护窗口到期或出现新事件时，再由审查负责人用当轮完整快照和实际消费图核对包 ID、上游原名和版本，结合其他来源形成逐入口决定。12 月 6 日 NuGet 源下轮重叠起点为 `2026-12-06T01:29:58Z`。其他来源各用自己的检查点。[消费图复算命令](r5-nuget-consumer-graph-review.md#运行命令) · [各来源的接续位置](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)
