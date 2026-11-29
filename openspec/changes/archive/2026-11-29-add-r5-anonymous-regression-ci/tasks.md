# R5 匿名判定回归 CI 实施任务

## 1. 主仓 Python 入口与失效验证

- [x] 1.1 新增 `eng/tests/run_verify_r5_anonymous_tests.py`，按 BOOT-01、TENANT-01、LANG-01 独立加载并运行既有用例，输出各组发现、实际执行、失败、错误和跳过数及总计。在完整干净候选树上记录 Python 3.12 版本，执行 `python3 -E -S -B eng/tests/run_verify_r5_anonymous_tests.py`，核对三组均有实际执行，均通过且退出 `0`。以 `17/22/15` 和总计 `54` 作为当前对照。
- [x] 1.2 从独立临时副本分别注入现有断言失败、测试执行异常和模块加载异常，用 1.1 的同一命令记录各次实际退出码、所属组计数和诊断，确认都返回非零，加载占位未计入实际执行。
- [x] 1.3 分别在临时副本移走 LANG-01 测试模块、只保留空的 LANG-01 测试模块、令 LANG-01 用例全部跳过，以及让全部三组为零。用 1.1 的同一命令核对对应组原因和每次非零退出。移走 LANG-01 时保留 BOOT-01、TENANT-01，确认其余两组仍通过（当前对照共 39 项）且整体失败。记录后清理临时副本并核对原候选内容。

## 2. GitHub Actions 接入与远端取证

- [x] 2.1 新增 `.github/workflows/verify-r5-anonymous.yml`，核对 `verify-r5-anonymous` 作业从触发提交的完整主仓检出以 Python 3.12 运行 1.1 的同一命令，失败原样传播，分组日志及摘要可见。检查 `main` 与取证分支共用的 `push.paths` 命中三份实现、三组测试及夹具、共享与传递依赖（包括 `docs/maintenance/baseline-tools/inventory.py`）、CI 入口和工作流自身。核对 R0 的工作流与定向入口差异为空。
- [x] 2.2 实施进入 GitHub `main` 后，按准确实施 SHA 回读 R5 检查实际名称、运行链接、Python 版本、三个组的完整计数、退出状态和运行结论，确认日志检出的 SHA 与实施 SHA 一致。
- [x] 2.3 优先核对已有的单实现脚本 `push`。无合格事件时，在原工作树按设计使用独立临时索引和 Git 对象，获授权后通过临时远端分支的第二次推送补做取证。记录 `push` 事件、分支、`before`、`after`、唯一文件差异、`head_sha` 和实际检出 SHA、R5 运行链接及三组结果。补做探针时确认探针提交未进入 `main`，保存回执后清理本轮自建的临时索引及远端取证分支。

## 3. 证据登记与集成核对

- [x] 3.1 在现有匿名验收指南登记 `main` 实施和单文件触发证据各自的完整 SHA、检查名、运行链接、按组发现／实际执行／失败／错误／跳过计数、退出状态与结论。保留 R0 基线和三项 Chrome / SQL Server 实测证据入口，核对链接与记录的证据身份。
- [x] 3.2 用 `openspec-cn validate add-r5-anonymous-regression-ci --strict --no-interactive`、`openspec-cn validate --all --strict --no-interactive` 和 Git 差异检查复核集成，核对只存在计划范围内的变更，登记实际命令、环境、运行和证据终态。
