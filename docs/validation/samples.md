# ASP.NET Boilerplate Samples：Fork 取舍与兼容验收样例规划

<a id="当前状态2026-12-01"></a>

## 样例维护范围

普通克隆初始化主仓固定的 Samples 后，从主仓根目录执行 `python3 -B eng/run_r5_offline_suite.py`。主仓 `a23b2dd`、Samples `ca9eb2e9` 的普通克隆、真实推送与手动作业均通过六项检查。[复跑指南与三份回执](r5-db-offline.md#同一提交的三份回执) · [隔离结果](r5-db-offline.md#隔离克隆的四次失败)

主仓已接入由本项目维护的 Samples fork。上游参考基线为 `e53d60895d354eb066c39d73c9e38c0c133fc69b`。按选定场景维护消费者，可以在对应样例中修正接入、按需升级依赖，并使用样例现有业务入口验证兼容性。[子模块地址](../../.gitmodules) · [R0 样例参考和状态](../maintenance/release-baseline.json)

`SimpleTaskSystem` 是本轮 Angular 19 消费样例，固定 `Angular 19.2.1`、`abp-ng2-module 12.1.0` 与 `abp-web-resources 6.1.0`。同一前端已分别连接原版 .NET 8 和公开 R5 的 .NET 10 后端，验证任务接续与备份恢复。[迁移验收](#simpletasksystem-r5-公开包采用) · [样例说明](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#angular-19-维护入口)

`SimpleTaskSystem` 也以框架预发布 `v11.0.0-preview.1` 实跑两入口的公开源还原、空库安装，以及隔离 SQL 的备份恢复和原库回切。[预发布 Samples 命令](https://github.com/dusdong/du.aspnetboilerplate/blob/ba05ec3d68cf5bba66db9b72a087303b14271794/docs/maintenance/next-major-preview-public.md#samples-空库安装与隔离-sql-升级回切) · [公开发行回执](../maintenance/next-major-preview-release.md)

`10.6.0-preview.1` 从 nuget.org 冷还原后已在隔离 SQL Server 上验证空库安装、从 `v10.5.4` 直接接续、升级前备份的另库恢复，以及封存旧 Host 在原库读回两笔业务记录。[公开复跑命令](../maintenance/framework-10.6-preview-public.md#公开冷还原与新装) · [公开验收](../maintenance/framework-10.6-preview-release.md) · [本地候选复跑](../maintenance/next-major-samples.md#1060-preview1-正式候选)

`MultipleDbContextEfCoreDemo` 已用 R5 公开包完成 SQL Server 双库实测。Person 和 Course 分别由正常仓储提交至 Default 和 Second，迁移、种子及业务记录在同库重跑后保持一致。Samples 已推送双库验证入口，8 项 OpenSpec 任务已归档。[双库实测与复跑](#45-r5-公开包双库实测) · [双库交付与复核](#双库交付与复核) · [稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-多-dbcontext-样例使用可追溯的公开包) · [归档任务](../../openspec/changes/archive/2026-12-01-validate-r5-sample-multiple-dbcontext/tasks.md)

`InterceptionDemo` 在 Samples `aae33d2c` 上用原版 ABP 9.0.0 和公开 R5 v10.5.4 各通过十七例，覆盖默认计时、同代理并发、目标任务取消、审计和工作单元生命周期。Samples `948320f5` 将双版本公开复跑收为一个命令，默认分支手动作业已用该命令通过双侧十七例。[工作单元生命周期](#默认计时与工作单元生命周期) · [双版本命令与手动 CI](#拦截器双版本手动-ci) · [十五例与审计范围](#int-07-审计与默认计时组合) · [取消传播](#int-06-目标任务取消传播) · [重叠调用](#int-08-并发隔离)

2026-12-03，Samples `84181428` 已交付两个 Webhook `10.5.4` 维护样例，主仓已接入。公开验收从 nuget.org 独立冷还原，采用任务 10/10 已归档。[交付实测与复跑](#r5-webhook-1054-样例采用)

2026-12-04，Samples `d291e7af` 交付 DB-05 验收入口。公开 `v10.5.4` 的两个测试库各通过正常提交和异常回滚对照。[DB-05 实测与复跑](#db-05-单库事务实测) · [稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可逐库验证单个工作单元的提交与异常回滚) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-single-db-rollback/tasks.md)

2026-12-04，Samples `dbd83c68` 交付 DB-07。公开 R5 `v10.5.4` 的共享 Default 库通过角色归属、列表隔离、本方更新和双向跨租户目标不可见四个场景。[DB-07 实测与复跑](#db-07-共享-default-库角色租户隔离实测) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-tenant-roles/tasks.md)

## 两租户的审计归属

2026-12-04 在固定 Samples `6ff76c3adacc540422975272c7f9ee4095fdcf66` 的普通克隆中，从空缓存还原公开 R5 v10.5.4，以 SDK 10.0.404 构建 Release 并在 .NET 10.0.15 与隔离 SQL Server 2022 CU23（16.0.4236.2）上运行。构建有 214 条警告，0 个错误。Default 与 Second 分别应用 29 和 1 条迁移。四笔业务与审计使用共享 Default 库。[包与各进程实载 DLL](tenant-audit/packages.json) · [环境、迁移、SQL 与退出码](tenant-audit/sql.json)

租户服务创建新租户 B，Identity 在各自会话内读取两位真实管理员。独立 SQL 从租户表与用户表确认 A 为租户 1、用户 2，B 为租户 2、用户 3。调用前的四个标记均无业务行或审计行。每个会话经 Castle 代理调用同一 `AuditedPersonService.WriteAsync`，在物理事务内按 ID 和标记查得一行。下表的 Person 行数取自作用域释放后的新连接。[初始快照](tenant-audit/receipts/tenant-audit-sql-before.log) · [四笔调用后的 SQL](tenant-audit/receipts/tenant-audit-sql-b-rollback.log)

| 调用 | 租户 / 用户 | 事务内 Person ID / 行数 | 唯一调用方终态 | 最终 Person 行数 | 审计 ID（各一行） |
| --- | --- | --- | --- | --- | --- |
| A 成功 | 1 / 2 | 1 / 1 | 返回 1 | 1 | 2 |
| B 成功 | 2 / 3 | 2 / 1 | 返回 2 | 1 | 3 |
| A 回滚 | 1 / 2 | 3 / 1 | `ExpectedAuditRollback`，消息等于本次标记 | 0 | 4 |
| B 回滚 | 2 / 3 | 4 / 1 | `ExpectedAuditRollback`，消息等于本次标记 | 0 | 5 |

两条成功审计的异常字段均为空。两条失败审计均保留本次异常类型与完整标记，先前提交的两条 Person 在最终快照仍可读。仅将 B 回滚审计的身份换为 A 的真实身份后，核验命令退出 1，报告“r5-target-20261204T033446Z_5b1a7c-b-rollback 审计身份不符：期望租户 2、用户 3，实际租户 1、用户 2。”正式命令退出 0，专用容器与还原缓存已回收。Person 以标记和 ID 追踪，本轮验证的租户及用户归属取自审计行。[错置身份的副本](tenant-audit/receipts/tenant-audit-wrong-owner.log) · [拒绝诊断](tenant-audit/receipts/tenant-audit-wrong-owner-check.log) · [既有单租户实测](#回滚后的失败审计)

主仓 `957f3e84d850ce2d552e7236fe2c760b50775ee0` 的 gitlink、登记远端 Samples `master` 和三个 SQL 模式的受验提交均为 `6ff76c3adacc540422975272c7f9ee4095fdcf66`。同一候选重放此前单租户正式原件，成功与回滚的报告均与归档一致。另从空缓存重跑 DB-07 和单租户回滚模式，两次正式命令均退出 0，专用资源均已回收。本次 gitlink 推送的四组离线用例共通过 15/15。[主仓接入提交](https://github.com/dusdong/du.aspnetboilerplate/commit/957f3e84d850ce2d552e7236fe2c760b50775ee0) · [共用路径回归回执](tenant-audit/regression.json) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47260687954/job/144799096734) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-tenant-audit-attribution/tasks.md)

在 Samples 的 `MultipleDbContextEfCoreDemo` 目录执行以下命令，可在隔离 SQL Server 上重新采集四笔调用。[Samples 指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/6ff76c3adacc540422975272c7f9ee4095fdcf66/MultipleDbContextEfCoreDemo/README.md#两租户的成功与回滚审计)

```sh
python3 -B aspnet-core/validation/verify-r5.py --mode tenant-audit --output "$PWD/tenant-audit-evidence"
```

### 重放两租户审计原件

在已初始化 Samples 子模块的主仓根目录执行以下命令，只需 Python 标准库。这里的库名与标记取自本次归档的 `sql.json`。第一条 Python 命令应退出 0，输出两位管理员和四笔调用。第二条应退出 1，指出 B 的失败审计被记在 A 名下。[原件摘要、库名与标记](tenant-audit/sql.json) · [预期拒绝诊断](tenant-audit/receipts/tenant-audit-wrong-owner-check.log)

```sh
tenant_receipts=docs/validation/tenant-audit/receipts
tenant_verifier=aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_tenant_audit.py
tenant_db=R5DbTarget_Default_20261204T033446Z_5b1a7c
tenant_marker=r5-target-20261204T033446Z_5b1a7c
python3 -E -S -B "$tenant_verifier" "$tenant_receipts" "$tenant_db" "$tenant_marker" "$tenant_receipts/tenant-audit-sql-b-rollback.log"
python3 -E -S -B "$tenant_verifier" "$tenant_receipts" "$tenant_db" "$tenant_marker" "$tenant_receipts/tenant-audit-wrong-owner.log"
```

在历史取证提交 `6ff76c3a` 上复核时，13 份留存文件的 SHA-256 均与清单一致。四笔原始探针日志均先记录事务内读数，再记录调用方返回或异常。在 B 回滚日志的副本中，仅对调 `person-in-transaction` 与 `caller-exception` 两行，核验器仍退出 0，报告与原件相同。该版本只按事件的唯一性和内容判定。[B 回滚探针原件](tenant-audit/receipts/tenant-audit-probe-b-rollback.log)

### 十九例离线回归与固定版本重放

在已初始化 Samples 的主仓根目录运行以下组合命令。第一条命令先校验 13 份历史原件的 SHA-256，再读取当前主仓 HEAD 的 gitlink 并核对实际 Samples HEAD。版本匹配时才以该核验器重放四笔正常结果和错归属反例。第二条命令逐名运行 DB-05 四例、DB-07 三例、审计参数六例与回滚审计六例。

```sh
python3 -B eng/replay_r5_tenant_audit.py &&
  (cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo && python3 -B ../../eng/r5_db_offline.py)
```

版本修正单独在主仓 `936bff9` 验收。当时的 gitlink 为 `8c6cef4d`，历史 SQL 取证版本为 `6ff76c3a`。匹配时独立重放退出 0。仅将子仓切回取证版本，同一命令在 13 份摘要通过后打印期望与实际完整 SHA，退出 1，正常和错归属核验均未启动。损坏一字节的定向回归仍优先报告摘要错误。[匹配版本](tenant-audit-gitlink/local-replay.txt) · [错版本](tenant-audit-gitlink/mismatch.txt) · [修正提交的十七例推送与独立重放](tenant-audit-gitlink/hosted.txt)

主仓 `3af82f7bafdb05c490c05d410b50c75b430eb716` 同次固定 Samples `b7f64e3f33f0a050574411d469ca93c08cc00e3e` 并接入中文两例。普通克隆与真实推送均通过 19/19，每个名称各执行一次。事件 SHA 与检出提交一致，gitlink 与实际子仓 HEAD 一致。独立重放核对了 13/13 份摘要，四笔结果完整相等，错归属核验按预期退出 1。六轮失败、跳过和漏跑对照均使总入口退出 1，其余三组每轮完整执行。[普通克隆十九例](audit-zh/local.txt) · [独立重放](audit-zh/local-replay.txt) · [六轮反例](audit-zh/group-negatives.json) · [托管回执](audit-zh/hosted.txt) · [真实推送](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47270061316/job/144830197811)

### 审计事件顺序、十七例与原件重放

Samples `8c6cef4d` 要求每次调用的事务内读数早于唯一终态，两条观测之间允许有普通输出或其他运行观测。普通克隆的回滚组六例通过。正式 CLI 重放单租户两笔和双租户四笔报告，均与归档逐项相同。只在双租户 A 成功、B 回滚日志副本中各交换两行，修正前两次均退出 0，修正后均退出 1，诊断指出对应标记及晚于返回或异常的事务内读数。[远端 Samples 六例回执](audit-order-ci/samples.txt) · [两套原件、倒序副本摘要及具体诊断](audit-order-ci/order.json)

复跑本节历史十七例时，在主仓 `4a8f16f` 及其固定 Samples 的普通克隆根目录运行以下命令。先核对主仓 gitlink 和实际 Samples HEAD，再逐名运行 DB-05 四例、DB-07 三例、审计参数四例与回滚审计六例。独立的重放脚本会核对 13 份原件的 SHA-256、四笔正常结果以及错归属诊断。在本节的历史十七例版本中，脚本会打印历史取证提交和实际核验器提交，下面的命令在测试前检查固定版本。

```sh
(
  set -e
  pinned_samples=$(git rev-parse --verify HEAD:aspnetboilerplate-samples)
  actual_samples=$(git -C aspnetboilerplate-samples rev-parse --verify HEAD)
  if [ "$actual_samples" != "$pinned_samples" ]; then
    printf 'Samples 提交不符，主仓固定 %s，实际检出 %s\n' "$pinned_samples" "$actual_samples" >&2
    exit 1
  fi
  (cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo && python3 -B ../../eng/r5_db_offline.py)
  python3 -B eng/replay_r5_tenant_audit.py
)
```

主仓 `4a8f16faddbe6db1ec3e341b4e6dfc617f77c8d5` 的普通克隆与真实 `main` 推送均通过 17/17，无跳过及漏跑。事件 SHA 等于检出的主仓 HEAD，gitlink 和实际 Samples HEAD 均为 `8c6cef4dde0174f580fb19c02327c23bafcfffa5`。原件重放在另一独立步骤验证 13/13 份摘要，四笔完整报告一致，错归属副本明确报告期望租户 2、用户 3，实际租户 1、用户 2。[普通克隆十七例](audit-order-ci/local.txt) · [普通克隆原件重放](audit-order-ci/local-replay.txt) · [托管分步回执](audit-order-ci/hosted.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47266596821/job/144818616190)

归档提交 `042a6c9` 补入了三份单租户 SQL 快照与两份探针日志。在该版本的主仓根目录可直接执行下列命令，输出对应归档中的 `evidence.commit` 和 `evidence.rollback`。[单租户 SQL 与探针原件](audit-order-ci/single-tenant) · [预期报告](audit-rollback/sql.json)

```sh
single=docs/validation/audit-order-ci/single-tenant
python3 -B aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_audit_rollback.py \
  R5DbTarget_Default_20261204T024228Z_01a8df r5-target-20261204T024228Z_01a8df \
  "$single/rollback-sql-before.log" "$single/rollback-sql-commit.log" "$single/rollback-sql-rollback.log" \
  "$single/probe-commit.log" "$single/probe-rollback.log"
```

复核时，在主仓 `042a6c9` 的本地隔离克隆中把 Samples 切回历史取证版 `6ff76c3a`，单独运行 `eng/replay_r5_tenant_audit.py` 仍退出 0。上面的提交检查能在运行测试前识别这个组合。托管作业已在取件步骤核对两仓身份。从主仓 `936bff9` 起，直接执行重放脚本也会核对 gitlink。[当前普通克隆入口](#十九例离线回归与固定版本重放)

另在固定 `8c6cef4d` 的隔离副本中只改一份探针原件的首字节，按工作流原有 Bash 步骤执行，四组仍通过 17/17，重放在业务核验前点名摘要不符的文件并退出 1，最终检查退出 1。六轮断言失败、跳过及漏跑回归的总入口也均退出 1，每轮其余三组全部通过。[单字节损坏与步骤退出码](audit-order-ci/isolation.txt) · [六轮分组回执](audit-order-ci/negative.json)

## 双库与审计的四组离线回归

Samples `c858d3156bff21898753d1daa377b7c94a48b7e5` 修正了回滚审计的调用方终态判定。用上一轮 SQL 运行 `run-20261204T024228Z_01a8df` 的三份 SQL 快照、两份探针日志重放，退出 0。成功、回滚两份完整报告均与归档 JSON 一致。旧核验器在成功日志追加异常或回滚日志追加返回时仍退出 0。修正后两个副本均退出 1，诊断列出该次标记及两种事件。单独删去失败审计行时，核验器按该标记报实得 0 条，退出 1。[重放命令、输入摘要与逐轮诊断](audit-offline-ci/replay.json) · [原始 SQL 实测](#回滚后的失败审计)

复跑本节的历史十五例时，使用主仓 `3de6308` 及其固定的 Samples `c858d315`。在子仓的 `MultipleDbContextEfCoreDemo` 目录运行第一条命令，在该主仓克隆的 `aspnetboilerplate-samples/MultipleDbContextEfCoreDemo` 目录运行第二条。两条命令仅依赖 Python 标准库。

```sh
python3 -E -S -B aspnet-core/validation/test_audit_rollback.py -v
python3 -B ../../eng/r5_db_offline.py
```

独立从登记远端检出该 Samples 并禁网后，完整回执、缺少失败审计、成功混入异常、回滚混入返回四例各通过一次。总入口按组和用例名分别核验 DB-05 四例、DB-07 三例、旧审计参数四例、回滚审计四例。主仓用隔离脚本复验六轮反例，三轮沿用 DB-05，另三轮分别给审计组注入断言失败、跳过或漏跑。每轮总入口均退出 1，其余三组完整执行。断言失败的子进程退出 1，跳过与漏跑的子进程退出 0。[Samples 禁网回执](audit-offline-ci/samples.txt) · [六轮分组回执](audit-offline-ci/negative.json)

主仓 `3de6308987f5f6d4d87ae3a281bc123a6389c152` 在同一次 `main` 推送中更新 Samples gitlink、总入口、失败回归及工作流。实际 `push` 事件 SHA 与主仓 HEAD 相同，事件树的 gitlink 与实际 Samples HEAD 同为 `c858d3156bff21898753d1daa377b7c94a48b7e5`。普通克隆与托管运行逐组逐名一致，4＋3＋4＋4 例各通过一次，无跳过，四组子进程和总入口退出码均为 0。[普通克隆回执](audit-offline-ci/local.txt) · [托管逐例回执](audit-offline-ci/hosted.txt) · [真实推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47258986631/job/144793443240) · [终态修正规范](../../openspec/changes/archive/2026-12-04-fix-r5-audit-rollback-caller-outcome/tasks.md) · [四组 CI 规范](../../openspec/changes/archive/2026-12-04-extend-r5-db-offline-ci-with-audit/tasks.md)

## 回滚后的失败审计

2026-12-04，主仓 `3a3d6daba3bed746f3259d0b2cac5cd2d3134ecb` 固定 Samples `98e9e5c9d7e95c24b96c997e519f65089ddb6ef2`。正式 SQL 验收使用包含下载修正 `a3f4f864` 的共同候选。两次调用使用同一测试租户和种子管理员，通过 Castle 代理的 `AuditedPersonService.WriteAsync` 写入分别带有成功和失败标记的 Person。[主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/3a3d6daba3bed746f3259d0b2cac5cd2d3134ecb) · [包与实载程序集](audit-rollback/packages.json)

公开 R5 v10.5.4 使用 SDK 10.0.404 从独立空缓存仅经 nuget.org 还原，在 .NET 10.0.15 与 SQL Server 2022（16.0.4236.2）的 Default 单库执行。Release 构建有 214 条警告、0 个错误，首次迁移在 Default 与 Second 分别应用 29 和 1 条。调用前按两个标记查询，业务行和审计行均为零。两次调用使用 `Abp.Auditing.AuditingStore`，独立 SQL 均对上租户 1、用户 2、服务、方法和标记。

| 代理调用 | 当前事务内按 ID 与标记读数 | 调用方结果 | 新连接按本次标记读回 |
| --- | --- | --- | --- |
| 成功 | Person ID 1，1 行 | 返回 ID 1 | 1 条 Person、1 条成功审计。审计 ID 1，异常字段为空 |
| 目标异常 | Person ID 2，1 行 | 收到 `ExpectedAuditRollback`，消息为本次失败标记 | 0 条 Person、1 条失败审计。审计 ID 2，异常消息与调用方标记相同 |

最终 SQL 仍可读到成功组原记录。仅从最终快照副本删除失败审计行后，核验器明确报告该标记实得 0 条并退出 1。正式验收总命令退出 0，临时容器和还原缓存已回收。按阶段保留的原始 SQL、探针和构建日志位于验收机 `.git/r5-audit-rollback/run-20261204T024228Z_01a8df/`。

复核时，以正式 SQL 快照和两份探针日志重放，输出与归档回执一致。成功日志只有一次 `caller-return`，回滚日志只有一次 `caller-exception`。另在各自副本为同一标记追加相反的调用方事件，两次核验仍退出 `0`。该差异已在 Samples `c858d315` 修正。[终态重放与拒绝诊断](#双库与审计的四组离线回归) [核验器](https://github.com/dusdong/aspnetboilerplate-samples/blob/98e9e5c9d7e95c24b96c997e519f65089ddb6ef2/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_audit_rollback.py#L44-L50)

在普通 Samples 克隆的 `MultipleDbContextEfCoreDemo` 目录复跑。使用指南列出的 SDK、公开包源与 SQL Server 镜像，将回执写入新目录。[SQL 与调用方原件](audit-rollback/sql.json) · [固定版双库指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/98e9e5c9d7e95c24b96c997e519f65089ddb6ef2/MultipleDbContextEfCoreDemo/README.md) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-audit-after-rollback/tasks.md)

```sh
python3 -B aspnet-core/validation/verify-r5.py --mode audit-rollback --output "$PWD/audit-rollback-evidence"
```

### 两个样例的公开签后材料

双库与 InterceptionDemo 的公开入口从固定提交 `cfb78d3f` 直接读取两份原始文件。实际最终地址均为该提交的 raw.githubusercontent.com 地址，HTTP 状态均为 200。两入口分别核对 `verified-downloads.json` 与 `package-evidence.json` 的原 SHA-256，并关联同一冻结批次 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6`。双库的公开消费回执来自上表的同一次 SQL 运行，冷还原仅使用 nuget.org。[两入口、材料摘要与冻结批次](audit-rollback/downloads.json) · [同轮包证据](audit-rollback/packages.json)

下载修正提交 `a3f4f864` 留有反例与本地输入选项的回执。只改变双库清单或拦截器逐包证据的一个字节，对应入口均在 R5 还原前指出文件摘要不符并退出 1。双库 `--manifest` 验到读取指定清单并取得固定逐包证据，`--batch` 验到生成冻结批次的源映射，两项都在还原前结束。拦截器 `--local-batch` 完成两侧还原、构建与探针。两入口的本地批次均将六个维护包映射到 `candidates`、四个沿用包映射到 `carry`，其他依赖映射到 nuget.org。共同候选 `98e9e5c9` 重验了两个公开入口，双库公开还原及 SQL 结果见上表。[各提交的输入选项与反例回执](audit-rollback/downloads.json) · [归档任务](../../openspec/changes/archive/2026-12-04-align-r5-sample-evidence-downloads/tasks.md)

### 旧审计列核验器的四例离线回归

在普通 Samples 克隆的 `MultipleDbContextEfCoreDemo` 目录执行以下命令。共同候选在禁网环境以 Python 标准库通过四个具名用例，每例一次，无跳过，退出 0。完整回执核对两次业务返回与两条审计行。三个反例分别命中缺行、等长错文和用户归属不符。错文仅替换保留前缀中的一个 ASCII 字符，标记、末尾 `...`、1024 字符长度和 2048 字节读数均与有效回执一致。[四例输出](audit-rollback/offline.txt) · [既有 SQL 实测](#旧库审计参数实际落库) · [归档任务](../../openspec/changes/archive/2026-12-04-add-r5-audit-parameter-offline-regression/tasks.md)

```sh
python3 -E -S -B aspnet-core/validation/test_audit_parameters.py -v
```

## 拦截器双版本手动 CI

从已初始化 Samples 子模块的主仓根目录运行以下命令。原版需要 .NET 8 和 ASP.NET Core 8，公开 R5 需要对应的 10 运行时，两侧均使用 SDK 10.0.404。传入一个新目录，每侧的 `probe.log`、`exits.tsv`、`identity.json` 和 `release/` 分别保留逐例判定、阶段退出码、程序集身份和实际 DLL。总退出码见 `summary.tsv`。[Samples 普通克隆用法](https://github.com/dusdong/aspnetboilerplate-samples/blob/948320f503ef93977c01b93d8be61ac4ca5bf5e1/InterceptionDemo/aspnet-core/validation/README.md)

```bash
python3 -B aspnetboilerplate-samples/InterceptionDemo/aspnet-core/validation/run-public.py "$PWD/interception-evidence"
```

2026-12-04 在 GitHub 默认分支 `main` 手动触发。事件 SHA 和作业实际检出的主仓 HEAD 均为 `c04efa3d69a0eabcd66228ce44d2db88dd545c25`。该树的 gitlink 与实际 Samples HEAD 均为 `948320f503ef93977c01b93d8be61ac4ca5bf5e1`，包含 B 的工作单元场景及 A 的双库审计入口。托管 macOS ARM64 从独立空缓存分别冷还原、Release 构建和运行两侧。原版 ABP 9.0.0 与公开 R5 v10.5.4 的十七个约定标识各通过一次，两个探针及总命令均退出 0。下载作业制品后，分别以实存 DLL 核对了每侧 11 个加载记录的 SHA-256。[成功作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47248996984/job/144759535433) · [逐例及程序集回执](interception-ci/hosted.txt) · [托管制品](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47248996984/artifacts/15796835585)

首次手动作业中原版通过 17/17，R5 读取公开清单时 GitHub Contents API 返回 HTTP 403，总命令退出 56。Samples 随后改从同一固定提交的原始文件地址读取，两份材料仍按原 SHA-256 验证。普通克隆也在修正后的 Samples 上独立通过双侧 17/17。隔离副本仅在原版省略 `INT-07-uow-fault`，原版记录缺项并退出 1，R5 通过 17/17，总命令退出 1。[首次作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47247881812/job/144755711746) · [普通克隆及漏跑回执](interception-ci/local.txt) · [归档任务](../../openspec/changes/archive/2026-12-04-add-r5-interception-manual-ci/tasks.md)

## 旧库审计参数实际落库

主仓 `62068dd26cf4b8fce43eedbcfd93cc6efd0be73a` 固定 Samples `ef502444c098e237b1768a3c2deee452aa44decb`，其父提交是已通过工作单元验收的 `aae33d2c`。本次在专用 SQL Server 2022 `16.0.4236.2` 上经正常 Migrator 初始化 Default、Second 两个测试库，分别执行 29 和 1 条迁移。独立 SQL 确认 Default 的 `dbo.AbpAuditLogs.Parameters` 为 `nvarchar(1024)`。SDK 10.0.404 从独立空缓存仅用 nuget.org 还原公开 R5 v10.5.4 组合，Release 构建和 Migrator 均退出 0；运行时 .NET 10.0.15，构建 214 个警告、0 个错误。Probe 和 Migrator 各解析 66 个包，入选资产及实际加载的程序集摘要分别留存。[主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/62068dd26cf4b8fce43eedbcfd93cc6efd0be73a) · [包与实载 DLL 回执](audit-parameters/packages.json)

SQL 回执的 `samples` 字段记录 Samples 提交，`tree` 字段记录该提交下的 `MultipleDbContextEfCoreDemo` 子目录树。可从主仓运行 `git -C aspnetboilerplate-samples rev-parse ef502444:MultipleDbContextEfCoreDemo`，与回执中的 `c79642ce3600293d47a8560ca756b0afce0c9c18` 核对。[SQL 回执](audit-parameters/audit-parameters.json)

租户 1 的种子管理员（用户 2）通过同一 Castle 代理调用 `AuditParameterService.EchoAsync`。实际存储为 `Abp.Auditing.AuditingStore`。序列化后的 ASCII 文本包含不同的运行标记，两次业务返回均与各自传入值全文一致。调用前独立查询均为零行，作用域结束后按本次标记分别读回一行，服务、方法、租户、用户全部匹配。

| 序列化输入长度 | 审计行 ID | 独立 SQL 读回的参数 | `DATALENGTH` |
| ---: | ---: | --- | ---: |
| 1024 | 1 | 与序列化原文逐字符相同 | 2048 字节 |
| 1025 | 2 | 原文前 1021 个字符加三个英文句点 `...` | 2048 字节 |

改用未写入标记查询同一库，将零行结果交给核验器，核验器指出预期标记缺行并退出 1。整轮验收退出 0，专用容器及本轮空缓存已回收。原始结果位于验收机 `.git/r5-audit-parameter-storage/run-20261204T015253Z_4dd03a/`。从固定 Samples 的 `MultipleDbContextEfCoreDemo` 目录复跑，回执包含合成输入、业务返回、调用前后 SQL 全文及各阶段退出码。[SQL 与业务回执](audit-parameters/audit-parameters.json) · [复跑环境与命令](https://github.com/dusdong/aspnetboilerplate-samples/blob/ef502444c098e237b1768a3c2deee452aa44decb/MultipleDbContextEfCoreDemo/README.md#审计参数在-default-历史列中的存储)

```bash
python3 -B aspnet-core/validation/verify-r5.py --mode audit --output /绝对路径/审计参数验收回执
```

<a id="中文审计参数候选场景"></a>

### 中文审计参数落库与离线重放

公开 R5 v10.5.4 的取证提交为 Samples `99a5bd72`。运行 `run-20261204T045106Z_470e04` 使用独立空缓存、SDK 10.0.404、.NET 10.0.15 和隔离 SQL Server 2022 CU23。Release 构建有 214 条警告、0 个错误。种子管理员（租户 1、用户 2）通过同一个 Castle 代理两次调用 `AuditParameterService.EchoAsync`。实际审计序列化文本均保留字面“中”，从零计数的 UTF-16 偏移均为 48，调用方两次读回完整业务值。[正式报告、SQL 环境和退出码](audit-zh/sql.json) · [包与实载程序集](audit-zh/packages.json)

| 原文 UTF-16 单元数 | 独立 SQL 的行数（调用前 → 后） | 审计 ID | 历史列中的实际文本 | DATALENGTH |
| --- | --- | --- | --- | --- |
| 1024 | 0 → 1 | 1 | 与序列化全文一致 | 2048 字节 |
| 1025 | 0 → 1 | 2 | 原文前 1021 个单元加 `...` | 2048 字节 |

现场命令退出 0，专用 SQL 容器及临时还原缓存已回收。在 Samples 的 `MultipleDbContextEfCoreDemo` 目录运行以下命令。取证与离线候选之间的变更限于测试、回执和说明。[独立查询 SQL](audit-zh/receipts/audit-parameters.sql) · [四份原件与预期报告](https://github.com/dusdong/aspnetboilerplate-samples/tree/b7f64e3f33f0a050574411d469ca93c08cc00e3e/MultipleDbContextEfCoreDemo/aspnet-core/validation/audit-zh)

```sh
python3 -B aspnet-core/validation/verify-r5.py --mode audit-zh --output "$PWD/audit-zh-evidence"
python3 -E -S -B aspnet-core/validation/test_audit_parameters.py -v
```

离线候选 Samples `b7f64e3f33f0a050574411d469ca93c08cc00e3e` 在禁网普通克隆通过审计参数组六例。两个中文用例读取同一轮原件。正例的两笔报告与现场完整相等。反例仅将超长 SQL 行中的“中”改为“文”，保留标记、后缀与 2048 字节读数，正式核验命令退出 1，指出该标记的存储参数全文不符。[禁网六例与错文诊断](audit-zh/offline.txt)

## 默认计时与工作单元生命周期

主仓 `7d5cf11cc96f664779be92ebaf4c07bd65037675` 固定 Samples `aae33d2ca59408b2d7e028b0bfa96a543b481c69`。在 macOS 27.2.1 ARM64 上用 SDK 10.0.404 对同一提交先运行原版 .NET 8.0.30／ABP 9.0.0，再运行 .NET 10.0.15／公开 R5 v10.5.4。两侧从独立空缓存仅用 nuget.org 还原，Release 构建、探针均退出 0，十七个标识分别通过一次。各核对 11 个实载程序集，R5 的 9 个 Du 包与签后材料匹配。原版与 R5 构建分别有 239、238 个警告，错误均为零。[主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/7d5cf11cc96f664779be92ebaf4c07bd65037675) · [固定版复跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/aae33d2ca59408b2d7e028b0bfa96a543b481c69/InterceptionDemo/aspnet-core/validation/README.md)

| 同一代理方法的调用 | 后置动作与成功计时 | 目标内活动实例的事件顺序 | 调用方终态 |
| --- | --- | --- | --- |
| `INT-07-uow-success` | 起止各一次，计时一次 | `Completed → Disposed`，各一次 | `RanToCompletion`，值为 1729 |
| `INT-07-uow-fault` | 起止各一次，计时零次 | `Failed → Disposed`，各一次 | `Faulted`，`ProbeFault` 类型与本次标记吻合 |

两侧实际实现均为 `Abp.Domain.Uow.NullUnitOfWork`，进入目标时尚未释放，调用前后的 `IUnitOfWorkManager.Current` 均为空。隔离 R5 副本只禁用该方法的工作单元，成功业务仍返回 1729，两个新场景均因缺少活动实例与生命周期事件失败，探针退出 1。原十五例的 111 条事件在各侧与前轮一致，本轮两侧的 136 条事件在归一化计时和动态异常标记后逐条一致。验收机保留本次完整原件，位于 `.git/r5-sample-interception/int07-uow/{original,r5}/`，包含冷还原、构建、探针原始日志及各阶段退出码。SQL 事务结果见 DB-05。[原版回执](int07-uow/original.txt) · [公开 R5 回执](int07-uow/r5.txt) · [禁用反例](int07-uow/uow-off.txt) · [DB-05 单库事务实测](#db-05-单库事务实测)

## 双库 CI 触发与拦截器验收

### 双库工作流自身变更触发

2026-12-04，主仓从 `2521e31d9950325fe179681dadcab8d65c25d6a1` 推送至 `16a6a2d965b844c79e61f9170cd07f6e58675d8f`。此次修改了 `.github/workflows/verify-r5-db-offline.yml`，前后两棵树的 Samples gitlink 均为 `c4765361f215a4cc0ac3809d40678aea49f4f0f4`。双库作业事件为 `push`，检出的主仓等于 after，实取 Samples 等于该 gitlink。DB-05 和 DB-07 分别退出 0。[推送差异](https://github.com/dusdong/du.aspnetboilerplate/compare/2521e31...16a6a2d) · [双库托管作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47242165688/job/144735536335) · [手动及 gitlink 历史回执](#双库离线-ci)

路径过滤还包含主仓判定脚本 `eng/r5_db_offline.py`。`16a6a2d` 这次推送命中的是工作流文件。单改判定脚本的触发行为可在该脚本下次实际变更时核对。[固定版本的触发配置](https://github.com/dusdong/du.aspnetboilerplate/blob/16a6a2d965b844c79e61f9170cd07f6e58675d8f/.github/workflows/verify-r5-db-offline.yml#L3-L10)

| 分组 | 运行标识 | 作业输出 |
| --- | --- | --- |
| DB-05 | `test_course_rollback_observation_in_wrong_database_is_rejected` | `ok` |
| DB-05 | `test_duplicate_course_rollback_observation_is_rejected` | `ok` |
| DB-05 | `test_missing_course_rollback_observation_is_rejected` | `ok` |
| DB-05 | `test_valid_receipt_returns_four_commit_and_rollback_scenarios` | `ok` |
| DB-07 | `test_complete_receipt_preserves_role_isolation_results` | `ok` |
| DB-07 | `test_missing_tenant_b_list_is_rejected` | `ok` |
| DB-07 | `test_missing_tenant_b_role_in_final_sql_is_rejected` | `ok` |

普通克隆在主仓根目录运行 `python3 -E -S -B eng/tests/test_r5_db_offline.py -v`。三例使用临时 unittest 输入调用真实判定脚本，均针对 DB-05 的 `test_duplicate_course_rollback_observation_is_rejected`。断言失败、跳过、漏跑三轮的 DB-05 子退出码依次为 `1/0/0`，总入口均退出 `1` 并指出该标识。三轮的 DB-07 均有三个逐名 `ok` 且退出 `0`。未初始化子模块的干净克隆通过三例。同一次推送的维护 CI 逐名执行三例，CONF-01 49/49，全套 410/410，失败、错误及跳过均为零。[主仓反例](../../eng/tests/test_r5_db_offline.py) · [维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47242165665/job/144735537084) · [归档任务](../../openspec/changes/archive/2026-12-04-extend-r5-db-offline-ci-triggers/tasks.md)

### INT-06 目标任务取消传播

主仓 `6a0852f2ac02d4b6a706d5848222cae03455538c` 从登记远端接入 Samples `dca3805e1df142ec93812c6237bc98ad498a3274`。从该候选先运行原版，再运行公开 R5。两侧在 macOS ARM64 上用 SDK 10.0.404、独立空缓存和 nuget.org 冷还原，Release 构建与探针均退出 0。原版 .NET 8.0.30／ABP 9.0.0 解析 87 个包，构建 239 个警告。公开 R5 .NET 10.0.15／v10.5.4 解析 43 个包，构建 238 个警告。两侧均无构建错误，各核对 11 个实载程序集，R5 的 9 个 Du 包对上签后材料。[固定版复跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/dca3805e1df142ec93812c6237bc98ad498a3274/InterceptionDemo/aspnet-core/validation/README.md) · [主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/6a0852f2ac02d4b6a706d5848222cae03455538c)

`INT-06-task-cancellation` 和 `INT-06-generic-cancellation` 都在后置动作结束前观察到原任务为 `Canceled`、代理为 `WaitingForActivation`。动作结束后代理为 `Canceled`，调用方收到 `TaskCanceledException`，携带的令牌等于本次已取消令牌。每例动作起止各一次，成功计时零次。两组均有十三个唯一标识，每例一次通过。隔离 R5 副本换用另一枚已取消令牌后，两例均报告 `tokenMatches=False`；十一例通过、两例失败，退出 1。原始还原、构建与探针日志保存在验收机 `.git/r5-sample-interception/int06/`。[原版 13/13](int06/original.txt) · [公开 R5 13/13](int06/r5.txt) · [错误令牌反例](int06/wrong-token.txt) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-task-cancellation/tasks.md)

### INT-07 审计与默认计时组合

从主仓 `6a0852f` 已接入的十三例 Samples `dca3805e` 继续。主仓 `063ffac05251877c1902334d3d2363d52073f682` 的 gitlink 固定为 `d4e6c6c073723d86570de1210a8bf5d16d97bd9e`，与登记远端交付的 Samples 一致。探针只在两次 INT-07 调用期间允许匿名审计，均走同一已解析的 Castle 代理方法 `InterceptionProbe.ProbeService.ReadAsync`。此前十三例结束时记录型 `IAuditingStore` 为空。[主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/063ffac05251877c1902334d3d2363d52073f682) · [固定版复跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d4e6c6c073723d86570de1210a8bf5d16d97bd9e/InterceptionDemo/aspnet-core/validation/README.md)

| 实际调用 | 审计存储 | 调用方 | 后置动作与计时 |
| --- | --- | --- | --- |
| 成功 | 0 → 1，`SaveAsync` 一次，记录的异常为空 | 代理 `RanToCompletion`，读回 1729 | 动作起止各一次，成功计时一次 |
| 目标异常 | 1 → 2，`SaveAsync` 一次，记录同一 `ProbeFault` 类型和本次唯一标记 | 代理 `Faulted`，收到同一类型与标记 | 动作起止各一次，成功计时零次 |

两侧均用 macOS ARM64、SDK 10.0.404 从 nuget.org 独立冷还原并执行 Release 构建。原版 .NET 8／ABP 9.0.0 与 .NET 10／公开 R5 v10.5.4 各通过十五个唯一场景，阶段退出码均为 0。原版与 R5 构建分别报告 239 和 238 个警告，错误均为零。各侧分别核对 11 个实载程序集，R5 选中的 9 个 Du 包与签后材料匹配。对计时值及本次生成的异常标记做归一化后，两侧各自原十三例的 90 条事件与 INT-06 基线一致，两侧十五例的 111 条事件也逐条一致。关闭匿名审计的隔离 R5 副本仍读回 1729，此次新增记录为零，触发缺失写入断言；异常例同样缺少写入，合计十三例通过、两例失败，退出 1。验收覆盖经典 ABP 审计写入 `IAuditingStore` 与默认计时的组合，工作单元事务与数据库审计持久化另行验收。完整原件位于验收机 `.git/r5-sample-interception/int07/`。[原版 15/15](int07/original.txt) · [公开 R5 15/15](int07/r5.txt) · [关闭审计反例](int07/audit-off.txt) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-audit-composition/tasks.md)

## 双库离线 CI 与 INT-08 实测

### 双库离线 CI

工作流从事件提交的树读取 `160000 commit`，只检出该树指定的 Samples。下表主仓 SHA 同时为事件 SHA 和实取 HEAD，Samples SHA 同时为 gitlink 和子仓实取 HEAD。[工作流](../../.github/workflows/verify-r5-db-offline.yml) · [逐例判定入口](../../eng/r5_db_offline.py)

| 托管事件 | 主仓 SHA | Samples SHA | DB-05 | DB-07 |
| --- | --- | --- | --- | --- |
| [`workflow_dispatch`](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47237811466/job/144721451637) | `8b12fa5160230b23986cf8eb11abb5ac8859bc7c` | `ae599373088dd3d37b13f6d1d07e98012f087601` | 4/4，退出 0 | 3/3，退出 0 |
| [`push`](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47238366820/job/144723188312) | `07ad80195c8739ff362ee33a7fa028e053e58dc9` | `c4765361f215a4cc0ac3809d40678aea49f4f0f4` | 4/4，退出 0 | 3/3，退出 0 |

在已初始化 Samples 的主仓，从 `aspnetboilerplate-samples/MultipleDbContextEfCoreDemo` 运行 `python3 -B ../../eng/r5_db_offline.py` 即可复跑同一检查。两次托管作业均在测试步骤各执行以下七例一次，逐例报告 `ok`。末步将同一份输出写入作业摘要，回看完整日志时按步骤计数。

| DB-05 | DB-07 |
| --- | --- |
| `test_course_rollback_observation_in_wrong_database_is_rejected` | `test_complete_receipt_preserves_role_isolation_results` |
| `test_duplicate_course_rollback_observation_is_rejected` | `test_missing_tenant_b_list_is_rejected` |
| `test_missing_course_rollback_observation_is_rejected` | `test_missing_tenant_b_role_in_final_sql_is_rejected` |
| `test_valid_receipt_returns_four_commit_and_rollback_scenarios` | |

在 `ae599373` 的三个临时副本中，对 DB-05 的 `test_duplicate_course_rollback_observation_is_rejected` 分别注入失败断言、标记跳过、改名使其漏跑。DB-05 命令依次退出 `1/0/0`，逐名判定三次均失败，总命令均退出 `1`。三轮的 DB-07 均执行三例并退出 `0`。另以临时 Git 仓分别验证主仓 SHA 不符和缺少 gitlink，输入检查均退出 `1`。SQL Server 现场结果见 [DB-05 实测](#db-05-单库事务实测)与 [DB-07 实测](#db-07-共享-default-库角色租户隔离实测)。

### INT-08 并发隔离

2026-12-04，主仓 `07ad80195c8739ff362ee33a7fa028e053e58dc9` 接入 Samples `c4765361f215a4cc0ac3809d40678aea49f4f0f4`。两侧均从该提交干净导出，使用独立空包缓存和 HTTP 缓存，只从 nuget.org 还原。环境为 macOS 27.2.1 ARM64、SDK 10.0.404。两份回执列出各阶段退出码、十一个场景的逐名结果、INT-08 的完整事件序列及实载程序集的名称、版本、目标框架和 SHA-256。[固定版复跑命令](https://github.com/dusdong/aspnetboilerplate-samples/blob/c4765361f215a4cc0ac3809d40678aea49f4f0f4/InterceptionDemo/aspnet-core/validation/README.md) · [主仓接入](https://github.com/dusdong/du.aspnetboilerplate/commit/07ad80195c8739ff362ee33a7fa028e053e58dc9)

| 输入 | 原版 | 公开 R5 |
| --- | --- | --- |
| 框架与包 | `net8.0`、ABP 9.0.0 | `net10.0`、公开 v10.5.4 |
| 共享运行时 | 8.0.30 | 10.0.15 |
| 解析包数、实载 Abp 版本 | 87，9.0.0.0 | 43，10.5.1.0 |
| 还原、Release 构建、探针退出码 | 0 / 0 / 0 | 0 / 0 / 0 |
| 构建警告、错误 | 239 / 0 | 238 / 0 |
| 逐项回执 | [通过 11/11](int08/original.txt) | [通过 11/11](int08/r5.txt) |
| B、A 的实测计时（毫秒） | 201.167、201.890 | 201.111、201.743 |

在验收机 `.git/r5-sample-interception/int08/` 下，分别统计 `original/build.log` 与 `r5/build.log` 在构建成功汇总前首次输出的诊断。两侧各有 234 条缺少 XML 注释（`CS1591`）和 4 条 XML 注释格式诊断（`CS1570`）。原版另有 1 条 `ISystemClock` 过时警告（`CS0618`）。

同一 `IProbeService` 代理先启动 A、再启动 B。两个目标都已进入时，四个任务均为 `WaitingForActivation`。放行 B 的原任务并执行其后置动作后，调用方读回 `82`，此刻 A 的原任务与代理任务仍为 `WaitingForActivation`。随后放行 A，读回 `41`。两侧均按各自标记核对一次目标进入、动作开始、动作结束、计时及调用方完成。R5 的九个 Du 包已对照公开签后包和所选程序集，运行日志中的实载 DLL 摘要与 Release 输出一致。[签后核对材料](../maintenance/r5-webhook-public-evidence/README.md)

在隔离的 R5 副本中，删除 INT-08 调度后虽有十例通过，仍报告 `coverage missing INT-08-overlapping-generic-calls`。重复调度后十二次调用通过，报告同一标识 `duplicate count=2`。交换目标返回值后，B 的断言报告“预期返回 82，实得 41”，共通过十例、失败一例。三次探针均退出 `1`。完整还原、构建和反例原件位于验收机 `.git/r5-sample-interception/int08/`。

## DB-07 共享 Default 库角色租户隔离实测

### 公开包、源码和数据库输入

主仓基线 `afc000472f731bebd9352a67e5ce7aee70905e66` 固定 Samples `d291e7af25b3f9a3ec59e50b96ab1594bfa35998`。基于该 Samples 提交叠加四文件候选实测后，将交付提交 `dbd83c6810073a1d9cf409c84eec79d750fd20a4` 推送到登记远端 `master`。从该远端独立获取的提交树为 `a21f72af9ee4c6f121d25ba6dda86edc3c077c04`，与 DB-07、默认 DB-05 各 12 份验收输入逐字节一致。从远端 `main` 取回主仓 `1c6055c65016e034effce4c7a2d3d79a41696ee3` 后，用 `git ls-tree` 确认 gitlink 指向 `dbd83c68`。主仓推送作业实际检出同一 SHA，CONF-01 定向 49/49、维护工具 Python 全套 407/407，失败、错误和跳过均为零。Samples `dbd83c68` 无对应 Actions 运行。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1c6055c65016e034effce4c7a2d3d79a41696ee3) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47222622256/job/144668562279) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/dbd83c6810073a1d9cf409c84eec79d750fd20a4)

验收进程在 macOS ARM64 使用 SDK `10.0.404`、`net10.0`、.NET 与 ASP.NET Core `10.0.15`、EF Core SQL Server `10.0.15` 和 SqlClient `6.1.7`。SQL Server 2022 Developer `16.0.4236.2` 运行于固定 Linux AMD64 镜像，镜像摘要及环境准备见样例指南。以 `R5Sample=true` 从独立空包、HTTP 和插件缓存只用 nuget.org 还原。Probe 与 Migrator 分别将公开 `v10.5.4` 批次的 6 个维护包与 4 个沿用 Du 包，对照固定签后证据、选中资产、Release 输出和实载摘要。例如 `Du.Abp/10.5.4` 两侧实载均为 `Abp, Version=10.5.1.0`。Probe 实载 `Abp.AutoMapper` 和 `AutoMapper`，Migrator 实载 `Abp.Castle.Log4Net`。包与程序集的对应关系及未加载项逐入口保留原件。[固定版样例指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/dbd83c6810073a1d9cf409c84eec79d750fd20a4/MultipleDbContextEfCoreDemo/README.md#db-07-共享库角色租户隔离) · [签后包材料](../maintenance/r5-webhook-public-evidence/README.md)

2026-12-04 06:44（北京时间）启动通过的 `run-20261203T224430Z_df83fb`。专用空库为 `R5DbTarget_Default_20261203T224430Z_df83fb` 和 `R5DbTarget_Second_20261203T224430Z_df83fb`，由真实 Migrator 完成 29 条和 1 条迁移及种子核对。Default 保留宿主和默认租户 A 种子，B 经原租户服务创建并使用同一 Default 库。三位实际管理员在每次角色调用的新 DI 作用域和工作单元中分别验证 `Pages.Roles`、租户 ID、`MayHaveTenant` 开启状态和数据库归属。

### 四个场景与独立 SQL 对照

| 角色归属 | 管理员用户 ID | 会话和工作单元 TenantId | 角色 ID | 最终显示名 |
| --- | ---: | ---: | ---: | --- |
| 宿主 | 1 | NULL | 4 | `db07-20261203T224430Zdf83fb-host` |
| 租户 A | 2 | 1 | 5 | `db07-20261203T224430Zdf83fb-a-updated` |
| 租户 B | 3 | 2 | 6 | `db07-20261203T224430Zdf83fb-b-updated` |

1. **创建归属。** 三个身份经 DI 解析的同一 `IRoleAppService.CreateAsync` 创建角色。独立 SQL 在 Default 的 `dbo.AbpRoles` 查得三个返回 ID 各一行，分别归属 NULL、1 和 2，创建时显示名等于各自的角色名。
2. **列表隔离。** 角色服务分别为宿主、A、B 查询覆盖本轮三条标记的列表，各自在新作用域只读到 ID 4、5、6 中属于本方的一条。ID 和角色名与创建后的 SQL 一致。
3. **本方更新。** A、B 经 `UpdateAsync` 修改各自角色的显示名并提交，新作用域分别读回表中的最终值。独立 SQL 确认两条更新已持久化、角色归属保持且宿主显示名保持创建值。
4. **双向交叉更新。** A 更新 ID 6、B 更新 ID 5，均由 `RoleAppService.UpdateAsync` 进入 `AbpRoleManager.GetRoleByIdAsync` 并返回该目标 ID 的不可见结果。两次调用后分别以独立连接在 Default 查询，三行的 ID、租户归属、角色名和显示名均等于本方更新后的基准。

DB-07 的 Probe 和验收命令均退出 `0`，Second 的最终 SQL 快照等于首迁后快照。同一候选的默认 DB-05 公开验收 `run-20261203T224522Z_d23a41` 退出 `0`，两库提交、回滚和同库重跑继续通过，Default 仍只有默认租户种子。DB-07 的结果覆盖本次包组合、共享 Default 和角色服务。Web 登录、独立租户数据库与跨库事务分别验收。[稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可验证共享-default-库角色的租户隔离)

### 初次运行与恢复

- 首轮 `run-20261203T224124Z_07e1ed` 通过迁移与租户 B 创建。Probe 退出 `1`，宿主首个角色名长 33，超过现有角色 DTO 的 32 字符上限，应用服务校验拒绝。缩短标记后继续验证。
- 第二轮 `run-20261203T224229Z_7dfd2d` 的 SQL 已记录租户 B 管理员角色、成员关系和 `Pages.Roles` 授权，但复用 Migrator 的 `NullEventBus` 使正常的权限缓存失效机制无法生效，Probe 在 B 的权限检查退出 `1`。最终 Probe 保留样例 Identity 装配，使用正常 ABP 事件总线随实体变更使缓存失效。原业务服务、权限和租户过滤沿用样例规则。

### 收尾审查与回执完整性

2026-12-04，修正前以 Samples `581ccb54` 的汇总函数重放上述 DB-07 通过轮原件。12 条角色调用的会话与工作单元租户相符，权限及过滤均已开启。三方列表各有一条本方标记角色，两次交叉更新后的三行 SQL 分别与本方更新后的基准相同。DB-05 离线命令在同一提交另行复跑，四例均通过。主仓 `8270336` 的两个索引入口共六个链接与锚点均已核实。该提交固定 Samples `581ccb54`，推送 CI 实际检出 `8270336`，CONF-01 通过 49/49，维护工具全套通过 407/407。[文档索引](../README.md#按任务查阅) · [收尾作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47227512256/job/144685624969)

#### DB-07 核验器离线回归

2026-12-04，在普通本地 Samples 克隆以 `581ccb54` 为基线，只加入验收脚本、DB-07 离线测试和样例 README，生成临时候选 Git 树 `df3cd0bbef769fbb487f932ece411e679d7115f1`。在干净检出用 macOS ARM64、Python `3.14.7` 执行 README 命令，DB-07 三例和 DB-05 四例均逐名通过，两条命令各退出 `0`。随仓用例使用构造数据和 Python 3.9+ 标准库。用同一份 DB-07 测试对照基线，完整用例通过，两个缺证用例因旧版接受缺损输入而失败，退出 `1`。

随后从 `.gitmodules` 登记的公开远端独立克隆 `master`，检出交付提交 `ae599373088dd3d37b13f6d1d07e98012f087601`。提交树 `df3cd0bbef769fbb487f932ece411e679d7115f1` 与本地受验树一致，三份变更文件的 SHA-256 逐项匹配。在公开克隆复跑，DB-07 三例和 DB-05 四例均通过，两条命令各退出 `0`。完整原件与两个缺损副本也得到同样的判定，重放命令退出 `0`。主仓接入时以 `git ls-tree` 从索引树回读 Samples gitlink，指向该公开提交。按该 Samples 提交查询到零次 Actions 运行。[Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/ae599373088dd3d37b13f6d1d07e98012f087601) · [固定版离线复跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/ae599373088dd3d37b13f6d1d07e98012f087601/MultipleDbContextEfCoreDemo/README.md#db-07-回执离线回归)

收尾提交 `7156523` 固定 Samples `ae599373`。本次复核在该 Samples 提交上重放完整原件及两个删减副本，并复跑下列离线用例，DB-07 通过 3/3、DB-05 通过 4/4。主仓推送作业实际检出 `7156523`，CONF-01 通过 49/49、维护工具 Python 全套通过 407/407，失败、错误和跳过均为零。[收尾提交](https://github.com/dusdong/du.aspnetboilerplate/commit/715652392edb08366b528c62fdf35b9478da07a8) · [收尾作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47234821094/job/144711002744)

在普通 Samples 克隆的 `MultipleDbContextEfCoreDemo` 目录执行：

```sh
python3 -B aspnet-core/validation/test_db07_verifier.py -v
python3 -B aspnet-core/validation/test_db05_verifier.py -v
```

用基线和候选的 `verify_tenant_roles` 分别重放 `run-20261203T224430Z_df83fb` 原件。两者的角色报告九个字段、值及顺序均与 `assertions.json` 相同，序列化后的 SHA-256 为 `a9a8a0b803c37720d5db67a7cb26ec6608b9b3a7f6cf0ca614e75ed3d75810d6`。`migrationCounts` 由现场入口追加。另从原件分别构造两个内存副本，核对完成事件和两库终态 SQL 快照均与原件一致。[基线汇总函数](https://github.com/dusdong/aspnetboilerplate-samples/blob/581ccb54b83f31289c92d6176c25b2d9300a7a20/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify-r5.py#L165-L186) · [原件重放设计](../../openspec/changes/archive/2026-12-04-fix-r5-db07-receipt-completeness/design.md)

| 对通过轮副本的修改 | 基线 `581ccb54` | 交付版 `ae599373` |
| --- | --- | --- |
| 只删除租户 B 的首次列表观测（`db07-visible`，`operation=list`），保留 B 本方更新读回 | 接受，列表只剩宿主和 A。 | 拒绝并报告 `DB-07 B/list 缺少 db07-visible 回执。` |
| 只删除 `after-b-to-a` 阶段 SQL 观测中租户 B 的角色行（ID 6） | 接受，最后阶段只剩两行。 | 拒绝并报告 `DB-07 after-b-to-a 的 SQL 缺少本轮角色 ID 6。` |

两轮重放命令均退出 `0`，原件的五份输入摘要一致。候选差异限于 Python 汇总逻辑、离线测试与 README，本轮使用历史现场原件离线重放。验收机的 `.git/fix-r5-db07-receipt-completeness/C/` 保存命令、逐名输出、退出码和候选摘要。公开包的 SQL Server 现场入口见下文。[回执完整性规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-普通-samples-克隆可离线核验-db-07-角色回执的完整性) · [归档任务](../../openspec/changes/archive/2026-12-04-fix-r5-db07-receipt-completeness/tasks.md#验收记录) · [现场入口](#复跑与原件) · [现场稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可验证共享-default-库角色的租户隔离)

### 复跑与原件

```sh
git clone https://github.com/dusdong/aspnetboilerplate-samples.git
git -C aspnetboilerplate-samples checkout --detach dbd83c6810073a1d9cf409c84eec79d750fd20a4
cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo
python3 -B aspnet-core/validation/verify-r5.py --mode db07 --output "$PWD/db-07-receipts"
python3 -B aspnet-core/validation/verify-r5.py --output "$PWD/db-05-receipts"
```

验收机的主仓相对目录 `.git/validate-r5-multiple-dbcontext-tenant-roles/` 保留原件。`samples/db07/` 下保留三轮 DB-07，`samples/db05-default/` 下保留默认入口回归。每轮的 `commands.log` 和 `exits.tsv` 记录命令与退出，`probe.log` 保留业务读数、失败堆栈及 DB-07 四阶段 SQL，`first-*.log` 与 `tenant-roles-final-*.log` 保留 DB-07 的独立分库快照，`assertions.json` 汇总通过轮结果。包图、实载对账和候选摘要随各轮保留。`delivery/roles-samples/` 保存独立取回和 gitlink 校验，`samples/cleanup.json` 记录专用容器与临时目录回收。普通克隆可按命令另生成回执。

## DB-05 单库事务实测

2026-12-04 04:34（北京时间）启动 `run-20261203T203422Z_9acbc4`。公开 R5 `v10.5.4` 的 Default／Person 和 Second／Course 各通过一次成功提交与一次写入后异常回滚。每次写入各用一个工作单元，异常退出后的独立 SQL 快照确认回滚行消失、成功行保留。结论覆盖本次包、SQL Server 与两条单库工作单元路径。[前轮双库实测](#45-r5-公开包双库实测) · [DB-06 事务支持范围](#db-06-事务支持范围)

### 固定输入与交付对应关系

主仓基线 `b6a8b7e48bb6c397339c22a2bc89bf9a8ca6cca1` 固定 Samples `d501429f0552440ffd12f50c6fb3a4db77097119`。现场在该 Samples 基线上叠加三文件候选，补丁 SHA-256 为 `fb30ad8fd0f83c5b58635734278b7bb3ce1d7da0deb92a00e005211fb80e0b43`。从主仓 `.gitmodules` 登记的 GitHub 仓库独立取得 Samples `master` 上的交付提交 `d291e7af25b3f9a3ec59e50b96ab1594bfa35998`，其提交树 `a2dab21ee1f10804191b607cc56e6d42bda3f5f8` 中，11 份验收输入与实跑采集文件逐字节一致。主仓已推送提交 `68584f5340a4a5e4ab21b6ce945340b0c8ec699e`。从远端取回该提交后，用 `git ls-tree` 确认其 `aspnetboilerplate-samples` gitlink 指向上述 Samples 提交。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/68584f5340a4a5e4ab21b6ce945340b0c8ec699e) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/d291e7af25b3f9a3ec59e50b96ab1594bfa35998)

主仓推送作业实际检出 `68584f5`，CONF-01 定向回归 49/49，维护工具 Python 全套 407/407，失败、错误及跳过均为零，作业退出 `0`。四个提交与回滚场景、迁移、种子和同库重跑的 SQL 读数来自现场公开包实测。[主仓推送 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47200086661/job/144589002449)

收尾提交 `afc0004` 补记了维护计划和样例页，gitlink 继续指向 `d291e7af`。该次推送作业检出 `afc0004`，CONF-01 通过 49/49，维护工具全套通过 407/407，失败、错误和跳过均为零，作业退出 `0`。本次审查另行核对了现场清单的 113 项 SHA-256，并用交付版核验器离线重放原始回执。四个业务场景均通过，事务内观测缺失、重复和错库的三个反例均被拒绝。[收尾提交](https://github.com/dusdong/du.aspnetboilerplate/commit/afc000472f731bebd9352a67e5ce7aee70905e66) · [收尾作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47215402573/job/144643475836)

应用以 macOS `27.2.1` ARM64 原生进程运行，使用 SDK `10.0.404`、`net10.0`、.NET 与 ASP.NET Core `10.0.15`、EF Core SQL Server `10.0.15`、SqlClient `6.1.7`。SQL Server 2022 Developer `16.0.4236.2` 使用 Linux AMD64 镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`。

Probe 与 Migrator 均启用 `R5Sample=true`，从独立空包、HTTP 和插件缓存只用 nuget.org 冷还原。各解析 66 个包，其中 6 个为 `10.5.4`、4 个为沿用 Du 包。逐入口核对签后包、选中资产、Release 输出和实际加载程序集。签后清单与逐包证据分别绑定 SHA-256 `ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911` 和 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`，对应冻结批次 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6`。[签后包材料](../maintenance/r5-webhook-public-evidence/README.md)

### 四个场景与同库重跑

| 实际库名与表 | 场景 | ID | 本轮标记 | 抛错前事务内 SQL | 工作单元释放后独立 SQL |
| --- | --- | ---: | --- | --- | --- |
| `R5DbTarget_Default_20261203T203422Z_9acbc4`／`dbo.Persons` | 正常提交 | 1 | `r5-target-20261203T203422Z_9acbc4-person` | — | ID 和标记匹配 1 行 |
| 同一 Default 库与表 | 写入后异常 | 2 | `r5-target-20261203T203422Z_9acbc4-person-rollback` | ID 和标记匹配 1 行，随后抛出 `ExpectedRollbackException` | 回滚标记 0 行，成功 ID 1 与原标记仍匹配 1 行 |
| `R5DbTarget_Second_20261203T203422Z_9acbc4`／`dbo.Courses` | 正常提交 | 1 | `r5-target-20261203T203422Z_9acbc4-course` | — | ID 和标记匹配 1 行 |
| 同一 Second 库与表 | 写入后异常 | 2 | `r5-target-20261203T203422Z_9acbc4-course-rollback` | ID 和标记匹配 1 行，随后抛出 `ExpectedRollbackException` | 回滚标记 0 行，成功 ID 1 与原标记仍匹配 1 行 |

两库首跑前皆为零表。Default 首迁 29 条、创建 37 张表，核对 Standard edition、Default 租户、宿主和租户 admin、Admin 角色及用户角色关联、宿主 4 条和租户 3 条权限。Second 首迁 1 条，只创建 `Courses` 和迁移历史。两库迁移版本均为 `10.0.15`，迁移后的业务表均为零行，交叉查询对方的业务表均返回 SQL 208。仓储路由、新作用域读回和连接生命周期检查通过。Probe 后用同一对库重跑 Migrator，逐库比较重跑前后快照，迁移、种子、成功行和回滚终态所在的快照逐字节一致。首次 SQL 就绪探测超时退出 `1`，第二次退出 `0` 后才建库。首迁、Probe、同库重跑、独立快照和整轮验收均退出 `0`。

### 公开复跑与原件

普通克隆可直接取得固定 Samples 交付提交，按样例指南准备 SDK、运行时、Python 和固定 SQL Server 镜像，执行以下命令生成该次的回执。验收入口会另建专用 SQL 库、独立空缓存和本轮标记，并在退出时清理临时运行资源。[固定版样例指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d291e7af25b3f9a3ec59e50b96ab1594bfa35998/MultipleDbContextEfCoreDemo/README.md#r5-双库验收)

```sh
git clone https://github.com/dusdong/aspnetboilerplate-samples.git
git -C aspnetboilerplate-samples checkout --detach d291e7af25b3f9a3ec59e50b96ab1594bfa35998
cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo
python3 -B aspnet-core/validation/verify-r5.py --output "$PWD/db-05-receipts"
```

现场从样例目录执行 `python3 -B aspnet-core/validation/verify-r5.py --output "$evidence/final-public"`。验收机的 `$evidence` 是主仓 `.git/validate-r5-multiple-dbcontext-single-db-rollback/samples/` 的绝对路径，普通克隆可另取原件或按上文生成新回执。`final-public/run-20261203T203422Z_9acbc4/` 下的 `commands.log` 和 `exits.tsv` 记录命令与退出，`probe.log` 记录事务内读数和异常，`empty-*.log`、`first-*.log`、`before-rerun-*.log`、`after-rerun-*.log` 记录独立 SQL，`assertions.json` 汇总四场景，`graphs/`、`*-loaded-reconciliation.json` 和 `candidate-files/` 记录包及源码输入。从 `$evidence` 执行 `shasum -a 256 -c final-evidence.sha256` 核验留存字节。Samples 远端比对记录位于同一验收目录上一级的 `close/remote-samples.json`。

离线重放原件退出 `0`。保留独立 SQL 原件，只在回执副本中删除 Course 的 `rollback-observed` 事件后，核验器退出 `1`，报告预期一条、实际零条。重复该事件、把其目标库改为 Default 的两个反例也分别退出 `1`。对应命令、输入副本和退出记录位于 `$evidence/final-receipt-replay/`。

## DB-05 核验器离线回归

2026-12-04，从已登记的 Samples 公开远端独立克隆 `master`，检出交付提交 `581ccb54b83f31289c92d6176c25b2d9300a7a20`。该提交的父提交是 DB-07 的 `dbd83c6810073a1d9cf409c84eec79d750fd20a4`，提交树 `ad39d5cc03e46edd1c64b2f37be483094d3c8e85` 与通过的本地验收候选一致。变更的 README 与测试文件逐字节匹配验收摘要。该 Samples 提交无对应 Actions 运行。[Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/581ccb54b83f31289c92d6176c25b2d9300a7a20)

从远端 `main` 取回主仓 `1075786f8b81b280a352b46c7518530fa46c10df`，用 `git ls-tree` 确认 Samples gitlink 指向 `581ccb54`。推送作业实际检出同一 SHA，CONF-01 定向 49/49、维护工具 Python 全套 407/407，失败、错误和跳过均为零。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1075786f8b81b280a352b46c7518530fa46c10df) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47224802440/job/144676164764)

在该 Samples 提交的 `MultipleDbContextEfCoreDemo` 目录，使用 Python 3.9+ 和标准库执行指南中的命令。公开克隆执行四例均逐名报告 `ok`，进程退出 `0`。[固定版离线命令](https://github.com/dusdong/aspnetboilerplate-samples/blob/581ccb54b83f31289c92d6176c25b2d9300a7a20/MultipleDbContextEfCoreDemo/README.md#db-05-核验器离线回归)

```sh
python3 -B aspnet-core/validation/test_db05_verifier.py -v
```

有效回执返回两库的四个提交与回滚结果。三个独立反例分别验证 Course 的事务内观测缺失、重复和错库，保留相同的两库构造终态快照。四例直接调用现场入口的核验函数。公开克隆取回记录和逐名日志位于验收机 `.git/validate-r5-multiple-dbcontext-tenant-roles/delivery/offline-samples/`。[现场 SQL 读数与复跑](#db-05-单库事务实测) · [稳定规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-普通-samples-克隆可离线复验-db-05-的回执判定) · [归档任务](../../openspec/changes/archive/2026-12-04-add-r5-db05-offline-verifier-regression/tasks.md)

## SimpleTaskSystem R5 双入口构建

准备 Git、Python 3.12 或更高版本、.NET SDK `10.0.404` 和可访问的 nuget.org。从主仓根目录初始化 Samples，然后运行构建命令。

```bash
git submodule update --init -- aspnetboilerplate-samples
python3 -B eng/r5_simpletasksystem_build.py
```

命令从本次主仓 `HEAD` 的 gitlink 对象分别导出 Web.Host 和 Migrator 的后端源码。两入口各自在自己的 `aspnet-core` 目录读回 SDK，并分别求值默认 `net8.0` 和显式 R5 `net10.0`。R5 以独立空缓存仅从 nuget.org 还原，用 Release 和 `--no-restore` 构建。日志显示主仓和 Samples 提交、逐阶段命令和退出码、源、缓存初态及两份 DLL 的路径和 SHA-256。临时源码和产物在命令结束时清理。

两个入口均通过时退出 `0`。任一必需阶段失败时退出 `1`，日志列出失败和未执行的阶段。一个入口失败时，另一入口仍独立验证。数据库迁移、任务接续、登录和恢复见[公开指南独立复跑](#simpletasksystem-公开指南独立复跑)。

在 GitHub Actions 打开 **SimpleTaskSystem R5 双入口构建**，点击 **Run workflow**，选择 `main` 并启动。作业在 `macos-26` 使用 SDK `10.0.404` 执行同一命令。打开该次运行的 **Summary** 核对事件、主仓 SHA、Samples gitlink、实际取用的 Samples SHA 和双入口的阶段结果。在作业步骤日志中查看实际 SDK、目标框架、有效源、命令退出码、DLL 路径和失败诊断。[手动工作流](https://github.com/dusdong/du.aspnetboilerplate/actions/workflows/verify-r5-simpletasksystem-build.yml)

2026-12-03，默认分支 `main` 首次手动运行 `workflow_dispatch`，第 1 次运行成功。事件 SHA 与实际主仓 `HEAD` 均为 `4927bf407cf78616824376dac1fc75b424745ea1`。Samples gitlink、子模块实际 `HEAD` 和双入口源码导出均为 `d501429f0552440ffd12f50c6fb3a4db77097119`。Runner 标签为 `macos-26`，实际镜像为 `macos-26-arm64` `20261130.0538.1`，系统为 macOS `26.7.2`。构建命令退出 `0`，作业结论为成功。[首次运行摘要](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47118366895) · [构建作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47118366895/job/144295432994)

两入口分别读回实际 SDK `10.0.404`，默认目标均为 `net8.0`，显式设置 `R5Sample=true` 后均为 `net10.0`。两次还原各用独立空缓存，已检查的还原资产唯一有效源均为 `https://api.nuget.org/v3/index.json`。目标 DLL 均在各项目的 `bin/Release/net10.0/` 核对。

| 入口 | 冷还原退出码 | Release `--no-restore` 退出码 | DLL 和 SHA-256 |
| --- | --- | --- | --- |
| Web.Host | `0` | `0`（337 个警告，0 个错误） | `SimpleTaskSystem.Web.Host.dll` · `fab8e7f380be165c4d57d7d97bb2fd7bfb3f3d3ba05080223db8089b99b11ae5` |
| Migrator | `0` | `0`（1 个警告，0 个错误） | `SimpleTaskSystem.Migrator.dll` · `d4767a995b41d1fccf08d19e50b55b3d62a24ef64aaaf66b159680afc157227b` |

同一主仓提交和 Samples gitlink 的本地普通克隆直接运行已交付脚本，两入口均完成冷还原、Release 构建和 DLL 核对，总退出 `0`。本次本地从登记的 GitHub 仓库通过 SSH 取得主仓和 Samples。验收机的默认网络将 nuget.org 重定向到区域镜像，本地复跑使用仅对该进程生效的 TLS 透传，仍校验官方域名和证书。

本地两个负例在 B 的 `9fd75f6` 普通克隆中使用同一版本的脚本。未初始化 Samples 时，共享输入阶段失败，两入口均未执行，总退出 `1`。单入口故障注入仅令 Web.Host 的构建命令退出 `73`，该入口的产物检查跳过，Migrator 仍完成还原、构建和产物检查，总退出 `1`。本地原件分别位于验收机 `.git/add-r5-simpletasksystem-manual-build-ci/local-delivered/` 与同目录下的 `b/`。

### 双入口构建失败的离线回归

准备 Git、Python 3.12 和系统 `/bin/sh`，在普通主仓克隆的根目录执行以下命令。用例自行构造临时 Git 主仓和 Samples 提交，通过本地 Git 对象执行源码查找及导出。`dotnet` 由夹具提供，无需初始化实际 Samples，也无需安装 .NET SDK 或连接 NuGet、SQL Server。

```bash
python3 -E -S -B -m unittest discover -s eng/tests -p 'test_r5_simpletasksystem_build.py' -v
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
```

定向和全套输出应分别按下列用例名称核对 `ok`。

| 用例 | 被测构建进程的预期结果 |
| --- | --- |
| `test_uninitialized_samples_skips_both_entries` | 主仓有 Samples gitlink，共享输入报告子模块未初始化，两入口均未执行且无 `dotnet` 调用，退出 `1`。 |
| `test_fixed_build_does_not_pass_sample_mode_environment_to_dotnet` | 固定入口排除外层环境中的样例选择属性，子进程分别求值默认 `net8.0` 和显式 R5 `net10.0`。 |
| `test_host_build_failure_still_completes_migrator` | Web.Host 还原成功，Release 构建退出 `73`，产物检查未执行。Migrator 实际调用还原与 Release 构建，均退出 `0`，产物检查与入口结果通过。整个构建进程退出 `1`。 |

Samples `19de4d9f` 新增用于现场复验的显式 R5 `net9.0` 源端。固定双入口工具和手动作业仍从本次主仓提交的 gitlink 导出，验证默认 `net8.0` 和 R5 `net10.0`。发布后在本地显式导出新子仓提交，分别使用现场已取得的包离线还原、构建两个 `net10.0` 入口，解析闭包分别为 94 和 66 个包，与现场对应还原图一致。两代 R5 业务、备份和恢复复验可使用固定提交或基点加补丁。[Samples 同库迁移记录](../maintenance/r5-site-runtime-migration.md) · [两代复跑](../maintenance/r5-site-runtime-replay.md)

2026-12-03，在 macOS 27.2.1 ARM64、Python 3.12.14、Git 2.55.0 上，从 `80db5dd` 的未初始化子模块克隆叠加两份回归候选文件。定向 2/2、CONF-01 49/49、全套 407/407，失败、错误与跳过均为零，两条命令均退出 `0`。在另一克隆故意只执行 Web.Host 时，第二例因缺少 Migrator 的实际还原与构建调用而失败，定向和全套均退出 `1`。随后正式候选复跑通过。

同日从公开仓库重新克隆主仓 `main`，实际检出 `f37ad16353719dd57f7ebce213412ae0acd6af39`。工作树干净，直接使用该提交的测试，Samples gitlink 为 `d501429f0552440ffd12f50c6fb3a4db77097119`，子模块未初始化。Python 3.12.14 定向 2/2、CONF-01 49/49、全套 407/407，两条命令均退出 `0`。同一提交的 `push` 作业在 `macos-26-arm64` 用 Python 3.12.10 实际检出 `f37ad16`，CONF-01 49/49、全套 407/407，两个新增用例均为 `ok`，作业退出 `0`。上述复跑与作业的失败、错误和跳过均为零。[推送作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47135348551/job/144355812588) · [归档任务](../../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-offline-build-failure-regression/tasks.md)

2026-12-04 复核归档提交 `b6a8b7e`。其推送作业实际检出该提交，使用 Python `3.12.10`，上述两例均逐名报告 `ok`。CONF-01 定向执行 49/49 项，维护工具全套执行 407/407 项，失败、错误和跳过均为零，总退出码为 `0`。本地复跑两例通过。归档任务 4/4，新增的 1 条要求、3 个场景与稳定规范逐字一致。全仓严格校验通过 17/17，历史归档检查通过 63/63。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/b6a8b7e48bb6c397339c22a2bc89bf9a8ca6cca1) · [归档提交的推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47137282946/job/144362761737) · [稳定规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-普通克隆可离线复验-simpletasksystem-双入口构建的失败结果)

离线回归验证退出状态、实际调用和阶段结果。公开包的冷还原、真实 Release 构建和程序集核对见本节的手动构建回执，数据库和浏览器行为见[公开指南独立复跑](#simpletasksystem-公开指南独立复跑)。

## SimpleTaskSystem R5 公开包采用

2026-12-03，Samples `master` 交付 `2e7a9f6cf84373cf25002a84e83f9528448f08c7`。通过 HTTPS 独立抓取超时后，改用 SSH 从 `.gitmodules` 登记的同一 GitHub 仓库取得该提交，逐文件核对 `SimpleTaskSystem` 目录树 `5d7343d3a46a1442d24101bb77ab971a914dfefd`。主仓 `dc6e32c` 的 `aspnetboilerplate-samples` gitlink 已固定上述提交。归档任务 11/11，增量规范的 4 条要求、8 个场景与稳定规范新增正文逐字一致。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dc6e32c6464a482dc12db155a5487b60ef14c647) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/2e7a9f6cf84373cf25002a84e83f9528448f08c7) · [子模块来源](../../.gitmodules) · [归档任务](../../openspec/changes/archive/2026-12-03-adopt-r5-public-packages-in-simpletasksystem/tasks.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-simpletasksystem-可复跑原版任务与依赖基线)

保留原版 .NET 8、ABP `9.1.0` 和冻结 Angular 19 的复跑入口。公开 `v10.5.4` 的 `net10.0` Host 与 Migrator 已完成本机实测，覆盖独立空库、原版同库接续、默认登录、可选 Identity 自然到期及从原版备份独立恢复。从登记远端检出上述提交，按样例说明复跑两入口和对应业务场景。[固定版复跑](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/README.md#r5-公开包入口) · [归档提案](../../openspec/changes/archive/2026-12-03-adopt-r5-public-packages-in-simpletasksystem/proposal.md) · [归档设计](../../openspec/changes/archive/2026-12-03-adopt-r5-public-packages-in-simpletasksystem/design.md) · [公开签后包证据](../maintenance/r5-webhook-public-evidence/README.md)

归档后 OpenSpec 全仓严格校验通过 17/17，历史归档严格校验通过 60/60。GitHub Actions 实际检出主仓 `dc6e32c`，维护工具 Python 回归的 CONF-01 定向 49/49、全套 405/405 均通过，失败、错误、跳过均为零。Host、Migrator、浏览器与 SQL Server 的业务实测见下文。[交付 CI 作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47092140664/job/144203578154)

### 工作包 A 原版实测

2026-12-03，本机运行 `a-20261203t094202z-e2fd54` 固定 Samples `84181428`、样例树 `fdc5dd298253fd2381d1e4359f39938e2d8a4dcb`。macOS ARM64 上以 SDK `10.0.404` 构建原版 `net8.0`、ABP `9.1.0` 的 Web.Host 与 Migrator Release，两入口均实际加载 .NET 和 ASP.NET Core `8.0.22`。Node `22.22.0` 与 Yarn `1.22.22` 从独立空缓存冻结安装并完成 Angular `19.2.1` production 构建。Chrome for Testing `158.0.8127.88` 收到的主脚本和全局脚本均与同次构建 SHA-256 相同。

专用 SQL Server 2022 Developer `16.0.4236.2` 空库由原版 Migrator `-q` 完成 28 条迁移及账号、角色和权限初始化，退出 0。默认登录、页面创建并指派、更新为已完成和 `State=0/1/2` 查询均 HTTP 200，页面与同库 SQL 的登录账号、任务状态和指派对应。停 Host 后取得原生带校验和备份，`RESTORE VERIFYONLY WITH CHECKSUM` 返回有效，容器与本地介质 SHA-256 均为 `0f0e8f03a08722c70cc9bb0e8d5332999a4f95abd2fee604a692a708afe05043`。原库、备份及同次前端静态资产保留供 B 接续和独立恢复验收。

两入口的公开生产依赖探针已从 nuget.org 还原，逐入口选中 13 和 10 个 Du 包，归档及实际选中成员与签后清单一致。候选直接依赖采用六项维护包 `[10.5.4]`、EF Core SQL Server／Design／Tools 和 JwtBearer `10.0.15`，沿用 Windsor 适配器 `4.1.0` 和 Swashbuckle `6.5.0`。候选样例实际编译与业务验收在 B 执行。原版 .NET Tests 9 通过、0 失败、0 跳过，Angular Karma 14 通过、0 失败、0 跳过。Web.Tests 缺失固定树外的 Web.Mvc，定向构建失败且未执行用例。`Du.Abp.TestBase` 与 `Du.Abp.AspNetCore.TestBase` 精确 `10.5.4` 和版本索引均返回 404，缺口限于测试入口。

验收机回执在 `.git/adopt-r5-public-packages-in-simpletasksystem/package-a/`。 `handoff.md` 登记复跑入口、依赖决定和保留资源，`evidence/summary.json` 的 SHA-256 为 `a3aaa47470d8dad91204d0183939628434ace5dbc57c3f47819c3babadcd1e4f`。 `SHA256SUMS` 固定该目录的脱敏原件及脚本，可在回执目录运行 `shasum -a 256 -c SHA256SUMS`。备份及运行配置位于本机受控目录。

### SimpleTaskSystem R5 本地候选实测

2026-12-03，主仓 `95cc272f` 与 Samples 基线 `84181428` 上的本地候选，在 macOS ARM64 用 SDK `10.0.404`、.NET/ASP.NET Core `10.0.15`、SQL Server 2022 Developer `16.0.4236.2`、Chrome for Testing `158.0.8127.88` 实测。两个入口各自在隔离源码和空缓存仅从 nuget.org 还原，Release 均退出 0。Host 和 Migrator 分别解析 94/66 个包，其中 13/10 个 Du 包与签后归档和成员一致；业务分别实际加载 50/25 个 Release DLL。Host 的集合映射引擎出现在产物中，受测任务路径未触发其加载。Migrator 的映射资产未实载，包图无 Web、SignalR 和 JwtBearer。[样例复跑说明](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#r5-公开包入口)

B 初版差异 SHA-256 为 `8b57c15886b4d38d82574872d6d6a550b3375b5384848dbd502ffd4a5cd6ea75`。复修将 R5 EF Core SQL Server、Design、Tools 和 JwtBearer 收紧为 `[10.0.15]`，复修时的差异 SHA-256 为 `0c347f75a6e58dd3196c887fac4df1c132dd88e423483d6d0cc9b67c0911ff4e`。两入口重新冷还原与构建通过，包闭包、所选成员、运行配置及所有原实载 DLL 按 SHA-256 一致。收口仅更新 Samples README。交付提交相对其父提交的十份文件差异，与采用变更工作包 C 封存的最终候选补丁逐文件一致。业务回执沿用同字节产物的实际运行，复修和收口均未向原库追加写入。

| 场景 | 已验证结果 |
| --- | --- |
| 首次迁移与空库 | 早期候选因 EF 模型存在待迁移差异退出 1。新增 R5 专用迁移 `20261203100303_R5SqlServerModelAlignment` 后，独立空库从零用户表完成 29 条 `10.0.15` 迁移及种子初始化。默认 Bearer 登录、任务创建指派、状态更新和 `State=0/1/2` 查询的 HTTP、页面及 SQL 一致。 |
| 同库接续 | 原库 GUID、原 28 条 `8.0.1` 迁移、种子及原任务均保留，追加 1 条 `10.0.15` 迁移。新浏览器会话读回原任务，升级后另写入并从 SQL 确认唯一标记，原库最终有两条任务。 |
| HTTPS 自然到期 | 同次冻结 production 前端在独立会话显式开启两端续期。任务查询 401，单次续期 200/成功，同一查询用新 Bearer 重试 200，保持同账号任务及原订阅完成。票据仅用于受保护的会话入口，正常退出 204，随后续期 401。共享失败仍按 AUTH-02 四组回执验收。本轮未复验普通会话重载、Remember me 和其他租户。 |
| 独立恢复 | 升级前已核对的备份实际还原到独立库与 MDF/LDF。原版 Host 用新会话成功登录并读回一条原任务。恢复库保留 28 条原版迁移，无升级后标记。恢复后新增一次成功登录，任务数仍为一。升级库保留作后续写入对账，恢复点以后的写入需单独补录。 |

收口复跑中，当前候选默认 `net8.0` Tests 通过 9 项。冻结 Angular 使用 A 的已核对缓存副本离线还原，production 构建和 Karma 14 项通过，两份脚本与已验收字节一致。收口的空缓存网络尝试在下载阶段结束，A 的同一冻结锁此前已完整冷还原。旧 Web.Tests 因缺少 MVC 项目在构建阶段失败，未执行用例。公开 R5 的两个 TestBase 包缺少对应版本，R5 测试套件未执行。主仓样例证据工具 5 项和维护工具全套 405 项通过。

本机原始回执位于 `.git/adopt-r5-public-packages-in-simpletasksystem/package-b/`，精确版本复修记录位于其 `exact-versions/`。同级 `package-c/` 的 `handoff.md`、`SHA256SUMS` 和 `evidence/` 提供候选产物对账、回归与 SQL 资源终态。交付复核时逐份重算 A、B、精确版本复修和 C 的清单，分别匹配 129、101、31、68 项。C 清单的 SHA-256 为 `b5ea95d43add746fb4c3b49736011105f497ed4e60254e260970f1a7a42b3709`。专用 SQL Server 容器已停止，验收机保有升级前备份，离线重算的摘要与 A 记录一致。

## SimpleTaskSystem 公开指南独立复跑

2026-12-03，从登记的 GitHub 仓库干净克隆主仓 `dc6e32c6464a482dc12db155a5487b60ef14c647` 和 Samples `2e7a9f6cf84373cf25002a84e83f9528448f08c7`，用 `git ls-tree` 核对实际 gitlink。固定版 README 首跑发现 SDK 选择与隔离端口两处缺口。修订版在相同交付源码上从各自可重建的前置状态复验通过，完成原版写入、R5 同库接续及原版独立恢复。修订指南已随 Samples `master` 的 `d501429f0552440ffd12f50c6fb3a4db77097119` 交付。主仓 `9fd75f6` 的 gitlink 已指向该提交。从登记远端独立取得的 README 与 A 复验使用的修订指南逐字一致。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/9fd75f650af3fa77285f665062d66263c87304bc) · [固定版首跑指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/README.md#r5-公开包入口) · [已交付修订指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口) · [归档复跑设计](../../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/design.md#a-用消费者能取得的输入从头建立恢复点)

| 步骤 | 固定版首跑 | 修订版复验 |
| --- | --- | --- |
| SDK 选择 | 同机选到 `11.0.100`，原版 Migrator 的 SDK 检查退出 `1`。 | 在新建复跑父目录执行 `dotnet new globaljson --sdk-version 10.0.404 --roll-forward disable`。四个隔离源码副本启动前的 `dotnet --version` 均为 `10.0.404`。 |
| Host 隔离端口 | `ASPNETCORE_URLS=https://localhost:44931` 被应用 Kestrel 已配置的端点覆盖，进程实际监听 `44311`，目标端口 curl 退出 `7`。 | 原版迁移已完成且任务与登录均为 0 时，以 `Kestrel__Endpoints__Http__Url=https://localhost:44931`、`App__ServerRootAddress=https://localhost:44931` 重启原版 Host，读回实际监听 `44931`，随后验证三条业务路径。 |

在 macOS ARM64，四个入口各以独立源码、初始空 NuGet 缓存从公开 `https://api.nuget.org/v3/index.json` 还原，各自生成 Release 产物并从对应输出目录运行。公开版使用 `-p:R5Sample=true`；Migrator 从各自输出目录运行 `dotnet SimpleTaskSystem.Migrator.dll -q`，Host 运行 `dotnet SimpleTaskSystem.Web.Host.dll`。[四入口公开命令](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口)

| 入口 | 核心包与本轮运行所用共享框架 | 解析包数 | 还原／构建 |
| --- | --- | ---: | --- |
| 原版 `net8.0` Web.Host | ABP `9.1.0`、EF Core SQL Server `8.0.0`；.NET 与 ASP.NET Core `8.0.22` | 149 | `0 / 0` |
| 原版 `net8.0` Migrator | ABP `9.1.0`、EF Core SQL Server `8.0.0`；.NET 与 ASP.NET Core `8.0.22` | 113 | `0 / 0` |
| 公开 R5 `net10.0` Web.Host | Du.Abp／Du.Abp.AspNetCore `10.5.4`、EF Core SQL Server／JwtBearer `10.0.15`；.NET 与 ASP.NET Core `10.0.15` | 94 | `0 / 0` |
| 公开 R5 `net10.0` Migrator | Du.Abp `10.5.4`、EF Core SQL Server `10.0.15`；.NET 与 ASP.NET Core `10.0.15` | 66 | `0 / 0` |

冻结 Angular `19.2.1` 用 Node `22.22.0`、显式 Yarn Classic `1.22.22`，独立新缓存从当次核验的公开包镜像执行 `yarn install --offline --frozen-lockfile` 和 `yarn build`，均退出 `0`。构建标识为 `7a415756a17739cb`，三条路径各自的新 Chrome `158.0.8127.89` 会话实收主脚本、全局脚本与同次 production 资产逐一对 SHA-256。业务请求使用 Bearer，登录均未产生续期会话 Cookie 或续期请求。[冻结前端指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/angular/README.md)

| 路径 | HTTP、页面与只读 SQL 对账 |
| --- | --- |
| 原版写入与恢复点 | 独立 SQL Server 2022 CU23 `16.0.4236.2` Linux x64 容器，空库进入原版 Migrator 前有 0 用户表，退出 `0` 后有 28 条 `8.0.1` 迁移，Default 租户和 host 均有 Admin 种子。host `admin` 成功登录并读回 UserId 1，创建任务 ID 1、指派给 UserId 1，更新 HTTP 200，页面与 SQL 一致为 State 2。停 Host 后观测写入会话 0，以 COPY_ONLY/CHECKSUM 备份，备份集 `360B83DC-8182-4A01-A442-D8BF3DBC30DD`，`RESTORE VERIFYONLY WITH CHECKSUM` 通过。 |
| R5 同库接续 | R5 Migrator 退出 `0`。DB ID 5、GUID `1FD245AF-BEDA-45B2-90DC-EBA2D4A67E94` 同原版，原 28 条逐行保留，仅追加 `20261203100303_R5SqlServerModelAlignment`／`10.0.15`。R5 Host 新会话读回已完成的任务 1，另外创建标记任务 ID 2 `STS-A-20261203113432-upgrade`，SQL 为 State 1。 |
| 从本轮介质独立恢复 | 用 `WITH MOVE` 恢复至 DB ID 6、GUID `7C8B9A74-DA6B-41E9-8067-EAD30F503B16` 和独立 MDF/LDF。原版 Host 新会话登录并读回已完成任务 1。恢复前后均为原 28 条迁移，任务 2 仅留在升级库。 |

恢复点后有三项写入需分别对账。备份时成功登录行累计 3，前两行源于认证成功后浏览器取证重试，二次尝试均未写任务。升级库增加一条成功登录和一条任务，恢复库从备份中的 3 行增加一条成功登录，任务仍为一。两库各自新增的成功登录均为 UserId 1，本地时间分别为 `19:52:44.876`、`19:52:53.126`，独立于升级库的任务 2。[SQL Server 隔离恢复说明](https://learn.microsoft.com/en-us/sql/linux/migrate/tutorial-restore-backup-sql-server-container?view=sql-server-ver16)

当次公开获取的过程回执保留了 GitHub HTTPS 空响应及超时后改用同一登记主机 SSH、NuGet 地区重定向后同主机名与 TLS 的公开边缘复跑、宿主 Docker 写盘 ENOSPC 恢复，以及开发证书仅为本次独立浏览器会话信任的步骤。Node 公共镜像 tar.xz 按官网 SHA-256 验证，.NET 与 ASP.NET Core `8.0.22` ARM64 发行件按官方 SHA-512 验证。首次 Yarn 受用户设置影响选到 `4.12.0` 并终止；后续从当次直连成果（353 件）和公开 npm 镜像（940 件）重建 1,293 件锁定下载，逐件核验锁内摘要，清单与锁前后同字节。直连安装在镜像复验后停止。[SDK 选择](https://learn.microsoft.com/en-us/dotnet/core/tools/global-json) · [.NET 官方发布清单](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/8.0/releases.json) · [Node 官方校验清单](https://nodejs.org/dist/v22.22.0/SHASUMS256.txt)

主机的三个 Host、三个静态进程、浏览器和 NuGet 路由均已结束，SQL `15473`、HTTPS `44931`、临时 NuGet `44932`、静态 `44933` 均无监听。本轮专用数据库容器已停止并保留两库文件，`docker stop` 退出 `0`，容器读回 `exited`、进程退出码 `137`。容器源备份与本地备份 SHA-256 均为 `62843c068b3445f87211b97cedbdd5dcce30bee437b22ded039f022ee1b1e521`，本地副本为 7,720,960 字节、权限 `0600`，停机后已重算。

交付后清理了三份 NuGet 重试缓存中的 13,392 个重复文件，合计逻辑长度 2,121,372,651 字节。2026-12-04 核对恢复清单和删除日志各自的归档摘要，再按原目录、保留目录和相对路径将 13,392 条记录逐一对应。保留缓存中每个副本的实读字节数和 SHA-256 均与两份记录吻合。本轮只读核验恢复来源，尚未实际写回这些文件。验收机的 `.git/verify-r5-simpletasksystem-consumer-and-maintenance-review/closeout/cleanup/handoff.md` 收录恢复命令，同目录的 `restore-manifest.json` 与 `unlink-journal.jsonl` 记录文件对应关系和实际删除项。

公开克隆可依据两个指南的差异和上述场景自备专用库与介质。验收机脱敏原件位于 `.git/verify-r5-simpletasksystem-consumer-and-maintenance-review/a/`。固定版／修订版指南 SHA-256 分别为 `6906c396824f55f01c474e4a99e01680f7b9ef732651cf4fceebc07cb6ce8837`、`0440811081007444fe2665cf6f0cbba7e02aa66bfff8bd6905edf21e303c565f`。在该目录执行 `shasum -a 256 -c receipt-manifest.sha256`；清单摘要为 `6f7de47e8156166f1651faeb10f9d2a7a9329192d9c91ab587a5eddaff403170`。四入口命令、退出与产物见 `logs/` 和 `evidence/`；页面、HTTP 和 SQL 汇总 `evidence/end-to-end-reconciliation.json` 的摘要为 `6396638334f413aaf8b367ae3df561d28cf36eb3e22cb1567853476ce1526533`。静态资产清单及资源终态分别见 `evidence/angular-production.sha256` 和 `evidence/resource-final-state.txt`。

本次独立复跑的实测范围为上述三条路径。原版 Tests 9/9、冻结 Angular Karma 14/14、可选 Identity 自然到期续期和 R5 空库新装仍使用各自的历史证据；旧 Web.Tests 的 Web.Mvc 缺口与公开 R5 TestBase 缺版本也保留原记录。本轮交付 CI 检出 `9fd75f6`，CONF-01 定向 49/49、维护工具 Python 全套 405/405，失败、错误、跳过均为零。四入口还原、浏览器业务与 SQL 恢复由本地独立复跑提供证据。[原交付验收](#simpletasksystem-r5-公开包采用) · [本轮交付 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47106062715/job/144252089569) · [样例两入口审查](../maintenance/r5-public-patch-review.md#2026-12-03-simpletasksystem-消费与维护复核)

## SimpleTaskSystem 恢复补录与升级审计

2026-12-04 从主仓 `f62ef2d`、Samples `b7f64e3f` 接续。主仓接入提交 `b96f5113db17ad377fe396bb3e91bb7f6693eaf4` 固定受验 Samples `99a2f5d0d2e158c1fcec226736dee4a975181e89`。在该 Samples 提交的干净克隆重新构建 Release，复用来自 nuget.org 的包缓存。原版 .NET 8 / ABP 9.1.0 与 .NET 10 / 公开 R5 10.5.4 分别运行 Migrator、Host。两场演练独立使用 SQL Server 2022 `16.0.4236.2`，专用 Host 均已退出，SQL 容器及卷均已回收。[从零复跑](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#恢复点后的任务补录与升级审计参数) · [A 入口与包](simpletasksystem-restore/environment.json) · [B 入口与包](simpletasksystem-upgraded-audit/environment.json)

**A · 恢复点后的任务。** 原版备份时宿主账号 `admin`（用户 1）有一条进行中任务。停写制作的 COPY_ONLY 备份通过 CHECKSUM 和 VERIFYONLY。同一库升级后保留原 28 条迁移并追加 R5 的第 29 条。独立恢复库保留原 28 条，源和目标的数据库 GUID、物理文件分别核对。首次只读清单要求更新原任务、创建新任务。经恢复库原版 Host 各执行一次，对同一账号重新登录后用 GetTasks 和 SQL 逐笔核对，第二次清单为零项。升级侧两笔任务与停写快照逐字段一致。[备份集与摘要](simpletasksystem-restore/media.json) · [补录前清单](simpletasksystem-restore/plan-before.json) · [补录后清单](simpletasksystem-restore/plan-after.json) · [脱敏 HTTP](simpletasksystem-restore/http.json)

| 标记 | 升级库 ID | 恢复库补录前 | 恢复库补录后 |
| --- | --- | --- | --- |
| `restorec357a222bf77-old` | 1 | ID 1，进行中 | ID 1，已完成，指派给用户 1 |
| `restorec357a222bf77-new` | 2 | 无记录 | ID 2，进行中，指派给用户 1 |

CreateTask 未返回 ID，两端 ID 均由标记查回。备份后的登录按库单列，升级库一次，恢复库两次。两次清单保留了各自的登录时间和任务创建时间。[升级侧终态 SQL](simpletasksystem-restore/source-final.json) · [恢复侧终态 SQL](simpletasksystem-restore/after.json)

**B · 升级库的中文审计。** 独立库 `STS_auditf325099c52de` 从 28 条迁移升级到 29 条，参数列从 `nvarchar(1024)` 扩为 `nvarchar(max)`。短标记创建审计 ID 1 在升级前后全行一致。两笔正式调用均由宿主用户 1 经授权 CreateTask 完成，服务端进入真实审计存储前均读到位于偏移 47（从零计）的汉字。GetTasks 与独立 SQL 读回的业务描述、ID、指派用户一致。[原审计行](simpletasksystem-upgraded-audit/legacy-audit.json) · [迁移后原行](simpletasksystem-upgraded-audit/retained-audit.json) · [服务端原文](simpletasksystem-upgraded-audit/server.jsonl) · [独立 SQL](simpletasksystem-upgraded-audit/audit-rows.json)

| 审计原文（UTF-16 单元） | 任务 ID／审计 ID | 业务描述单元数 | SQL 审计参数 | DATALENGTH |
| --- | --- | --- | --- | --- |
| 4096 | 3／3 | 4049 | 全文一致 | 8192 字节 |
| 4097 | 4／4 | 4050 | 原文前 4093 单元加 `...` | 8192 字节 |

正式原件重放退出 0，两笔与现场报告一致。只把超长行前缀中的“汉”改为“字”，标记、三个英文句点、字节数均相同，重放退出 1 并报告 `auditf325099c52de-4097 审计全文差异`。[现场报告](simpletasksystem-upgraded-audit/report.json) · [离线正反例](simpletasksystem-upgraded-audit/replay.json)

在固定主仓提交并初始化 Samples 后，从主仓根目录执行以下命令。末条预期退出 1。

```bash
tool=aspnetboilerplate-samples/SimpleTaskSystem/validation
a=docs/validation/simpletasksystem-restore
b=docs/validation/simpletasksystem-upgraded-audit
test "$(git rev-parse HEAD:aspnetboilerplate-samples)" = "$(git -C aspnetboilerplate-samples rev-parse HEAD)" || exit 1
(cd "$a" && shasum -a 256 -c SHA256SUMS) || exit 1
(cd "$b" && shasum -a 256 -c SHA256SUMS) || exit 1
python3 -B "$tool/reconcile.py" "$a/backup.json" "$a/source.json" "$a/before.json"
python3 -B "$tool/reconcile.py" "$a/backup.json" "$a/source-final.json" "$a/after.json"
python3 -B "$tool/audit_replay.py" "$b"
python3 -B "$tool/audit_replay.py" "$b" --sql "$b/wrong-text.json"
```

建议 SQL 演练保留按需执行。若审计存储、参数序列化或核验器继续演进，可单独评估把标准库离线重放接入 CI。现有双库十九例及双租户原件重放仍按各自范围验收。[接入推送的既有双库作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47274668459/job/144845411777)

### 查询回执核验与补录中断接续

2026-12-04，主仓 `11dba80c291e6af0424703df98046f2afaa55344` 固定受验 Samples `22fdffe9a7c68718b656bc01cfc23a3168c819b8`。本批从主仓 `2792b2b`、Samples `99a2f5d0` 接续。[样例现场与离线复跑命令](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#升级审计的查询回执与中断补录)

接入推送按相同 gitlink 通过既有双库十九例和双租户原件重放，维护回归通过 49/49、415/415。下列 A、B 现场与离线回执来自本次本地验收。[既有双库检查](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47277596074/job/144855037195) · [维护回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47277596115/job/144855037250)

**审计观察版同轮实载。** Samples `ca9eb2e9` 在 macOS ARM64、SQL Server 2022 上以 `R5Sample=true` 和 `ObserveTaskAudit=true` 联合核对 Host 实载、两笔任务和 SQL 全文。正式结果及同轮身份、正常 SQL 回放、等长错文与另一进程反例均已独立复核。[专项验收、完整对账和复跑](../maintenance/r5-sample-observed-host.md)

**A · 两笔创建后的业务查询。** 使用上节的 14 份原件及其 SHA-256 清单。基线版在响应正文保持不变时接受四种错误查询，也接受提前的查询，五次报告均与正式报告相同。修正版按 HTTP 记录位置关联两笔已成功的正式创建，核对观察版 Host、本轮升级库、方法、完整路径、筛选和状态，再用该响应中的任务对照独立 SQL。普通克隆在 macOS 禁网环境运行标准库回归，七例合计 0.293 秒。[逐例命令、耗时及完整诊断](simpletasksystem-audit-query/replay.json) · [归档 HTTP](simpletasksystem-upgraded-audit/http.json) · [归档报告](simpletasksystem-upgraded-audit/report.json)

| 输入 | 退出码 | 核验结果 |
| --- | --- | --- |
| 正式查询 | 0 | 两笔完整报告与归档逐项相同 |
| 仅改库名 | 1 | 期望 `STS_auditf325099c52de`，实际库名多出 `_other` |
| 仅改状态 | 1 | 期望 200，实际 500 |
| 仅改方法 | 1 | 期望 GET，实际 POST |
| 仅改筛选 | 1 | 期望 `State=0`，实际 `State=2` |
| 查询提前至第二次创建前 | 1 | 指出缺少两笔创建完成后的查询 |
| SQL 等长错文 | 1 | 点名 `auditf325099c52de-4097` 的审计全文差异 |

**B · 更新已提交后的中断。** 在独立 SQL Server 2022 `16.0.4236.2` 使用原版 .NET 8 / ABP 9.1.0 和 .NET 10 / 公开 R5 10.5.4。原版停写后制作并校验备份，原库同库升级，再将备份恢复至独立文件。恢复库宿主测试账号为用户 1。[备份集与摘要](simpletasksystem-interrupted-restore/media.json) · [库名、包及 Host 进程](simpletasksystem-interrupted-restore/environment.json)

| 恢复阶段 | 只读清单 | 业务现场 |
| --- | --- | --- |
| 首次登录 | 2 项，更新旧任务、创建新任务 | Host 10084 执行一次 PUT 200。结束 Host 前，独立 SQL 只读到已完成的旧任务 ID 1。 |
| 重启原版 Host 并登录 | 1 项，仅创建新任务 | Host 10412 以同一账号接手，重新读取两个库。按中间清单的来源描述和指派人创建，POST 200。 |
| 再次登录并读回 | 0 项 | GetTasks 与独立 SQL 均确认旧任务已完成、新任务进行中，均指派给用户 1。两库分别按标记查回新 ID，均为 2。 |

恢复侧整轮恰有一次 PUT 和一次 POST。升级侧在重新接手及最终核对时，两条任务均与停写快照一致。普通克隆从三组 SQL 快照复算的清单逐字节等于现场文件。原有连续补录命令在另一个专用库复跑通过。现场 Host 已退出，容器及临时构建和 SQL 工作目录已回收，正式容器挂载数为零。[中断点 SQL](simpletasksystem-interrupted-restore/update-committed.json) · [三次待办与实际写入](simpletasksystem-interrupted-restore/handoff.json) · [脱敏 HTTP](simpletasksystem-interrupted-restore/http.json) · [离线复算及资源核对](simpletasksystem-interrupted-restore/replay.json)

从已初始化 Samples 的主仓根目录重放。下列三次对账命令的输出分别与同目录 `plan-before.json`、`plan-resumed.json`、`plan-after.json` 对照。

```bash
test "$(git rev-parse HEAD:aspnetboilerplate-samples)" = "$(git -C aspnetboilerplate-samples rev-parse HEAD)" || exit 1
tool=aspnetboilerplate-samples/SimpleTaskSystem/validation
b=docs/validation/simpletasksystem-interrupted-restore
python3 -E -S -B "$tool/check_query_receipts.py" docs/validation/simpletasksystem-upgraded-audit
(cd "$b" && shasum -a 256 -c SHA256SUMS) || exit 1
python3 -B "$tool/reconcile.py" "$b/backup.json" "$b/source.json" "$b/before.json"
python3 -B "$tool/reconcile.py" "$b/backup.json" "$b/source-resumed.json" "$b/target-resumed.json"
python3 -B "$tool/reconcile.py" "$b/backup.json" "$b/source-final.json" "$b/after.json"
```

### 恢复文件与不同任务 ID 的验收结果

2026-12-04，主仓 `70779f294c39e10d99040a64fb5fc1bb2d3b890a` 固定 Samples `8740b09dfa89e9cc95dd76b5d780f7d75fc4c300`。两项验收共用运行 `restorebfaba65d7d79`、同一备份集及同一 gitlink。公开 R5 `v10.5.4` 在升级库停写后，恢复侧由 .NET 8 / ABP 9.1.0 的原版 Host 接续。SQL Server 2022 实测版本为 `16.0.4236.2`。[备份集与介质摘要](simpletasksystem-restored-task-ids/sql/media.json) · [运行入口、包与进程身份](simpletasksystem-restored-task-ids/sql/environment.json)

**A · 文件核验。** 普通克隆校验了历史 17 份 SHA-256，三次重放与原报告逐项一致。十份隔离副本覆盖恢复库空清单、恢复库缺日志、升级库缺数据、备份缺数据或日志、逻辑名或类型不符、路径字段缺失、空白路径及跨库路径重合。每份副本命中预期诊断，退出 `1`，标准输出为零字节。本轮 18 份 SQL 和运行原件摘要全部吻合。首次、接续及终态都对上备份中的两个逻辑文件和各自的 `ROWS`、`LOG` 类型，两库使用不同的物理路径。三份现场清单与普通克隆的输出逐字节一致。[逐例诊断与两库文件路径](simpletasksystem-restored-task-ids/file-evidence.json) · [本轮 18 份原件清单](simpletasksystem-restored-task-ids/sql/SHA256SUMS)

**B · 业务接续。** 核实恢复库身份后，自增计数由 1 调至 3，前后均只有备份中的一条任务，行内容相同。恢复侧第一次由 PID `56541` 执行一次 PUT 200。独立 SQL 此时只读到已完成的旧任务。该 Host 结束后，PID `56781` 以同一账号重新登录，根据两库新快照仅执行一次 POST 200。创建后再次登录，GetTasks 按标记查得的两个 ID 与本库独立 SQL 相同。升级库两条任务从停写至终态保持原值。[自增准备前后](simpletasksystem-restored-task-ids/sql/id-gap.json) · [更新提交读数](simpletasksystem-restored-task-ids/sql/update-committed.json) · [脱敏 HTTP](simpletasksystem-restored-task-ids/sql/http.json)

| 任务标记 | 备份 ID | 升级库 ID | 恢复库 ID | 两库终态及指派人 |
| --- | --- | --- | --- | --- |
| `restorebfaba65d7d79-old` | 1 | 1 | 1 | 已完成（2），用户 1 |
| `restorebfaba65d7d79-new` | — | 2 | 4 | 进行中（1），用户 1 |

三阶段待办数为 **2 → 1 → 0**。现场结束后，四个 Host、两个 Migrator 均已退出，专用容器已移除，容器挂载数为 0，本轮 SQL、构建及克隆临时目录已回收。[首次清单](simpletasksystem-restored-task-ids/sql/plan-before.json) · [接续清单](simpletasksystem-restored-task-ids/sql/plan-resumed.json) · [终态清单](simpletasksystem-restored-task-ids/sql/plan-after.json) · [两个实际 ID 对](simpletasksystem-restored-task-ids/sql/task-ids.json) · [业务验收及资源回收](simpletasksystem-restored-task-ids/business.json)

**归档与 CI。** 2026-12-04 回读 GitHub Actions，接入提交 `70779f2` 的作业检出了固定的 Samples，既有十九例、双租户重放和查询七例全部通过。归档提交 `772bbd4` 固定同一 gitlink，维护回归 CONF-01 为 49/49，全套为 415/415，失败、错误和跳过均为零。A、B 的验收依据是上面的 SQL 现场原件和离线复算。[接入离线作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47284110474/job/144876523146) · [归档维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47284458978/job/144877670492)

**复跑时先核对归档清单。** 在临时副本中同时移除 `task-ids.json` 和它的摘要行，单独运行 `check_restore_files.py` 仍退出 0，报告 17 份文件。它按传入清单校验摘要，三阶段对账只读取其中的快照和任务清单。下面的命令先比对归档提交中的两份 `SHA256SUMS`，再验证文件内容。历史批次应报告 17 份，本轮应报告 18 份，两者均应得到 2 → 1 → 0 和十个预期拒绝结果。

**复跑历史版本。** 在专用于历史复验的干净主仓克隆根目录执行以下命令。主仓 `772bbd4` 固定 Samples `8740b09d`。复跑当前版本请直接使用[主仓恢复核验入口](#恢复证据离线-ci-与创建后中断接续)。SQL 现场的构建与运行开关见 [Samples 复跑说明](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#恢复文件核验与不同任务-id)。

```bash
(
  set -eu
  git switch --detach 772bbd4
  git submodule update --init -- aspnetboilerplate-samples
  test "$(git rev-parse 772bbd4:aspnetboilerplate-samples)" = "$(git -C aspnetboilerplate-samples rev-parse HEAD)"
  historical=docs/validation/simpletasksystem-interrupted-restore
  current=docs/validation/simpletasksystem-restored-task-ids/sql
  git diff --exit-code 772bbd4 -- "$historical/SHA256SUMS" "$current/SHA256SUMS"
  check=aspnetboilerplate-samples/SimpleTaskSystem/validation/check_restore_files.py
  python3 -E -S -B "$check" "$historical"
  python3 -E -S -B "$check" "$current"
)
```

### 恢复证据离线 CI 与创建后中断接续

**离线 CI。** 2026-12-04，普通克隆、真实 `main` 推送和手动作业均验收主仓 `336f687ca0333b0446b1d29da3b21886e14e3067`，事件 SHA 与主仓 HEAD 相符，gitlink 与 Samples HEAD 均为 `8740b09dfa89e9cc95dd76b5d780f7d75fc4c300`。三次五项全部执行并通过。[普通克隆摘要](simpletasksystem-restore-ci/local-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47287515247/job/144887665138) · [推送摘要](simpletasksystem-restore-ci/push-summary.txt) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47287519576/job/144887683326) · [手动摘要](simpletasksystem-restore-ci/manual-summary.txt)

| 工作流步骤 | 三次共同结果 |
| --- | --- |
| 双库及审计十九例 | 4＋3＋6＋6，各例通过一次 |
| 双租户重放 | 13 份原件、四笔调用、错归属诊断通过 |
| 查询七例 | 14 份原件，七个具名结果符合预期 |
| 恢复文件核验 | 两批冻结成员及摘要分别为 17/17、18/18。每批三阶段待办 2 → 1 → 0，输出逐字节一致。十个具名文件反例各执行一次，均命中诊断、退出 1、标准输出为空。 |
| 恢复业务核验 | 从 `restorebfaba65d7d79` 的备份、自增、SQL 和 HTTP 原件得出 1 → 1、2 → 4，自增计数 1 → 3。恢复侧一次 PUT 200、一次 POST 200，最终新会话读回与 SQL 相符，升级侧任务保持停写读数。 |

普通克隆的隔离副本中，变更一个字节或同时删除 `task-ids.json` 及其清单行，都在启动业务重放前点名该文件。把归档的新 ID 从 4 改成 5 或移除最终 GetTasks 时，同一个业务判定函数分别指出标记及 ID 差异、缺少最终查询，均退出 1。另对工作流五项逐一注入失败，每轮其余四项全部通过，汇总退出 1。事件 SHA 不符时，摘要列出五项均未执行。接入推送的维护回归通过 49/49、415/415。[四个反例](simpletasksystem-restore-ci/counterexamples.json) · [七轮工作流退出码](simpletasksystem-restore-ci/local-workflow.json) · [维护回归](simpletasksystem-restore-ci/maintenance.txt)

**复跑当前版本。** 在干净主仓克隆根目录执行以下命令，按当前主仓提交初始化 Samples。归档版本 `22bdf03` 对应 Samples `ca9eb2e9`。前两条 Python 命令分别核验文件与业务原件，最后一条在临时副本复跑反例。三个既有业务命令见[查询七例托管验收](#simpletasksystem-查询七例托管验收)。

```bash
(
  set -eu
  git submodule update --init -- aspnetboilerplate-samples
  python3 -E -S -B eng/replay_r5_restore.py files
  python3 -E -S -B eng/replay_r5_restore.py business
  python3 -E -S -B eng/check_r5_restore_counterexamples.py
)
```

**创建后中断。** 现场独立使用 Samples `ca9eb2e994be69e8c059b85204e5412cf28227be`，主仓 `3f6da90e9c91869c187f89df194545f57ffbda81` 固定同一 gitlink。SQL Server 2022 `16.0.4236.2` 运行标记为 `restore156a53b9e2ff`。原版 .NET 8 / ABP 9.1.0、公开 R5 v10.5.4 的 Host 和 Migrator 均由同一候选构建。[备份集及校验结果](simpletasksystem-after-create/sql/media.json) · [包、入口与进程身份](simpletasksystem-after-create/sql/environment.json)

| 恢复侧原版 Host | 新快照待办 | 任务写尝试 | 独立读数 |
| --- | ---: | --- | --- |
| 更新，PID 10772 | 2 | 一次 PUT 200 | 只读到已完成的旧行，ID 1 |
| 创建，PID 10952 | 1 | 一次 POST 200 | 新标记恰有一行，ID 2。向接续方交付确认及创建后业务查询之前结束 Host。 |
| 重启接续，PID 11187 | 0 | 0 次 | 同一账号重新登录，重读两库。GetTasks 与独立 SQL 对上旧 ID 1、新 ID 2，两个标记各一行，描述、状态和指派人一致。 |

终态再次对账为零。升级侧任务与停写快照一致。普通克隆核对 21 份原件及四份清单，并复算发送尝试、HTTP 次序和两侧 ID。连续补录、更新后中断、不同 ID 三种原命令另行通过。五个现场 Host 均已退出，专用容器已移除、挂载数为零，本轮临时目录已回收。[发送前的两笔尝试](simpletasksystem-after-create/sql/task-attempts.json) · [脱敏 HTTP](simpletasksystem-after-create/sql/http.json) · [创建中断点 SQL](simpletasksystem-after-create/sql/create-committed.json) · [第三段零待办清单](simpletasksystem-after-create/sql/plan-after-create.json) · [离线分支、现场与资源回收](simpletasksystem-after-create/acceptance.json)

从已接入创建后中断提交的主仓根目录运行以下命令。第一条验证现场共用分支在历史终态及中间快照上分别写零次、仅创建一次。第二组重放本轮原件。新建 SQL 现场的构建和运行命令见 [Samples 指南](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#创建已提交后重启接续)。

```bash
test "$(git rev-parse HEAD:aspnetboilerplate-samples)" = "$(git -C aspnetboilerplate-samples rev-parse HEAD)" || exit 1
check=aspnetboilerplate-samples/SimpleTaskSystem/validation/check_create_handoff.py
python3 -E -S -B "$check" branch docs/validation/simpletasksystem-restored-task-ids/sql
sql=docs/validation/simpletasksystem-after-create/sql
(cd "$sql" && shasum -a 256 -c SHA256SUMS) && python3 -E -S -B "$check" receipt "$sql"
```

### 第三批创建后中断原件的离线验收

2026-12-04，主仓 `70226ad` 接入第六项检查。受验提交 `55534792c74832406fa6482fede97135555f33ef` 只新增第三批目录的 `offline-acceptance.json`，触发真实 `main` 推送作业。该提交的普通克隆及两次托管作业均核对主仓 HEAD、gitlink 和实际 Samples HEAD。两个托管事件 SHA 均等于 `5553479` 的完整提交，固定 Samples 为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。[触发路径和两仓身份](simpletasksystem-create-handoff-ci/hosted.json) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47291523956/job/144900826816) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47291529849/job/144900850432)

**第三批原件。** 正式入口以主仓 `3f6da90` 固定的 21 个成员和清单 SHA-256 `4da2e6d83ac0befd876a00a043502943473917a619bc8af15184fba875e3b3ef` 核对文件。不同 ID 批次的 18 份原件核准后，Samples 的 `branch` 从终态和接续快照分别得出零次写调用、仅一次创建。`receipt` 从第三批原件重放 `restore156a53b9e2ff`，四次待办为 **2 → 1 → 0 → 0**，第三段写尝试为零，整轮恢复侧一次 PUT 200、一次 POST 200。创建提交点和最终读回的新 ID 均为 2，旧 ID 为 1。最终 GetTasks 与 SQL 对上两条任务，升级侧维持停写快照。文件数、两份实际输出与 `acceptance.json` 的 `verifiedFiles`、`branchChecks`、`ordinaryClone` 逐项一致。[冻结清单](simpletasksystem-after-create/sql/SHA256SUMS) · [现场归档](simpletasksystem-after-create/acceptance.json) · [离线验收汇总](simpletasksystem-after-create/offline-acceptance.json)

**六项 CI。** 普通克隆、推送和手动作业均通过十九例、双租户重放、查询七例、前两批恢复文件、不同 ID 业务核验及创建后接续。前两批各验 17、18 份原件，各有三份逐字节一致的清单及十个文件反例。下表七个恢复反例在三次验收中均各执行一次，子命令退出 1，各次原始摘要保留实际诊断。[普通克隆摘要](simpletasksystem-create-handoff-ci/local-summary.txt) · [推送摘要](simpletasksystem-create-handoff-ci/push-summary.txt) · [手动摘要](simpletasksystem-create-handoff-ci/manual-summary.txt)

| 隔离反例 | 实际拒绝依据 |
| --- | --- |
| 单字节变更 | 不同 ID 批次的 `task-ids.json` 摘要不符 |
| 原件及摘要行同时缺失 | 冻结成员中缺少 `task-ids.json` |
| 新任务 ID 错置 | 同一标记的恢复侧 ID 在 SQL 为 4，在副本映射中为 5 |
| 缺少最终 GetTasks | 缺少创建后最终新会话的查询回执 |
| 第三批缺少 handoff.json 及摘要行 | 点名缺少 `handoff.json`，重放子进程启动数为零 |
| 第三段多一次写尝试 | 仅向 `task-attempts.json` 添加第三段发送记录，Samples 的 `receipt` 报告恢复侧发送尝试或写入回执数不符 |
| 汇总错报第三段尝试数 | 21 份原件完好，现场汇总 `acceptance.json` 的 `ordinaryClone.resumeAttempts` 重算为 0、归档副本为 1 |

在隔离克隆仅改坏第三批汇总、漏跑多写反例、或让多写反例意外退出 0 时，这三轮的其余五项均完成并通过，最终检查各退出 1。公共输入的事件 SHA 不符时，六项均标为未执行，最终检查退出 1。维护回归本地与托管均通过 49/49、415/415。[隔离步骤、诊断及最终退出码](simpletasksystem-create-handoff-ci/local-workflow.json) · [维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47291524000/job/144900826571)

在已初始化 Samples 的普通主仓克隆根目录执行以下命令。命令从归档读取输入，反例只修改临时副本。其余五项的复跑入口见[上一批样例指南](#恢复证据离线-ci-与创建后中断接续)。

```bash
python3 -E -S -B eng/replay_r5_restore.py handoff
python3 -E -S -B eng/check_r5_restore_counterexamples.py
```

公开离线回执 `offline-acceptance.json` 另存了采集时的完整输出。主仓 `56ff102` 的原件可复算一致。只改这份公开回执时，归档版本的 `handoff` 仍输出重算值并退出 0。[两份汇总的范围与临时副本复现](simpletasksystem-create-handoff-ci/offline-report-review.md)

#### 创建后中断公开回执的完整比对

在含公开回执且已初始化固定 Samples 的普通克隆，运行上方的 `handoff` 和反例命令。`handoff` 从 21 份创建后中断原件和 18 份分支输入重算一次，核对现场 `acceptance.json` 的 `verifiedFiles`、`branchChecks`、`ordinaryClone`，再核对公开 `offline-acceptance.json` 的整个 `result`，包含两批清单的摘要。公开回执的采集提交为 `70226ad`。[现场汇总](simpletasksystem-after-create/acceptance.json) · [公开回执](simpletasksystem-after-create/offline-acceptance.json)

原件退出 0，标准输出与基线逐字节一致（1357 字节）。单改公开回执的第三段写尝试数，命令退出 1、标准输出为空，标准错误为 `offline-acceptance.json result.ordinaryClone.resumeAttempts 不符，重算 0，归档 1`。缺文件、无效 JSON、缺少 `result`、缺字段、多字段、布尔值替代数值和数组倒序也分别被拒绝。调整对象键序及空白后仍输出相同结果。[十组输入、退出码及诊断](simpletasksystem-create-handoff-ci/offline-report/fields.json)

2026-12-04，普通克隆、真实 `main` 推送和手动作业均通过六项检查。托管事件 SHA 与主仓 HEAD 均为 `491871bbad61764cd5e49ae57dbf3bdc2042c27f`，Samples gitlink 与子仓 HEAD 均为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。三份摘要逐项对上十九个用例、双租户原件重放、查询七例、两批恢复文件、不同 ID 的业务接续和创建后接续。第六项重算的待办为 2 → 1 → 0 → 0，接续阶段零次写尝试，整轮各一次 PUT 200 和 POST 200。[普通克隆摘要](simpletasksystem-create-handoff-ci/offline-report/local-summary.txt) · [推送摘要](simpletasksystem-create-handoff-ci/offline-report/push-summary.txt) · [手动摘要](simpletasksystem-create-handoff-ci/offline-report/manual-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47295361536/job/144913467797) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47295365818/job/144913485648)

八个反例在三处均各执行一次。现场汇总错值的诊断指向 `acceptance.json ordinaryClone.resumeAttempts`，公开回执错值的诊断指向 `offline-acceptance.json result.ordinaryClone.resumeAttempts`。隔离克隆分别只改公开回执、删去新增反例的调用、让新增反例意外退出 0，三轮其余五项均通过，第六项均失败，最终检查均退出 1。[两次托管身份及反例清单](simpletasksystem-create-handoff-ci/offline-report/hosted.json) · [隔离输入、逐步退出码与诊断](simpletasksystem-create-handoff-ci/offline-report/local-workflow.json)

#### 创建后中断两份汇总的数值精度

在 `828c08e`、Samples `ca9eb2e9` 上，两份汇总各有一次将 `2.0000000000000001` 当成 `2` 而通过的记录。[修复前的八次复现](simpletasksystem-create-handoff-ci/number-precision-review.md)

受验主仓为 `abc156e7fba0885adaa57375499b843ff63c84c9`，Samples gitlink 与实取 HEAD 均为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。从已初始化固定 Samples 的主仓根目录执行 `python3 -E -S -B eng/replay_r5_restore.py handoff`。分别把现场与公开汇总中的 `committedNewId` 写为 `2`、`2.0`、`2e0`，六次退出 0，输出均与冻结基线逐字节相同（1357 字节，SHA-256 为 `0cfdf774392212f4db3423173097cbf065259020ba9a62727ebfd2b881975952`）。原有十组字段输入的退出码、输出和诊断均与上一批一致。[十八组输入、逐例诊断和输出摘要](simpletasksystem-create-handoff-ci/number-precision/fields.json)

仅将其中一份副本的该数字文本改为 `2.0000000000000001`，两轮均退出 1、标准输出为空。现场汇总报告 `acceptance.json ordinaryClone.committedNewId 不符，重算 2，归档 2.0000000000000001`。公开回执报告 `offline-acceptance.json result.ordinaryClone.committedNewId 不符，重算 2，归档 2.0000000000000001`。

在同一普通克隆执行 `python3 -E -S -B eng/check_r5_restore_counterexamples.py`。2026-12-04，普通克隆、真实推送与手动作业均通过六项检查。第六项的十个具名反例各运行一次，均退出 1 并命中预期诊断。两次托管事件 SHA 均等于检出的主仓 HEAD，Samples HEAD 均等于 gitlink。[普通克隆摘要](simpletasksystem-create-handoff-ci/number-precision/local-summary.txt) · [推送摘要](simpletasksystem-create-handoff-ci/number-precision/push-summary.txt) · [手动摘要](simpletasksystem-create-handoff-ci/number-precision/manual-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47298701669/job/144924529737) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47298706539/job/144924552801)

在隔离克隆分别只改坏现场汇总和公开回执。另两轮分别删去公开回执精度反例的调用、将该反例的输入改为等值的 `2.0`。四轮使用工作流的实际命令，其余五项均通过，第六项失败，最终检查均退出 1。[隔离输入、步骤退出码及诊断](simpletasksystem-create-handoff-ci/number-precision/local-workflow.json) · [两次托管身份与十例明细](simpletasksystem-create-handoff-ci/number-precision/hosted.json)

#### 创建后中断的六个等值数值正例

在初始化固定 Samples 的普通主仓克隆根目录运行 `python3 -E -S -B eng/check_r5_restore_equivalent_numbers.py`。命令在临时副本中分别重放两份汇总的 `2`、`2.0`、`2e0`。六次均退出 0，标准输出逐字节匹配历史摘要中的 1,357 字节（SHA-256 为 `0cfdf774392212f4db3423173097cbf065259020ba9a62727ebfd2b881975952`）。[冻结输出](simpletasksystem-create-handoff-ci/number-precision/local-summary.txt)

在隔离克隆模拟误拒等值小数后，两个整数正例通过，两份汇总的 `2.0` 和 `2e0` 均退出 1。入口列全六例并退出 1。漏跑、用重复组合替代，以及保持 1,357 字节但改变输出缩进，也分别使入口退出 1。[修复前的隔离复核](simpletasksystem-create-handoff-ci/equivalent-number-coverage.md)

2026-12-04，普通克隆、真实推送和手动作业均通过六项检查。两次事件 SHA 与主仓 HEAD 均为 `9cf74c0d8bd17e20ff7f2bd789fb2a340bd98eda`，gitlink 与 Samples HEAD 均为 `ca9eb2e994be69e8c059b85204e5412cf28227be`。三处摘要的第六项分别列出原件重放、六个等值正例和十个具名反例，逐例结果一致。[普通克隆摘要](simpletasksystem-create-handoff-ci/equivalent-numbers/normal-summary.txt) · [推送摘要](simpletasksystem-create-handoff-ci/equivalent-numbers/push-summary.txt) · [手动摘要](simpletasksystem-create-handoff-ci/equivalent-numbers/manual-summary.txt) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47302496648/job/144937258935) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47302501731/job/144937289500)

在同一提交的隔离克隆执行工作流的实际命令。比较器误拒小数时，正例入口列出的四个失败均能定位到文件及输入写法。原件、十个反例和其余五项通过，第六项失败，最终检查退出 1。单独令公共输入的事件 SHA 不符时，六项均显示跳过。[隔离作业摘要](simpletasksystem-create-handoff-ci/equivalent-numbers/reject-summary.txt) · [正例清单、字节差异及失败传播](simpletasksystem-create-handoff-ci/equivalent-numbers/isolation.json) · [托管身份与逐例结果](simpletasksystem-create-handoff-ci/equivalent-numbers/hosted.json)

### SimpleTaskSystem 查询七例托管验收

2026-12-04，主仓 `e3d71504ea14403d83b976050f42fe01700fd97a` 接入 Samples `0c20b1f7aa8e2a527a2b9bdd46b0b76ce1c81d7b`。普通克隆、真实 `main` 推送和同一提交的手动运行均核对了主仓 HEAD、gitlink 和实际 Samples HEAD。两次托管事件 SHA 均等于检出的主仓 HEAD。[自动推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47280663309/job/144865184979) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47280668340/job/144865207113)

在作业摘要或“记录输入、十九例、双租户重放与查询七例”步骤查看三项结果。十九例按四组列出 4、3、6、6 个用例。双租户重放校验 13 份原件、四笔正常结果及错归属诊断。查询七例输出 JSON，其中 `verifiedFiles` 为 14，`manifestSha256` 对应归档清单，`cases` 列出实际名称、子命令退出码、诊断及耗时。[普通克隆摘要](simpletasksystem-query-ci/local-summary.txt) · [推送摘要](simpletasksystem-query-ci/push-summary.txt) · [手动摘要](simpletasksystem-query-ci/manual-summary.txt) · [14 份原件清单](simpletasksystem-upgraded-audit/SHA256SUMS)

| 查询用例 | 子命令退出码 | 两次托管验收的判据 |
| --- | --- | --- |
| 归档两笔 | 0 | 两笔完整报告逐项等于归档 |
| 错误数据库 | 1 | 点名期望及实际库名 |
| HTTP 500 | 1 | 期望 200，实际 500 |
| 错误方法 | 1 | 期望 GET，实际 POST |
| 错误筛选 | 1 | 期望 State=0，实际 State=2 |
| 提前读回 | 1 | 查询早于两笔正式创建完成 |
| SQL 等长错文 | 1 | 指出超长标记和审计全文差异 |

每例各完成一次，七例总入口退出 0。在两个独立副本中移除“错误方法”、用第二次“HTTP 500”执行替代它，旧版 `22fdffe9` 都退出 0。交付版两轮均退出 1。后一轮同时报告“缺少 错误方法”和“重复 HTTP 500（2 次）”。[逐名完整性与隔离回执](simpletasksystem-query-ci/coverage.json)

在隔离克隆仅将 `http.json` 的一个空格换成制表符，JSON 正文值相同。七例步骤点名该文件 SHA-256 不符，退出 1。独立跟踪同一输入的业务重放进程启动数为 0，正常输入为 7。十九例和双租户重放通过，最终检查退出 1。分别使十九例或双租户重放失败时，其余两项也都执行并通过。事件 SHA 不匹配时三项均跳过，摘要逐项标为未执行。[单字节损坏摘要](simpletasksystem-query-ci/one-byte-summary.txt) · [各步骤退出与最终检查](simpletasksystem-query-ci/local.json)

从已初始化固定 Samples 的主仓根目录执行以下命令可复跑三个业务步骤。工作流支持 `workflow_dispatch` 和所列路径在 `main` 上的推送，升级审计原件目录中的 `SHA256SUMS` 也在触发范围内。恢复补录的 SQL 演练继续按需执行。[工作流](../../.github/workflows/verify-r5-db-offline.yml) · [恢复演练](#查询回执核验与补录中断接续)

```bash
test "$(git rev-parse HEAD:aspnetboilerplate-samples)" = "$(git -C aspnetboilerplate-samples rev-parse HEAD)" || exit 1
(cd aspnetboilerplate-samples/MultipleDbContextEfCoreDemo && python3 -B ../../eng/r5_db_offline.py)
python3 -B eng/replay_r5_tenant_audit.py
python3 -E -S -B aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py \
  docs/validation/simpletasksystem-upgraded-audit
```

## SimpleTaskSystem Identity 会话续期实测

2026-12-01，在 macOS ARM64 用样例 Web.Host、ASP.NET Core `8.0.22`、独立 SQL Server 2022 样例库和 Chrome for Testing `158.0.8127.88` 复验。输入为 Samples `e53d6089` 加已验收的 Angular 19 工作树及本轮续期改动。两侧分别实际安装和构建，验证浏览器收到的主脚本和资源脚本与对应构建一致。[样例配置](../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#登录与续期) · [双包封存身份](../maintenance/r5-angular19-package-pair.md#固定输入) · [归档提案](../../openspec/changes/archive/2026-12-01-add-sample-identity-session-refresh/proposal.md)

| 包来源 | 登录与任务 | 访问令牌到期后 | 退出 |
| --- | --- | --- | --- |
| 公开冻结锁，构建 `a50c7d2e13450c1f` | HTTP 200，创建并查询指派给当前账号的任务 | 原 Bearer 查询 401，续期 200，新 Bearer 重试一次 200，返回原任务 | HTTP 204，已撤销的票据续期返回 401 |
| 封存双包，构建 `4a40d50ad850ef0e` | HTTP 200，创建并查询指派给当前账号的任务 | 原 Bearer 查询 401，续期 200，新 Bearer 重试一次 200，返回原任务 | HTTP 204，已撤销的票据续期返回 401 |

两侧关闭会话功能时，登录与任务查询仍为 200，登录不发会话 cookie，Angular 无续期请求。启用时，两侧拒绝错误来源、缺标记、错租户、仅凭过期 Bearer 的续期以及仅带 cookie 的任务请求。两侧还实测普通会话重载、Host 单侧关闭后的本地退出。普通会话重载时，过期访问令牌仍存于浏览器会话 cookie，Host 返回匿名配置，Angular 续期并重新取得同账号配置和原任务。Host 单侧关闭时，退出 404 后仅清理浏览器凭据。封存侧额外验证记住登录的 JWT 自然到期后重新加载能恢复任务，以及普通会话在绝对截止后拒绝续期。

两侧 Karma 各 14/14，含续期 HTTP、网络、超时及凭据写入失败的脱敏诊断，以及退出 404、网络错误和 HTTP 503 的不同处理。后端代码及 Host 构建摘要一致，复用原 `SimpleTaskSystem.Tests.csproj` 的 9/9。该结果覆盖安全戳撤销、停用账号及租户和锁定账号。样例的 `SimpleTaskSystem.Web.Tests.csproj` 位于解决方案外，本轮未运行。

验收机保留初次回执，新构建、定向回执和退出码位于 `.git/r5-auth-refresh/sample-identity-20261201/review-fix/`。样例将续期错误映射为固定扩展接口的 `false`，上述定向用例验证样例如何处理失败。AUTH-02 的 Observable 报错输入和双请求共享失败跨轮观测仍按该基线登记，四组实包回执为 0/4。[AUTH-02 回执](../maintenance/r5-angular19-auth-refresh.md#尚缺的完整回执)

## SimpleTaskSystem 自然到期证据采集与离线复核

公开锁和封存双包各用新构建、独立 Chrome 上下文、真实 Web.Host 和隔离 SQL Server 实跑一次。登录后，Chrome 页面先读到两个验收任务中的活动任务。原访问令牌自然到期后，页面切换到全部任务，只发起一次新的只读操作。原请求返回 HTTP 401，Identity 续期一次并返回 HTTP 200 及 `true`，同一查询用新 Bearer 重试一次并返回 HTTP 200。两侧页面都显示同账号的活动和已完成任务，原查询订阅均直接发出一次 `complete`。数据库读回的任务与预置一致，浏览器实际收到的主脚本和全局脚本与本轮 production 构建一致。两轮各自的浏览器、静态服务、Web.Host、SQL 容器和临时目录均已回收。

| 包来源 | 正式运行 | 同次日志登记的原件 SHA-256 |
| --- | --- | --- |
| 公开冻结锁 | `20261201T021348Z-edf7ebaf` | `e81bb2eef1b8ea36046d06235512b3496eadd1a465ff590e9302d2f9e2bd9c53` |
| 封存双包 | `20261201T022516Z-3827c6b5` | `85fbc5275781ec7da146564a9f163f6c8cb86bff61cf0d22a2fdd7574b70d9da` |

### 复跑采集

在主仓根目录运行。准备 Node.js `22.22.0`、Yarn Classic `1.22.22` 的 `bin/yarn.js`、能构建 .NET 8 的 SDK、包含 `Microsoft.NETCore.App` 与 `Microsoft.AspNetCore.App 8.0.22` 的运行时、安装 Playwright `1.59.0` 的 Python、已登记的 macOS ARM64 Chrome for Testing `158.0.8127.88`、OpenSSL 和可运行 Linux AMD64 容器的 Docker。Docker 须已有镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`。从 npm 登记准备公开归档，分别保存为 `abp-ng2-module-12.1.0.tgz` 和 `abp-web-resources-6.1.0.tgz`。入口核对样例冻结锁后安装，再逐包核对归档摘要、锁内完整性和已安装的包本体文件。[适配器公开归档](https://registry.npmjs.org/abp-ng2-module/-/abp-ng2-module-12.1.0.tgz) · [资源包公开归档](https://registry.npmjs.org/abp-web-resources/-/abp-web-resources-6.1.0.tgz)

将环境变量设为上述工具绝对路径及归档目录。采集器用原工作树实际文件建立会自动删除的临时源目录，使用空 Yarn 缓存冻结安装并执行 production 构建。启动专用环回 HTTPS 静态站和 Web.Host、专用 SQL Server、临时 Chrome 上下文。Web.Host 将运行主目录和数据保护文件留在本次临时目录。访问令牌测试时长 15 秒，页面等真实凭据到期后才操作，待观察区间结束后回收资源。原件包含请求标记、顺序、状态、计数、布尔观察和资源状态。执行失败时保留已取得的读数和阶段。采集退出 0 表示运行到观察截止，证据链结论由离线入口给出。子进程的输出和 stderr 原文留在内存或丢弃，执行记录只保留批准字段。

```sh
"$PLAYWRIGHT_PYTHON" -B eng/r5_sample_auth_refresh_capture.py \
  --output .git/sample-auth-refresh-runs \
  --node "$NODE22" --yarn "$YARN_CLASSIC_JS" \
  --sdk "$DOTNET_SDK" --runtime "$DOTNET8_RUNTIME" \
  --chrome "$CHROME_FOR_TESTING" --archives "$PUBLIC_ARCHIVES"
```

封存侧使用样例历史冷装保留的 `package.json` 和 `yarn.lock`。验收机的样例封存输入位于 `.git/r5-auth-refresh/sample-identity-20261201/inputs/pair/`，两个封存归档位于同一证据根的 `inputs/archives/`。用这两个目录的绝对路径设置 `SAMPLE_PAIR_INPUTS` 和 `SEALED_ARCHIVES`。采集器把两份封存归档分别复制到本轮安装目录的相邻 `archives/`，按 manifest 和锁中的 `file:../archives/` 定位，以空缓存冻结安装。逐包核对锁内 SHA-1、已登记的归档 SHA-256、独立计算的 SHA-512 SRI 和实装文件。样例封存锁的 SHA-256 为 `c973ec25e9ad068694a802741671e29a726559028e8c0bbe7c6fe93c21886619`，安装和构建后均一致。相对样例公开锁，其余 1294 条锁记录一致。封存适配器和资源包分别核对 25 和 42 个实装文件。[样例冷装背景](#simpletasksystem-identity-会话续期实测) · [两份封存归档及摘要](../maintenance/r5-angular19-package-pair.md#固定输入)

普通克隆需另行取得封存侧这四个输入文件。可从下文封存运行目录取两份冻结文件及两份归档，按上述目录参数传入。已核对该目录的四份文件摘要均与采集器要求一致，交付复验的执行范围为离线重放。[封存运行目录](#独立复核本轮原件)

```sh
"$PLAYWRIGHT_PYTHON" -B eng/r5_sample_auth_refresh_capture.py \
  --side pair --pair-inputs "$SAMPLE_PAIR_INPUTS" \
  --output .git/sample-auth-refresh-runs \
  --node "$NODE22" --yarn "$YARN_CLASSIC_JS" \
  --sdk "$DOTNET_SDK" --runtime "$DOTNET8_RUNTIME" \
  --chrome "$CHROME_FOR_TESTING" --archives "$SEALED_ARCHIVES"
```

### 独立复核本轮原件

每侧以各自的运行目录单独复核。若在另一台机器上复核，用该侧完整的运行目录替换下方的 `run` 路径。离线入口只使用 Python 标准库和本地回执文件，从同次 `run.log.json` 读取预期 SHA-256 和运行编号，先核对 `original.json` 原字节，再核对两仓候选、冻结安装、production 构建、Chrome 页面实际收到的主脚本和全局脚本、业务与资源终态。完整通过退出 0，缺证或失配退出 2。

```sh
run=.git/r5-auth-refresh/sample-evidence-implementation-20261201/public-fix/runs/20261201T021348Z-edf7ebaf
python3 -E -S -B eng/r5_sample_auth_refresh_evidence.py --side public \
  --report "$run/original.json" --log "$run/run.log.json"

run=.git/r5-auth-refresh/sample-evidence-implementation-20261201/pair/runs/20261201T022516Z-3827c6b5
python3 -E -S -B eng/r5_sample_auth_refresh_evidence.py --side pair \
  --report "$run/original.json" --log "$run/run.log.json"
```

分别核对输出的 `retryHttpStatus: 200`、`pageShowsExpectedTasks: true`、`callerTerminal: "complete"`。原件的 `observation.events` 保存实际关联和原订阅通知，`observation.receivedScripts` 保存浏览器实收字节摘要，`production.json` 保存同轮产物摘要。`candidate.json` 保存主仓和 Samples 的完整 HEAD、gitlink、工作树候选及实际使用文件。两仓已跟踪文件的差异和本轮采集或构建使用的未跟踪源码副本随回执保存。未跟踪源码位于 `untracked-sources/`，复核时按候选清单逐个核对摘要。缺少请求或续期因果证据时，离线结果标为 `incomplete`，并保留直接观察到的调用方终态。

两次正式浏览器采集均发生在交付前。主仓起点为 `36c65b669825fb41315b82492f9ce7183bea104f`，Samples HEAD 与主仓 gitlink 均为 `e53d60895d354eb066c39d73c9e38c0c133fc69b`，各轮实际工作树输入见对应的 `candidate.json`。候选验收时，维护 Python 全套 387/387，OpenSpec 严格校验 19/19。

样例正常操作未观察到两类共享失败及同实例跨轮复原，样例的续期运行故障仍交付 `false`。AUTH-02 活动任务为 2/4，两侧共享失败回执为 0/4，历史 `live-scope` 离线重放仍退出 2。[AUTH-02 回执](../maintenance/r5-angular19-auth-refresh.md#尚缺的完整回执)

### 样例离线核验器随仓回归

五例随主仓 `e27bb77` 交付，纳入维护工具 Python 全套 396/396，零跳过。[交付提交的维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46577435893)

**构造回归。** 普通克隆运行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 即可自动发现五例。测试在临时目录构造公开侧回执、独立运行日志、最小冻结锁和微型归档，仅在测试作用域绑定构造输入的摘要，执行正式离线入口。通过例核对重试 HTTP 200、页面任务与原订阅完成，四个反例各自核对拒绝结果与原因。错侧、实收脚本与构建错配、原订阅终态缺失三例的原件 SHA-256 均先通过核对。以 `1b680327` 独立克隆并叠加本包候选，未初始化子模块且无验收机记录，定向 5/5、CONF-01 49/49、维护 Python 全套 388/388，均退出 `0` 且零跳过。含 AUTH-02 候选的工作树全套为 392/392。[随仓用例](../../eng/tests/test_r5_sample_auth_refresh_evidence.py)

**真实原件复核。** 本轮按上方命令分别用公开侧和封存侧各自的原件及同次运行日志独立重放。两侧均退出 `0`，确认正式包身份、重试 HTTP 200、页面任务、原订阅 `complete` 与资源释放。随仓构造用例用于回归离线判定，样例覆盖仍以两侧真实原件为准。[本轮原件复核命令](#独立复核本轮原件)

### 样例交付与复核

2026-12-01，Samples `master` 交付 `128c1ffa785b929fc61f710f8f6f01b25802084c`，主仓 `main` 的 `1b6803274bed172899de014917c5754ab558ddad` 记录了指向该 Samples 提交的 gitlink。用交付版核验器按上述命令各自读取两侧的运行日志重放，两侧均退出 `0`，均确认重试 HTTP 200、页面显示预期任务、原查询订阅 `complete` 及资源已释放。[Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/128c1ffa785b929fc61f710f8f6f01b25802084c) · [主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1b6803274bed172899de014917c5754ab558ddad)

主仓该提交触发的两条 Python 回归均通过。本地用 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 复验交付树，CONF-01 为 49/49、全套 383/383。候选工作树全套 387/387，差额为样例交付外的四项 AUTH-02 单侧入口测试。样例原件及基于原件的离线正反例留在验收机 `.git` 证据目录。[维护工具 Python 回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46563831952) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46563831973) · [后续交付的随仓回归](#样例离线核验器随仓回归)

样例 Identity 会话续期 7/7 和自然到期证据 5/5 均已归档，两项变更的三条要求、十三个场景已同步至稳定规范。交付树 OpenSpec 全仓严格校验 17/17、历史归档严格校验 48/48。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-simpletasksystem-可用样例自身的-identity-会话续期) · [Identity 会话续期归档任务](../../openspec/changes/archive/2026-12-01-add-sample-identity-session-refresh/tasks.md) · [样例证据归档任务](../../openspec/changes/archive/2026-12-01-add-sample-auth-refresh-evidence/tasks.md)

## 下一轮拦截器验收计划

本节保留现场验收前的计划。首轮已完成，实际回执记录了复跑入口与覆盖范围。[InterceptionDemo 原版与 R5 公开包实测](#interceptiondemo-原版与-r5-公开包实测)

建议为 `InterceptionDemo` 单独提出 OpenSpec 变更，先在固定 Samples 目录树 `532e85f638af7731ce18406c86314202d2200295` 实跑原 `net8.0`、ABP `9.0.0`，再以 `net10.0` 和 R5 `v10.5.2` 公开包运行同一组定向用例。两侧都记录实际解析的包、关键加载程序集、入口与结果。现有用户、会话和 Home 控制器用例可供参考，首包补充针对代理参与、事件顺序和调用方终态的直接断言。[原 Core 项目][R07] · [公开 R5 发行](../maintenance/r5-public-release.md) · [现有测试入口](../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/InterceptionDemo.sln)

加载实际 `InterceptionDemoApplicationModule`，由 Castle IoC 解析并调用实现 `IApplicationService` 的目标和普通服务对照，验证默认注册的 `AbpAsyncDeterminationInterceptor<MeasureDurationWithPostAsyncActionInterceptor>` 只介入目标。源码中的另两种注册已注释。[应用模块](../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/InterceptionDemoApplicationModule.cs) · [默认注册器](../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/Interceptors/MeasureDurationInterceptorRegistrar.cs)

首包覆盖 INT-01 至 INT-05。核对同步调用和 `Task<T>` 的返回值、`Task` 与 `Task<T>` 的完成，以及同步异常和异步异常如何传回调用方。异步路径先执行 `proceed`，再等待 `TestActionAsync`，随后才等待原任务，两条异步活动可能重叠。用可控任务和逐调用日志记录目标开始与结束、附加动作起止、成功计时日志和调用方终态，验证成功调用等待两者结束，并按实跑结果比较异常路径。顺序由事件和任务状态判定。取消、工作单元或审计组合、并发隔离（INT-06 至 INT-08）、完整 UI 和数据库场景留待单独验收。[默认拦截器源码](../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/Interceptors/MeasureDurationWithPostAsyncActionInterceptor.cs) · [原调研用例表](#53-建议验收用例)

## InterceptionDemo 原版与 R5 公开包实测

2026-12-01 在 macOS 27.2.1（26B131，ARM64）使用 .NET SDK `10.0.404` 执行。实际 `InterceptionDemoApplicationModule` 与 Castle 容器加载样例默认注册的 `MeasureDurationWithPostAsyncActionInterceptor`。两侧使用逐字节相同的 `Program.cs` 和 `ProbeSupport.cs`，十个调用场景各通过一次。最终候选省略 `R5Sample` 的默认组合也通过十个场景。[稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-拦截样例的原版与-r5-公开包对照可追溯) · [归档任务](../../openspec/changes/archive/2026-12-01-validate-r5-sample-interception/tasks.md)

| 现场运行 | 运行编号 | 目标和实际共享运行时 | 还原 / Release 构建 / 运行 / 对账 |
| --- | --- | --- | --- |
| 正式原版对照 | `run-20261201T072830Z_f5f6f8` | `net8.0`、ABP `9.0.0`、.NET 和 ASP.NET Core `8.0.30` | `0 / 0 / 0 / 0`。239 条既有警告，零错误 |
| 正式公开 R5 | `run-20261201T074508Z_5f081b` | `net10.0`、R5 `v10.5.2` 公开混合包、.NET 和 ASP.NET Core `10.0.15` | `0 / 0 / 0 / 0`。238 条既有警告，零错误 |
| 最终候选默认组合复跑 | `run-20261201T074321Z_e9e12c` | `net8.0`、ABP `9.0.0`、.NET 和 ASP.NET Core `8.0.30` | `0 / 0 / 0 / 0`。三项目还原图与正式原版一致，附加的 `InterceptionDemo.Web.Core` 默认还原与构建也退出 `0` |

### 候选源码身份

现场起点为主仓 `main` 的 `d754f73ae0f7c7d0c69229965afc046d20474274`。当时 `aspnetboilerplate-samples` 的 `master` HEAD、主仓 HEAD 和主仓索引中的 gitlink 都指向 `f228feecfe55b2fa42bb76f5ab318026d8ebe83a`，其 `InterceptionDemo` 树与上游参考提交 `e53d60895d354eb066c39d73c9e38c0c133fc69b` 同为 `532e85f638af7731ce18406c86314202d2200295`。现场先在原工作树验收正式原版，然后在同一工作树接入 R5，运行两个最终组合。

| 相对 Samples HEAD 的输入 | 跟踪补丁 SHA-256 | 新增文件补丁 SHA-256 |
| --- | --- | --- |
| 正式原版仅新增 `InterceptionProbe.csproj`、`Program.cs`、`ProbeSupport.cs`，沿用 Core、Application 和原包声明 | 空补丁 | `517769c2f8edd2485b14174735b90db32735774b48c660708d3ddf23baa81bff` |
| R5 及最终默认复跑使用同一候选，改动 Core、Application 项目文件及样例 `Identity/SecurityStampValidator.cs`，四个新增文件含上述入口和 `validation/README.md` | `bbca028b2fd28b6c85843b46d801c541f306ab78c456b84eb1e6ef8071fac488` | `dc7590c21c288dee82fef416d9e974cbdfd8c34a271025f01451cfea8607b934` |

`R5Sample=true` 将定向入口及其两个样例模块切至 `net10.0`，Core 直接引用 `Du.Abp.AutoMapper [10.5.2]` 和 `Du.Abp.ZeroCore.EntityFrameworkCore [10.5.1]`。省略该属性时保留 `net8.0` 和原包声明。两种组合复用模块、注册器和默认拦截器源码。

### 拦截器交付与复核

2026-12-01，主仓 `main` 交付 `cc13eb837c9d2bf313d782634b3882e338b55c51`，其 `aspnetboilerplate-samples` gitlink 固定 Samples `master` 的交付提交 `5598ef6f36f9caea3293a8d1bca844341e831f30`。该提交的 `InterceptionDemo` 目录树为 `42f861af8e340321158b589f787d58f2f16f1620`，包含现场最终候选的三个修改和四个新增文件。复核从远端另行克隆并检出该提交，在 macOS ARM64 上用 SDK `10.0.404` 从空缓存分别启动两组 Bash 复跑。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/cc13eb837c9d2bf313d782634b3882e338b55c51) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/5598ef6f36f9caea3293a8d1bca844341e831f30) · [复跑命令](#复跑命令与原件位置)

首发提交 `cc13eb83` 的推送触发维护工具 Python 回归。CONF-01 通过 49/49，全套通过 396/396，均为零失败、零错误、零跳过，总退出码为 `0`。Samples 首发推送未触发工作流。[主仓首发 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46607054418)

| 干净副本复跑 | 实际 .NET 与 ASP.NET Core | 还原 / Release 构建 / 运行 | 调用场景 |
| --- | --- | --- | --- |
| 默认组合（`net8.0`） | `8.0.30` | `0 / 0 / 0` | 10/10 |
| 公开 R5（`net10.0`） | `10.0.15` | `0 / 0 / 0` | 10/10 |

首次交付干净复跑的命令、退出码、场景日志、宿主跟踪和清理回执位于验收机的 `.git/r5-sample-interception/delivery/clean-replay-20261201T081912799326Z/`，主仓 CI 日志节选在同级的 `delivery-ci.log`。两侧通过数以 `original-default.log` 与 `r5.log` 的 `case` 原文为准。相同的十个不同场景各有一条 `PASS`，包含 INT-03、INT-04 各两种完成顺序及 INT-05 三条异常路径。复跑前后均核对工作树状态，临时副本和两套缓存已回收。包及程序集对账沿用下文登记的正式现场原件。

### 探针计数与退出状态复核

2026-12-01，先在 macOS ARM64 上采集计数修复候选的回执。输入为 Samples `5598ef6f` 加当时的工作树差异，`InterceptionProbe/Program.cs` 的 SHA-256 为 `5bc0e2b72ea8920442298e3ad130a456acf37982af965b49ab3da20fea17dd3a`。候选与后续交付版复跑使用相同的 SDK、空缓存策略和共享运行时版本。原版 ABP `9.0.0` 和公开 R5 `v10.5.2` 各有十条 `PASS`，逐项匹配冻结提交中的十个标识。两侧 `summary` 均为执行 10、通过 10、失败 0，还原、构建、探针均退出 `0`。

主仓 `main` 提交 `153d1a26b81a25a899ff2468009ba63f7a19cbce` 将 `aspnetboilerplate-samples` gitlink 固定到 Samples `master` 的计数修复提交 `3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。本次主仓 push CI 检出了该主仓提交，CONF-01 49/49、维护工具 Python 全套 396/396，均为零失败、零错误、零跳过，总退出码 `0`。Samples 本次推送未触发工作流。[主仓计数修复交付](https://github.com/dusdong/du.aspnetboilerplate/commit/153d1a26b81a25a899ff2468009ba63f7a19cbce) · [Samples 计数修复提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f) · [计数修复交付 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46618010813)

从远端另行克隆并检出计数修复提交，复跑前核对 README、探针项目及两个源码文件的四份摘要与候选一致。按交付版 README 的双宿主说明，两侧独立从空缓存经 nuget.org 还原，用 SDK `10.0.404` 作 Release 构建。原版实际使用 .NET 与 ASP.NET Core `8.0.30`，R5 使用 `10.0.15`。两侧均按冻结版的十个标识核对原始 `case`，每项恰有一条 `PASS`，实际汇总均为执行 10、通过 10、失败 0，Bash 均退出 `0`。复跑前后检出目录均干净，临时副本与两套缓存已回收。普通克隆按 Samples README 复跑这两组正常实包。[公开复跑命令](#复跑命令与原件位置)

验收机本地证据目录为 `.git/r5-sample-interception/count-exit-20261201/`。候选的两组正常实包位于 `normal.FxUDevWy/original/` 和 `normal.FxUDevWy/r5/`。候选的四个受控反例均运行于原版组合，原件位于 `controlled.x4xxqudj/`，各有输入补丁、逐调用原文 `runtime.log` 和进程回执 `exits.tsv`。采集器 `run-normal.bash`、`run-counterexamples.py`、离线核验器 `verify-receipts.py` 及上述原件都在验收机本地。交付版两组正常实包另存于 `delivery/clean-replay/`，含 `commands.tsv`、`exit-codes.tsv`、`checkout-head.log`、`input.sha256`、两侧原始日志、`cases.tsv`、`summaries.tsv` 及 `cleanup.tsv`。计数修复交付的 CI 日志节选见 `delivery/maintenance-ci.log`。[五种实测结果](../maintenance/du-abp-maintenance-plan.md#84-samples)

重新采集时，在验收机的证据目录使用已检出的修复版 Samples。执行 `bash run-normal.bash` 重新运行两组正常实包，执行 `python3 run-counterexamples.py` 重新运行四个受控反例。两条命令各自生成新回执。

离线复核既有回执时，在验收机的主仓根目录执行以下命令。使用 Python 3.10 或更新版本，并保留原证据目录布局及已检出的修复版 Samples。

```sh
cd .git/r5-sample-interception/count-exit-20261201 &&
  python3 -B verify-receipts.py normal.FxUDevWy controlled.x4xxqudj
```

该命令逐项核对六个候选进程的标识、计数、覆盖诊断和退出码。留存回执中该命令退出 `0`，输出见 `delivery/receipts-replay.tsv`。首次离线对账读取 Bash 命令转义时遇到编码错误，原始错误已保留。修正读取方式后，同批回执重新核对通过。

### 包与程序集证据

两侧从各自的空缓存经 `nuget.org` 还原。R5 的九份维护版 `.nupkg` 实际下载并与公开签后清单逐包核对 SHA-256，包括 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`，以及 `10.5.1` 的 `Du.Abp`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`。R5 定向入口解析 43 个包，`.deps.json` 保留 35 个节点及 44 条依赖边。三个项目各自的还原图、运行图及所选编译和运行资产可逐项对账。[R5 公开清单与发行身份](../maintenance/r5-public-release.md)

每侧对账 11 个实际加载 DLL，包括探针、Core、Application、`Abp`、`Abp.AutoMapper`、`Abp.Zero.Common`、`Abp.ZeroCore`、`AutoMapper` 及 Castle Core、Windsor、AsyncInterceptor。原版解析 `AutoMapper 12.0.1`、Castle Core `5.1.1`，R5 使用维护版映射包和 Castle Core `5.2.1`，两侧 Windsor `6.0.0` 与 AsyncInterceptor `2.1.0` 一致。R5 实载 `Abp.AutoMapper.dll` 源自 `Du.Abp.AutoMapper 10.5.2` 的 `lib/net9.0`，程序集版本为 `10.5.1.0`。加载记录核对全名、路径、目标框架和摘要，框架程序集来源唯一。R5 的六个静态输出为 `AutoMapper.Collection`、三个 Abp EF 组件、`Castle.Facilities.Logging` 和 `Castle.Windsor.MsDependencyInjection`，单独记录在 `static-origins.json`。

### 逐项实测

| 用例 | 正式原版与正式 R5 的共同观测 |
| --- | --- |
| INT-01 | 目标和普通服务均执行并返回 `1729`。目标代理链含一个默认计时拦截器并计时一次，普通服务代理链为空，产生零条计时和附加动作事件。 |
| INT-02 | 同步目标执行一次并结束，再记录一次成功计时，调用方随后取得 `1729`，附加动作事件为零。 |
| INT-03 | 目标先启动，附加动作随后启动。目标先结束和附加动作先结束均取得待完成的代理 `Task`。单侧结束时，代理仍待完成且成功计时为零。两侧完成后成功计时一次，随后调用方观察到 `RanToCompletion`。 |
| INT-04 | `Task<int>` 也覆盖目标先结束和附加动作先结束，等待、计时和成功终态与 INT-03 一致，调用方取得原任务的 `1729`。 |
| INT-05 | 同步异常从调用处抛出且附加动作事件为零。原 `Task`、`Task<int>` 先 `Faulted` 时，代理在附加动作结束前保持待完成，此后 `Faulted`。三条路径均收到对应的原 `ProbeFault` 类型及各自唯一标记，成功计时均为零。 |

首轮十例只对计时耗时和动态生成的异常标记作归一化，同一调用的目标与调用方均保留同一标记。该轮结论限于上述两种组合及 macOS ARM64 定向入口。后续在公开 R5 v10.5.4 组合补验了重叠调用、目标取消和审计写入。[INT-08 实测](#int-08-并发隔离) · [INT-06 实测](#int-06-目标任务取消传播) · [INT-07 审计实测](#int-07-审计与默认计时组合)

### 复跑命令与原件位置

**复跑计数修复版。** 在独立目录克隆 Samples 并检出固定提交。

```bash
git clone --no-checkout https://github.com/dusdong/aspnetboilerplate-samples.git
git -C aspnetboilerplate-samples checkout --detach 3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f
cd aspnetboilerplate-samples/InterceptionDemo/aspnet-core
```

使用 .NET SDK `10.0.404` 和对应的 .NET、ASP.NET Core 共享运行时。共用宿主时原样执行 README 的 Bash 段。若需两个宿主，按 README 分两次运行，每次只保留末尾对应的 `run_probe` 调用，并在首行用 `RUNTIME_DOTNET=/path/to/dotnet bash <<'BASH'` 指定该组的宿主。每次还原、构建或启动失败都会返回相应非零退出码，Bash 行为曾以 dotnet 替身单独验证。实包复跑逐侧核对十个标识各一条 `PASS`、汇总执行 10、通过 10、失败 0，以及 Bash 退出 `0`。[修复版 README](https://github.com/dusdong/aspnetboilerplate-samples/blob/3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f/InterceptionDemo/aspnet-core/validation/README.md) · [计数修复回执](#探针计数与退出状态复核)

**复跑首次交付版。** 使用同一 SDK 和相应共享运行时。将冻结 README 中的 Bash 正文原样保存到样例目录外的 `probe.bash`，保留末尾两条 `run_probe` 调用。若同一个宿主具备两组运行时，在样例的 `aspnet-core` 目录用 `bash -e` 执行，并将 `/path/to/probe.bash` 换成脚本的实际绝对路径。`-e` 使原版失败时立即返回非零，否则 R5 成功可能掩盖该失败。若共用宿主需要显式指定，在 `bash -e` 前加上 `RUNTIME_DOTNET=/path/to/dotnet`。[首次交付版 README](https://github.com/dusdong/aspnetboilerplate-samples/blob/5598ef6f36f9caea3293a8d1bca844341e831f30/InterceptionDemo/aspnet-core/validation/README.md)

```bash
git clone --no-checkout https://github.com/dusdong/aspnetboilerplate-samples.git
git -C aspnetboilerplate-samples checkout --detach 5598ef6f36f9caea3293a8d1bca844341e831f30
cd aspnetboilerplate-samples/InterceptionDemo/aspnet-core
bash -e /path/to/probe.bash
```

若两组需要不同的宿主，把 `probe.bash` 另存为 `probe-one.bash`，将最后两条调用替换为一条 `run_probe "$@"`。在同一 `aspnet-core` 目录执行以下命令，填入脚本与两个运行时宿主的实际绝对路径。原版成功后才启动 R5。

```bash
RUNTIME_DOTNET=/path/to/dotnet8 bash /path/to/probe-one.bash &&
  RUNTIME_DOTNET=/path/to/dotnet10 bash /path/to/probe-one.bash -p:R5Sample=true
```

**重现现场采集。** 在主仓历史提交 `d754f73ae0f7c7d0c69229965afc046d20474274` 及它固定的 Samples `f228feecfe55b2fa42bb76f5ab318026d8ebe83a` 的干净副本中应用已存档的候选补丁。正式原版只应用原版的 `new-files.patch`。重现最终候选时应用正式 R5 的 `tracked.patch` 和 `new-files.patch`。从主仓根目录用 `git -C aspnetboilerplate-samples apply` 传入补丁绝对路径。精确原版候选没有随附说明，可使用上文的分侧脚本 `probe-one.bash`，只启动默认组合。重采包和程序集证据还需取得验收机本地脚本及正式原版运行目录，保持 `.git/r5-sample-interception/` 下的相对布局。在主仓根目录运行下列命令。第一条对应仅叠加三个新增入口文件的正式原版候选。第二、三条对应最终候选，其中第三条是默认行为回归。采集器在专用临时目录执行还原、构建和运行。命令中的 dotnet 绝对路径及各次 `commands.tsv` 内的临时路径属于验收机。另一台机器需使用本机的 SDK 与共享运行时路径。带 `--manifest` 的 R5 命令使用已留存的公开附件，省略该参数会尝试匿名下载。

```sh
evidence=.git/r5-sample-interception
python3 "$evidence/original/replay.py" /Users/sdongdu/.dotnet/dotnet
python3 "$evidence/r5/replay.py" r5 --dotnet /usr/local/share/dotnet/dotnet \
  --manifest "$evidence/r5/run-20261201T074106Z_660f3c/R5-PACKAGE-CHECKSUMS.json"
python3 "$evidence/r5/replay.py" original --dotnet /usr/local/share/dotnet/dotnet \
  --runtime-dotnet /Users/sdongdu/.dotnet/dotnet
```

原件位于验收机 `.git/r5-sample-interception/`，普通克隆需另行取得。正式原版位于 `original/run-20261201T072830Z_f5f6f8/`，正式 R5 与最终默认复跑分别位于 `r5/run-20261201T074508Z_5f081b/` 和 `r5/run-20261201T074321Z_e9e12c/`。各目录的 `input-identity.txt`、补丁和文件摘要固定候选，`commands.tsv`、`exit-codes.tsv` 和 `run-environment.json` 记录实际命令、状态和环境。`package-origins.tsv`、`graphs/`、`selected-assets.tsv` 记录包与资产，`runtime.log` 保留逐事件原文，`loaded-origins.tsv`（原版）或 `loaded-origins.json`（最终候选）记录实载来源。正式 R5 另有 `verified-nupkgs/`、`R5-PACKAGE-CHECKSUMS.json`、`call-comparison.json` 及实际共享运行时记录。上述三个原件目录均来自现场原工作树。

### 初次失败与修正

- 原版辅助采集器初次因 Python 非 ASCII 字节字面量解析失败，退出 `1`，原件在 `original/runner-parse-failure/`。`run-20261201T072607Z_170ff5` 还原、构建退出 `0`，系统 dotnet 缺 ASP.NET Core 8 使启动退出 `150`。下一次换用已有 `8.0.30` 宿主，十例通过。对账器当时错误要求进程实际加载 `AutoMapper.Collection`，退出 `1`。正式原版保留相同探针输入，并按静态输出登记该 DLL。
- R5 首轮 `run-20261201T073816Z_0a3755` 还原退出 `0`、构建退出 `1`。样例 `SecurityStampValidator` 的旧五参数基类调用触发 CS1729，R5 基类提供四参数构造函数。按目标框架适配样例构造函数，`net10.0` 使用四参数，默认组合保留五参数。修正后的 `run-20261201T074106Z_660f3c` 还原、构建、运行、附件匿名下载及对账均退出 `0`。
- 默认复跑 `run-20261201T074106Z_374199` 十例通过，对账器因缓存路径尾斜线假设退出 `1`。更正路径比较后，`run-20261201T074321Z_e9e12c` 对账通过并补采宿主运行时选择。
- R5 `run-20261201T074321Z_011cc9` 十例通过，重复下载清单先超时，随后因 HTTP/2 分帧错误退出 `16`。正式 R5 从新空缓存还原包，并用先前成功匿名下载的清单完成对账。该清单 SHA-256 为 `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5`。

**下文保留原调研建议和当时的实施状态。**

> 更新日期：2026-11-23（Asia/Shanghai）。  
> 对象：aspnetboilerplate/aspnetboilerplate-samples。  
> 适用目标：长期维护和发行经典 ASP.NET Boilerplate，同时控制支持范围。  
> 当前状态：静态调研与实施建议；尚未还原、构建、运行、升级或发布这些样例。

## 一、建议结论

**当前不建议将整个 samples 仓库纳入长期维护承诺。建议保留固定上游参考，首批选择 MultipleDbContextEfCoreDemo 与 InterceptionDemo，改造成维护发行版的专项验收项目。**

如果希望保留完整历史、方便比较上游，可以创建仅供参考的 fork；但应明确哪些目录经过维护、哪些仅为历史材料。是否在 GitHub 上执行 fork，与是否承诺持续维护全部项目，是两个不同决定。

| 处理方式 | 建议 | 目的 |
| --- | --- | --- |
| 保存固定提交链接或源码快照 | 当前即可采用 | 可追溯阅读、比较与提取 |
| fork 整仓，明确标注参考用途 | 可选 | 保留历史与上游对应关系 |
| 精选少量样例并持续验收 | 优先推荐 | 为自己的框架发行提供兼容性证据 |
| 升级整仓并承诺全部样例可运行 | 当前不推荐 | 会显著扩大目标框架、平台、前端及数据库支持范围 |

本仓库是“使用框架的示例集合”，不是 ASP.NET Zero 运行时还必须引入的一项基础库。README 说明各示例在自己的目录中提供说明。[R01]

### 1.1 本次推荐的维护定位

建议将仓库记录为：

> 参考仓库，暂不整仓接管。固定上游提交 e53d60895d354eb066c39d73c9e38c0c133fc69b；首批评估多 DbContext 与拦截器样例，按实际需要增加插件或特定数据库场景。

这里是建议记录的决策，不表示已经创建了远程 fork 或完成了样例移植。

### 1.2 必须继承的用户约束

- 经典 ABP 的 `Abp` / `Abp.*` 命名空间长期保持不变。
- `Du.` 前缀只用于 NuGet PackageId，不进入框架代码命名空间。
- 以存量正常业务行为兼容为核心，不能只证明新代码可以编译。
- 应用原生运行于 Windows、Linux、macOS；不引入 Docker、Kubernetes 或虚拟机前提。
- AutoMapper 兼容验证仍以真实业务配置、集合映射与查询投影为依据。
- 样例接管不阻塞既定 Parquet 首包及其他无关模块的发行。

## 二、核实的源码基线与仓库状态

| 项目 | 本次核实结果 |
| --- | --- |
| 仓库 | `aspnetboilerplate/aspnetboilerplate-samples` |
| 主分支 | `master` |
| 固定 commit | `e53d60895d354eb066c39d73c9e38c0c133fc69b` |
| 该提交日期 | 2024-08-14（北京时间） |
| 该提交主题 | 将 MultipleDbContextEfCoreDemo 更新到 ABP 9.3 |
| 归档状态 | 核实时未标记为 archived |
| 仓库许可证 | MIT |
| 验证范围 | 公开仓库元数据、README、项目与包声明、少量关键源码 |

固定提交与许可证见 [R02][R03]。以上状态截至调研日期，后续分支可能变化。

“未归档”不能作为持续更新所有样例的证明；仓库页面或元数据发生更新时间变化，也不等于主分支新增了代码。本指南以实际提交与项目内容作为依据。

### 2.1 技术基线抽查

| 样例 | 项目源码声明 | 建议用途 |
| --- | --- | --- |
| MultipleDbContextEfCoreDemo | `net8.0`；ABP 9.3.0 | 首批专项集成候选 |
| InterceptionDemo | `net8.0`；ABP 9.0.0 | 首批精简拦截器候选 |
| SimpleTaskSystem | `net8.0`；ABP 9.1.0；Angular `^17.0.4` | 按业务场景参考，避免重复维护完整模板 |
| SimpleTaskSystem-Core | `netcoreapp2.0`；ABP 3.4.0 | 历史参考 |
| PlugInDemo | `.NET Framework 4.6.1`；ABP 3.4.0 | 按需提取插件机制 |
| SqliteDemo | `netcoreapp2.0`；EF Core SQLite 2.0.1 | 有真实 Provider 需求时再处理 |
| AbpWpfDemo | `.NET Framework 4.6.1`；ABP 2.2.2 | 不纳入首批跨平台维护范围 |
| AbpCoreEf7JsonColumnDemo | `net7.0`；EF Core SQL Server 7.0.0 | 使用 JSON 列时再参考 |

来源：[R04][R07][R09][R10][R11][R12][R13][R14][R17]。

这些都是源码声明，**不是实际还原或运行结果**。本次没有证明对应样例可在当前 SDK、数据库和操作系统上直接运行，也没有仅凭旧版本号认定某个具体漏洞。

目录名称也不能作为新旧判断依据：本次快照中的 `SimpleTaskSystem` 已使用 .NET 8，而名称含 Core 的 `SimpleTaskSystem-Core` 仍是 .NET Core 2.0。[R09][R11]

## 三、为什么不优先维护整个仓库？

### 3.1 它不构成新增运行时依赖

框架和适配器被应用消费，samples 则展示怎样消费框架。维护型 fork 的首要责任是发行包、依赖关系与业务兼容，而不是让所有历史示例同时跟上新版本。

这个仓库可以提供场景和代码参考，但没有必要先接管整个仓库，才能发布 `Du.Abp.*`。

### 3.2 各目录不是统一升级的一套产品

抽查显示，样例跨越多个 .NET、ABP、EF 与前端版本。升级其中一个目录，不代表其他目录已经兼容；也不能简单统一所有版本号后就宣布完成。

整仓维护可能涉及：

- 旧式与现代项目系统。
- 不同的认证、宿主与依赖注入接入方式。
- 不同数据库 Provider 与迁移策略。
- 多套前端依赖、静态资源和界面。
- 与当前平台目标不一致的桌面或旧 Web 技术。

这属于根据已核实版本差异作出的工程判断，不是对每个目录都完成了升级成本估算。

### 3.3 示例展示与验收测试的职责不同

多 DbContext 的 README 展示两个上下文各自的迁移及 Migrator 使用方式。[R05]

但“有一个双 DbContext 示例”并不证明以下事项已经验证：

- 仓储总能解析到正确上下文。
- 异常后能够按约定回滚。
- 两个上下文共享事务时具备预期原子性。
- 租户、连接与工作单元不会互相污染。
- 新发行包的程序集和依赖关系仍然兼容。

需要把这些要求写成针对真实承诺的用例。测试应证明约定行为，不应只重复实现细节。

### 3.4 完整样例可能与启动模板重复

`SimpleTaskSystem` 自带后端和 Angular 应用，其依赖仍有自己的版本组合。[R09][R10]

如果只是验证启动、认证、基础 CRUD 和前后端接线，已有的 `module-zero-core-template` 更适合承担统一应用基线。samples 应补充专项能力，减少多套完整后台同时维护的负担。

## 四、首批候选一：MultipleDbContextEfCoreDemo

### 4.1 已确认的参考价值

该示例的 Core 项目声明 .NET 8、ABP 9.3.0。EF 模块注册了两个 DbContext，分别处理已有连接与连接字符串两条配置路径；README 描述了分别建立迁移及运行 Migrator 的流程。[R04][R05][R06]

这些内容很适合转成框架集成回归的起点。

### 4.2 建议保留的内容

- 两个上下文及其必要实体。
- 各自仓储与依赖注入关系。
- 连接选择与配置。
- 两套迁移及必要种子数据。
- 能够展示读取、写入与失败情况的最小应用入口。

完整管理后台不是首轮验收的必要条件。可以保留有用界面，也可以将核心逻辑接入精简宿主，以减少无关前端维护。

### 4.3 建议新增的验收用例

| 编号 | 场景 | 要证明的结果 |
| --- | --- | --- |
| DB-01 | 两个 DbContext 注册与解析 | 各实体、仓储和上下文关联正确 |
| DB-02 | 连接字符串配置 | 使用预期数据库与连接 |
| DB-03 | 已有连接接入 | 按约定复用连接，并正确处理其生命周期 |
| DB-04 | 两套迁移与初始化 | 迁移作用于正确上下文，重复初始化符合预期 |
| DB-05 | 正常提交与异常回滚 | 公开 R5 已逐库通过提交与回滚对照。[实际 SQL 读数与复跑](#db-05-单库事务实测) |
| DB-06 | 跨上下文事务 | 已核对公开包源码与样例配置，当前 Default／Second 双库组合没有全局原子提交保证。[事务支持范围](#db-06-事务支持范围) |
| DB-07 | 共享 Default 库的角色租户隔离 | 公开 R5 的三方列表、本方更新、双向不可见和独立 SQL 已通过。[DB-07 实测](#db-07-共享-default-库角色租户隔离实测) |

#### DB-06 事务支持范围

公开 R5 `v10.5.4` 组合沿用 `Du.Abp.EntityFrameworkCore 10.5.1`，签后包登记的源码为 `bed57726`。事务工作单元先保存活动上下文，再调用事务策略提交。在同一工作单元中，以相同连接字符串取得的关系型上下文可以复用已打开的连接和同一数据库事务。不同连接字符串分别建立事务，完成时逐项提交。[签后包与源码身份](../maintenance/r5-webhook-public-evidence/package-evidence.json) · [工作单元完成路径](https://github.com/dusdong/aspnetboilerplate/blob/bed57726b56f6f9de5c2d82e8dbe55e0130bddd0/src/Abp.EntityFrameworkCore/EntityFrameworkCore/Uow/EfCoreUnitOfWork.cs#L74-L91) · [事务复用与提交](https://github.com/dusdong/aspnetboilerplate/blob/bed57726b56f6f9de5c2d82e8dbe55e0130bddd0/src/Abp.EntityFrameworkCore/EntityFrameworkCore/Uow/DbContextEfCoreTransactionStrategy.cs#L30-L82)

Samples `d291e7af` 的 Probe 要求 Default 和 Second 指向两个不同的库。样例按上下文选择连接，使用上述默认事务策略。若第一笔事务已提交，后一笔提交失败，前一库的写入可以保留。因此该配置只承诺已在 DB-05 实测的逐库事务结果。本次结论来自包源码与样例配置审查，尚无跨库提交中断的 SQL 实测回执。若以后为某个具体组合提供跨库原子性保证，应登记 Provider、协调机制和配置，实测提交过程中第二笔失败时两库的独立终态。[样例连接路由](https://github.com/dusdong/aspnetboilerplate-samples/blob/d291e7af25b3f9a3ec59e50b96ab1594bfa35998/MultipleDbContextEfCoreDemo/aspnet-core/src/MultipleDbContextEfCoreDemo.EntityFrameworkCore/EntityFrameworkCore/SampleConnectionStringResolver.cs) · [Probe 的双库前提](https://github.com/dusdong/aspnetboilerplate-samples/blob/d291e7af25b3f9a3ec59e50b96ab1594bfa35998/MultipleDbContextEfCoreDemo/aspnet-core/validation/Probe/Program.cs#L46-L53) · [DB-05 实测](#db-05-单库事务实测)

应使用实际支持的数据库 Provider 验证相应行为；将全部测试改成内存数据库，不能替代对真实连接、迁移和事务的验证。

### 4.4 首轮验收边界

首轮只承诺一个已选定的 .NET 与数据库组合。确认价值后，再扩大版本或 Provider 范围。

应用应在目标操作系统原生运行；数据库使用符合实际部署方式的原生服务或现有测试实例。不要为了跑这个样例额外引入容器前提。

### 4.5 R5 公开包双库实测

2026-12-01 验收时，主仓基准 `1f1780c38cd7fa02e35d1e2bf8f1c5ed30852f89` 的 gitlink 记录 Samples `128c1ffa785b929fc61f710f8f6f01b25802084c`。原样例目录树为 `29cfc21458f01e2ec94e02d2245f76bd1e491f9b`，与上游 `e53d60895d354eb066c39d73c9e38c0c133fc69b` 的同目录一致。R5 实跑使用该 Samples 提交加本地候选，跟踪文件差异与新增构建输入随回执保存。

候选构建输入已对照交付提交逐项核对。[双库交付与复核](#双库交付与复核) · [验收设计](../../openspec/changes/archive/2026-12-01-validate-r5-sample-multiple-dbcontext/design.md)

下表各次测试均使用独立 SQL Server 2022 Developer `16.0.4236.2` 测试库。原版和最终 R5 均以 macOS ARM64 原生 .NET 进程运行，SDK 为 `10.0.404`。原版两项共享运行时为 `8.0.30`，原 `Abp.* 9.3.0`、EF Core SQL Server `8.0.7`、SqlClient `5.1.5`。R5 两项共享运行时均为 `10.0.15`，目标 `net10.0`、EF Core SQL Server `10.0.15`、SqlClient `6.1.7`。

| 阶段 | 原版观察与 R5 预修复 | R5 正式运行 |
| --- | --- | --- |
| 空库与首迁 | 原版双库各从 0 张表开始，Migrator 退出 0。R5 第一次首迁退出 1，EF 模型差分指向 `AbpAuditLogs.Parameters` 的历史 1024 长度与 R5 默认 4096 长度。样例沿用 1024 的数据库模型及审计截断后，两上下文均通过 EF 待迁移模型检查。 | 两库首跑前 0 张表。Migrator `-q` 退出 0。Default 逐条对上 29 个迁移 ID，末条为 `20240806111637_Added_Person_Entity`。Second 只有 `20240806111703_Added_Course_Entity`。`Persons` 和 `Courses` 各在对应库且初始 0 行。 |
| 初始化 | 原版 Default 生成宿主和共享默认租户种子，Second 无种子表。 | Default 有 Standard 版本和共享 Default 租户，宿主及租户各有 admin、Admin 及成员关系，权限数分别为 4 和 3，逐条核对权限键、角色归属、用户归属和授予状态。Second 只有 `Courses` 和迁移表。 |
| 正常 DI 仓储 | 原版及使用 R5 包但尚未修正路由的样例中，Course 的 EF 次上下文实际连到 Default，写入、读回均收到 SQL 208。两次原样例式诊断入口均捕获该异常。 | Probe 退出 0。Person 与 Course 分别在活动事务中提交，在新 DI 作用域和独立工作单元异步读回。独立 SQL 确认两实体 ID 都为 1、标记分别以 `-person` 和 `-course` 结尾，反向表查询均实得 SQL 208。 |
| 连接 | 原版显式连接字符串和外部已有连接均可命中各自的目标。 | 两个上下文分别实测字符串建立的连接由上下文释放。传入另一库的连接字符串及调用方已打开的连接对象时，两个上下文均使用原对象并命中调用方的库。释放上下文后调用方在原连接继续查询，再自行关闭和释放。 |
| 同库重跑 | 原版及 R5 预路由修复轮均退出 0，重跑前后只有 Person 业务行。 | Migrator `-q` 再次退出 0。两库重跑前后的独立 SQL 快照逐行相等，迁移、种子及两条业务行保留。 |

R5 样例通过 ABP 工作单元的 `DbContextType` 参数选取 `Second`，其余调用继续使用 ABP 原有解析器。旧版 `Web.Core` 使用默认 `net8.0`、原包引用的还原和构建均退出 0。验收覆盖 DB-01 至 DB-04 及单库成功提交和独立读回。Web 与 UI 运行、InMemory 用例、其他操作系统与 Provider、异常回滚、跨库原子性、多租户隔离矩阵、拦截器和 AUTH-02 均未执行。

#### 公开包与加载对账

官方 R5 校验附件的 SHA-256 为 `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5`。只用 nuget.org，从同一对独立空全局包缓存和空 HTTP 缓存还原一次 Probe 项目图，再分别对账 Probe 与其项目引用 Migrator 的资产。两入口各解析 66 个包，10 个 Du 包的下载文件逐项匹配官方签后 SHA-256。下表中的 EF Core 与 SqlClient 是此次下载实物的摘要。完整闭包连同所有包摘要由各项目的 `package-inventory.json` 保存。[R5 公开发行](../maintenance/r5-public-release.md) · [官方校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json)

| 包 | 版本 | 下载文件 SHA-256 |
| --- | --- | --- |
| `Du.Abp` | `10.5.1` | `25f28a24f254242062dd2f3832137fc32c4196237a22e693afb987af578d3141` |
| `Du.Abp.AutoMapper` | `10.5.2` | `0dff890160a7d7acfdea7a45fb642fdb8f753185810abd28f5c53599b33a660a` |
| `Du.Abp.Castle.Log4Net` | `10.5.1` | `c39cc82003dad710176a3a11d550e6f7243787b6e4486ca04f0507952e24b114` |
| `Du.Abp.EntityFramework.Common` | `10.5.1` | `14c3269f6151cc795290beb8d94b0e781d47c9621f5850049ca5f78b6db748c6` |
| `Du.Abp.EntityFrameworkCore` | `10.5.1` | `4c5d0d45bd2b32d364463942e077013f6cdc54c078d075edfda947fb5ea493d8` |
| `Du.Abp.Zero.Common` | `10.5.1` | `33b2293af780bcaa2184c7fd7e6d49efd0f614be74ce82fbe5f69ba6d2ba3d8e` |
| `Du.Abp.ZeroCore` | `10.5.1` | `9d6813a02d146f7e8606b706fb5ee27904a29ea8f983accccab149e194257742` |
| `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.5.1` | `f7cd57d79039cd4f07368bbde08afd7efa7be1adc1e1a042628790c71e4c7285` |
| `Du.AutoMapper` | `14.0.1` | `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` |
| `Du.AutoMapper.Collection` | `11.0.1` | `1a18668579da5051d6df46d7c7b00afd3186ab50a41df3bd5a91a64db2532004` |
| `Microsoft.Data.SqlClient` | `6.1.7` | `fb285ea5d1f882c38b071dbf0d5c397116b41dac1cf9fd34d162240102c079fb` |
| `Microsoft.EntityFrameworkCore` | `10.0.15` | `b8290df4495eca015bcfed8a5c8fe0518df0484ceceac4c1e8a83962811ef8ae` |
| `Microsoft.EntityFrameworkCore.Abstractions` | `10.0.15` | `69c0298bec2a031223696630ef224464d5872130023f229bf57e75e7d4224284` |
| `Microsoft.EntityFrameworkCore.Relational` | `10.0.15` | `04f267c9fa04ffc95769abdfdc963c0dea061a9d47e87d84a8a96f1f0301e421` |
| `Microsoft.EntityFrameworkCore.SqlServer` | `10.0.15` | `f1b7d944984104eb95c78e6c64dffd5196f5e28a3c14534287c1a42c7fae16c3` |

两套 `.deps.json` 的包版本、依赖边与运行资产分别对回 `project.assets.json`，再对照包内 `.nuspec` 和选中的 DLL。两个运行节点间的依赖边和解析版本双向核对，未带入运行图的包记录共享框架提供的资产或无运行资产的原因。SDK 对 SqlClient 声明的 `System.Diagnostics.DiagnosticSource 9.0.11` 应用已登记剪枝。EF 的 Design、Tools 和 Analyzers 是还原图中的工具依赖，两个入口的运行依赖图中均无这些包。实际加载的框架 DLL 保留 `Abp.*` 程序集名。Migrator 实际加载 Log4Net 适配器，三个映射包均未加载。Probe 实际加载 `Abp.AutoMapper` 和 `AutoMapper`，其 Log4Net 适配器及 `AutoMapper.Collection` 未加载。两入口均实载 EF Core、Abstractions、Relational 和 SQL Server Provider 的 `net10.0` 资产，以及 SqlClient 的 `runtimes/unix/lib/net9.0/Microsoft.Data.SqlClient.dll`。实际加载全名、加载路径、文件版本、目标框架及 DLL 摘要见运行回执。

#### 复跑与原件

复跑首轮 `v10.5.2` 时，在独立的 Samples 克隆中检出 `f228feecfe55b2fa42bb76f5ab318026d8ebe83a`，进入 `MultipleDbContextEfCoreDemo` 后运行以下命令。Python、SDK 与 SQL Server 镜像要求见该提交的说明。[首轮 Samples 复跑说明](https://github.com/dusdong/aspnetboilerplate-samples/blob/f228feecfe55b2fa42bb76f5ab318026d8ebe83a/MultipleDbContextEfCoreDemo/README.md#r5-双库验收)

```sh
python3 -B aspnet-core/validation/verify-r5.py \
  --output /绝对路径/验收回执
```

本机最终回执为 `.git/r5-sample-multiple-dbcontext/r5/run-20261201T060544Z_8c9102/`。在 `commands.log`、`exits.tsv`、`graphs/`、`*-loaded-reconciliation.json`、`probe.log` 以及 `empty-*.log`、`first-*.log`、`before-rerun-*.log`、`after-rerun-*.log` 依次核对命令、包、程序集和分库结果。运行候选见 `samples-head.log`、`samples-diff.log`、`candidate-files/` 及 `candidate-files-sha256.json`。专用容器及库已回收，NuGet 缓存和构建临时目录已清理。

原版见同一证据根的 `baseline/run-20261201T053821Z_07b6d4/`，其 `baseline/README.md` 记录原版构建与复跑命令。R5 首次迁移失败和修正模型后的路由偏差分别见 `r5/run-20261201T054724Z_b9e584/` 与 `r5/run-20261201T054917Z_da44f0/`。首个成功轮 `r5/run-20261201T055551Z_3ab315/` 保留原样。两个图单独缺边、运行边版本错误和权限种子同计数变体的定向反例见 `r5/review-fix/counterexamples.log`。失败路径和资源终态见 `r5/README.md`。

#### 双库交付与复核

主仓 `main` 提交 `d754f73ae0f7c7d0c69229965afc046d20474274` 的 Samples gitlink 固定到已推送的 `master` 提交 `f228feecfe55b2fa42bb76f5ab318026d8ebe83a`。该 Samples 提交的 8 个已修改和 7 个新增构建输入与交付前正式候选 `20261201T060544Z_8c9102` 的记录逐一吻合。双库结论沿用该候选的实跑，复核时两库重跑前后的 SQL 原件分别逐字节一致。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/d754f73ae0f7c7d0c69229965afc046d20474274) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/f228feecfe55b2fa42bb76f5ab318026d8ebe83a) · [本地回执入口](#复跑与原件)

主仓该提交的 push CI 执行维护工具 Python 回归，CONF-01 为 49/49，全套为 396/396，零跳过。按 Samples 交付提交查询到 0 次 push CI 运行。主仓 8 项双库任务已归档，OpenSpec 全仓严格校验 17/17、历史归档严格校验 49/49。[主仓维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46589968320) · [双库归档任务](../../openspec/changes/archive/2026-12-01-validate-r5-sample-multiple-dbcontext/tasks.md)

## R5 Webhook 10.5.4 样例采用

Samples `master` 交付提交为 `841814285e6a3663520d0b7fd1576ce2eb73c3c0`。InterceptionDemo 的 `aspnet-core` 目录树为 `e135eeafec90c4a0a7b68fb9de31dadf9a803609`，双库目录树为 `5ce4b0f2cc8f01b7e38184bf9a99f803f827a547`。相对 `3cf1c6be` 的七文件二进制差异 SHA-256 为 `ae6e51b597853772145e3872bcd6a48bfa830b136540c75a1f0a48162fcc2817`，与公开候选完全一致。2026-12-03 从登记远端另行克隆，在 macOS 27.2.1 ARM64 使用 SDK `10.0.404` 按两个样例说明，仅从 nuget.org 独立冷还原，构建 Release 并实际启动。[Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/841814285e6a3663520d0b7fd1576ce2eb73c3c0) · [采用归档](../../openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md)

固定签后清单 SHA-256 为 `ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911`，逐包证据为 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`，均关联冻结批次 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6`。公开候选及交付复跑均用这些材料核对下载归档、选中资产、Release 输出和实际加载的程序集。[固定公开材料](https://github.com/dusdong/du.aspnetboilerplate/tree/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-webhook-public-evidence) · [固定公开安装指南](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-public-install.md#webhook-出站保护安装)

| 交付版入口 | 公开复跑结果 |
| --- | --- |
| InterceptionProbe 原版 | `net8.0`、ABP `9.0.0`，实际还原 87 个包，加载 .NET 和 ASP.NET Core `8.0.30`。十个固定场景各通过一次，探针退出 0。实载 `Abp.dll` SHA-256 为 `d061fded5f47fa080415cfbc84cd2756920eac9dea9c8e25060de5201966764b`。 |
| InterceptionProbe R5 | `net10.0`，实际还原 43 个包，包括 5 个 `10.5.4` 和 4 个沿用包，加载 .NET 和 ASP.NET Core `10.0.15`。十个固定场景各通过一次，探针退出 0。实载 `Abp.dll` SHA-256 为 `0a022e3afeb761df0009356d29ed9c45cccb341eca5fe916f503ea999c47f02a`。 |
| 双库 Probe 与 Migrator | 两入口各实际还原 66 个包，包括 6 个 `10.5.4` 和 4 个沿用包，核对实际加载的 EF Core SQL Server `10.0.15`、SqlClient `6.1.7` 及对应框架资产。两个 SQL Server 2022 Developer `16.0.4236.2` 空库分别完成 29、1 条迁移，种子和表归属正确。Person 与 Course 分库提交，在新上下文读回，连接归属和生命周期通过。首迁、Probe 和同库重跑均退出 0，两库重跑前后 SQL 快照分别逐字节一致。 |

在独立 Samples 克隆中检出本节固定交付提交，按各自 README 重现。InterceptionDemo 从 `aspnet-core` 分别运行原版及 R5，使用独立空缓存与两个回执目录。双库从样例根目录运行 `python3 -B aspnet-core/validation/verify-r5.py --output /绝对路径/公开验收回执`，自动取得签后材料。该命令收集源、包图、实载程序集与 SQL 断言，并回收专用资源。[拦截公开复跑](https://github.com/dusdong/aspnetboilerplate-samples/blob/841814285e6a3663520d0b7fd1576ce2eb73c3c0/InterceptionDemo/aspnet-core/validation/README.md) · [双库公开复跑](https://github.com/dusdong/aspnetboilerplate-samples/blob/841814285e6a3663520d0b7fd1576ce2eb73c3c0/MultipleDbContextEfCoreDemo/README.md#r5-双库验收)

本地候选 `delivery-3/`、公开候选 `samples-public-3/` 及交付复跑 `samples-public-4/` 原始回执均位于验收机受控目录 `.local-release/prepare-r5-webhook-outbound-release/`。本地冻结验收和公开候选均通过上述定向场景。独立的固定双库原版为 `128c1ffa785b929fc61f710f8f6f01b25802084c`，其中 Course 仓储连接到 Default，写入和读回均为 SQL 208。原版和首轮 R5 继续按各自固定输入复跑。[本地冻结交接指南](../maintenance/r5-webhook-stable-handoff.md#固定输入和接收材料) · [历史拦截复跑](#复跑命令与原件位置) · [历史双库复跑](#45-r5-公开包双库实测)

## 五、首批候选二：InterceptionDemo

### 5.1 已确认的参考价值

Core 项目声明 .NET 8、ABP 9.0.0。关键注册器监听 Castle 的组件注册事件，筛选 `IApplicationService` 实现，并添加 `AbpAsyncDeterminationInterceptor` 对应的拦截器。[R07][R08]

参考价值主要集中在少量拦截器与注册代码，适合迁入精简测试宿主。

### 5.2 建议保留的内容

- 拦截器注册过程。
- 用于展示同步与异步调用的最小应用服务。
- 能检查执行顺序、返回值和异常的记录方式。
- 当前维护版所需的依赖注入与模块启动代码。

不要因为原目录来自完整模板，就把其中的账户页面、主题及所有前端依赖一起升级。

### 5.3 建议验收用例

| 编号 | 场景 | 要证明的结果 |
| --- | --- | --- |
| INT-01 | 服务注册 | 目标服务得到预期拦截，非目标服务符合约定 |
| INT-02 | 同步调用 | 返回值和前后执行顺序正确 |
| INT-03 | 返回 Task | 异步完成与后置动作顺序正确 |
| INT-04 | 返回 Task&lt;T&gt; | 结果正确传播，无额外阻塞 |
| INT-05 | 同步或异步异常 | 异常按约定传播，必要清理仍执行 |
| INT-06 | 取消路径 | 如果接口支持取消，取消行为符合约定 |
| INT-07 | 与工作单元或审计组合 | 多个实际启用的拦截器按预期协同 |
| INT-08 | 并发请求 | 不共享或污染应属于单次调用的状态 |

上表保留最初的选例口径。双侧十七例已覆盖目标任务取消令牌、同一代理的重叠调用、异步成功及异常的审计写入和工作单元生命周期。双库样例另有真实 SQL 对照，分别验证事务回滚与旧审计列的实际存储。[取消传播](#int-06-目标任务取消传播) · [审计写入](#int-07-审计与默认计时组合) · [并发隔离](#int-08-并发隔离) · [工作单元生命周期](#默认计时与工作单元生命周期) · [DB-05](#db-05-单库事务实测) · [旧库审计列](#旧库审计参数实际落库)

## 六、其他样例怎样取舍？

### 6.1 PlugInDemo：按需重建现代宿主

旧样例采用 `Global.asax` / `AbpWebApplication`，通过插件目录加载模块；插件项目目标为 .NET Framework 4.6.1，并使用 Windows `copy /Y` 构建后命令复制 DLL。[R14][R15]

建议保留其机制参考：

- 无直接项目引用时的插件发现。
- 模块初始化与依赖注入。
- 必要的后台服务注册。
- 插件与宿主的程序集加载关系。

如果业务确实使用插件，应在当前支持的 .NET 宿主中重建小型验证项目。先明确“支持哪些已经编译的消费者”，再测试 `Du.Abp.*` 发行包及其程序集能否满足这个范围。

**不承诺所有 ABP 3.4 时代的历史插件都能在新维护版中直接运行。** PackageId、命名空间与程序集身份是不同层面的兼容事项。

### 6.2 SimpleTaskSystem：需要业务场景时再采用

该项目可提供真实业务交互的参考，但自带的 Angular 与后端依赖形成另一套维护组合。[R09][R10]

只有它的任务业务流程能补足当前验收项目时，才有必要提取或升级。基本框架接线已经由启动模板覆盖的部分，可共用现有验收基础。

### 6.3 SqliteDemo、JSON 列等数据库样例：由实际需求决定

`SqliteDemo` 的项目声明仍处于 .NET Core 2.0、EF Core 2.0.1；JSON 列示例则基于 .NET 7、EF Core 7，并展示租户实体的 JSON 元数据。[R12][R16][R17]

它们可以提供思路，但应在真实使用对应数据库能力时再建立现代验证场景。不必为了示例目录齐全而新增多个数据库支持承诺。

这也不改变独立 SQLite 库项目不使用 ABP 的既定边界。

### 6.4 AbpWpfDemo：保留参考，不列入首批支持

该示例采用 .NET Framework 4.6.1，并引用旧版 ABP、WPF 相关程序集。[R13]

本维护计划的首批目标是原生跨 Windows、Linux、macOS 的当前技术路线，因此不将这个历史桌面示例纳入必须升级的项目。若以后需要桌面宿主，可单独参考其框架启动和依赖注入思路。

### 6.5 没有深入检查的目录

仓库还有后台任务、消息、GraphQL、身份认证、其他数据库等示例。本次没有对全部目录完成逐项审计。

不能将本文的抽查结论扩大成“其他样例全部无用”，也不能据此宣称它们已经适合当前生产版本。后续只为实际使用或承诺支持的能力选择样例。

## 七、与现有维护项目的分工

| 对象 | 主要验收职责 |
| --- | --- |
| 经典 ABP 主仓库及其测试 | 框架实现与局部行为 |
| abp-ng2-module 与 Web Resources | Angular 适配、脚本、类型和前后端协议 |
| module-zero-core-template | 完整应用主链：启动、登录、权限、租户、本地化、资源加载 |
| 精选 samples | 多 DbContext、拦截器、插件等专项能力 |
| 真实业务项目 | 实际配置、数据模型、定制行为与端到端结果 |

免费启动模板的定位与源码说明见 [R18]。

这几层应互相补充：

- 样例中出现框架缺陷时，将最小复现与必要回归放到合适位置。
- 不必让每个样例携带一份完整账户管理界面。
- 不要求所有样例随每次无关补丁全量运行；根据变更影响和发布承诺选择验证。
- 最终发行仍要有真实应用消费结果，不能仅依赖演示项目。

AutoMapper 的完整行为兼容，需要使用真实业务 Profile、集合更新和查询投影配置。samples 仓库本身不是这一要求的替代证明。

## 八、如果 fork，怎样保持维护范围可控？

### 8.1 参考 fork 的职责

如果创建整仓 fork，建议在首页明确：

- 固定的上游仓库与提交。
- 仓库主要用途。
- 哪些目录已维护、哪些只是原样保留的历史示例。
- 每个维护样例已验证的版本与环境。
- 上游参考目录不代表对外支持承诺。

无需仅为了表示“已接管”，就给全部历史样例创建升级任务。

### 8.2 精选样例的职责

正式进入维护范围的样例，应同时具备：

1. 明确的框架能力或用户场景。
2. 简短、准确的运行说明。
3. 固定、可还原的依赖组合。
4. 可观察的成功与失败结果。
5. 可自动验证的关键行为。
6. 与当前发行包对应的验收记录。

无法说明它验证了什么、服务于哪个消费者的样例，先保留为参考。

### 8.3 保留来源与许可证

仓库 MIT 许可允许使用和修改，并要求保留相关版权和许可文本。[R03]

提取源码时，建议记录：

| 来源字段 | 内容 |
| --- | --- |
| 上游仓库 | 原始 repository URL |
| 固定提交 | 完整 commit SHA |
| 原始目录或文件 | 被移植内容的位置 |
| 修改范围 | 升级、删除或重构的内容 |
| 许可证 | 保留的版权和许可文本 |
| 对应验收 | 用例、环境与结果 |

复制进样例的其他库、静态资源和依赖仍按各自许可处理；根目录 MIT 不自动覆盖所有第三方内容。

## 九、如何让样例真正验证 Du.Abp 发行包？

### 9.1 增加实际包消费路径

开发时可以使用源码引用，但最终发行验收应增加一条消费**实际打包产物**的路径：

- 使用候选 `Du.Abp.*` 包安装样例。
- 检查直接与传递依赖。
- 检查发布目录中的程序集。
- 在承诺支持的环境中运行。
- 将结果关联到具体源码和包版本。

原因是 NuGet 依赖按包标识与版本关系解析；源码引用跑通，不能证明改名后的包已形成正确的依赖闭包。[R19]

应特别检查：是否仍有其他包拉入原始 `Abp.*`，是否出现同名程序集资产，以及承诺支持的反射或插件加载路径是否正常。

### 9.2 对每个样例声明验证范围

| 维度 | 应记录什么 |
| --- | --- |
| 框架来源 | 上游基线、维护提交、候选包版本 |
| 运行环境 | .NET SDK、目标框架、操作系统 |
| 数据库 | Provider、版本与连接模式 |
| 前端 | 如果存在，记录 Angular、适配器、资源包及锁文件 |
| 用例 | 本样例具体证明的能力 |
| 限制 | 未验证、暂不支持或需额外条件的场景 |

运行成功后，只发布与证据一致的支持声明；不由一个 Provider 的通过结果推断所有 Provider，也不由源码编译成功推断所有已编译插件兼容。

### 9.3 测试数据与可重复执行

样例应使用专用测试数据和清楚的初始化、清理方式。失败后可以再次执行，且不会污染其他样例。

对数据库提交与回滚，应设置可验证的结果；对异步拦截，应观察执行顺序和结束状态。避免以“页面没有报错”作为唯一通过标准。

## 十、实施顺序与下一轮清单

### 10.1 建议顺序

| 阶段 | 工作 | 交付 |
| --- | --- | --- |
| 0：记录来源 | 固定本次上游提交与样例清单 | 来源说明与范围决策 |
| 1：确定目标 | 选择真实消费项目、运行版本与首个 Provider | 小范围支持矩阵 |
| 2：迁入两个候选 | 多 DbContext 与拦截器；保留必要代码 | 能构建的候选验收项目 |
| 3：消费候选包 | 使用实际 Du.Abp 包，核对依赖与程序集 | 包消费检查记录 |
| 4：补充行为验证 | 执行相应数据库、异步和错误路径用例 | 可重复的验收结果 |
| 5：形成维护规则 | 发布运行说明、来源、支持范围与限制 | 精选样例维护入口 |

首批候选数量建议控制为两个。插件或数据库专题应由真实需求触发，而不是为了覆盖原仓库所有目录。

### 10.2 可直接转为待办的清单

- [ ] 将上游固定到 `e53d60895d354eb066c39d73c9e38c0c133fc69b`。
- [ ] 记录当前不承诺整仓维护。
- [ ] 选择首个支持的 .NET、操作系统与数据库组合。
- [ ] 提取多 DbContext 示例必要部分。
- [ ] 提取拦截器示例必要部分。
- [ ] 保留 MIT 版权和来源信息。
- [ ] 消费候选 `Du.Abp.*` 包并检查依赖闭包。
- [ ] 为选定能力补充有明确结果的回归用例。
- [ ] 与启动模板、真实应用分工，减少重复界面维护。
- [ ] 发布说明中区分已验证范围与历史参考目录。

以上全部为拟议待办。当前交付仅为文档，没有执行 fork、代码迁移、构建、运行测试或包发布。

## 十一、决策摘要

**当前定位：参考来源。**

**首批候选：MultipleDbContextEfCoreDemo、InterceptionDemo。**

**按需扩展：插件、实际使用的数据库与业务专题。**

**暂不承诺：整仓升级、所有历史框架版本、全部 UI 与数据库组合。**

对长期维护发行版而言，这个仓库最有价值的部分，是可以转化为清晰兼容证据的少量场景。先让这些场景可靠地消费自己的发行包，再决定是否扩大样例维护范围。


---

## 参考资料

以下源码引用均固定到本次读取的提交；在线文档可能继续更新。

- [R01：仓库 README：示例集合的定位][R01]
- [R02：本次固定提交及更新主题][R02]
- [R03：根目录 MIT LICENSE][R03]
- [R04：多 DbContext 示例：Core 项目][R04]
- [R05：多 DbContext 示例：README 与迁移步骤][R05]
- [R06：多 DbContext 示例：上下文注册实现][R06]
- [R07：拦截器示例：Core 项目][R07]
- [R08：拦截器示例：注册实现][R08]
- [R09：SimpleTaskSystem：Core 项目][R09]
- [R10：SimpleTaskSystem：Angular 依赖][R10]
- [R11：SimpleTaskSystem-Core：旧 Core 项目][R11]
- [R12：SQLite 示例：EF Core 项目][R12]
- [R13：WPF 示例：UI 项目][R13]
- [R14：插件示例：插件项目与构建后事件][R14]
- [R15：插件示例：Global.asax 入口][R15]
- [R16：JSON 列示例：README][R16]
- [R17：JSON 列示例：EF Core 项目][R17]
- [R18：免费启动模板 README：用途与许可证][R18]
- [R19：Microsoft：NuGet 依赖解析][R19]

[R01]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/README.md
[R02]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/commit/e53d60895d354eb066c39d73c9e38c0c133fc69b
[R03]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/LICENSE
[R04]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/MultipleDbContextEfCoreDemo/aspnet-core/src/MultipleDbContextEfCoreDemo.Core/MultipleDbContextEfCoreDemo.Core.csproj
[R05]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/MultipleDbContextEfCoreDemo/README.md
[R06]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/MultipleDbContextEfCoreDemo/aspnet-core/src/MultipleDbContextEfCoreDemo.EntityFrameworkCore/EntityFrameworkCore/MultipleDbContextEfCoreDemoEntityFrameworkModule.cs
[R07]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/InterceptionDemo/aspnet-core/src/InterceptionDemo.Core/InterceptionDemo.Core.csproj
[R08]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/Interceptors/MeasureDurationInterceptorRegistrar.cs
[R09]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.Core/SimpleTaskSystem.Core.csproj
[R10]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/SimpleTaskSystem/angular/package.json
[R11]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/SimpleTaskSystem-Core/src/Acme.SimpleTaskApp.Core/Acme.SimpleTaskApp.Core.csproj
[R12]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/SqliteDemo/aspnet-core/src/Volo.SqliteDemo.EntityFrameworkCore/Volo.SqliteDemo.EntityFrameworkCore.csproj
[R13]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/AbpWpfDemo/AbpWpfDemo.UI/AbpWpfDemo.UI.csproj
[R14]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/PlugInDemo/PlugIns/DatabaseMaintainer/DatabaseMaintainer.csproj
[R15]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/PlugInDemo/PlugInDemo.Web/Global.asax.cs
[R16]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/AbpCoreEf7JsonColumnDemo/README.md
[R17]: https://github.com/aspnetboilerplate/aspnetboilerplate-samples/blob/e53d60895d354eb066c39d73c9e38c0c133fc69b/AbpCoreEf7JsonColumnDemo/aspnet-core/src/AbpCoreEf7JsonColumnDemo.EntityFrameworkCore/AbpCoreEf7JsonColumnDemo.EntityFrameworkCore.csproj
[R18]: https://github.com/aspnetboilerplate/module-zero-core-template/blob/2e9536872673a7ff1986a19e798c51684d16afe5/README.md
[R19]: https://learn.microsoft.com/en-us/nuget/concepts/dependency-resolution

