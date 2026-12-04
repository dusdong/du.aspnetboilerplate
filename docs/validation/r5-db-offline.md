# 在普通克隆复跑 R5 双库与审计六项检查

从主仓 `a23b2dd` 起，可在一次运行中取得六项结果。该提交和前一批归档 `9b7ef36` 均固定 Samples `ca9eb2e9`。八条业务命令与托管工作流一致，最后三条共同决定“创建后接续”的结果。[工作流](../../.github/workflows/verify-r5-db-offline.yml)

## 准备固定输入

在主仓克隆根目录使用 Git 和 Python 3，托管基线使用 Python 3.12。首次复跑先执行 `git submodule update --init -- aspnetboilerplate-samples`。输入准备好后可离线运行。先核对下面三行输出，最后两行须是同一提交。

```bash
git rev-parse --verify HEAD
git rev-parse --verify HEAD:aspnetboilerplate-samples
git -C aspnetboilerplate-samples rev-parse --verify HEAD
```

## 一条命令执行六项检查

在已准备好固定 Samples 的主仓克隆根目录执行以下命令。

```bash
python3 -B eng/run_r5_offline_suite.py
```

总命令首先打印主仓 HEAD、Samples gitlink 和实际检出 SHA，再逐项报告业务结果及子命令退出码。第六项分别列出原件重放、六个等值正例和十个具名反例。从 `c93f348` 起，还会核对八个约定入口是否各启动一次。六项全部通过且调用次数相符时退出 `0`。输入身份错误时六项均显示未执行。单项业务失败时后续独立项照常执行，整轮退出 `1`。

## 逐项复跑

以下各行从主仓根目录独立执行。第一行在子目录中运行十九例，括号使后续命令仍从主仓根目录开始。逐项检查退出码和原始输出。

```bash
# 1. 十九例
(cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo && python3 -B ../../eng/r5_db_offline.py)
# 2. 双租户审计原件
python3 -B eng/replay_r5_tenant_audit.py
# 3. SimpleTaskSystem 升级审计查询七例
python3 -E -S -B aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py docs/validation/simpletasksystem-upgraded-audit
# 4. 两批恢复文件
python3 -E -S -B eng/replay_r5_restore.py files
# 5. 两库不同任务 ID 的业务接续
python3 -E -S -B eng/replay_r5_restore.py business
# 6. 创建后中断的原件、等值正例、具名反例
python3 -E -S -B eng/replay_r5_restore.py handoff
python3 -E -S -B eng/check_r5_restore_equivalent_numbers.py
python3 -E -S -B eng/check_r5_restore_counterexamples.py
```

