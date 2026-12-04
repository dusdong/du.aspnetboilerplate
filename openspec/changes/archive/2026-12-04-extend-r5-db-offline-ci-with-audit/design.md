# Design

## Context

主仓 `2b23de5` 的 `eng/r5_db_offline.py` 以 DB 编号拼接测试路径并逐名检查 unittest 输出。工作流已固定事件提交与 Samples gitlink。四组共用样例根目录，审计套件的文件名采用 `test_audit_*.py`。旧审计参数四例从 Samples `98e9e5c9` 已可运行，回滚四例从 A 取得。

## Goals / Non-Goals

保持维护者现有的总命令与工作流路径，给普通克隆、推送和手动作业提供一致的组别和诊断。作业复验回执判定。真实 SQL 结论沿用样例页相应现场记录。

## Decisions

- 在既有组清单上明确每组名称、脚本和预期标识。继续调用 DB-05、DB-07 原命令，审计组分别指向 `test_audit_parameters.py` 与 A 的 `test_audit_rollback.py`。逐组核对具名结果及子进程退出码，最后汇总退出。两个审计组均有 `test_complete_receipt`，以组和名称共同识别用例。
- 沿用 `eng/tests/test_r5_db_offline.py` 的夹具，在普通主仓克隆中生成四组临时测试脚本。保留 DB-05 原三种反例。对新增审计组分三轮施加断言失败、跳过、漏跑。选择至少一轮让旧审计参数组失败，以便检查随后运行的回滚审计组仍完整。
- 同步工作流的作业说明、输入错误摘要和测试结果摘要，保留三个既有推送路径和手动入口。普通克隆从 `aspnetboilerplate-samples/MultipleDbContextEfCoreDemo` 运行 `python3 -B ../../eng/r5_db_offline.py`。

## Risks / Trade-offs

如果先推送四组工作流，旧 gitlink 缺少 A 的文件，首次 CI 会因输入不齐失败。先取得含 A 四例且可从登记远端获取的 Samples 提交，再在同一个主仓接入提交更新 gitlink、判定脚本和工作流。用这次真实推送核对四组与两仓身份即可形成托管回执。[既有七例托管基线](../../../../docs/validation/samples.md#双库离线-ci)
