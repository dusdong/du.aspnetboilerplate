# 读取历史与隔离恢复一件

本文仅供原主符隔离接口及旧证据复验。尚未冻结的新版本另见[新批 NuGet 规则](nuget-batch-policy.md)和[第三版按键恢复接口](release-contract.md#第三版按键恢复接口)。

[Python 交接契约](release-contract.md)的 P3 读者分两种输入。10.6 原账只读。新批次先按[日常进度](release-daily.md)核原尝试，另批恢复只接本地隔离目标。没有正式恢复开关，不会触发旧查账、联网、托管派发或真实上传。

## 旧定稿账本

用 [release_history.status](../../eng/release_history.py) 显式选择旧格式。传入独立登记的 `legacyLedger` 原字节及 SHA-256 和 `roots={"ledger": original_dir}`。若同级有独立修订账本，另须同时提供 `revisionLedger` 原字节及登记摘要。保持原目录关系和原名，所有路径无链接。未提供登记、原件不符或读者不兼容时停止，禁止推测前缀或切换写者。

- [Ledger](../../eng/publish_106_stable.py) 验证原意向、回执、既存登记和有序修订引用。读者复核已验主包的下载、签名成员、冻结成员及验签日志，已验符号另核 DLL 和 PDB。只读离线原件，不刷新签名信任或公开可用性。历史回执若仅以摘要引用任意目录中的额外受理补证，当前无法定位原件，停止核验。
- `records` 按原位置列出尝试、既存凭据或引用。`attempts` 只列真实类型的尝试，一次恢复保留嵌套的 `recovery.prior`、原证明摘要、来源和原结论。`accepted` 保留原值，假值不能推断整次未受理。曾接受残余风险的维护者决定不能用作其他件的证明。
- `revisions` 分别列出修订封存、七字段原引用、关联索引链末摘要和是否已关联。第 13、14 位原附件不抵扣修订。只封存或只有孤立关联索引时不计入连续前缀。内置过渡演练仍按[原入口](../../eng/rehearse_106_transition.py)核专用母本和演练修订。
- `verifiedPrefix`、`firstBlock` 和 `nextAction` 仅报告可核范围。原账至 2 时首阻为 3，原因是 `EXISTING_EVIDENCE_REQUIRED`。3、4 可按[版本 2](106-stable-publishing.md#signalr-实物验收)分别登记。未知的历史归属与处理保留原值。
- 独立 Log4Net 账本按同级原位置复核。`pairVerified` 列独立已验，`pairLinked` 列原账已关联。到 4 或 5 时核 `nextLinkSequence`，只可[另批关联](106-stable-publishing.md#按原序号逐件关联)相应的 5 或 6。`pairReference` 不增加 `attempts`。缺账、原件错绑或摘要冲突时查证，禁止创建新意向。
- 合法追加会改变原账整文件摘要。重启先看 `release_pair.py status` 并核此前的记录和本件新增引用或凭据。旧登记摘要继续保护旧快照，新快照须另核，不得用文件当前值自动刷新。

## 新批先查证

调用 [release_recovery](../../eng/release_recovery.py) 的 `inspect` 和 `prepare`。两者只读，不创建工作目录或加写锁。输入沿用日常 `status` 原件和独立摘要。明确指定 `item={"packageId": ..., "version": ..., "kind": ...}`，必须精确匹配本批冻结键。

```python
import release_recovery
from release_contract import require_entry

inspect = require_entry(release_recovery, "inspect")
prepare = require_entry(release_recovery, "prepare")
history = inspect(view_inputs, view_pins, roots=view_roots, item=key)
proposal = prepare(view_inputs, view_pins, roots=view_roots, item=key)
```

`disposition` 为本件判断。未启动、未知、冲突、在途、占用、未核或过期均无计划。已受理或索引延迟只续验。日常原账的 `attempts`、`firstBlock`、`dailyBlocked` 和 `simulatedPrefix` 保持原义，`verifiedPrefix` 恒为空。

原完整尝试有失败退出、逐次响应和撤销原件时，可另传经独立登记的隔离替身查证原件 `reconciliation`。必须由外部查证确定结论，禁止按 CLI 失败或 404 自动生成。测试中的[合成样例](../../eng/tests/test_release_recovery.py)只用于隔离故障注入。文档按 `release_contract.encode` 编码，字段如下。

| 字段 | 核对要求 |
| --- | --- |
| `schemaVersion, target, batchId, manifestSha256, policySha256, publisher, executionCommit` | 同日常批准，目标固定为 `isolated` |
| `ledgerSha256, approvalSha256, item, intentId, runId, failure` | 原账快照、原候选批准、包含序号及摘要的原件键、原意向和运行，`failure` 为原 `cliReceipt` 事件的 `evidence` 对象 |
| `requests` | 每个上传请求按顺序列 `ordinal`（从 1 起）、`phase, status, outcome`。须逐笔匹配原 CLI，均有明确的 `not-accepted` 结论。成功响应、冲突或缺失响应均不能恢复 |
| `registration, download, conflict, inFlight, observedAt` | 两个目标事实均为 `vacant`，无冲突、无在途，UTC 秒时间不早于原撤销，且在已登记策略时效内 |

只有连续前缀后的原失败件满足全部查证条件才返回 `RECOVERY_REQUIRED`。准备结果的 `missing` 为空时，`recoveryPlan` 和 `recoveryPlanSha256` 供另行核准。计划绑定原意向、失败、原账、查证和计划输入，不生成许可。

## 另批执行并重启复核

沿用日常执行的五根、原 `state` 与全新 `work`。输入为日常执行角色加原 `ledger`、`reconciliation`、`recoveryPlan`，每个角色另传原字节摘要。保留原候选批准 `approval`。将操作许可 `authorization` 换为独立的同件一次授权，`action="recover"`，`items` 仅含该件。另加 `recoveryPlanSha256, priorIntentId, failureSha256` 和 `tools`。后者登记[恢复工具](../../eng/release_recovery_log.py)的 `TOOLS` 两个文件及实际字节摘要。

```python
publish = require_entry(release_recovery, "publish")
result = publish(execution_inputs, execution_pins, roots=roots, work=work, state=state, item=key)
```

原批排他锁内重放原件，复核候选、工具、许可和查证时效。固定在原批目录同级独占创建 `recovery-<planSha256>/`，其中使用原选件计划摘要。一次写入新意向和派发，消耗一次放行，最多启动一个隔离替身。主包不附送符号，符号另核原账的同版主包。SDK 只执行版本查询。隔离回读核归档和成员，消费引用原本地实测。未做公开验签、符号服务或公开消费。

重启用原日常查看输入另加已独立核实的 `recoveryLedger` 原字节和摘要，调用 `inspect`。恢复账本名为 `recovery-<planSha256>-ledger.json`，内含恢复计划、查证、独立授权、新意向及逐条回执引用。`recoveryAttempt` 与原尝试分存，`recoveryClosed` 只表示本件隔离结果。恢复成功后余件另评，不改日常前缀，不自动续发。恢复件受理后若索引延迟或验收中断，按下节续验。再次失败、未知、孤证、索引不明或重复申请均停止，保留全部目录和原件。禁止换根、删除重建、恢复第二次或交给旧写者。

## 已受理恢复件只续验和补记

`inspect` 报告 `nextAction="verify"` 时，使用原 `ledger`、当前 `recoveryLedger` 及其独立原字节摘要。两次调用均要重读原账、恢复账本和原件，核当前索引、收件登记、候选、工具、执行指针、同版主包和本地实测。必须保留原批独占目录。查证仍未知、实物冲突、许可不符或索引不可见时停止，不得再发。

1. 用 `release_recovery.VERIFY` 所列角色（日常执行角色加两本账）和日常五个根。沿用原候选批准，换用独立的 `authorization`。按本件恢复许可的字段固定原计划和首败，改为 `action="verify-recovery"`，加 `recoveryIntentId` 及 `acceptanceSha256`，分别取已受理的恢复意向和恢复账本 `acceptance` 事件的 `evidence.sha256`。核当前恢复工具登记与有效窗口。调用 `verify` 后仅在全新目录分存 `continuation.json`。两个账本保持原字节。
2. 独立核准该回执和摘要后，在上述角色中加入 `continuation`，更新当前 `recoveryLedger` 快照和独立摘要。再次换用单件许可，改为 `action="resume-recovery"`，增加 `continuationSha256`。显式调用 `publish` 补记。传入恢复账本或续验原件后，只允许补记，不调用启动路径。

```python
verify = require_entry(release_recovery, "verify")
proof = verify(check_inputs, check_pins, roots=roots | {"ledger": state},
               work=check_dir, item=key, scope="isolated")
# 独立核准分存回执和补记许可后再进入。
result = publish(append_inputs, append_pins, roots=roots | {"continuation": check_dir},
                 state=state, work=append_dir, item=key)
```

原恢复发送窗口失效后，可为已受理件另批续验和补记，不继承发送权。每次补记在原批锁内只追加尚缺的 `observation, signature, consumer, closure`，逐条留绑定许可及回执。重复进入零新增。中断后先重读两本账及原件。续验过期要另存新回执，已补记部分保留。没有受理记录、落盘不明或索引与原件不符时只查证。关闭后 `nextAction="review-remaining"`，不自动续发。

## 定向复验

在发行仓根执行以下命令。合成样例在临时目录生成，拦截外部进程和网络。历史实物需对已独立登记的原件另行复核。

```sh
python3 -B -m unittest discover -s eng/tests -p test_release_history.py -v
python3 -B -m unittest discover -s eng/tests -p test_release_recovery.py -v
python3 -B -m unittest discover -s eng/tests -p test_release_interruptions.py -v
```
