# Tasks

## 1. 主仓离线用例

- [x] 1.1 在 `eng/tests/test_replay_r5_adapter_receipts.py` 用完整仓内材料调用正式命令。逐版核对内核、严格轮及历史业务轮、诊断计数、五种判据及各自的结局。完整输入退出 0。
- [x] 1.2 用三个独立副本分别删除历史版输入、改动当前版诊断一个字节、用另一版输入替换本版文件。断言每例退出非零、指出具体文件且无整批通过结论。再次重放原件确认仍能通过。

## 2. 本地与托管验收

- [x] 2.1 运行 `python3 -I -B -m unittest discover -s eng/tests -p test_replay_r5_adapter_receipts.py -v` 和 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`。核对新增用例名和状态，记录 CONF-01 和 FULL 的实际计数、退出码及受测输入。在实施记录附定向与全仓 OpenSpec 严格校验结果。
- [ ] 2.2 含实现的提交获准进入 `main` 后，从已触发的维护工具 Python 作业回读工作流链接、推送末端和检出 SHA、日志中的新增用例、CONF-01／FULL 及作业终态。若失败，保留原始结果并定位失败用例。实际通过后回填本项。

## 本地验证

- 2026-12-06 05:10–05:11 UTC，Python 3.14.7。受验输入是 `main@f2b016207aa3fe8238bbdae72909de39fce4e919` 的本地工作树，含离线交接的正式脚本、五份 JSON 及复审后的测试。测试文件 SHA-256 为 `66273c2b94fd9cbfc8785289806019c53d85039f639fb60529972a3a2971504a`。
- 隔离副本复核通过。只改写来源释义或增加说明行的两例仍通过。其余输出保留时，更换来源轮次、改错或增添拒绝原因，以及重复、缺失或多报判据的六例均触发预期断言失败。
- 2.1 所列定向命令通过 4/4，全套发现并执行相同四例。CONF-01 通过 49/49，FULL 通过 422/422。两组失败、错误、跳过和加载错误均为 0，两条命令均退出 0。
- `openspec-cn validate cover-r5-adapter-receipt-replay --type change --strict --no-interactive` 验证通过，`openspec-cn validate --all --strict --no-interactive` 通过 20/20，均退出 0。

## Workflow follow-up

- 实施和托管结果齐备后，将增量同步至 `maintenance-baseline` 并归档。交付顺序及现场并行工作见[维护安排](../../../docs/maintenance/r5-adapter-follow-up.md)。
