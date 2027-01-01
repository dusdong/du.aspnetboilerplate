# 新批次的 Python 交接契约

## 第三版冻结接口

发行仓 `eng` 下显式调用 [release_version.py](../../eng/release_version.py)，原字节、独立登记和信任边界见[单主包选件](release-selection.md#第三版单主包)。Python 接口仍按 `API_VERSION=1` 探测能力，计划、候选、验收回执和冻结清单的文档版本均为整数 3。未知版本、旧许可、跨批摘要和任意例外均不接收。

```python
from release_version import plan_main, prepare_main, check_main, read_main

report = plan_main(inputs, pins, roots=roots)
# 由受信调用方另行固定计划原件、独立摘要和确认值。
result = prepare_main(inputs | {"plan": plan_bytes}, pins | {"plan": plan_pin},
                      roots=roots, work=batch_dir, confirm_plan=confirmed_sha256)
```

- `plan_main` 接收 `release_topology.ROLES` 八角色及 `source, baseline, feed` 三根，返回只读报告、计划和原始计划摘要。`prepare_main` 按 `release_version.PLAN` 九角色复算确认。无变化返回 `unchanged=true, writeOperations=false`，不建目录、不登录。非空计划依次通过[制备与冷验](release-candidate.md#第三版主包候选)，完整复核后才在新目录写 `verify/manifest.json`。结果的 `bindings` 含全部原件摘要，`manifestSha256` 须另存和独立复核。已有合格结果以 `existing` 另传已登记的 `candidate, evidence, manifest` 三个摘要，只读重验，不重制。
- `check_main(inputs, pins, roots=roots)` 用 `MAIN_FROZEN` 十二角色复核本地证据。增加 `candidate` 根即 `batch_dir/candidate`、`evidence` 根即 `batch_dir/verify`。三份新增原件依次为 `candidate/candidate.json`、`verify/evidence/preflight.json`、`verify/manifest.json`。复算图和绑定，核实际归档、检查命令回执、空缓存消费、实载与回退。重读依赖当时原件和目录，不重跑 .NET。
- `read_main(raw, manifest_sha256, candidate=folder)` 给受信作业读取已独立核准的清单原始字节和主包。返回清单，验证原始摘要、批次、目标、来源绑定、键、顺序、前置、逐包字节、声明与逐目标 DLL/PDB。根目录按 `feed/<ID>.<version>.nupkg` 取件，不需要本地冷验缓存。作业仍须从受信上下文核对批准、发布者、作业与执行提交、目标、动作、预算和有效窗口。隔离输入只可供隔离验证。
- 清单的 `batchId` 为 `main-` 加计划完整摘要，签前候选单独用 `local-` 标识。顶层保存 `target, product, releaseLine, createdAt, source, toolchain, policy, request, versions` 及输入摘要 `bindings`。唯一待发集合 `packages` 按序列出新制主包、声明、前置、调试资产、签名前字节与身份。复用、排除、场景、传播原因和消费范围分别见 `reuse, excluded, checks, topology, consumption`。确认计划和生成清单均不签发权限，所有授权及执行记录另存。

求值拓扑 3 的普通换版见[已核输入的替换和复读](release-selection.md#求值组合的制备与独立复读)。`plan_main` 成功后仍须以 `release_scenarios.select(plan)` 核实受信行为组合。未覆盖时不得进入制备。原拓扑 2 沿用原探针和工具。

## 第三版批量推送接口

[推送器](../../eng/release_main_push.py)与[受信入口](../../eng/release_main_hosted.py)分别导出 `API_VERSION=1`。受信调用方先验工具来源和文件摘要，再调用接口。现有 10.6 入口保持原约。以下是第三版的 Python 交接，正式授权和公开验收另行取得。

1. `scope(manifest, manifest_sha256)` 从已验原件生成一次核准所需字段，含发布者、源、仓库、工作流、环境、作业、执行与生产提交、批次、独立原件摘要、有序主包键与摘要、复用依据。须逐项对照独立登记，不能直接将清单自报字段用作批准。
2. 维护者核准的单份 JSON 用 `release_contract.encode` 保存，独立固定 SHA-256。字段为上述 `scope`、`actions`（`push` 及获准的 `retry`、`rerun`、`inspect`）、UTC 整秒 `startsAt` 和 `expiresAt`（左闭右开）、整份许可的正整数启动预算 `maxStarts`、可选正整数 `windowLimit`（默认 250）、已核账户签名策略 `accountPolicy=unsignedAllowed` 和有效权限依据 `permissionSha256`。隔离仅限 `isolated`，正式仅限 `https://api.nuget.org/v3/index.json`。已验复用项不上传。
3. `prepare_batch(inputs, pins, roots=roots, authorization=raw, authorization_sha256=pin, selection=selection)` 接上节十二角色。空计划仅用九角色，空计划与全部已验均可省许可，返回 `None`。其余返回 `Batch`。默认选全部，重跑由受信读者提供 `Selection(manifest_sha256, selected, verified=(), conflicts=(), rerun=True)`。序号元组严格递增，已验及冲突来自独立核验，禁止从失败清单自报取得。只有许可含 `rerun` 时才能显式重跑，启动失败与 CLI 请求分别记录。
4. `simulate(batch, state=state, port=port)` 仅接受隔离批和 `Isolated` 传输替身。用同源同身份共用的既有独占目录，按次追加并同步 `attempts.jsonl`，返回本次事件。`events(state)` 只读全部隔离运行，按清单摘要分批，窗口不按批次重置。
5. 正式 `dispatch(batch, state=state, draft=draft_id, recheck=recheck)` 只接受受信控制端。使用独立的控制目录。无待发件返回 `None`。派发前受信函数 `recheck()` 重核撤销、停止、适用权限与账户事实，返回仍有效的独立权限依据摘要。控制端保存派发参数和可得的运行绑定，结果不明时先按派发轮次核实在途。仅取[既有冻结原件](nuget-batch-policy.md#受信入口)。受信作业重新核权并取件，使用和隔离端相同的调度器。完成后按[外部检查接口](#第三版外部检查接口)取得原运行证据，新作业从同源历史重建窗口。保留原运行和脱敏回执，不能用过期或已删日志证明未启动。

[受信作业](../../.github/workflows/publish-main-nuget.yml)固定检出本次执行提交并取得发行仓历史，不检出组件，不持久化凭据。拓扑 2 仍要求每个生产提交与执行 `HEAD` 的 gitlink 完全一致。拓扑 3 按冻结清单的 `bindings.topology` 核对原登记，再从 `productionReleases` 逐仓定位生产发行提交。该提交须为执行提交本身或其可证祖先，生产树的 gitlink 须同时匹配 `source.gitlinks`、`source.productionCommits` 和核准范围。执行树允许指针前移，仍须保留相应 gitlink。两棵树的 `.gitmodules` 均须匹配登记路径及仓库 URL。缺对象、归属不明、来源或摘要不符时在换证与上传前停止，不以当前检出替代历史来源。

每条事件携带 `target, publisher, batchId, manifestSha256, authorizationSha256, runId, at, event`，时间为 UTC Unix 秒。一次运行从 `open` 开始，按需记录 `exchange`、`wait`、`blocked`。每个 `start` 仅登记即将启动的一件，含原序号、键、摘要与轮内尝试号。`result` 同序号和尝试号，含启动事实、退出码、可辨 HTTP 阶段与状态、等待依据和分类。缺 `result` 的启动意向保守占额度，实际启动及结果保持未知。`stop` 仅结束该次发送，缺失不抹去单件证据。事件不能授权或替代批末验收。

## 第三版外部检查接口

离线查看只复读原件。只有控制端显式选择外查后，才从独立登记读取原授权、草稿 ID、原轮次输入和检查依据。原推送授权含 `inspect` 且仍有效时可用它检查。另获核准时，检查原件只含以下字段，不能带上传动作、凭据、重跑选件或预算。

| 字段 | 核对依据 |
| --- | --- |
| `schemaVersion` | 整数 `1` |
| `target, batchId, manifestSha256, authorizationSha256` | 同一正式源、原批、冻结摘要和原授权摘要 |
| `roundId` | 本地保存的原派发轮次，32 位小写十六进制。每次取证仅核这一轮 |
| `actions` | 非空、无重复，只允许 `collect`（取作业证据）和 `verify`（补验本批公开实物）中获准的动作 |
| `startsAt, expiresAt` | 本次检查独立的 UTC 整秒时窗，左闭右开 |

受信回调 `recheck(action)` 每次从独立登记复核适用动作未停用、相应许可未撤销、原件和登记未变。另证时返回独立保存的检查原件 SHA-256，使用原 `inspect` 时返回原 `authorizationSha256`。任一条件失效须拒绝。不可直接回传待验材料自报值。写入的 `recheck()` 仍单独核权限和账户，只有原写入许可可以派发。

```python
import release_main_hosted as hosted
import release_main_push as push
import release_public_verify as acceptance

# 先核完整冻结输入。这里即使原推送许可已到期或没有待发件也能复读历史身份。
batch = push.Batch(raw, manifest_sha256, candidate=candidate,
                   authorization=authorization, authorization_sha256=authorization_pin)
# 用原 inspect 时 permit 和 permit_pin 都传 None。
access = dict(state=state, draft=draft_id, round_id=round_id, recheck=recheck,
              permit=permit, permit_sha256=permit_pin)
record = hosted.collect_round(hosted.Inspection(batch, action="collect", **access))
# 独立保存 record["binding"]、record["events"] 和原件摘要。已核旧轮次按原登记复读。
# 另获 verify 时可直接用相应轮次的 access，不要求重做 collect。
checked, review = acceptance.verify_main_batch(
    raw, manifest_sha256, candidate=candidate, history=history, history_sha256=history_pin,
    evidence_root=evidence, work=work, baseline=baseline, debugger=debugger, previous=previous,
    inspection=hosted.Inspection(batch, action="verify", **access))
```

- 派发响应丢失时保留 `<roundId>.json`。取证在原控制目录独占执行，按标题核唯一候选、仓库、工作流、操作者、执行提交、首次尝试与终态。仅在核实后独占补存缺少的 `<roundId>-run.json`。已有绑定须完全相同。已知绑定可调用 `read_run(runId, head, title, inspection=...)` 取得同一事件列表。未匹配、多匹配、绑定冲突、仍在运行或归属不符均停写，不派发新作业查证。
- 作业明确跳过上传时，控制端保存一条 `event=inspection, stage=step-skipped` 的观察，按原筛选记未启动。缺步骤、无逐件事件或日志不可读分别记 `step-missing`、`events-missing`、`log-unavailable`，未证实的次数保持未知，不把缺证解释成零启动。可证前缀按原顺序保留，不补造上传事件。重取须保留旧原件，同一运行不能重复累计或用较短前缀覆盖已知事实。
- 逐轮取证后按下节汇合本批历史。补验只核原冻结范围的公开包、源码与消费，可以独立于未决发送结果进行。已有同批其他轮次按原证据本地复读，检查一轮不得读取其他轮的日志。未查明的轮次单列待取证，不能以公开同物追认上传，也不能按空历史重派。
- `push.remaining_starts(history, grant, authorization_sha256)` 返回原许可保守可用额度。已记 `start` 缺结果仍占名额，截断后的潜在启动按剩余键及获准重试上限保留额度。缺整段上传证据时返回 `None` 并停止重跑。未取证的轮次也须在控制端显示预算未知。滚动窗口另由原作业历史复核。
- 每次查平台、读取日志、匿名取件及启动联网验签或还原前重核对应许可。控制端能限制第三方命令的启动，不能逐次拦截命令内部的 HTTP 请求。检查中断保留已产生的原件，后续使用新的独占目录和最近一次已登记的完整回执。离线复读、原主符读者和隔离镜像不要求外查许可。

## 第三版按键恢复接口

[release_main_progress.py](../../eng/release_main_progress.py) 导出 `API_VERSION=1`。先按[第三版冻结接口](#第三版冻结接口)核完整输入和工具，保留清单、候选及每次运行原件。查看与编制筛选只读本地材料，无需上传权限。九角色合法空计划由[推送入口](#第三版批量推送接口)的 `prepare_batch` 确认并返回 `None`，调用方退出 0，不伪造空清单。

1. 用 `status(raw, manifest_sha256, candidate=candidate, history=history, history_sha256=pin, review=review)` 重算。前两项是第三版原始清单字节及独立登记的摘要。隔离事件取 `release_main_push.events(state)`。正式事件由受信方另行按每次派发轮次调用 `collect_round` 取得，核实归属和覆盖范围后保存，离线重建不联网。按 `release_mapping.digest(release_contract.encode(release_main_push.batch_history(history, manifest_sha256)))` 固定本批事件摘要，隔离按原落盘顺序，正式按运行号和步骤内原序。摘要在证据取得时独立登记，重启时比对，不能拿待验材料的当前值自动刷新。原件缺失不可当作空历史。
2. `review` 可省。验收读者独立核查原件后才可传 `Review(manifest_sha256, evidence_sha256, verified=(), conflicts=(), reuse_verified=(), reuse_conflicts=(), consumed=False)`。结果绑定同一清单和独立验收证据摘要。新制件按原序号递增元组，复用件按原包 ID 元组。`verified` 表示已验同物，`consumed` 表示整批所需消费已通过。禁止直接接收外部自报的这些字段。上游冲突要求复核下游，保留实际发送事实。
3. 读 `packages` 和 `reuse` 看逐键状态，`total` 只数原新制件。`runs` 保留每轮申请、停止和未见末尾记录的事实，`attempts` 保留逐次启动意向及可证结果，`firstFailure` 保留首个异常。`evidence`、`result` 按本批事件从 0 索引。`confirmedStarts` 是确认的启动数，`cliStarts`、`repeatedStarts`、`httpCount` 缺证为 `null`。重复启动按同键第二次起计，是否获准另核原许可。`exitCode` 在所有新制和复用件已验且整批消费通过时为 0，否则为 1。调用方将 `Blocked` 映射为 1，`InvalidInput` 映射为 2。
4. 保存 `release_contract.encode(report["failures"])` 原字节。显式重跑调用 `rerun`，传同一组 `status` 参数，另传 `failures` 原字节、`state`、独立的 `authorization` 原字节及 `authorization_sha256`。可另传 `selected` 原序号严格递增元组，省略时选全部可重跑项，含可随前置解阻的下游。隔离仅传 `port`，正式另传 `draft`、`recheck`，返回值同推送器的 `simulate` 或 `dispatch`。本次筛选不改变原分母。已验、已受理及冲突项不重发，批末验收另算。
5. 只容许原有效授权内的同件重跑。事件变化后重新查看并生成筛选。隔离端在原写锁内复核事件摘要，正式控制端和作业按原运行复核。派发响应丢失时按本地轮次核对平台完成状态，未查明前不再派发。不能用失败清单给新许可签字，也不能切到旧写者。

## 第三版批末接口

[release_public_verify.py](../../eng/release_public_verify.py) 导出 `API_VERSION=1`。先核完整冻结原件、工具、基线适用性及[原事件](#第三版按键恢复接口)，下列调用都不需要上传凭据。只读查看与显式取件分开。新制件沿原顺序，复用也逐包核对。无变化用原计划判定，勿构造空批。

```python
import release_public_verify as acceptance

common = dict(candidate=candidate, history=history, history_sha256=history_pin)
result, review = acceptance.verify_main_batch(
    raw, manifest_sha256, **common, evidence_root=evidence, work=work, baseline=baseline,
    isolated=mirror, debugger=(debugger_directory, debugger_pins), previous=previous)
# 独立登记本次 result["reviewSha256"] 后，重启时使用原登记值。
status, review = acceptance.read_main_batch(
    raw, manifest_sha256, **common, record=(work, review_pin))
```

1. `candidate` 为原候选根，`baseline` 为原复用件根，无复用可省。`evidence_root` 为冻结时的验收根，含 `evidence/preflight.json`、检查器日志、默认与显式消费工程和回退工程与缓存。核查在互不嵌套的独占绝对路径操作，`work` 须为未创建的新目录。第一次传 `previous=None`，显式续验必须传最近已登记的 `(上次目录, 上次独立摘要)`。保留旧目录及首败，不用当前文件摘要替换登记。
2. 正式清单的 `isolated=None`，另传[有效检查许可](#第三版外部检查接口) `inspection`。隔离清单则须提供镜像目录。用 `prepare_main_mirror(raw, manifest_sha256, candidate=candidate, evidence_root=evidence, work=mirror)` 从原默认冷验缓存提取隔离镜像。只在副本中增加固定测试成员及模拟登记。该镜像和 `simulated=True` 的结果都不能转作公开验收或上传。
3. [冷还原与行为](../../eng/release_consumption.py)沿用登记工程、探针及整个还原图。正式批仅用 nuget.org，核实际缓存包与相应签后下载摘要、依赖、实载程序集与代表调用。默认与显式复制分别从空缓存执行，按[调试入口](../../eng/release_main_debug.py)在同一输出首次和再次启动核实进程、模块、生产源码行、真实命中及正常退出。`debugger_directory` 为经审的 netcoredbg 独占目录，`debugger_pins` 是独立登记的文件名到 SHA-256 表，包含程序和全部伴随文件。默认不复制时可无命中，显式两次各须命中每个适用包。未提供调试器不能关闭。回退用原已验基线整图另做空缓存还原、实载和调用，单列 `frozen-baseline`。
4. 当前适用范围为已登记的经典仓 net10.0 消费探针，断点按已核源文件与行号固定，源码变化后需另核适用性。缺探针不得扩大结论。模板、采用方宿主和生产支持另验。按[结果约定](nuget-batch-policy.md#公开核验与退出)查看 `verification`、`consumer` 和原状态字段。复读按已登记 `review.json` 摘要核对原件，重新合并当前事件。仅传本次返回的 `review` 给按键恢复接口，不能从报告自行生成。已知冲突保留并传递下游。受理缺索引只补验，消费失败不重新上传。

## 原主符隔离接口

下文仅供旧证据复验。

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

冻结清单沿用[字段约定](../../openspec/changes/archive/2026-12-31-define-dual-release-paths/design.md#冻结清单)，在 `source.planSha256` 绑定计划，包条目增 `sourceRole`。复用在计划中单列，不占发送序号。核主符各自 nuspec、同版前序 `mainPackage`、PDB 与 Source Link。核准固定该清单的原字节和验收范围。许可另绑批次、摘要、主体、目标、动作、执行与策略身份、精确有序件和摘要、有效窗口。仅工具写账，运行时凭据不经接口。

报告含 `schemaVersion, bindings, blocked, blockers, writeOperations, externalReads, externalWrites`。日常与恢复事件逐件列 `sequence`、包键、`intentId, status, at, evidence`，分列派发、放行、进程退出、逐请求结果、受理、回读、验收和撤销，保留首败。状态各范围列来源、UTC 观察时间、分子和分母。缺正式依据时 `verifiedPrefix=null`，不从行数或下载补齐。只读操作不联网、不读凭据、不加写锁、不创建文件。

`bindings` 为本次角色到摘要的映射。参数或格式非法抛 `InvalidInput`（退出 2）。能力或证明缺失、合法摘要不符抛 `Blocked` 或返回 `blocked=true`（检查退出 1），诊断定位动作、包和字段，不回显输入。已发生副作用时保留原件并报告实际范围与未决项。正常检查退出 0，合法状态查看默认 0，严格查看同报告遇阻断为 1。缺能力不得降级执行旧写者。
