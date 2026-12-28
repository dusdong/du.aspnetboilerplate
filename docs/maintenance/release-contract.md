# 新批次的 Python 交接契约

**已提供的范围**为 Python 3.11+ 的 [release_contract.py](../../eng/release_contract.py) 和[独立格式样本](../../eng/tests/test_release_contract.py)。`API_VERSION = 1`。以下为[隔离流程](dual-release-paths.md)的接口，缺所需能力时阻断。旧命令、工作流、历史材料及禁发规则沿用[原路径](dual-release-paths.md)。不启用新批发送。

## 内存交接

调用方从代码固定导入各模块，用 `release_contract.require_entry(module, name)` 取得对应函数。模块缺失时传 `None`，版本不符或函数缺失抛 `Blocked`。按实际来源与工具摘要核模块，禁止从材料取模块名、函数名或命令。各函数返回可直接输出 JSON 的 `dict`，共享以下参数。

- `inputs: dict[str, bytes]` 按角色传 UTF-8 JSON 原件。`pins: dict[str, str]` 按相同角色另传登记的原字节 SHA-256（64 位小写十六进制）。策略由可信版本登记固定，候选按工具独立记录和核准引用传递，禁止取材料自报值或临时重签。摘要相符只证明字节一致。
- 各动作先以代码确定角色集合，调用 `checked_inputs(inputs, pins, required={...}, optional={...})` 取得按角色解析的对象。新文档 `schemaVersion=1`，唯独新 `manifest` 为 2。只接受整数数值，拒绝嵌套重复字段。新文档的 `encode(document)` 采用 UTF-8、键排序、保留中文、两空格缩进、末尾一个 LF。已有原件禁止重新编码后验摘要。
- `roots: dict[str, Path]` 是只读调用上下文。按动作提供 `source`（发行仓及固定子模块）、`baseline`（已验材料）、`feed`（独立锁定的离线源）、`candidate`（已制备实物）、`evidence`（回执）及 `ledger`（只读进度目录）。`work: Path` 是本次独占的新输出目录，`state: Path` 是发行侧唯一可追加的批次目录。调用方按登记定位，发行侧校验用途和隔离。本机根路径不进入 JSON，文件引用仅为所属根下的相对路径。双方均拒绝越界、链接和错根。
- 调用方校验登记、授权边界和返回绑定。发行侧逐层检查字段白名单、类型、身份、引用、实物和所需证明，拒绝未知字段、凭据、跨批、降级与冒用历史例外。通用解析不替代这些检查。严格区分隔离与正式目标、目录、许可和回执，禁止从样例、模拟或本地成功推断正式进度。

### 普通叶对的调用

