# R5 适配器维护机回执交接与后续安排

截至 2026-12-06，十入口复审已完成并本地归档。维护机两版原严格还原均因签名验证退出 `1`。离线交接变更 **4/4**，逐版输入、时间戳归因和断网重放已完成，稳定规范已同步，变更已本地归档。离线交接时目标宿主严验专项为 **1/4**。后续两版指定 macOS ARM64 严格还原均退出 1，专项 **4/4** 并本地归档。两版包侧均暂不能判定。[专项归档](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-strict-restore/tasks.md) · [离线交接任务](../../openspec/changes/archive/2026-12-06-prepare-r5-adapter-receipt-replay/tasks.md)

## 各批候选范围

| 批次 | 已核对的内容 | 交付时的核对依据 |
| --- | --- | --- |
| 十入口复审归档 | 基于 `f2b016207aa3fe8238bbdae72909de39fce4e919` 的 17 个路径，11 修改、6 新增。归档 6/6。 | 主仓 Git 目录中的 `r5-adapter-strict-20261206/A/archive-manifest.json`，SHA-256 `71fca3981f00a243c32c86e032106791b2cd2bb357ee1c68ce8f853da2fc562c`。 |
| 适配器专项阶段结果 | 8 个路径，与前批无交叉。含两版维护机判断和 1/4 的活动变更。 | 同目录树的 `E/delivery-recheck.json`，SHA-256 `c47e0324d26a4a941c821ead4a733dbfd10fb96e0ee29fe4907f1d7123369500`。交付这 8 项取 `planning[].currentSha256`，该值记录专项实施后的字节。 |

离线交接实施验收时有 15 个路径，实测字节摘要见主仓 Git 目录的 `r5-adapter-replay-20261206/C/candidate-paths.json`。归档后本批交付 16 个路径，包含归档后的五份制品、两处说明、七份回执资料、重放入口及稳定规范的增量，实际路径和摘要见同目录树的 `archive/delivery-manifest.json`。

交付依次使用 17 项原归档、8 项专项执行结果及本批独立增量。第一批从 `A/archive-files` 取稳定规范的原归档字节，第二批按 `E/delivery-recheck.json` 核对实施后的 8 项。工作树最新稳定规范同时含第一批及本批条款，本批仅提交新增的一条需求及三个场景。暂存第一批时须使用原快照，整件暂存最新稳定规范会带入本批增量。[稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-普通克隆可离线核对适配器的维护机失败回执)

## 普通克隆要能回答的问题

| 核对项 | 当前版 `10.5.4` | 历史版 `10.5.2` |
| --- | --- | --- |
| 内核与真实还原结果 | 内核 `10.5.4`，退出 1。残图 14 包，本次可核对四个维护包的缓存字节。 | 内核 `10.5.1`，退出 1。残图 1 包，四个维护包有下载记录，实物对照来自历史批次。 |
| 脱敏诊断 SHA-256 | `c98b654f5f2284a90d501b609796a978a5c0f167ea5c32135bb001db0f6a3f14` | `896e298446b441024e180157836ff26e08558fff042506da9d8a078ea886a13f` |
| 离线核验应读出的结论 | 每版均有 11 个第三方包版本，按包版本和签名类型去除日志末尾重复汇总后，分别有 14 条 `NU3028` 和 14 条 `NU3037`。 | 与当前版相同的诊断集合须从本版材料算出。两份原始维护机回执均止于还原，目标宿主的后续状态见专项。 |

在主仓根目录执行，搬移整套材料后可使用同一条命令。

```sh
python3 -I -B eng/replay_r5_adapter_receipts.py
```

命令只读取脚本相对路径下的索引、两份轮次输入和两份脱敏诊断。索引的独立 SHA-256 为 `d5e7c5fdd2273c0733c3fe424288d5c30f95b64082529ee3f4b1b4eb7608cf3f`。轮次输入 `inputs-10.5.4.json` 的独立 SHA-256 为 `48f3f75656366300635c0c2f9a649a196dfed12d7cd57af28ed508ea3b27e5db`，`inputs-10.5.2.json` 为 `63ffd5dfbe95620845351824275415506b404bf21a40e84b9eda9805b8673f78`。各轮次均保留原日志和原图的来源与摘要，原始文件留在维护机。[仓内输入索引](../../validation/automapper/adapter-receipts/index.json) · [原件身份与检查边界](r5-adapter-strict-restore.md#回执身份)

验收在仅装有命令和五份 JSON 的新目录执行，使用 macOS `sandbox-exec` 强制禁止联网，并以同一本地 TCP 监听器确认正常进程可连接、沙箱进程被系统拒绝。完整目录搬移后复跑，两次报告逐字节相同，退出 `0`。缺件、改件、两版文件互换、改写索引均退出 `1` 并定位文件。[执行入口](../../validation/automapper/README.md#离线复核适配器回执)

## 时间戳判断与平台对照

两版维护机原日志各核对 28 条明细和对应重印，区分了包签名证书与时间戳响应证书。维护机日志记录 `ExplicitDistrust` 与 `Deny`，该轮尚未取得具体链节点和策略。两份代表包在 Windows ARM64 和 Barn Linux ARM64 上分别以相同归档字节实测验签，两边均退出 `0`。签后归档与两份历史业务轮的缓存匹配，维护机失败轮仍缺这两份归档的独立摘要。[时间戳证据与最小补证](../../validation/automapper/adapter-receipts/timestamp-evidence.md)

## 真正需要采用方决定的事项

两版指定目标已收件。宿主、SDK、签名或应用依赖有可验证变化时，按本版冻结输入和独立新空缓存复验。后续处置与实际业务覆盖见分版决定；代表时间戳归因见后续复核。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [时间戳复核](r5-adapter-target-follow-through.md)

Samples 自维护隔离迁移已于 2026-12-07 验收 5/5。其他采用方仍按自己的应用、两代入口、隔离库、备份和业务键复验。AUTH-02 按任一侧可信到件推进，跨实例恢复 D 和下游联动沿既有条件。新的维护窗口从 12 月 6 日逐来源位置续查。[Samples 现场回执](r5-site-runtime-migration.md) · [条件事项](r5-post-release-review-2026-12-06.md#有触发条件的工作) · [来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)
