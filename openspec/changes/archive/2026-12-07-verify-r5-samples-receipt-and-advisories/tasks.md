# Tasks

## 1. Samples 现场回执离线核验

- [x] 1.1 从 [现场原回执及归档](../../../../docs/maintenance/r5-site-runtime-migration.md#普通克隆核对)取得包图、实载和 SQL 基线。从现场验收机 Git 目录的 `r5-samples-site-20261207/p1/round-1/` 取得四入口原图、发布 `.deps.json`、发布摘要和相关包成员。对照 `receipt.json` 的 `assetsSha256` 与 `publishManifestSha256`，按六次进程记录核对三个必需组件。SqlClient 的 unix 资产须有独立包成员摘要。登记原件来源及离线核验所需的脱敏补充材料，缺项按入口和组件注明。
- [x] 1.2 修订 [离线核验器](../../../../docs/maintenance/r5-site-runtime-evidence/verify.py)，逐项检查实载与所选包、运行资产、发布路径和摘要。把四个候选库进程与各阶段的独立 SQL 身份绑定，把两次恢复 Host 读回与各自独立库、恢复介质和 SQL 身份绑定。升级前控制库保留自身的独立 SQL 读数。定向回归从原件生成两个独立副本，只删除目标 Host 的 SQL Server Provider 实载项，或只把 `sql.targetMigrator.identity.databaseGuid` 改成恢复后库的 GUID。分别通过语义判据执行，预期退出非零并定位进程和缺项包键、或独立 SQL 字段。正例、两反例及对应错误用计划新增的 `test_verify_r5_site_runtime.py` 登记。
- [x] 1.3 在普通克隆断网执行下列命令。在独立 Samples 克隆按 [固定源码](../../../../docs/maintenance/r5-site-runtime-replay.md#固定源码)分别检出发布提交 `19de4d9f` 和现场基点 `ca9eb2e9` 加归档补丁，用 `--sample-source` 运行两次。两次均退出 0，各核对同一 252 份文件和 `sourceFileIndexSha256`。默认命令也退出 0，保留 29 条迁移、两代业务与恢复写入核对。核对 `receipt.json` 与原补丁仍同 `de397d3` 的摘要，更新 `verify.py` 的摘要与必要的补充清单条目。将逐项结果和离线复跑入口补到 [现场记录](../../../../docs/maintenance/r5-site-runtime-migration.md#普通克隆核对)及 [复跑说明](../../../../docs/maintenance/r5-site-runtime-replay.md)。

```sh
evidence="$PWD/docs/maintenance/r5-site-runtime-evidence"
(cd "$evidence" && shasum -a 256 -c SHA256SUMS)
python3 -E -S -B "$evidence/verify.py"
python3 -E -S -B "$evidence/verify.py" --sample-source "$samples_checkout"
python3 -I -B -m unittest discover -s eng/tests -p 'test_verify_r5_site_runtime.py' -v
```

`samples_checkout` 设为当次固定源码克隆的绝对路径。回归文件为本包拟交付项。

## 2. Samples NuGet 公告匹配

- [x] 2.1 从 [12 月 6 日 NuGet 完整检查点](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)和 [12 月 7 日抽查](../../../../docs/maintenance/r5-maintenance-review-2026-12-07.md)接续。取得官方全球 CDN 索引 `https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json` 和索引列举的全部页。按 [快照清单格式](../../../../docs/maintenance/r5-nuget-snapshot-diff.md#运行命令)记录索引及每页的 UTC、HTTP 状态、直列及实际 URL、更新时间、字节与独立 SHA-256，保存请求原件。比较器能读取完整两轮并列出新增、修订和移除，缺页或水位倒退时保留最后完整检查点及原因。
- [x] 2.2 从 [设计中所列的现场构建原件](design.md)登记 `net9.0` Web.Host 116 包和 Migrator 81 包的两份最终图，以及 Host 四个、Migrator 两个具名子图。按实际 TFM、目标键、项目、入口、阶段与 RID 保存真实原图的字节数和摘要，核对现场回执登记的最终图摘要及包数。列出各入口实际包，并从 [历史映射出处](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)复用可证实的映射，变化项逐版本补证。现场原图缺失时记录阻塞并按 [隔离还原命令](../../../../docs/maintenance/r5-site-runtime-replay.md#构建四入口)定向重建，重建证据单独验收。
- [x] 2.3 用下列匹配命令对新增的两份最终图和六个子图运行本轮完整有效集合。逐图检查 `graphVerified`、覆盖计数与实际／上游匹配结果，完整运行应退出 0。有命中时记录包、解析版本或原名及基点、路径、公告、范围、处置和实际证据。对 `net10.0` Web.Host 94 包、Migrator 66 包及其子图登记已比对的 ID、版本、依赖边与复用条件。公告新增、修订或移除涉及任一既有图时，把所有相关最终图与子图加入该轮匹配并更新各自处置。缺页、缺图、缺映射或适用性待明时逐项记录阻塞与重查入口。用两套原清单重算 12 月 6 日十个入口、12 份最终图、18 个子图、1,799 个包引用，原输出 SHA-256 须为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150`。执行比较器与匹配器定向回归，把本轮结果、原件索引及后续检查点补到现有 [消费图维护指南](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md)。

从主仓根目录运行。将 `history` 设为 12 月 6 日 [原件移交目录](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)，`review` 设为本轮独立材料目录。按既有清单格式在后者保存 `snapshot/manifest.json`、`graphs/manifest.json` 与对应材料。重算输出也保存在后者。

先采集官方索引，保存每页请求和原文。索引直列地址不可用时，依既有快照格式核验同轮官方全球 CDN 的同路径页面。

```sh
mkdir -p "$review/snapshot"
date -u '+%Y-%m-%dT%H:%M:%SZ' > "$review/snapshot/index.started-utc"
curl --fail --silent --show-error --location \
  --dump-header "$review/snapshot/index.headers" \
  --output "$review/snapshot/index.json" --write-out '%{http_code} %{url_effective}\n' \
  https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json > "$review/snapshot/index.http"
shasum -a 256 "$review/snapshot/index.json"
jq -er '.[] | [."@name", ."@id", ."@updated"] | @tsv' "$review/snapshot/index.json"
```

```sh
(cd "$history" && shasum -a 256 -c SHA256SUMS)
python3 -I -B eng/compare_r5_nuget_snapshots.py \
  --before "$history/materials/snapshot/manifest.json" \
  --after "$review/snapshot/manifest.json" > "$review/snapshot-diff.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$review/snapshot/manifest.json" \
  --graphs "$review/graphs/manifest.json" > "$review/matches.json"
python3 -I -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$history/materials/snapshot/manifest.json" \
  --graphs "$history/materials/graphs/manifest.json" > "$review/historical.json"
shasum -a 256 "$review/historical.json"
python3 -I -B -m unittest discover -s eng/tests -p 'test_compare_r5_nuget_snapshots.py' -v
python3 -I -B -m unittest discover -s eng/tests -p 'test_match_r5_nuget_consumer_graphs.py' -v
```

## 3. 现行任务入口与整体验收

- [x] 3.1 将 [总计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)和 [问题清单](../../../../docs/maintenance/r0-r5-review-findings-2026-12-07.md)的现行入口指向 1 和 2。登记 `e11013d` 已交付及 `de397d3` 的现场 5/5 已归档。核对变更文档、相对链接和锚点，以及暂停事项原有入口。
- [x] 3.2 两条工作线完成后记录实际输入、命令、退出码及未执行项，运行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`、`openspec-cn validate verify-r5-samples-receipt-and-advisories --strict --no-interactive`、`openspec-cn validate --all --strict --no-interactive` 和 `git diff --check`，检查未跟踪交付材料、文档链接及锚点。确认新结论保留历史采集范围与各独立事项的复查条件。

## 4. 复审后续

- [x] 4.1 补齐 [本轮公开复算指南](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#本轮材料与离线复算)。用本轮快照与 12 月 6 日图清单生成 `history-current-snapshot.json`，从独立输出目录按仓内证据索引核对全部五份输出的字节数和 SHA-256。系统禁网重跑指南退出 0，五份输出均与仓内登记的字节数、SHA-256 及留存报告相符。
- [x] 4.2 补齐 [整段实载字段缺失的诊断](../../../../docs/maintenance/r5-site-runtime-replay.md#离线核验)及定向回归。对完整回执的独立副本只移除 `processes.target-host.provider` 对象。语义核验须非零退出并报告该完整字段。运行 `python3 -I -B -m unittest discover -s eng/tests -p 'test_verify_r5_site_runtime.py' -v`，复验整段缺失、原单项缺包诊断和既有正反例。再按 1.3 复跑默认命令和两条源码正例。实现后更新 `verify.py` 的登记摘要和复跑结果，保留原回执及补丁字节。

  - **同一候选的语义验收。** 从普通克隆或独立副本断网执行 1.3 的默认核验，再分别以发布 Samples 和现场基点加补丁运行 `--sample-source`。三次均退出 0，两条源码路径均核对同一 252 份文件及源索引摘要。另由真实回执生成三个独立单点副本，通过语义入口核对非零退出和诊断。整段缺失指向 `processes.target-host.provider`，仅缺 SQL Server Provider 时同时指出字段和包键，独立 SQL 串库时定位 `sql.targetMigrator.identity.databaseGuid`。对照原回执、补丁和补充清单的既有摘要，验证更新后的核验器摘要。
  - **同一候选的整包验收。** 运行本节定向回归，以及 3.2 的维护工具 Python 全套、定向和全仓严格 OpenSpec 校验、`git diff --check`。逐件核对新文件及相对链接和锚点，登记候选身份、命令、退出码和实际测试数量。提交前可凭候选差异和新增文件摘要确定整包复核的输入。独立复核重放三条正例、三个语义反例并核对整包回执一致后勾选 4.2。

## Workflow follow-up

- 4.2 独立复核通过后，现场回执新增要求和消费入口要求的两个新场景已同步到稳定规范，10 项任务已本地归档。[现场回执规范](../../../specs/maintenance-release-review/spec.md#requirement-现场迁移回执可离线对账实载组件与各库身份) · [消费入口规范](../../../specs/maintenance-release-review/spec.md#requirement-同一公开版本的维护决定可核对到新增消费者的实际入口)

### Git 交付与托管验证

主仓提交 `f8a5903319163961ea616ef06089a8d517552109` 已推送至 GitHub `main`。该提交树记录的 Samples gitlink 为 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。维护工具作业记录的 `push` 事件 `after` 和 `checkout_sha` 均为 `f8a5903319163961ea616ef06089a8d517552109`。[GitHub 交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f8a5903319163961ea616ef06089a8d517552109) · [总计划的批次入口](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

该提交触发的三项托管检查均在首次运行通过。

- 维护工具 Python 回归，CONF-01 49/49，全套 456/456。[维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47754353686/job/146414206883)
- R5 匿名回归，54/54。[匿名回归作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47754353596/job/146414206920)
- R0 基线复验，12/12 阶段，1,313 项通过，0 项失败，2 项历史跳过。[R0 复验作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47754353834/job/146414207235)

上述托管结果对应 `f8a5903319163961ea616ef06089a8d517552109`。补录本回执时，文档变更尚无提交 SHA。
