# Tasks

## 1. Samples 离线回归

- [x] 1.1 在双库验证目录加入最小构造输入及标准库测试，调用现有 `verify_scenarios`。有效用例须逐项断言两库的四个场景、业务标记、成功行终读及回滚行事务内和终态读数。
- [x] 1.2 为同一组有效输入分别增加 Course 事务内观测缺失、重复和错库的独立用例。保持终态快照一致，逐例核对拒绝原因。在 Samples README 写明离线命令、Python 前提和四例结果的含义。

## 2. 独立复跑与主仓接入

- [x] 2.1 在干净 Samples 克隆只使用受验源码和跟踪夹具离线运行 README 命令。保留四例逐项结果和外层退出码，检查样例页可分别定位离线回归与已有 DB-05 现场证据。
- [x] 2.2 将实际验收输入与拟交付的 Samples 文件核对。按交付授权先交付 Samples、从登记远端取回验证，再接入主仓 gitlink、补记样例页并用 `git ls-tree` 核实。若 DB-07 已先接入，最终组合须包含两项变更，并在该组合复跑四例。

## 验收记录

- 1.1 有效用例逐项核对 Default／Person 与 Second／Course 的提交和回滚、业务标记、成功行终读和回滚行的事务内与终态读数。
- 1.2 三个具名反例直接调用同一核验器，保持两库终态快照一致，分别核对 Course 的零条、两条及错库诊断。[固定版 Samples README](https://github.com/dusdong/aspnetboilerplate-samples/blob/581ccb54b83f31289c92d6176c25b2d9300a7a20/MultipleDbContextEfCoreDemo/README.md#db-05-核验器离线回归)
- 2.1 本地干净候选与公开远端的独立干净克隆均执行 README 命令，四例逐名通过，外层退出 `0`。[离线回归](../../../../docs/validation/samples.md#db-05-核验器离线回归) · [现场 SQL 读数](../../../../docs/validation/samples.md#db-05-单库事务实测)
- 2.2 已从登记远端独立取回 Samples `581ccb54b83f31289c92d6176c25b2d9300a7a20`，核对提交树 `ad39d5cc03e46edd1c64b2f37be483094d3c8e85` 及两项变更摘要。其父提交为 DB-07 的 `dbd83c6810073a1d9cf409c84eec79d750fd20a4`。从远端 `main` 取回主仓 `1075786f8b81b280a352b46c7518530fa46c10df`，用 `git ls-tree` 确认 Samples gitlink 指向 `581ccb54`。推送作业实际检出同一 SHA，CONF-01 定向 49/49、维护工具 Python 全套 407/407，失败、错误和跳过均为零。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1075786f8b81b280a352b46c7518530fa46c10df) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47224802440/job/144676164764) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/581ccb54b83f31289c92d6176c25b2d9300a7a20)

## Workflow follow-up

- 已同步要求、归档变更、更新文档链接并通过严格校验。主仓推送 CI 见上方验收记录。
