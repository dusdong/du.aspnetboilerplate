# 任务

- [x] 复核现行登记、原始 CLI、公开实物、冷消费与关联边界
- [x] 复用现有核验工具完成匿名验收及离线复读
- [x] 将版本 2 限于原批第 3、4 件，保留旧读者与隔离接续
- [x] 验证缺项、错件、异常、顺序、禁止重发与历史兼容，更新指南和严格校验

## 验证边界

发行仓 `eng/tests` 下以 Python 3.12.14 `-ESB -m unittest -v` 运行 `test_release_pair`、`test_existing_106`、`test_release_history`、`test_106_stable_publishing`、`test_release_compatibility`、`test_rehearse_106_transition`，63 项通过。合成替身覆盖匿名取件、冷消费、原件复读、逐件登记与关联到 6 后仅重评 7，拒绝错序、漏首败、重复连接、异常及非本件证明。

上述定向检查另核三次实际 CLI 和既有匿名取件原件，未重新运行公开消费或正式登记。实施前后执行 `OPENSPEC_TELEMETRY=0 openspec-cn validate --all --strict --no-interactive`。

2026-12-27 后续[匿名验收](../../../../docs/maintenance/106-release-readiness.md#signalr-单库验收)使用 SDK 10.0.405 冷还原 35 包，依次建立两个连接并分别验证 Echo，符号复用同一主包的消费原件。另行取得 8 份远程源码并核对摘要。离线复读拒绝错件、漏掉首败及服务 PDB 变化。账户、草稿、正式复取和原账写入只用替身，正式连续前缀仍为 2，独立已验 5、6，尚未关联。
