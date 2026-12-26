# Tasks

## 1. 确定开发输入

- [x] 1.1 复算定稿目录、版本表和发行索引，确认独立观测修订只改变一对
- [x] 1.2 分别核对发行前置和包内声明，登记匿名回读、已占用版本以及尚未验证的范围
- [x] 1.3 对齐签名职责、只读核验和单件入口限制，给出下列开发验收样例

## 2. 发行仓只读核验

- [x] 2.1 先固定实际定稿、独立修订和不匹配样例。复用制备工具和索引核验，验证全量 53 件、修订只变两件、生产和执行指针分离
- [x] 2.2 输出按包键关联的前置、声明、还原差异。用 SignalR 和空依赖作正例，用错版、错框架、缺仓库、空 ID、来源漂移和 DLL 变化作反例
- [x] 2.3 复用既有验签与符号核验，区分账户策略未知、允许未签和强制签名。拒绝 `NU3027`、空字段、缺回执、PDB 不配和非签名内容变化
- [x] 2.4 从独立回执核登记、下载及接续条件。覆盖已存在、404、索引延迟、超时、同版异物、非连续前缀、修订位置和中断，断言零上传、零账本写入

## 3. 回归与集成

- [x] 3.1 用实际候选在隔离源冷还原并运行代表性入口，核依赖、实载及行为。记录范围和未执行项，验证空程序不可升级为真实消费
- [x] 3.2 重放已公开件的内容和签名证据。使用错源、缺符号和缺消费样例确认局部成功不提升整线状态。公开全量验收由单件发行变更接续
- [x] 3.3 在发行仓运行新增核验测试及相邻制备、验签、发行和账本回归，执行严格校验和差异检查。记录输入提交、命令、结果、限制和可复核样例

## 2026-12-26 准备记录

定稿与独立观测修订各通过 `prepare_106_stable_packages.py verify`，各含 27 个主包和 26 个新符号。定稿索引重算与登记文件逐字节一致。匿名核对见[标准队列](../../../../docs/maintenance/106-standard-batch-plan.md)。本次未实现核验器、未重新运行验签和消费者，未操作正式发布。

在发行仓根核对既有回归基线。以下 50 项中通过 49 项，`test_real_sign_and_reject` 因未配置 `SIGNED106_IMAGE` 跳过，实际隔离签名需要已核 SDK 和本机 Linux 镜像。该结果仅覆盖现有逻辑，不能勾选第 2、3 节。

```sh
python3 -E -S -B -m unittest eng.tests.test_prepare_106_stable_packages eng.tests.test_finalize_106_package_materials \
  eng.tests.test_verify_106_signed_consumption eng.tests.test_rehearse_106_stable_release \
  eng.tests.test_rehearse_106_transition eng.tests.test_106_stable_publishing
```

## 2026-12-26 发行仓实施与独立复验

以上准备记录保留当时范围。第 2、3 节依据本次实现与复验勾选。发行仓执行基线 `51ffc6b60cba489640a90d807559218a12de72a6` 加本次工作树核验工具，生产基线 `5b5ff94e47972f9ed437152d36a6977805a24ab7`。经典仓生产 `9ef84628b`、执行 `a910ecf97`，集合仓 `90e6ec340`。实物输入、环境、命令、行为断言与限制见[复核指南](../../../../docs/maintenance/106-release-readiness.md)。

- 2.1–2.2 核 53 件、40 条受控边和索引，修订只变两件。以修订误作定稿时退出 1。分列 SignalR 主符发行前置与实际声明、制备图及消费解析。
- 2.3–2.4 核心与模拟 24 项、公开证据 10 项通过。三主包验签、两份公开符号及一份本地配对分列。错用抓取摘要复核验签记录返回 1。账户策略只测分支，实况未知。5–6 共 16 步为内存回放，不产生正式意向。
- 3.1–3.2 本地实际报告及反例 7 项通过，两次冷验各 27 个受控程序集自然实载，Redis 使用字典替身。公开源仅三主包联合消费者，已交叉核缓存与实载摘要。尚未完成全量公开消费、独立安装矩阵或生产宿主验收。

### 3.3 发行仓回归

在发行仓根按复核指南准备 `WORK`、`REPORT_SHA`、`REVISION`，指定已存在的独占临时目录 `TEST_TMP`。初次禁用全部 Git 协议导致测试临时克隆失败，复跑仅为该命令允许本地 file 协议。

```sh
GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 \
TMPDIR="$TEST_TMP" LOCAL106_REPORT="$WORK/report.json" LOCAL106_REVISION="$REVISION" \
LOCAL106_SHA256="$REPORT_SHA" python3 -E -S -B -m unittest -v \
  eng.tests.test_consume_106_ready eng.tests.test_release_readiness \
  eng.tests.test_release_readiness_simulation eng.tests.test_observe_106 \
  eng.tests.test_prepare_106_stable_packages eng.tests.test_finalize_106_package_materials \
  eng.tests.test_verify_106_signed_consumption eng.tests.test_rehearse_106_stable_release \
  eng.tests.test_rehearse_106_transition eng.tests.test_106_stable_publishing \
  eng.tests.test_106_stable_login eng.tests.test_next_major_public \
  eng.tests.test_release_plan eng.tests.test_release_ledger eng.tests.test_unified_consumer \
  eng.tests.test_verify_local_106 eng.tests.test_zero_workspace
openspec-cn validate --all --strict --no-interactive
git diff --check
```

17 套共 212 项，211 通过，1 跳过。缺少本机 Linux 镜像，未复跑 `test_real_sign_and_reject`。本次公开仓库验签不替代隔离测试作者签名。正式操作和[单件发行任务 3.2](../../prepare-106-stable-publishing/tasks.md)保持独立。

发行仓定向校验与全量严格校验通过（31/31），本次文档差异检查通过。