| 检查 | 归档输入的复核依据 |
| --- | --- |
| 十九例 | DB-05、DB-07、审计参数、回滚审计四组分别通过 4、3、6、6 例。[各组范围](samples.md#十九例离线回归与固定版本重放) |
| 双租户审计 | 13 份原件摘要吻合，四笔调用的正常结果与归档一致，错归属副本命中预期诊断。[重放依据](samples.md#两租户的审计归属) |
| 查询七例 | 核对 14 份原件，七个具名用例分别得到预期结果。[七例判据](samples.md#simpletasksystem-查询七例托管验收) |
| 恢复文件 | 两批分别核准 17、18 份，三阶段待办均为 2 → 1 → 0，各批十个文件反例命中预期诊断。[文件原件与判据](samples.md#恢复文件与不同任务-id-的验收结果) |
| 不同 ID 的业务接续 | 旧 ID 为 1 → 1，新 ID 为 2 → 4，恢复侧一次 PUT 200、一次 POST 200。[按标记取得的两个 ID 对](simpletasksystem-restored-task-ids/sql/task-ids.json) |
| 创建后中断 | 第三批 21 份原件重放，四次待办为 2 → 1 → 0 → 0，第三段零写尝试。两份汇总的三种等值写法各执行一次，六次输出均为相同的 1,357 字节。十个具名反例各拒绝一次，反例入口退出 0。[逐例结果](samples.md#创建后中断的六个等值数值正例) |

2026-12-04 在 `9b7ef36 / ca9eb2e9` 的独立克隆中从本页逐行执行，八条业务命令均退出 0。`handoff` 的输出与公开回执的完整 `result` 一致，六个等值正例逐字节匹配冻结输出，十个反例各命中预期诊断。[公开回执](simpletasksystem-after-create/offline-acceptance.json) · [实施任务](../../openspec/changes/archive/2026-12-04-add-r5-local-offline-suite/tasks.md)

## 同一提交的三份回执

2026-12-04，普通克隆的主仓 HEAD、真实推送与手动作业的事件及检出提交均为 `a23b2dd070d4dee4817b71712eb09c445f2d12d7`。三处的 Samples gitlink 与实际 HEAD 均为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。[普通克隆输出](r5-local-offline-suite/local-summary.txt) · [推送摘要](r5-local-offline-suite/push-summary.txt) · [手动摘要](r5-local-offline-suite/manual-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47309714231/job/144961640212) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47309714692/job/144961648774)

三处六项全部通过。十九例逐名各一次，双租户重放核准 13 份原件和四笔调用，查询组核准 14 份原件、七例各一次。两批恢复文件的清单及具名反例一致，不同 ID 的业务接续读回新任务 2 → 4。第六项的 21 份原件通过，六个等值正例各返回 1,357 字节并与冻结输出逐字节一致，十个反例各执行一次、均命中预期诊断。普通克隆的八个子命令及总命令均退出 `0`。

### 隔离克隆的四次失败

四轮使用同一受验提交，每轮只改变下表的一项输入或比较行为。通过 Python 进程审计钩子记录总命令实际发起的业务进程，逐项状态和退出码见[启动记录](r5-local-offline-suite/isolation.json)。

| 隔离变化 | 业务命令启动数 | 总退出码 | 观察结果 |
| --- | ---: | ---: | --- |
| Samples 目录为空 | 0 | 1 | 六项均显示未执行，提示应检出的提交。[输出](r5-local-offline-suite/empty.txt) |
| 仅把 Samples 切回 `6ff76c3a` | 0 | 1 | 六项均显示未执行，列出期望和实际完整 SHA。[输出](r5-local-offline-suite/mismatch.txt) |
| 将查询原件 `http.json` 的末字节翻转一位 | 8 | 1 | 第三项点名文件和 SHA-256 差异。后三项均执行并通过。[输出](r5-local-offline-suite/query.txt) |
| 让比较器一律拒绝归档的等值小数 | 8 | 1 | 其余五项、第六项的原件和十个反例通过。两份汇总的 `2` 均通过，各自的 `2.0`、`2e0` 均按文件和写法报错。[输出](r5-local-offline-suite/decimal.txt) |

归档后另在 `b8eb9dc` 复核了总命令自身的调度。只移除等值正例时实际启动七条，保留其标签改调 `handoff` 时启动八条。两轮等值正例均为零次，总命令仍退出 0。[三轮隔离复现与命令](r5-local-offline-suite/dispatch-coverage-review.md) · [修复与持续回归任务](../../openspec/changes/archive/2026-12-04-fix-r5-offline-suite-dispatch-coverage/tasks.md)

## 核对八个实际调用

从主仓根目录执行 `python3 -B eng/run_r5_offline_suite.py`。每条“调度核对”列出组、工作目录、Python 参数、期望次数及实际启动次数。子进程的退出码另列在“子命令”行。三个恢复入口调用同一脚本，分别按 `files`、`business`、`handoff` 参数计数。

| 调度 | 八个约定入口的实际启动情况 | 六项结果 | 总退出码 |
| --- | --- | --- | ---: |
| 正常 | 各一次 | 全部通过 | 0 |
| 省略等值正例 | 启动七次。等值正例期望一次、实际零次 | 前五项通过，第六项失败。原件和十个反例通过 | 1 |
| 保留等值正例标签，改调 `handoff` | 启动八次。等值正例期望一次、实际零次，`handoff` 期望一次、实际两次 | 前五项通过，第六项失败。两次原件重放和十个反例均返回实际结果 | 1 |

独立观察总命令启动的子进程，可以用[归档复现页](r5-local-offline-suite/dispatch-coverage-review.md)的三轮命令在修复版重跑。输出的最后一列应依次为 `0、1、1`。

### 调度修复的同提交回执

2026-12-04，普通克隆的主仓 HEAD 为 `c93f3482b5b4dce12e1ad1720710cd44c1340be1`，双库推送和手动作业的事件 SHA 与检出 SHA 均与之相同。三处的 Samples gitlink 和实际 HEAD 均为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。六项全部通过，第六项的 21 份原件重放、六个等值正例和十个反例逐例相符。本地八个约定入口各启动一次，各自退出 0。[普通克隆](r5-local-offline-suite/dispatch/local-summary.txt) · [推送摘要](r5-local-offline-suite/dispatch/push-summary.txt) · [手动摘要](r5-local-offline-suite/dispatch/manual-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47317605023/job/144988526018) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47317604378/job/144988530598)

在同一克隆中用 Python 的 `subprocess.Popen` 审计事件独立记录工作目录和参数。两种调度反例均在七个或八个进程正常返回后判失败。另行复验 Samples 未初始化、错配的两轮均为零启动，查询原件损坏仅第三项失败，误拒等值小数仅第六项失败，四轮总命令均退出 1。[启动记录与六项状态](r5-local-offline-suite/dispatch/isolation.json) · [漏跑输出](r5-local-offline-suite/dispatch/missing.txt) · [同标签重复输出](r5-local-offline-suite/dispatch/repeat.txt)

维护全套使用临时目录中的轻量子脚本记录实际脚本、参数、工作目录和次数。可在未初始化 Samples 的主仓从根目录执行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`。在隔离副本仅移除次数不符分支中的 `passed = False`，正常回归通过，两种异常调度各失败一次，418 例全部执行，总退出 1。恢复该行后全套 418/418、总退出 0。同提交的维护 CI 日志逐名列出了全部三例。[三轮逐例维护回执](r5-local-offline-suite/dispatch/maintenance.txt) · [维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47317605044/job/144988526224)
