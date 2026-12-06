# R5 适配器指定目标的离线交接

截至 2026-12-06，主仓 `2b118be6` 已交付两版目标宿主的失败取证及时间戳诊断，两项专项各 4/4。本轮已汇入两个版本的四份脱敏材料，并提供目标宿主离线命令。四份回执已逐项对照原件，断网、搬移及错配用例均通过独立复核。OpenSpec 已完成 **4/4**，稳定规范已同步，原专项已本地归档。[复跑入口与回执](../../validation/automapper/adapter-receipts/README.md) · [归档任务](../../openspec/changes/archive/2026-12-06-replay-r5-adapter-target-host-results/tasks.md)

## 四份输入和复核读数

四轮均使用指定 macOS ARM64 宿主、SDK `10.0.404` 和 nuget.org，各自严格还原原生退出 1。表中“每码”分别指 `NU3028` 和 `NU3037`。按包 ID、版本、签名角色、诊断码与相应证书指纹去重，逐项目保留原始行与末尾重印的位置。

| 适配器／内核 | 入口 | 第三方报错包版本数 | 正式回执可重算的结果 |
| --- | --- | ---: | --- |
| `10.5.4 / 10.5.4` | 冻结单根消费者 | 11 | 每码 14 条，时间戳角色均属 G3 |
| `10.5.4 / 10.5.4` | Samples `ca9eb2e9` 常规 Web.Host | 32 | 五项目原始每码 128 条，去重每码 47 条。时间戳角色为 43 组 G3、4 组 G2，包含单根全部 11 个包版本 |
| `10.5.2 / 10.5.1` | 冻结单根消费者 | 11 | 每码 14 条，时间戳角色均属 G3 |
| `10.5.2 / 10.5.1` | Samples `3cf1c6be` InterceptionProbe | 11 | 三项目原始每码 42 条，去重每码 14 条，与同版单根的 28 项诊断逐项匹配 |

当前版材料源自取证机 Git 目录中的 `r5-sample-observed-host-20261206/adapter-target/{consumer-official,host-official}/`，历史版源自 `r5-adapter-chain-followthrough-20261206/history/target/official/{consumer,sample}/`。独立复核逐轮核对了 `restore.log`、命令退出、诊断明细的原件摘要及摘录对应关系。四轮后续四包逐件验签、Release、实载及业务均未执行。后续三件代表包验证仅按本批留存实物引用，原失败轮的三件整包摘要缺失。[目标回执与分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [时间戳实物依据](r5-adapter-target-follow-through.md#三件代表包的逐件验签与链节点)

## 复跑命令与本地结果

在包含本轮脚本和回执的普通克隆根目录运行以下命令。两种模式均可断网执行。

```bash
python3 -I -B eng/replay_r5_adapter_receipts.py
python3 -I -B eng/replay_r5_adapter_receipts.py --target-host
```

独立复核通过 `git clone --no-local` 取得 `2b118be6`，再复制工作树中的未提交候选脚本和五份目标宿主 JSON。该副本的 `.git` 中没有取证原件。macOS 进程沙盒以 `deny network*` 禁止网络，正对照可连接本地 TCP 监听，受限进程收到 `Operation not permitted`。两种模式均退出 `0`，整份克隆搬移后也均退出 `0`，各自前后报告逐字节一致。无参数报告与 `2b118be6` 旧报告逐字节一致，SHA-256 为 `25804ea84601c19fa7cc2e9665532db8de7f2a7cc4dde17bd3caa343a0b3b7e8`。目标报告 SHA-256 为 `09f8a5d295d37267afce7f7a1cfef11b3109211a4d3b47a2e647c82476dacf0a`。

删除或改写摘录、双向整份替换历史版两个入口、将两份历史材料同时调换、跨版替换、放入旧维护机回执、传入未知或多余参数，均退出 `1` 并定位到文件或参数，标准输出为空。本地 Python `3.12.14` 和 `3.14.7` 的定向各通过 12/12，正式维护入口的 CONF-01 各通过 49/49、全套各通过 430/430，零失败、错误和跳过。OpenSpec 定向、全仓严格校验 19/19、历史归档检查 117/117 均通过。[回归用例](../../eng/tests/test_replay_r5_adapter_receipts.py) · [正式维护入口](../../eng/tests/run_verify_maintenance_python_tests.py)

## 重启现场工作的条件

| 工作 | 承接方和启动条件 | 回交内容 |
| --- | --- | --- |
| 适配器严格还原 | 宿主或 NuGet 维护者取得支持的宿主／SDK 变化、新签名实物，或采用方给出具体依赖边与业务影响 | 记录变更前后身份，在正常信任条件下先验受影响代表件，再对受影响入口用新空缓存执行。还原成功后核对同轮验签、Release、实载及对应映射或拦截业务。[分版复验](r5-adapter-strict-restore.md#指定目标的分版维护决定) |
| 实际应用迁移 | 部署方可先登记脱敏位置。应用修订或发布物、两代 Host/Migrator、隔离库、可恢复备份、同租户业务键齐备 | 从任务 1.2 建源端恢复和读回基线，现为 1/5。[现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) |
| 下一维护窗口或新事件 | 维护者从各自检查点续查上游、公告、Issues 和仓库级评论 | 逐入口登记影响与下轮起点。CVE-2026-56158 按独立官方资料检查点续查。AUTH-02 可按侧收件，跨实例恢复 D、冻结 ERROR-01 按原条件承接。[来源与独立事项](r5-post-release-review-2026-12-06.md#有触发条件的工作) |
