# R5 匿名判定回归 CI 设计

## Context

主仓 `92d1c9e103004964b70d46cc5dfca3545e17e000` 的 `verify-r0` 使用 Python 3.12，定向入口只发现 `test_verify_r0.py`，之后执行完整 R0。主仓的匿名测试直接调用判定器，以夹具和模拟观测覆盖输入、匿名语义和对照结果。LANG-01 导入 TENANT-01 的测试夹具。三个匿名实现通过 `eng/r3_web_host.py` 和 `eng/r1_restore_inventory.py` 导入 `docs/maintenance/baseline-tools/inventory.py`，因此运行位置需要完整的主仓文件树。[R0 工作流](../../../../.github/workflows/verify-r0.yml) · [R0 定向入口](../../../../eng/tests/run_verify_r0_tests.py) · [共享清单导入](../../../../eng/r1_restore_inventory.py)

用该基线的完整 Git 导出及本机 Python 3.14.7 禁用第三方包执行旧通配命令，三组实际执行 `17/22/15`，总计 54，退出 `0`。只移走 LANG-01 测试模块后，BOOT-01 与 TENANT-01 共 39 项仍全部通过，命令仍退出 `0`。这两次记录用于确认漏组风险和对照测试数量。Python 3.12 的新入口结果须由实施验证取得。[提案](proposal.md) · [增量规范](specs/maintenance-baseline/spec.md)

## Goals / Non-Goals

### 目标

- 让维护者在本机和 GitHub Actions 通过同一命令确认三组判定均实际运行，定位失败或缺失的组。
- 用完整检出和标准库在 CI 复跑，取得准确实施 SHA 与独立自动触发的证据。

### 范围边界

- 工作流范围限于主仓 Python 判定回归。R0 继续复验其固定框架输入，固定 Angular 19.2.1 的 Chrome、Web.Host 和专用 SQL 现场验收继续按各自指南复跑。[匿名验收指南](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md) · [消费者稳定规范](../../../specs/template-maintenance-package-consumption/spec.md)
- `CONF-01`、发行物、组件 gitlink、分支保护和必需检查设置均在本次计划范围之外。

## Decisions

### 按预期模块识别组并汇总结果

新增 `eng/tests/run_verify_r5_anonymous_tests.py`。本机和 Actions 从主仓根目录执行 `python3 -E -S -B eng/tests/run_verify_r5_anonymous_tests.py`。入口定位本仓测试目录并按下表独立加载三组，使用标准库 `unittest` 执行原有测试和夹具。固定的是三个组及对应模块。通配发现可以复现现有基线，但漏掉一个模块时仅依据总数或 `wasSuccessful()` 会给出错误结论。

| 组 | 预期模块（相对于 `eng/tests/`） | 当前参考发现数 |
| --- | --- | ---: |
| BOOT-01 | `test_r5_angular_anonymous_bootstrap.py` | 17 |
| TENANT-01 | `test_r5_angular_anonymous_tenant_switch.py` | 22 |
| LANG-01 | `test_r5_angular_anonymous_language_switch.py` | 15 |

按真实 `TestCase` 统计发现数，按实际进入执行且未跳过的用例记录实际执行数，另列失败、错误和跳过。模块/类夹具级跳过和错误由所属组单独报告，并明确其计数是夹具事件。计算实际执行数时只从已经进入执行的测试中扣除被跳过的用例。检查模块文件位置，捕获每组加载错误并保留异常诊断，将其计作该组错误。加载失败所产生的占位结果不充抵发现数或实际执行数。各组独立生成汇总，对缺失和空组也输出一行。入口仅在三组各自有有效执行、且均通过时退出 `0`。打印总计，覆盖断言失败、运行错误及 `unittest` 报告的其他失败状态。历史的精确数量用于复核和排查。

### 独立 GitHub Actions 检查及路径范围

以 `.github/workflows/verify-r5-anonymous.yml` 注册 `verify-r5-anonymous` 作业。沿用 R0 工作流的受固定提交约束的检出及 Python 设置、macOS runner 与 Python 3.12，完整检出触发提交的主仓树，关闭凭据持久化，无需 sparse checkout 或初始化子模块。只调用上述 Python 命令，直接传播退出码。保留分组日志及汇总，即使命令失败也可查看已得到的诊断。日志登记实际检出 SHA、Python 版本以及推送事件的 `ref`、`before`、`after`。独立工作流让维护者可以直接定位 R5 日志，且只改匿名实现时可按 R5 的路径规则自动运行。

