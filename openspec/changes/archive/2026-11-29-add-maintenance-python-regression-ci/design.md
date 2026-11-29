# Design

## Context

`verify-r5-anonymous` 使用固定的 BOOT-01、TENANT-01、LANG-01 三组。CONF-01 的测试通过标准库夹具验证判定器，现场报告的复核另有需要原件及双侧清单的入口。新检查覆盖的是可由普通 Git 检出复现的测试。[匿名分组入口](../../../../eng/tests/run_verify_r5_anonymous_tests.py) · [CONF-01 定向测试](../../../../eng/tests/test_r5_angular_anonymous_user_configuration.py) · [现场报告复核](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#只读复核正式报告)

## Goals / Non-Goals

让维护者在同一提交看见 CONF-01 是否实际执行，以及主仓其他 Python 测试是否通过。R0、既有匿名三组、浏览器实跑各自继续提供原范围的结果。

## Decisions

1. **用真正的 Git 检出。** 规划时以 `60ef394` 做深度 1 的干净浅克隆，未初始化子模块，在 macOS ARM64 用 Python 3.12.14 的 `-E -S -B` 模式运行定向 49/49、全套 192/192。对同提交的纯文件导出，定向 49/49、匿名分组 54/54 通过，全套有 4 个断言失败。公开包回退用例要读取受跟踪归档的 Git 状态，复跑从仓库根执行并保留 Git 元数据。[回退用例](../../../../eng/tests/test_r5_public_switch.py)
2. **分两次执行并分别计数。** 从准确路径加载 `eng/tests/test_r5_angular_anonymous_user_configuration.py`，全套以 `eng/tests` 为发现根、`test_*.py` 为模式。输出两份结果，各附实际退出状态。历史全套的 192 项包含定向的 49 项，实际计数随发现结果更新。优先复用现有对有效执行、跳过和加载错误的判定语义。全套发现遇到模块导入失败时，计入错误并继续实际执行其余可运行用例。有效执行数只统计实际执行的用例，排除加载占位和跳过项。两个范围均产出结果后再确定作业退出状态。[现有分组判定](../../../../eng/tests/run_verify_r5_anonymous_tests.py)
3. **独立工作流覆盖每次主线推送。** 拟用检查名 `verify-maintenance-python`，沿用仓库现有 macOS Runner、固定版本的 checkout／setup-python 和只读权限，检出推送的 SHA，调用同一本地入口。全套读取的输入分布于 `eng/`、维护基线及 OpenSpec 归档，每次 `main` 推送均执行可避免遗漏这些依赖。代价是纯文档推送也占用一次轻量作业。[现有工作流约定](../../../../.github/workflows/verify-r5-anonymous.yml)
4. **按推送核对回执。** 实施交付后，按实施推送的 SHA 核对检出、两个范围的实际计数和退出状态、检查结论及运行链接。利用后续自然产生的仅更新验收回执文档的独立 `main` 推送，从事件的 `before` 到 `after` 核对改动均为回执文档且在既有 R5 匿名工作流的触发路径之外。用该次 `after` 核对同一检查自动触发、检出一致、两个范围均实际执行并通过，并按这次推送留存对应运行链接。第二次回执可直接回读交接。现有 CONF-01 实跑与正式报告摘要继续证明双前端、真实登录、查询与退出。当前 `db01920` 的远端 R0 和匿名三组继续按实际运行登记。[已交付 CI 回执](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-github-ci-回执)

## Risks / Trade-offs

标准库发现可能在模块被删除时成功执行其余测试，也可能在整组跳过时返回成功。通过定向模块缺失、零项、全跳过及组外断言失败的临时夹具验证退出语义。再用仅含导入失败的 CONF-01 模块和一个可通过用例的夹具，核对全套实际执行 1 项、错误 1 项，两份范围结果均可见，整体非零退出。远端状态未取得时，工作计划只登记本地结果和待回读的提交。