[独立成对入口](release-daily.md#普通日志补丁的一对隔离验收)使用 `require_entry(release_component, "run")`。传 `action` 及关键字参数 `directory, runs, batch, registration_sha256, answer_sha256`。两个根为规范绝对 `Path`，只传上下文，批准中绑定路径字节摘要。执行端从登记和批号解析原始角色、位置及独立批准，按原 v1 契约复核。仅隔离中断测试可在 `run` 传 `interrupt_after_acceptance=True`。调用方不得传回执结论或替换运行器。

`status` 不写。执行端独占取锁，调用方须先释放候选和原账锁。缺能力或登记不符时止于本入口。核返回的目标、批号、工具、执行提交、登记、答复、清单及原账摘要，逐项投影 `items`、首阻、缺项与成本。状态未知时不回退到其他写者。受阻返回 `blocked=true`，绑定本身无法确认时可能只有原因和查证提示。首次和补记都先返回单件结果。完整 `run` 在主包返回并独立复读后才另评符号。重入动作均限对应件，绝不由报告授予权限。

## 计划输入

维护者只需表达版本和范围。工具汇集以下七个角色，下文称为计划输入。列表的集合和数量取自当批数据，版本按组件指定。旧版清单与第三方锁由相应原格式读者按登记引用核实，保持原字节。

| 角色 | 关键字段和来源 |
| --- | --- |
| `request` | 维护意向含 `product, releaseLine, baselineId, target, versions, scenarios`。例如 `versions={"Du.Sample.Leaf":"1.2.1"}` 是意向映射，`scenarios` 是入口标识列表 |
| `versions` | 生产映射的 `packages[]` 含 `packageId, version, repository, project, assemblyName, rootNamespace, frameworks, dependencies, inputSha256`。依赖按 `tfm, id, range, include, exclude` 分列，受控边须精确 |
| `baseline` | 已验 `baselineId, manifestSha256, packages[]`，含逐件身份、来源、原版本和依赖、打包输入摘要、实物与验收引用。仅允许在登记覆盖范围内复用 |
| `source` | 独立登记 `releaseCommit, gitlinks, productionCommits, executionCommit, lockSha256, feedSha256`，分别核所属仓、依赖锁和离线源清单 |
| `toolchain` | 实际工具登记 `dotnet, python, openspec, tools`，`tools` 为相对工具名到摘要的映射 |
| `policy` | 独立核准的 `policyId, targets, repositories, symbols, requiredScenarios` 及信任、时效和强制门禁。首期 `symbols=independent`，隔离目标 `isolated` 禁外联 |
| `scenarios` | `entries[]` 列 `id, packages, framework, assertions`，仅引用工具内登记的场景与断言。请求不得删减必测项 |

## 动作、结果与边界

各模块位于 `eng/`，声明同一整数 `API_VERSION`。表中函数使用上述参数，`item` 为含 `packageId, version, kind` 的对象，`kind` 仅 `main` 或 `symbols`。包键按规范版本和不区分大小写的 ID 去重。下列结果字段叠加在共用报告上。

| 阶段及签名 | 角色、结果和限制 |
| --- | --- |
| P2.2 `release_selection.plan(inputs, pins, *, roots)` | 只读计划输入。唯一计算变更、反向联动、正向闭包及稳定拓扑。返回 `plan` 与 `planSha256=sha256(encode(plan)).hexdigest()`。计划含 `schemaVersion, bindings, upload, reuse, excluded, checks`，各件列包键、原因 `reason`、前置 `prerequisites` 及声明 `dependencies`，上传件另列从 1 起的 `sequence`。主先符后，复用只验，空集合列原因，影响未明即停。计划不含运行时钟或临时路径 |
| P2.3 `release_prepare.build(inputs, pins, *, roots, work)` | 计划输入加 `plan`，其独立摘要来自范围确认。重算一致才制备。返回 `candidate, candidateSha256`，候选含 `schemaVersion, batchId, planSha256, packages, evidence`。列新制和复用依据、相对文件、大小与摘要，不覆盖或重复构建 |
| P2.3 `release_verify.verify(inputs, pins, *, roots, work, scope)` | `scope="local"` 用制备输入加 `candidate`，实核主符、图、来源、独立冷还原、输出、实载和代表调用，返回 `checks, consumption, evidence`，通过才提供待核准 `manifest, manifestSha256`。`scope="public"` 阻断。已受理件的隔离续验用下列独立入口 |
| P2.5 `release_progress.status(inputs, pins, *, roots)` | 只读冻结 `manifest, plan, policy` 及可选 `evidence, ledger` 已存快照。返回 `availability, consumption, attempts, verifiedPrefix, firstBlock, nextAction`。发行侧按账本和原件核逐件连续性。10.6 旧批和修订引用另用 [release_history.status](release-recovery.md#旧定稿账本) |
| P2.5 `release_publish.publish(inputs, pins, *, roots, work, state)` | 核制备输入、冻结 `manifest`、候选核准 `approval`、`evidence` 和独立 `authorization`。锁内重读原账，核前置、在途和占用，先落意向后放行。返回进度及 `events`。已受理只补获准缺失核验，零重发。仅余件仍获授权且从未启动时继续 |
| P3 `release_recovery.inspect(inputs, pins, *, roots, item)` 和 `release_recovery.prepare(inputs, pins, *, roots, item)` | 同进度输入，仅读原件。分别返回 `attempts, disposition` 与 `missing, recoveryPlan, recoveryPlanSha256`。未证实完整尝试未受理、目标空闲且无在途或冲突时无可执行计划。禁止调用写账查证 |
| P3 `release_recovery.publish(inputs, pins, *, roots, work, state, item)` | 同日常执行输入加 `ledger, reconciliation, recoveryPlan`，改用绑定原意向、首败和恢复计划的独立同件一次许可。复核后仅可启动一次，返回该件 `events` 与进度。失败或不明只查证，成功后余件另评 |

[日常续验](release-daily.md#索引延迟和重入)使用 `release_publish.verify`。[恢复续验](release-recovery.md#已受理恢复件只续验和补记)使用 `release_recovery.verify`，另传精确 `item` 和两本账。均限定 `scope="isolated"`，只分存续验回执。补记须另核许可并重入对应的 `publish`，恢复件关闭后余件另评。

[单件等待](release-daily.md#索引延迟时的边界)仅供新批日常隔离续验。固定导入 `release_publish.wait_for_index(inputs, pins, *, roots, work, scope, wait_seconds, ledger_sha256, started_ns, started_at)`，角色与单件 `verify` 相同，`scope="isolated"`，`roots` 含原账根。另传正整数秒、首次核账的原字节 SHA-256、启动时单调纳秒与 UTC 秒字符串。等待目录和最终证明目录均由执行器独占新建，与原账目录同级且互不复用。调用方以候选根的父目录为批次锁目录。

返回共用报告及 `ledgerSha256`、`wait`。后者列 `bindings, batchId, item, intentId, acceptanceSha256, ledgerSha256`、起止与时限、`status, reason, stage, rounds, queries, elapsedNs, directory, index, indexSha256`。只有本次 `ready` 才可在先批次后原账的两把锁内复核原登记及所有绑定，向原 `release_publish.verify` 加传 `wait=report`。就绪本身不授权，`timeout` 和 `blocked` 均停止。无完整报告的中断保留原件，调用方按实际目录报告写入，不得用报告替代 `continuation`。

冻结清单沿用[字段约定](../../openspec/changes/define-dual-release-paths/design.md#冻结清单)，在 `source.planSha256` 绑定计划，包条目增 `sourceRole`。复用在计划中单列，不占发送序号。核主符各自 nuspec、同版前序 `mainPackage`、PDB 与 Source Link。核准固定该清单的原字节和验收范围。许可另绑批次、摘要、主体、目标、动作、执行与策略身份、精确有序件和摘要、有效窗口。仅工具写账，运行时凭据不经接口。

报告含 `schemaVersion, bindings, blocked, blockers, writeOperations, externalReads, externalWrites`。日常与恢复事件逐件列 `sequence`、包键、`intentId, status, at, evidence`，分列派发、放行、进程退出、逐请求结果、受理、回读、验收和撤销，保留首败。状态各范围列来源、UTC 观察时间、分子和分母。缺正式依据时 `verifiedPrefix=null`，不从行数或下载补齐。只读操作不联网、不读凭据、不加写锁、不创建文件。

`bindings` 为本次角色到摘要的映射。参数或格式非法抛 `InvalidInput`（退出 2）。能力或证明缺失、合法摘要不符抛 `Blocked` 或返回 `blocked=true`（检查退出 1），诊断定位动作、包和字段，不回显输入。已发生副作用时保留原件并报告实际范围与未决项。正常检查退出 0，合法状态查看默认 0，严格查看同报告遇阻断为 1。缺能力不得降级执行旧写者。
