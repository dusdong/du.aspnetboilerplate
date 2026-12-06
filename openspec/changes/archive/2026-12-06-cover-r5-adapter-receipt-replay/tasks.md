# Tasks

## 1. 主仓离线用例

- [x] 1.1 在 `eng/tests/test_replay_r5_adapter_receipts.py` 用完整仓内材料调用正式命令。逐版核对内核、严格轮及历史业务轮、诊断计数、五种判据及各自的结局。完整输入退出 0。
- [x] 1.2 用三个独立副本分别删除历史版输入、改动当前版诊断一个字节、用另一版输入替换本版文件。断言每例退出非零、指出具体文件且无整批通过结论。再次重放原件确认仍能通过。

## 2. 本地与托管验收

- [x] 2.1 运行 `python3 -I -B -m unittest discover -s eng/tests -p test_replay_r5_adapter_receipts.py -v` 和 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`。核对新增用例名和状态，记录 CONF-01 和 FULL 的实际计数、退出码及受测输入。在实施记录附定向与全仓 OpenSpec 严格校验结果。
- [x] 2.2 含实现的提交进入 `main` 后，已从维护工具 Python 作业回读工作流链接、推送末端和检出 SHA、四个新增用例、CONF-01／FULL 及作业终态。详见下方托管验收记录。

## 本地验证

- 2026-12-06 05:10–05:11 UTC，Python 3.14.7。受验输入是 `main@f2b016207aa3fe8238bbdae72909de39fce4e919` 的本地工作树，含离线交接的正式脚本、五份 JSON 及复审后的测试。测试文件 SHA-256 为 `66273c2b94fd9cbfc8785289806019c53d85039f639fb60529972a3a2971504a`。
- 隔离副本复核通过。只改写来源释义或增加说明行的两例仍通过。其余输出保留时，更换来源轮次、改错或增添拒绝原因，以及重复、缺失或多报判据的六例均触发预期断言失败。
- 2.1 所列定向命令通过 4/4，全套发现并执行相同四例。CONF-01 通过 49/49，FULL 通过 422/422。两组失败、错误、跳过和加载错误均为 0，两条命令均退出 0。
- `openspec-cn validate cover-r5-adapter-receipt-replay --type change --strict --no-interactive` 验证通过，`openspec-cn validate --all --strict --no-interactive` 通过 20/20，均退出 0。

## 托管验收

- 2026-12-06，GitHub Actions 由 `refs/heads/main` 的真实 `push` 触发。推送起点为 `f2b016207aa3fe8238bbdae72909de39fce4e919`，推送末端与作业实际检出均为 `03b934b9876041d6ba1632913461c5f93fce4fd3`。使用 Python 3.12.10，作业于 05:36:24 UTC 完成，run、job 和 check run 均为 `success`。[工作流 47613766448（第 1 次尝试）](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47613766448/attempts/1) · [作业 145969130357 日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47613766448/job/145969130357)
- CONF-01 发现并执行 49/49，FULL 发现并执行 422/422。两组失败、错误、跳过与加载错误均为 0。两组、`TOTAL` 和作业脚本均退出 0。
- FULL 中 `test_replay_r5_adapter_receipts.AdapterReceiptReplayTests` 的以下四例均实际执行一次，状态均为 `ok`。

  - `test_changed_current_diagnostic_identifies_the_corrupted_file`
  - `test_complete_receipts_report_each_version_and_its_five_criteria`
  - `test_cross_version_input_identifies_the_overwritten_file`
  - `test_missing_historical_input_identifies_the_missing_file`

## 归档

- 2026-12-06，四项任务完成，已将一条需求及其三个场景同步至 `maintenance-baseline`，变更在本地工作树归档。托管验收对应推送末端的实现提交，归档回填和规范同步是在该次托管验收之后完成的本地工作树变更。[稳定规范](../../../specs/maintenance-baseline/spec.md#requirement-维护工具-python-全套持续核对两版适配器离线回执) · [维护安排](../../../../docs/maintenance/r5-adapter-follow-up.md) · [目标宿主严验任务](../2026-12-06-verify-r5-adapter-strict-restore/tasks.md)
