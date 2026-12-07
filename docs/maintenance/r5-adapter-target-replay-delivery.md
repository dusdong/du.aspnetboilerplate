# R5 适配器离线命令的 Git 交付与托管验收

2026-12-06，四入口离线复核已随第一批快进推送至 GitHub `main`。公开克隆断网回放和同一推送的托管验收均通过。交付验收专项 **5/5**，第二批说明、规范与专项归档已在本地收口。[第一批交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/e76a0177d724349e55e7c103a93ce35516450df0) · [交付验收任务](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-target-replay-delivery/tasks.md)

## 交付范围

| 批次 | 交付内容与状态 |
| --- | --- |
| 第一批 | 离线脚本、回归用例、四份脱敏回执及索引、维护说明、`maintenance-release-review` 稳定规范和原专项归档。实际提交包含 17 个路径（11 个新增、6 个修改），六个子模块指针一致。 |
| 第二批 | 本页、文档入口、`maintenance-baseline` 新增验收场景以及本专项五份归档制品，共八个路径。本地归档完成，待单独 Git 交付。 |

第一批唯一父提交和推送前的远端 `refs/heads/main` 均为 `2b118be64357f2c24b16fbdeaed4b80cd933b819`。第一批交付提交和推送后回读的远端分支均为 `e76a0177d724349e55e7c103a93ce35516450df0`，提交树为 `af24a5e4c621fe6fc0d8b3de7c4186ec68187f1c`。17 路径逐件比对工作树、提交树及公开克隆中的字节数与 SHA-256。第一批路径清单 SHA-256 为 `0808750289ff3df496addcec154873e9c79090b2362e610dfd3000a1a89c0526`。[唯一父提交](https://github.com/dusdong/du.aspnetboilerplate/commit/2b118be64357f2c24b16fbdeaed4b80cd933b819) · [第一批原专项归档](../../openspec/changes/archive/2026-12-06-replay-r5-adapter-target-host-results/tasks.md) · [第二批稳定规范](../../openspec/specs/maintenance-baseline/spec.md#scenario-从项目远端复核指定目标宿主回执的交付提交)

## 从远端交付提交复跑

在新的空目录执行以下命令，核对输出的 HEAD 和唯一父提交与上文一致，工作树状态输出为空。克隆完成后切断网络，再从检出根目录运行两种模式，报告保存到克隆外。

```bash
git clone https://github.com/dusdong/du.aspnetboilerplate.git r5-replay
cd r5-replay
git checkout --detach e76a0177d724349e55e7c103a93ce35516450df0
git rev-parse HEAD HEAD^
git status --porcelain=v1 --untracked-files=all
```

```bash
python3 -I -B eng/replay_r5_adapter_receipts.py > ../r5-default.stdout 2> ../r5-default.stderr
printf 'default exit=%s\n' "$?"
python3 -I -B eng/replay_r5_adapter_receipts.py --target-host > ../r5-target.stdout 2> ../r5-target.stderr
printf 'target exit=%s\n' "$?"
shasum -a 256 ../r5-default.stdout ../r5-target.stdout
wc -c ../r5-default.stderr ../r5-target.stderr
```

2026-12-06 的独立复核在 macOS ARM64、Python 3.14.7 上使用 `/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)'` 启动实际回放命令。相同的回环 TCP 探针在沙盒外连接成功，套用策略后得到 `Operation not permitted`。复跑前后工作树干净，六个子模块均未初始化。两个报告只依赖检出树和 Python 标准库，stdout 各自与已验候选逐字节一致。

| 模式 | 复跑退出 | stdout 字节数 | stdout SHA-256 | stderr 字节数 |
| --- | ---: | ---: | --- | ---: |
| 无参数 | 0 | 16196 | `25804ea84601c19fa7cc2e9665532db8de7f2a7cc4dde17bd3caa343a0b3b7e8` | 0 |
| `--target-host` | 0 | 71427 | `09f8a5d295d37267afce7f7a1cfef11b3109211a4d3b47a2e647c82476dacf0a` | 0 |

无参数报告显示两版维护机回执的十项判据通过。目标报告显示以下四次原严格还原均在包签名校验阶段退出 1。四维护包逐件验签、Release 构建、DLL 实载及业务在这四轮均未运行。

| 适配器／内核 | 入口 | 回执所载源提交 | 原还原退出 | 第三方报错包版本数 | NU3028、NU3037 每码原始／重印／去重 | NU3028 G2／G3 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 10.5.4／10.5.4 | 冻结单根 `Consumer.csproj` | `03b934b9876041d6ba1632913461c5f93fce4fd3` | 1 | 11 | 14／14／14 | 0／14 |
| 10.5.4／10.5.4 | 常规 `SimpleTaskSystem.Web.Host.csproj` | `ca9eb2e994be69e8c059b85204e5412cf28227be` | 1 | 32 | 128／128／47 | 4／43 |
| 10.5.2／10.5.1 | 冻结单根 `Consumer.csproj` | `03b934b9876041d6ba1632913461c5f93fce4fd3` | 1 | 11 | 14／14／14 | 0／14 |
| 10.5.2／10.5.1 | `InterceptionProbe.csproj` | `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f` | 1 | 11 | 42／42／14 | 0／14 |

目标模式退出 0 表示四份回执完整、来源相符且结果可复算。后续三件代表包的逐件验签属于另一轮取证，原失败轮缺这三件原轮整包摘要。[逐入口与本地复核](r5-adapter-target-replay.md#四份输入和复核读数) · [时间戳实物依据](r5-adapter-target-follow-through.md#三件代表包的逐件验签与链节点)

## 按同一推送提交回读 CI

以仓库、`event=push`、`branch=main` 和交付完整 SHA 筛选 GitHub Actions。两次只读查询均返回以下三个运行，各自只有一个作业，run 和 job 均为 `completed/success`，均为首次执行（attempt 1）。维护工具和 R5 匿名作业日志记录 `ref=refs/heads/main`，`before` 为上述唯一父提交，`after` 和 `checkout_sha` 等于第一批交付提交。R0 作业的检出日志也确认了同一完整 SHA。

| 工作流 | 运行 | 作业 | 终态 | 实测结果 |
| --- | --- | --- | --- | --- |
| 维护工具 Python 回归 | [47650415783](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415783) | [verify-maintenance-python / 146084927143](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415783/job/146084927143) | `completed/success` | Python 3.12.10，CONF-01 49/49、FULL 430/430。两套件的失败、错误、跳过及加载错误均为 0，套件、总计及作业退出均为 0。 |
| R5 匿名回归 | [47650415782](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415782) | [verify-r5-anonymous / 146084927681](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415782/job/146084927681) | `completed/success` | BOOT-01 17/17、TENANT-01 22/22、LANG-01 15/15，合计 54/54，作业退出 0。 |
| R0 基线复验 | [47650415790](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415790) | [verify-r0 / 146084927341](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415790/job/146084927341) | `completed/success` | Python 自检 17/17。SDK 9.0.306 的[正式复验工件](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415790/artifacts/15988595470)记录 12 阶段全通过、退出 0，.NET 通过 1313、失败 0、跳过 2。 |

维护工具作业用 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 执行两套用例。原始作业日志第 189–194 行记录推送和检出字段及 Python 版本，第 250、820–822 行记录 CONF-01、FULL、总计和作业退出。下表八个全名位于 FULL 正文，每个只出现一次且结果均为 `ok`。[维护作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47650415783/job/146084927143) · [测试源文件](../../eng/tests/test_replay_r5_adapter_receipts.py)

| 原始日志行 | 完整测试名 | 次数 | 实际结果 |
| ---: | --- | ---: | --- |
| 642 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_cross_version_consumer_identifies_overwritten_file` | 1 | `ok` |
| 643 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_default_report_retains_baseline_bytes` | 1 | `ok` |
| 644 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_earlier_maintenance_receipt_cannot_replace_target` | 1 | `ok` |
| 645 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_historical_entry_replacements_reject_both_directions` | 1 | `ok` |
| 646 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_missing_target_receipt_identifies_file` | 1 | `ok` |
| 647 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_modified_target_receipt_identifies_file` | 1 | `ok` |
| 648 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_target_mode_reports_four_bound_failures_and_follow_up` | 1 | `ok` |
| 649 | `test_replay_r5_adapter_receipts.TargetHostReceiptReplayTests.test_unknown_parameter_or_combination_cannot_fall_back_to_default` | 1 | `ok` |

七个其他工作流未出现在该次推送清单。双库与审计离线回归的路径过滤未命中，两个样例与四个发包工作流采用手动入口。公开克隆的命令回执、原始 stdout/stderr、GitHub REST 回执及该 attempt 作业原始日志保存在维护机主仓 Git 目录的 `r5-target-delivery-20261206`。[维护工作流](../../.github/workflows/verify-maintenance-python.yml) · [R5 匿名触发路径](../../.github/workflows/verify-r5-anonymous.yml) · [R0 触发路径](../../.github/workflows/verify-r0.yml)

接手者可用 GitHub CLI 按相同 SHA 读取运行列表、首次维护作业及原始日志。日志保存后，按上表核对八个全名与退出状态。

```bash
gh api --hostname github.com --paginate --slurp --method GET \
  'repos/dusdong/du.aspnetboilerplate/actions/runs?event=push&branch=main&head_sha=e76a0177d724349e55e7c103a93ce35516450df0&per_page=100'
gh api --hostname github.com --paginate --slurp --method GET \
  'repos/dusdong/du.aspnetboilerplate/actions/runs/47650415783/attempts/1/jobs?per_page=100'
gh api --hostname github.com --method GET --allow-escape-sequences \
  'repos/dusdong/du.aspnetboilerplate/actions/jobs/146084927143/logs' > r5-maintenance-job.log
```

## 分版决定与条件事项

两版包侧决定仍为“暂不能判定”。取得可验证的宿主、SDK、签名或具体依赖边变化后，按版本复验受影响的真实入口。Samples 自维护隔离迁移已于 2026-12-07 验收 5/5。其他采用方仍按自己的应用、两代入口、隔离库、备份和业务键复验。AUTH-02 任一侧交齐可信采集、脱敏原件和独立摘要即可先验该侧。跨实例恢复 D、冻结 ERROR-01 及下次维护窗口沿各自启动条件办理。[Samples 现场回执](r5-site-runtime-migration.md) · [适配器与部署的触发条件](r5-adapter-target-replay.md#重启现场工作的条件) · [独立事项与窗口](r5-post-release-review-2026-12-06.md#有触发条件的工作)
