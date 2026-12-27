# 任务

- [x] 核对原账本、单库及独立修订边界
- [x] 在原锁和原保存入口实现逐件核准及可复核引用
- [x] 同步历史读者、单库状态、过渡演练与普通路径
- [x] 合成演练顺序、异常中断、旧快照、禁止重发和重启，更新指南并严格校验

## 验证边界

发行仓 `eng/tests` 下以 Python 3.12.14 `-ESB -m unittest -v` 运行 `test_release_pair`、`test_106_stable_publishing`、`test_existing_106`、`test_release_history`、`test_release_compatibility`、`test_rehearse_106_transition`、`test_106_stable_login`、`test_release_rollback`，69 项通过。补充错绑和旧快照断言后单库 22 项复验通过。修复正式旧快照误提示后，复验 `test_release_pair` 和 `test_release_history` 共 28 项通过，缺独立账的副本只读检查未提示操作。实施前后执行 `OPENSPEC_TELEMETRY=0 openspec-cn validate --all --strict --no-interactive`。

仅以隔离替身验证关联，正式进度仍为 2/52，独立已验 5、6，未关联、未放行后续件。
