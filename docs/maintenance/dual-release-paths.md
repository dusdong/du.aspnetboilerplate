# Du.Abp 日常发行与异常恢复

**10.6 原定稿**　先用[原账只读状态入口](106-next-release-preparation.md)核实进度与首阻，再按[单件操作索引](106-stable-publishing.md#原定稿单件操作索引)分步核准。原序列不能重发、跳号或由观察补账。

**2026-12-27 关联完成时的历史快照**　原账连续核至 6/52。第 3、4 件按[SignalR 实物验收](106-stable-publishing.md#signalr-实物验收)逐件登记，历史请求归属仍未知。第 5、6 件按[单库顺序例外](106-stable-publishing.md#按前置先行的单库主符对)独立验收后已[逐件关联](106-stable-publishing.md#按原序号逐件关联)。当时仅可重评第 7 件，未获发送许可。

**新批次目前仅支持离线隔离。** 发行仓提供 [Python 接口](release-contract.md)，下文动作名表示职责。新工具不提供正式发送或公开续验开关。10.6 第 3、4 件和原第 13、14 件禁发，隔离结果不授予任何后件发送许可。

| 要做的事 | 入口和可核范围 |
| --- | --- |
| 选件和制备 | [受控计划](release-selection.md)先核变更与闭包，再做[候选制备和本地冷验](release-candidate.md)。日志补丁一对、核心联动三对用真实未签包核候选及回退，后一组含 SignalR 主动关闭后再次连接 |
| 查看或演练日常进度 | [日常读者与执行器](release-daily.md)核同一冻结批次。上述两组沿用原冷验回执，传输、受理和回读为隔离替身。只计 `simulatedPrefix`，正式 `verifiedPrefix` 仍为空 |
| 核历史或处理中断 | [旧账与单件恢复](release-recovery.md)分开读取旧格式与隔离记录。恢复、补记和中断矩阵用合成样例。原账不动，已受理只续验，恢复再次失败只查证 |

[分项实测](../../openspec/changes/define-dual-release-paths/tasks.md)不抵扣下文的正式验收矩阵。10.6 另见[复跑说明](106-release-readiness.md)和[逐件队列](106-standard-batch-plan.md)。

[新批续验](../../openspec/changes/bound-release-verification/proposal.md)只扩展[隔离检查](release-daily.md#索引延迟时的边界)。可在单件许可内有界等待，按轮留证，锁内重验后由维护者另行启动补记。旧批第 13 位的当次交付证明正按[修订主包提案](../../openspec/changes/verify-106-otel-main-delivery/proposal.md)实施，已支持的范围见[独立修订手册](106-open-telemetry-revision-batch.md)。

## 1. 目标流程

**P4 只做新批正式接入准备。** 原批先按[第 9–12 件询问范本](106-release-approvals.md)逐件核准并测量成本。下表是后续版本的目标，须按[接入任务](../../openspec/changes/define-dual-release-paths/tasks.md#p4-新批正式接入准备)隔离验证，正式试点另批。

| 维护者的操作 | 工具应给出的结果 |
| --- | --- |
| 选定版本，查看 `plan` | 列出相对已验基线的变化、受影响的依赖与消费者、要制备或沿用的精确版本及原因。没有发行变化时结束 |
| 确认范围后 `build`、`verify` | 只制备缺少的合格候选。按独立摘要核实物、来源、签名用途、调试信息和实际消费。生成可核准的冻结清单和缺项 |
| 核准候选后，按精确清单一次授权 `publish` | 逐件核前置、记录意向、放行一次，单独取临时凭据。公开实物、消费和凭据处置核实后才继续。正常路径逐包人工审批为零 |
| 随时查看 `status` | 直接显示已完成范围、首个受阻件、原因、证据位置和下一步。中断后先查原件，不重建或重发 |
| 异常才用 `recover` | 先只读查证。已受理只续验，未知或冲突则停。完整尝试明确未受理且全部恢复条件满足时，另批同件一次 |

换版须另批候选并绑定精确执行提交，批内漂移即停。新批发布身份、受信执行链及信任范围可证等价时，换版无需重复仅登录。首次接入、身份约束或策略变化、执行链变化、等价不可证及异常时停发，另批[独立诊断](../../openspec/changes/define-dual-release-paths/design.md#p4-新批正式接入准备)。每次发送仍重新交换凭据，政策寿命上限不能代替真实处置依据。

例如，若某补丁（假设为 `10.6.1`，未排期）只改一个叶包且原依赖仍兼容，就沿用已验依赖，只制备该包和按策略要求的符号。若改动的是核心包，须检查所有受影响的精确引用，递归纳入必须换版的下游，再验证实际还原图。两种情况都不按上批件数全发，也不套用上批的特殊序号。

### 当前版本能否使用

| 问题 | 所需证据 |
| --- | --- |
| 能否下载、信任和使用 | 精确登记、Listed、主符各自下载及摘要，再看验签、载荷、PDB、源码、冷还原、进程实载和代表调用 |
| 哪一次上传获受理 | 逐次核原意向、目标请求、官方处理结果和当前实物归属。缺原件则标未证实，保留已证实的可用范围 |
| 本次能否写入 | 另核前置、账户策略、权限、目标占用、其他通道及在途、有效授权和独占窗口。仅有 404、没有账本记录或能下载均不授予许可 |

## 2. 清单和证据

版本计划列出产品版本、变更范围、精确依赖、复用关系、符号策略与应验场景。冻结的 `<batch>-manifest.json` 绑定实物和来源，独立核准其摘要。执行事件和原件另存，由 `<batch>-ledger.json` 引用。工具生成材料与索引，维护者不手工造账。清单不能给自己授权、选择任意执行命令或停用强制检查。

日常授权只覆盖指定批次、独立核准的清单及逐件摘要、发布与执行身份、目标、操作、精确包键及顺序和有效期。每次写前重核，撤销、漂移、过期、占用、在途、索引延迟、结果不明或中断都停止后续件。

**已受理但索引延迟时**，先看 `status`。隔离版保持单件 `verify` 许可及显式 `publish` 补记。未来托管拟一次授权分别限定发送、有界查证和补记，依据原意向、受理回执与原账逐件核权留证，已覆盖时不再问人。缺项、超期、预算耗尽或异常即停，查明后重新核准。

显式 `verify` 续验公开实物和消费，另存证据，不推进正式账本。显式重入 `publish` 时，工具在独占窗口核对原账、续验原件和适用授权，只补齐获准的核验记录，不再派发该件。只有从未启动的余件仍获明确授权且满足全部准入条件时才可继续。授权失效另批，结果不明或冲突仍停。

## 3. 工具分工

发行仓提供可独立运行的计划、制备、核验、上传适配、账本与恢复能力。通用选件与拓扑排序只在发行仓定义，调用方提供输入和证据，负责路由与展示。各工具按[调用链分组迁移](../../openspec/changes/define-dual-release-paths/design.md#现有工具职责)。

- 当前核验用 `release_readiness.py`、`observe_106*.py`、`consume_106_ready.py`。匿名取件、在线验签和真实消费会访问外部或写本地证据，须显式选择。
- 当前正式入口 `publish_106_stable.py` 负责本批意向及账本。`existing_106*.py` 处理既存凭据，`rehearse_106_transition.py` 只演练特定过渡。普通补丁不经过这些历史分支。

### 按组停写和复核

1. 停止对受影响批次发起新操作，核对在途执行与权限失效记录，未明则保持停发。保留原始工具、登记摘要、候选、账本目录、失败和孤立回执。按组撤下调用方的写入口，保留共享依赖，不删除模块或切换账本。
2. 停日常组时一并撤下 `release_publish.publish/verify/wait_for_index`，不再制备、写观察或生成新验收件。用 `release_progress.status` 读取原意向和首个阻断。已有恢复记录时同时停恢复组，撤下 `release_recovery.publish/verify`，用原日常账和恢复账调用 `release_recovery.inspect/prepare`，核新旧意向与首败。不得省略恢复账或另开目录。
3. 读者缺失、摘要不符或引用不连续即停。已记意向尚无受理依据时只查证，禁止降级、重派或重传。旧批按原提交、原输入和原命令复验，旧写者不得接管新账。停写期间连补记也不执行。

在发行仓根用以下命令复验。[回退样例](../../eng/tests/test_release_rollback.py)在意向落盘后模拟撤下函数，核查两类原件字节、关联、零新增请求及无恢复计划。[兼容样例](../../eng/tests/test_release_compatibility.py)另核旧命令和禁发。此处演练调用边界，未切换线上工作流。

```sh
python3 -B -m unittest discover -s eng/tests -p test_release_rollback.py -v
python3 -B -m unittest discover -s eng/tests -p test_release_compatibility.py -v
```

## 4. 命名规范

常规工具按职责命名，使用 `snake_case.py` 和 `test_<subject>.py`，不含产品版本号，不复制上一版脚本。批次、版本和种类进入数据和证据目录。保留旧脚本、Actions 和原件。

## 5. 统一入口契约

`plan`、`preflight`、`status`、`final-audit`、`evidence-index` 继续只读，沿用原输出与退出码。`recover inspect` 和 `recover prepare` 只展示事实与计划。当前的 `reconcile` 会写本地账本，不能由只读操作触发。实际恢复须显式 `recover publish`。动作边界与回退见[设计](../../openspec/changes/define-dual-release-paths/design.md#薄入口契约)。

## 6. ABP Framework 的借鉴边界

对照 ABP Framework [11.0.1](https://github.com/abpframework/abp/releases/tag/11.0.1) 的公开源码，采用维护者选版本、工具按清单执行的分工。公开脚本能说明各环节的职责，不能据此断言每次正式发布均无人值守。

| 可核对的实现 | Du.Abp 的选择 |
| --- | --- |
| [发行总入口](https://github.com/abpframework/abp/blob/11.0.1/deploy/_run_all.ps1#L37-L44)串联构建、打包和发布，[项目清单](https://github.com/abpframework/abp/blob/11.0.1/nupkg/common.ps1#L92)供打包遍历 | 保留同一入口和阶段划分。按各包精确版本与变更闭包选件，既有件只验。Git、标签、草稿、Release 与部署另决 |
| [批量上传脚本](https://github.com/abpframework/abp/blob/11.0.1/nupkg/push_packages.ps1#L58-L99)记录失败并含跳重和外层重试 | 保留官方 CLI，逐件记意向、进程、请求及公开结果。遇未知或冲突停后件，禁止跳重和外层自动重试 |
| [公共构建属性](https://github.com/abpframework/abp/blob/11.0.1/common.props#L14-L25)允许主包带 PDB 并使用 Source Link | 作为[后续版本符号对照](release-symbols.md)的一组输入。10.6 保留独立符号 |
| [发布后更新版本](https://github.com/abpframework/abp/blob/11.0.1/.github/workflows/update-versions.yml)由 Release 事件触发 | 新批拟按已核清单和账本生成版本摘要与下一步。公开版本提示与正式验收证据分开，禁止从事件自批进度 |

## 7. 验收矩阵

### 日常路径

| 阶段 | 必须通过的证据 |
| --- | --- |
| 计划和预检 | 独立清单、生产和执行提交、gitlink、依赖闭包、实际 nuspec、包摘要、PDB、Source Link 和候选冷验 |
| 授权和上传 | 有界授权、逐件意向及放行、短期凭据、固定 SDK 和官方源。一次最多启动一个 CLI 进程。核退出 0 和完整目标响应，主包 201 或 202，符号 201 |
| 公开回读 | 受理事实、Registration、下载、可信仓库签名和成员对账。独立符号另核同版 DLL、符号归档、服务 PDB 和调试标识 |
| 消费和关闭 | 独立空缓存、实际还原图、加载和行为、适用集成与回退、凭据撤销或失效、无范围外写入 |

### 异常恢复路径

保留首败、全部请求、意向及证据。只有原完整尝试明确未受理、摘要一致、目标未占用、无在途和冲突且另获同件一次授权才可恢复。恢复先记新意向再消耗一次放行。再次失败或未知只查证，关闭仍须完成适用的公开回读和消费。

### 签名按用途分开处理

- 正式输入沿用[冻结未签件与公开仓库签名](106-signed-consumption.md)。[NuGet 仓库签名](https://learn.microsoft.com/en-us/nuget/reference/signed-packages-reference)覆盖上传到 nuget.org 的包。下载后验证其来源、所有者、可信链、时间戳和载荷。
- 另按目标包核[账户证书设置和指定签名者](https://learn.microsoft.com/en-us/nuget/nuget-org/package-signing-certificates)。未核时保留待核项，继续离线准备。只有明确强制或另有已批准策略时才进入正式作者签名评估，另审材料与授权。
- 隔离测试作者签名须遵守[候选签名规范](../../openspec/specs/release-candidate-verification/spec.md)，使用临时 TSA 和可复核的 RFC 3161 时间戳。`NU3027` 阻止测试交接，测试副本严禁上传。

## 8. 本轮边界

- [10.6 正式任务 3.2](../../openspec/changes/prepare-106-stable-publishing/tasks.md)未完成。5–6 各八步为早期假设前四件已验的回放，后续单库正式验收另列。原 13–14 永久保留原件、禁止发送或替换，[第 13 位](106-next-release-preparation.md#第-13-位修订主包)按独立修订另账封存、另批关联。[第 14 位专项](../../openspec/changes/prepare-106-independent-symbol-release/proposal.md)仅提案。
- 本批主包和符号包仍各自核准。[同源符号对照](release-symbols.md)已比较归档大小、冷还原及本地栈，[Log4Net 单库](106-release-readiness.md#log4net-单库验收)已用独立符号命中真实断点。同源方案的调试与故障对照、消费者需求仍待核，P2.4 未决，继续独立符号。
- 本次演练不授权账户访问、联系支持、登记、上传、标签、草稿、Release、默认版本或生产切换。生产默认仍为 `v10.5.4`。