`push.branches` 覆盖 `main` 及专供取证的 `codex/r5-anonymous-ci-evidence-*`。两类分支共用 `push.paths`，包括 `eng/**`、`docs/maintenance/baseline-tools/**` 及 `.github/workflows/verify-r5-anonymous.yml`。`eng/**` 覆盖三份匿名实现、三组测试和夹具、CI 入口、`r3_template_browser.py`、`r3_template_runtime.py`、`r3_web_host.py`、`r1_restore_inventory.py`、`verify.py` 及其余传递实现。用目录模式承接共享依赖和测试夹具扩展；今后若引入这些目录之外的依赖，随同变更补入路径规则。R5 工作流保留原 R0 工作流的独立入口与路径判定。[GitHub Actions 事件及路径过滤](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)

### 用实现单文件推送取证

实施进入 GitHub `main` 后，记录准确实施 SHA `M`，并核对该提交的 `verify-r5-anonymous` 检查、运行链接和三组计数。

**优先复用合格事件。** 查找已有真实推送，以 `main` 上的单脚本推送为先。核对运行由 `push` 自动创建，目标为已存在的受监视分支。读取推送的 `before` 和 `after`，用 `git diff --name-status "$before_sha" "$after_sha"` 确认唯一变更是一个匿名实现脚本。运行的 `head_sha` 和日志中的实际检出均须等于 `after`，并实际执行本次交付的 R5 检查。用该 `after` 绑定自动触发证据。同一提交与运行若满足两项验收条件，可同时支持实施和触发证据。混有工作流或测试改动的推送、首次创建分支的推送和手动运行均不计入触发证据。

**没有合格事件时补做一次探针。** 经授权后，在已核实的原工作树给 `git read-tree`、`git update-index` 和 `git write-tree` 传入 `GIT_INDEX_FILE`，指向本轮临时目录中尚不存在的索引文件。用 `git read-tree` 装载 `M` 的树，从 `M` 读取 `eng/r5_angular_anonymous_language_switch.py` 并附加一行注释，以 `git hash-object -w --stdin` 生成新 blob，保留原文件模式并用 `git update-index --cacheinfo` 只替换临时索引中的该路径。用 `git write-tree` 生成候选树，再通过 `git commit-tree "$evidence_tree" -p "$implementation_sha"` 生成唯一父提交为 `M` 的取证提交 `E`。这组操作使用 Git 对象和临时索引，原工作树、当前分支和当前索引不参与修改。

向新建的 `codex/r5-anonymous-ci-evidence-<标识>` 远端分支推送 `M`，用 `git ls-remote --heads` 确认该分支已存在且指向 `M`。核对 `git diff --name-status "$implementation_sha" "$evidence_sha"` 只有该实现路径，再将同一分支更新到 `E`。用第二次推送的自动 R5 运行取证，回读 `push`、取证分支、`before=M`、`after=E`、`head_sha=E` 及实际检出 `E`，保存差异、检查名、运行链接、结论和三组摘要。确认 `E` 未进入远端 `main`。记录后只清理本轮创建的临时索引及仍指向 `E` 的远端取证分支，核对分支已不存在。

### 用相同入口检验失败路径

从原工作树的完整实施候选导出临时文件副本，在 Python 3.12 下先取得三组正常通过的输出。各反例从干净副本开始，执行同一命令并记录组摘要、诊断与退出码。分别注入现有断言失败、测试执行异常和模块加载异常，再分别验证 LANG-01 模块缺失、模块存在但零项、全跳过，以及三组均为零。只移走 LANG-01 时保留 BOOT-01 与 TENANT-01，须读到两组通过、LANG-01 缺失及整体非零退出。两组共 39 项仅是当前对照。反例完成后清理本轮临时文件副本并核对原候选内容。[增量规范](specs/maintenance-baseline/spec.md)

## Risks / Trade-offs

- 传递依赖或共享夹具改名可能使精准文件清单漏触发。用目录过滤覆盖当前依赖闭包，接受 `eng/` 内其他维护脚本也可能触发短时回归。
- 分支首次推送可能包含基准差异。补做探针时使用远端已经存在的分支和单文件第二次推送，按事件两端提交核对。
- 运行日志可能超出平台保留期。把实施与取证的完整 SHA、事件、运行链接、按组计数和结论登记到现有匿名验收指南，继续引用 R0 运行和三项现场验收原件。
