# Tasks

## 1. 登记触发和输入

- [x] 1.1 按已到期窗口、可核实的具名新事件，或维护者明确要求执行一次完整人工窗口的指令启动。登记触发凭据、UTC 上下界、入口和覆盖范围。以 [逐来源设计](design.md#逐来源取证) 对照既有完整水位与局部抽查，按各来源最近已核实的完整位置接续。核对实际所需的发行、源码、签后包或消费图。需要留存的新材料放入当轮证据目录，共同且仍适用的已核验材料引用原出处及摘要。

| 触发 | 适用任务与移交范围 |
| --- | --- |
| 尚无触发 | 只读已登记或已交付材料，报告等待条件。任务保持未开始，远端采集和水位更新留待实际触发。 |
| 现有窗口到期或明确执行一次完整人工窗口 | `1.1 → 2.1 → 3.1 → 3.2 → 4.1 → 5.1 → 5.2`。当前由单一实施者按顺序串行取证，三组可独立复核和交付。某组缺证时登记缺项并继续其他组。 |
| 单条具名反馈 | `1.1 → 4.1 → 5.1 → 5.2`，限评论或 Issue、父议题、关联入口及承接动作。可按反馈范围单独交付。 |
| 单张新图或一条变更公告 | `1.1 → 3.1 → 5.1 → 5.2`，限适用公告和入口。新图用仍适用的完整公告集合匹配，变更公告重查所有受影响的旧最终图和子图。涉及部署或服务公告时，以 `3.2` 核对相应服务与环境，包侧匹配按实际适用范围办理。 |

同轮有多项时合并上述适用子集。共享证据须核实适用时间、范围、材料身份及摘要，各来源和入口分别记录覆盖、缺项和决定。部分完成可先移交，整窗未完整验收的任务保持未完成。[回执模板](../../../../docs/maintenance/r5-maintenance-window-receipt-template.md)

## 2. 上游

- [x] 2.1 按 [分支表和初始检查点](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) 识别来源，从 1.1 登记的最近完整位置续查。整窗核对三仓六分支，按 GitHub REST 的 `repos/{repo}/git/ref/heads/{branch}`、`repos/{repo}/commits/{sha}`、`repos/{repo}/compare/{base}...{head}` 读固定起止点，并按 `releases`、`tags`、`git/matching-refs/tags/`、`security-advisories` 和原登记议题／会话端点查询至各自末页。可按前轮原件 `r5-postrelease-20261206/B/` 的脱敏请求字段和回执格式重做。用 `git ls-tree <发行解引用提交> -- <组件路径>`、组件提交对象或可取得的发布材料核对生产基线，逐条对照新增修复和上轮未决事项。验收时能以留存证据复查分支 SHA、标签对象与指向提交、实际查询终点和回补适用性。

## 3. 公告与部署

- [x] 3.1 对 1.1 选定的公告源和实际入口取证。需要重新采集 NuGet 时，从最近完整快照起查，初始材料见 [12 月 7 日完整快照](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮完整快照)。保留 [全球索引及其列明全页](../../../../docs/maintenance/r5-nuget-samples-evidence-2026-12-07.json) 的原文、脱敏后的来源 URL 与 UTC，沿 [快照清单格式](../../../../docs/maintenance/r5-nuget-snapshot-diff.md#运行命令) 验页、摘要和有效集合。GitHub NuGet 属于本轮范围时，从其最近完整位置续查存量、修订、撤回及原条，初始水位和端点沿 [原查询登记](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)。仅图变化时，用已核验且覆盖该范围的最近完整公告集合匹配新图。公告变化时重查所有相关旧最终图和子图。匹配验收按入口核对目标键、解析 ID、版本、路径、上游身份、公告区间、处置和缺件。
- [x] 3.2 本轮涉及部署或服务公告时，从 1.1 登记的最近完整位置复核适用端点。初始水位见 [Microsoft 各检查点和 CVE 单项参考](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)。将组件范围和版本映射到实际部署的共享框架、SDK、应用包、OS／RID 和发行形态，列运行环境和消费者行动。涉及 `CVE-2026-56158` 时单列官方证据、适用性与补查条件。按来源记录 UTC、留存件 SHA、末页或覆盖缺项。缺少部署范围时记录受影响判断及需要采用方提供的输入。

需要比较新的完整 NuGet 快照并核对消费图时，从主仓根目录运行以下命令。`prior` 指向最近完整快照材料，12 月 7 日移交目录 `r5-samples-review-next-20261207/implementation-B/` 可作为初始输入。`current` 指向本轮公告页与图清单，`output` 为预先创建的独立空目录。SDK 准备及历史复算见 [消费图指南](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮材料与离线复算)。本轮图清单用 [既有格式](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#运行命令) 登记。摘要或比较失败时整段命令退出非零，停止后续匹配。

```sh
(cd "$prior" && shasum -a 256 -c SHA256SUMS) &&
(cd "$current" && shasum -a 256 -c SHA256SUMS) &&
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$prior/snapshot/manifest.json" \
  --after "$current/snapshot/manifest.json" > "$output/snapshot-diff.json" &&
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$current/snapshot/manifest.json" \
  --graphs "$current/graphs/manifest.json" > "$output/matches.json"
```

仅有消费图变化时，令 `snapshot` 为覆盖本轮范围的已核验完整快照材料目录，`graphs` 为本轮新图材料目录。可直接验摘要并复配，两个目录的清单各自对应本次实际输入。

```sh
(cd "$snapshot" && shasum -a 256 -c SHA256SUMS) &&
(cd "$graphs" && shasum -a 256 -c SHA256SUMS) &&
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$snapshot/snapshot/manifest.json" \
  --graphs "$graphs/manifest.json" > "$output/matches.json"
```

## 4. 采用方反馈

- [x] 4.1 单项反馈先复核该 Issue 或评论、父议题、适用入口和承接条件。整窗用主仓 REST `repos/dusdong/du.aspnetboilerplate/issues` 的 `state=all&sort=updated&direction=asc` 和 `repos/dusdong/du.aspnetboilerplate/issues/comments` 的 `sort=updated&direction=asc` 独立查询，各用 `per_page=100` 和两路各自最近完整记录的重叠 `since`。初始两路均为 `2026-12-06T01:40:13Z`，分页随 `Link` 至各自终点。记录两个独立 UTC 起止、脱敏分页证据、末页、条数和摘要，核对 Issue、PR 会话与旧议题新增评论。单侧或单条可独立交付，只有覆盖相应整路的查询才推进该路的完整位置。

## 5. 逐入口决定和独立复核

- [x] 5.1 在现有审查回执按 [模板字段](../../../../docs/maintenance/r5-maintenance-window-receipt-template.md) 汇总实际覆盖和各来源最后完整位置。仅反馈可交付回执、相关入口和承接动作。涉及包侧判断的入口按 [稳定三态规则](../../../specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定) 登记，已确认需修复的入口判需补丁并单列其余缺证。尚无确认需修复项且缺证足以改变判断时判暂不能判定。证据充分支持沿用时判无需补丁。范围外入口沿原结果引用。把已完成部分和下一重叠起点接到 [现行维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划) 及 [补丁审查入口](../../../../docs/maintenance/r5-public-patch-review.md#十个入口的维护包判定)，留存件、摘要与实际复算输出从本轮证据索引取得。
- [x] 5.2 独立复核者按证据目录运行 `shasum -a 256 -c SHA256SUMS`，按实际覆盖复查脱敏来源、入口及相应分页或对象证据。仅反馈时核对反馈原件、父议题、入口与承接记录即可移交。消费图或公告匹配属于本轮范围时，才复算至少一个适用入口的实际名、上游名、版本区间、路径及处置。比较公告集合属于本轮范围时，对照两份完整集合并复查差异或无变化结论。整窗同时抽核一条上游分支的起止和两路反馈的独立分页。运行 `openspec-cn validate review-r5-next-maintenance-window --strict --no-interactive`、`openspec-cn validate --all --strict --no-interactive`、`git diff --check`，检查新文件、文档链接与锚点，登记命令、输入、退出码、缺项和独立结论。

## Workflow follow-up

- 单项或部分完成的回合可独立移交，仅勾选已完整验收的任务。未运行、部分运行及未覆盖整窗的任务保持未完成。下次从各来源最近已核实的完整位置续查，缺证来源保留其最近完整记录及重查条件。收到同步、归档或 Git 交付授权时，核对实际规范与归档链接、候选与提交身份以及对应 CI 回执。补丁实施和发行沿单独授权。

- 12 月 7 日人工整窗的七项任务均已独立复核。新增要求及五个场景已同步稳定规范，本变更已本地归档。[稳定规范](../../../specs/maintenance-release-review/spec.md#requirement-维护窗口按各来源的完整覆盖独立接续) · [窗口接续点](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#来源与接续) · [独立复核与证据移交](../../../../docs/maintenance/r5-manual-window-2026-12-07.md#独立复核与交接)

### Git 交付与托管验证

归档提交 `8951d0c136d09c473bc487304db43eff0a3812e8` 已推送至 GitHub `main`。该提交树的 Samples gitlink 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。[GitHub 归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/8951d0c136d09c473bc487304db43eff0a3812e8)

该提交唯一触发的托管作业为维护工具 Python 回归，首次运行成功。推送事件的 `after` 与作业的 `checkout_sha` 均为 `8951d0c136d09c473bc487304db43eff0a3812e8`。CONF-01 通过 49/49，维护全套通过 456/456，两组的失败、错误和跳过均为 0。[同提交维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47766273633/job/146452057797)
