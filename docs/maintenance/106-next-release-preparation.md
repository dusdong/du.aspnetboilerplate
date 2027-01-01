# 10.6 下一步发行准备

**[10.6 已正式发布](106-stable-guide.md#正式发行回读)，本次交付 52 件。** [正式恢复与公开验收](106-batch-publishing.md#正式恢复与公开验收)记录 15–52 的 19 对实物及独立续验结果。修订符号 14 [已获本次豁免](#第-14-位的条件分支)。

2026-12-30 13:18:38 UTC 当时已验复用引擎、1–12 和有效修订主包 13。修订符号 14 待查，原 13、14 禁发。当时生产默认 `v10.5.4`，[正式任务 3.2](../../openspec/changes/archive/2027-01-01-prepare-106-stable-publishing/tasks.md)当时未完成。

2026-12-31，NuGet 支持已回复，未提供逐件处理记录。普通件有新的逐件受理和验收依据，首轮提交事实仍未知。修订符号仍缺可判定的处理记录。已补[已公开组件安装及调试](106-stable-guide.md#最小安装复核)、[整线消费与六项验收](106-stable-guide.md#g6-整线消费与升级证据)和[同标签隔离实测边界](106-stable-guide.md#公开附件隔离方案)。

旧账仍为 11/52。下面的 `LEDGER` 命令只查原窗口。`firstBlock=12` 不表示第 12 件仍未发。

```sh
python3 -B eng/release_pair.py status --work "$LEDGER"
```

**历史快照**　2026-12-27 原账核到 6/52、首阻 7 时，第 3、4 件 SignalR 已分别登记两条 `existingEvidence`，第 5、6 件 Log4Net 已逐件关联两条 `pairReference`，四件均未重发。其他说明中的同次数字也只表示当时状态。

**MailKit 已关闭。** 主包已完成公开源新空缓存消费、实载和 MIME。[符号包单次上传](106-stable-publishing.md#第-12-件与第-1552-件托管通道)后完成归档、同版 DLL、服务 PDB 与源码复核。原授权已用尽。以下原工具和 I、J 阶段操作仅限既有记录的解释，不作为普通余件的执行指引。

## 第 10 件开发顺序

[第 10 件](106-component-acceptance.md#原第十件恢复关闭)已核验。原意向保留首次准备失败、未放行和两条上传均跳过的证据。新意向关联该记录，使用同一份冻结符号，未重建或重发同版主包。

1. 按[专项评审](../../openspec/changes/archive/2026-12-31-recover-106-unsent-item-10/design.md)撤下旧版控制系统及工作流，复用既有单件账本和托管作业。
2. 首轮诊断复现日志读取失败。修复后重新获准，验证非终态标题、同提交登录事件、实际渠道和目标状态。按[实际归档](106-release-approvals.md#未发送例外的核准顺序)单独决定发送一次。
3. [正式运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/52492318173)只有一次符号请求，返回 HTTP 201。只按该运行查账，不再使用诊断或发送入口。到 10 停止，后件须另审[后继兼容](../../openspec/changes/archive/2026-12-31-continue-106-approved-items/tasks.md#5-后继兼容评估)。

**原恢复入口只适用于原范围。** [恢复关联](../../eng/stable_106_retry.py#L55)与[第四版读者](../../eng/stable_106_resumed.py#L31)限定记录长度。保留该限制，不再为加入第 13 位而扩展。以下隔离样本仅说明原版本的行为。

### 后继隔离复核

[新读者](../../eng/stable_106_successor.py)只在独立进程复核[隔离设计](../../openspec/changes/archive/2026-12-31-continue-106-approved-items/design.md#恢复记录与普通后继的隔离验收)列出的证据。复用完整两账、原始作业、诊断、单件报告、消费和签发校验。首次失败按独立固定的十行快照核对，历史例外按第九件批准时的清单和原字节复核。新读者不改原工具、原快照和索引，不调用预检、交换或上传。

在发行仓根运行。须从同一独立核准记录取得原件根、隔离索引路径和摘要。缺任何一项即停。不得对待核文件现场自签。

```sh
python3 -ESB eng/stable_106_successor.py --root "$EVIDENCE_ROOT" \
  --index "$ISOLATED_INDEX" --index-sha256 "$ISOLATED_PIN"
```

- 版本 3 索引以 `publish_106_stable.encoded` 编码。`work`、`failure`、`jobs`、`priorIndex`、`diagnosis` 分别定位原账目录、原始失败十行、三份作业原件、当时版本 2 索引和诊断目录。路径相对原件根，无链接。未恢复时诊断为空。冻结清单、当前两账摘要和包含空锁及所有观察的文件清单摘要分别为 `inventorySha256`、`ledgerSha256`、`pairLedgerSha256`、`filesSha256`。清单按相对原账父目录的路径映射至文件 SHA-256，以同一编码计算摘要。
- `attempts` 按位置指定独立审批及受理原件目录，`items` 沿用单件报告、消费及关闭依据结构，`closures` 按位置提供当时独立复核回执的 `reference` 和 `sha256`。第 11、12 件仅在合成双账上演练，分别绑定追加之前的索引、读者及完整前缀。第 11 件核核心签后件及第 10 件关闭，第 12 件核第 11 件同版主包和消费。
- 退出 0 表示取得可复核的隔离事实。看 `verifiedPrefix`、`firstBlock`、`firstUnclosed` 和逐件 `stage`。意向和结果未知只查原意向。受理后仅补验。仅实物已验证仍须独立关闭。`historicalClose=verified` 表示保存的关闭回执与重算结果相符，离线 `close.status` 和实际凭据处置保持 `unchecked`。第九件仍保留原缺证。输入或证据不符退出 1，参数有误退出 2。
- 隔离结果不授权，`actionsAllowed=false`、`reviewCandidate=null`。即使读到 12 也不选 13、14。回退时停用此读者，保留全部原件与失败，沿用原入口拒绝和人工只读查账。禁止用真实账试写，正式适用性和每件操作另审。
- 在仓根用 `python3 -ESB -m unittest discover -s eng/tests -p test_106_successor.py` 重启复验。[测试夹具](../../eng/tests/successor_106_fixture.py)仅在独占空目录生成合成两账，替换隔离身份、固定样本摘要、公开下载与消费探针等外部证据。测试进程调用同一读者，正式入口不接受测试身份。

## 原定稿下一件只读预检

**以下是第 9 件原操作示例。** [原批历史例外](106-component-acceptance.md#第-9-件独立历史例外)不产生后件资格。禁止重做第 9 件或把示例改为 10 执行。第 10–12 件原有[限定续接](106-component-acceptance.md#原批限定续接)使用第二版索引，两次预检均须追加[只读准入的五个选项](106-component-acceptance.md#只读准入与独立索引)。本地前件检查未通过时，远端预检和登录均须停止。

只在已获准读取远端、已核实账户签名策略后执行。用干净的发行仓 `main`、本机原有 Git 对象、Python 3.12、SDK 10.0.405 和已登录的 `gh`。以下以第 9 件为例，只有实时状态确认前 8 件已验且第 9 件无意向，才按该序号核 `Du.Abp.HangFire.AspNetCore 0.2.0` 主包。不得从提示自动切换序号。先独立确认期望的完整发行仓提交 `HEAD_SHA`。用原账目录 `LEDGER`、定稿目录 `BUNDLE` 及冻结版本表文件 `VERSIONS` 的真实绝对路径。输出指向账本批次目录、发行仓和定稿目录以外尚不存在的独占目录，父目录须已存在。

```sh
python3 -B eng/stable_106_preflight.py --work "$LEDGER" --bundle "$BUNDLE" \
  --versions "$VERSIONS" --sequence 9 --workflow-commit "$HEAD_SHA" --output "$BEFORE" &&
shasum -a 256 "$BEFORE/report.json"
```

检查退出码 0、`status=observed` 和 `actionsAllowed=false`。报告的 `scope` 包含两账摘要、冻结索引与选件、原草稿和标签、各发布工作流、全量运行摘要、环境及生产和执行七针。按索引从 `feed` 或 `symbols` 取件。原门禁验签前置，主包核下载与精确登记，符号核同版主包、[归档及服务 PDB](106-stable-publishing.md#正式符号占用检查)。`observations` 仅保留脱敏结果和证据摘要。404 不能证明无在途。

**离线复核**　`report.json` 内的 `githubChecks` 逐轮记录 UTC 时间、各发布工作流的页数、运行总数和未完成数，以及草稿附件数、已标记数和目标空标记结果。`observations` 保留已取得的前置和目标回执事实，包括包版本、状态、HTTP 响应码及可用的签名结果。失败时只读已取得的部分，缺项不能当作零或通过。

`evidenceSha256` 覆盖仅由 `githubChecks`、`observations` 两字段构成的对象。按原入口 `encoded` 规则对键排序、保留中文、缩进两空格并追加一个换行，以 UTF-8 字节复算。登录后命令自动核对。原始签名日志、临时文件和响应正文不留存。`scope` 中的运行、标记、附件 ID 和环境策略摘要仅用于快照比对。离线回读可核对当次结果，无法重新验签或重建远端历史。

第 9–12 件可按[单件询问范本](106-release-approvals.md)合并询问。维护者另核 `outstanding` 所列的强制作者签名及发布策略、精确 ID 所有者和权限、全部渠道在途与独占窗口。核准本件范围、报告原文及摘要后，分别授权本件同提交的 `stable-login-only` 和成功后的预检。本命令不发起登录。取得本件新运行号 `LOGIN_RUN` 后使用原核定值 `BEFORE_SHA256`，不得临时重算替换。

```sh
python3 -B eng/stable_106_preflight.py --work "$LEDGER" --bundle "$BUNDLE" \
  --versions "$VERSIONS" --sequence 9 --workflow-commit "$HEAD_SHA" --output "$AFTER" \
  --login-run "$LOGIN_RUN" --before "$BEFORE/report.json" --before-sha256 "$BEFORE_SHA256"
```

仅允许队列新增这一个首次成功的稳定仅登录。核同提交、互斥步骤、两账未用及原范围未变。第 9 件的原运行未携带序号。续接三件必须用归档名绑定本件，仍须人工确认登录批准对应本件。退出码 0 且 `status=planned` 时，`approval.json` 和报告内的 `approvalSha256` 可供[原单件入口](106-stable-publishing.md)独立核准。须另批本件操作及摘要。两次观察均不锁账、不改标记、不提交。检查失败、退出非零或报告不完整均停用本轮材料，查看 `stage`、错误类型及已取得的观察，不覆盖原输出。中断时保管残留临时文件，不公开运行目录。主包已验后才另核符号，禁止复用登录或底稿。

## I 日常发行自动化

后续版本按[新批规则](nuget-batch-policy.md)另开批次，只用版本配置与必要数据描述变化。维护者选版和核准范围，工具负责依赖分析、复用判断、制备验证、授权内执行、进度与报告。下表和 J 记录原定稿入口的行为。对已交付件先按 [K 逐件计划](#k-1060-逐件计划)分流。

[原主符隔离演练](release-daily.md)已支持隔离批次的有界授权、单次续验和有界等待。合成样本分两次显式启动，主包 2 轮、符号 4 轮共 6 轮观察均通过，等待期间释放写锁。实包联验结果以[有界等待验收记录](../../openspec/changes/archive/2026-12-31-bound-release-verification/tasks.md)为准。新批演练不能用于本批正式操作。

| 环节 | 自动化输入和输出 | 停止条件与验收 |
| --- | --- | --- |
| 计划、预检、状态 | 从版本表、独立清单和登记索引按 ID、精确版本、种类生成对照，分列选件、前置、nuspec、还原图、公开事实、原状态及当前受限位置 | 只读，不加账本锁、不写意向。错批、缺件、空元数据、来源或摘要不符逐项定位。另用不同包数和版本回归 |
| 申请一件 | 复用原工具，核独占窗口、最新 main、生产与执行七针、工作流、同提交稳定仅登录、附注标签、原草稿及全套 52 附件。核 26 个精确 ID 的所有者、策略、主符权限，逐件核占用、在途和授权 | 账户强制作者签名待核时只做离线工作。若强制，另审新材料和身份，禁止重签原件。原序列只允许已验前缀后的首个合格件进入人工审批。底稿摘要与本件操作单独核准 |
| 写入与查证 | 按[正式入口](106-stable-publishing.md)先登记意向、绑定首次运行、消耗单次放行。使用 SDK 10.0.405 和官方源，一个归档最多一个 CLI 进程，主包禁附送符号 | 独立记录启动、退出、每次目标请求与受理。要求退出 0、目标主包 201/202 或符号 201，并符合原响应序列规则。SDK 内建请求与进程分计，禁止脚本重试或跳重 |
| 公开核验与关闭 | 主包核精确 Registration、Listed、下载、可信仓库签名、所有者、时间戳、吊销及除新增签名外所有成员。符号核同版公开 DLL、CodeView GUID、stamp、age、校验和、符号服务 PDB 与 Source Link | 主符分别出证。核公开源独立冷还原、实载和实际调用，核临时凭据撤销或失效、无越界写入。未完成项保持待验，关闭不启动下一件 |

每件保存批次与独立摘要、文件名和长度、来源仓及完整提交、工具版本、环境、UTC 观察时间、命令与退出码、预期和实测摘要、证据引用、首败及复验、未验项和下一动作。上传件另记审批、意向、首次运行、放行、CLI 和受理。既存件只记录可证事实。公开材料仅保留脱敏摘要和可复核引用，原件独立只读保管。

## J 异常恢复

任何中断先停后件，保全原意向、账本、原件及全部回执。拟议 `recover inspect` 与 `recover prepare` 仅输出查证结果和计划。实际 `reconcile` 会写本地账本，只能另获授权后查末件。按[证明字段和回执判据](106-stable-publishing.md)演练以下分支。

| 观察 | 处理 | 验收断言 |
| --- | --- | --- |
| A 唯一失败运行明确跳过上传且排除其他通道，或 B 官方确认整次未受理 | 原记录与历次核验均满足恢复条件，目标仍空且无在途时，独立核证明、同件摘要、新身份、登录和新底稿，再另批一次 | 同序号保留 prior，先存新意向。再次失败或中断只查新意向，不再恢复 |
| C 已受理或索引延迟 | 核原运行或官方受理证明，继续公开验签与消费 | 等待期间新增上传为零 |
| D 未知，包括旧 400、普通 403、404、超时、断流、缺回执 | 查唯一首次运行、所有请求及官方事实。原首件历史仍为 D，今天可下载，不能重用风险决定 | 不改写历史，不阻止报告已证实的下载，后件保持停发 |
| E 占用或冲突 | 有意向时按原匹配回执、官方归属和二次复取核实。无意向的标准件按[单件登记](106-stable-publishing.md#已公开且无原意向的单件登记)选择证明。第 3、4 件登记及修订主包 13 封存和关联可显式采用版本 2 | 保留原受理事实。版本 1 仍核官方历史和全部渠道。版本 2 只证明当前交付，保留未知历史。在途、异物、冲突和可疑替换均须停止 |

断网演练分别在意向持久化、派发、标记写入、CLI 启动、受理后记账及既存登记前后中断。记录派发、标记、CLI 进程和请求数。重启只读比对，核首次失败与重启后无追加写入。模拟回执不得转入正式账本。

## K 10.6.0 逐件计划

从[固定队列](106-standard-batch-plan.md)取得序号、版本与依赖。原定稿工具按原限制执行。以下 13 以后的调整见[余件提案](../../openspec/changes/archive/2027-01-01-plan-106-successor-acceptance/proposal.md)，批准、实现和验证前不得据此操作。

| 原位置 | 当前事实 | 下一步 |
| --- | --- | --- |
| 1–2 | Du.Abp 已连续核验 | 保留首败、恢复与原始回执，不发起新操作 |
| 3–4 | SignalR [匿名验收通过](106-release-readiness.md#signalr-单库验收)，逐请求官方归属和处理未知 | 已按[版本 2](106-stable-publishing.md#signalr-实物验收)分别核准登记。保留两份独立证据，不重发 |
| 5–6 | Log4Net [两件已独立受理、核验](106-release-readiness.md#log4net-单库验收) | 已按[单件关联](106-stable-publishing.md#按原序号逐件关联)分别追加 5、6 的 `pairReference`。保留独立原件和两份引用 |
| 7–8 | EntityFramework.Common | 按原意向复核，已验件不重发 |
| 9 | HangFire.AspNetCore 主包及实际作业已验 | 仅按[历史例外](106-component-acceptance.md#第-9-件独立历史例外)关闭。两次凭据实际处置仍未知，禁止重发 |
| 10 | 同版符号首次准备失败，单件恢复后已关闭 | 保留[两次运行及独立验收](106-component-acceptance.md#原第十件恢复关闭)，禁止重发 |
| 11–12 | MailKit 主符均已验已关 | 复用，不重新登录或上传 |
| 13 | [独立修订主包](106-open-telemetry-revision-batch.md)已公开验证 | 排除原件，复用 `otel-main` |
| 14 | 没有可核的独立符号交付证明 | 原件禁发。按[条件分支](#第-14-位的条件分支)核 `otel-symbols`，不得跳过 |
| 15–52 | 19 对均已公开验收 | 复用[主包消费及符号源码结果](106-batch-publishing.md#正式恢复与公开验收)，不重传 |

### 第 13 位修订主包

[现有实物检查](../../eng/release_readiness.py)能从定稿与独立修订生成有效清单。原 52 个位置有 50 个不变，另两件采用修订归档，复用引擎单列。[匿名验收](106-open-telemetry-revision-batch.md#独立匿名验收与复读)已核签后内容、精确依赖、实际加载、作业和跨度。直接复用有效主包，不发送，不重制。

[原工具的封存和关联](106-stable-publishing.md#修订主包的版本-2-证明)只适用于旧操作。拟停止向旧账续写。保留原件及当时的验证结果，不因旧账长度、恢复记录、摘要或路径限制补写记录或增设读者。

### 第 14 位的条件分支

**本次仅豁免独立修订符号 14。** 不再追查或补传，保留未核验事实。签后修订主包仍须验收。公开说明披露调试限制，校验附件排除该符号。以下是豁免前的查证依据。

2026-12-27 02:07 UTC 观察到主包 200、符号归档及三条服务 PDB 路径 404。原符号与修订件同名、摘要不同。404、没有本地记录、主包可用均不能证明符号未发。外查另批，按[该符号的处理规则](../../openspec/changes/archive/2027-01-01-prepare-106-independent-symbol-release/design.md)核归属、处理结果和相交的在途操作。

| 查证结果 | 处理 |
| --- | --- |
| 有原意向、响应丢失、在途或不明 | 只查原绑定，已受理只续验，禁止重派或改绑 |
| 已公开或出现 409 | 停发。核实际归属、内容、同版主包、服务 PDB 与源码。相符且无未决则复用，冲突则停 |
| 确证无意向、未发送、未占用、无在途和冲突，仍需提供 | 仅评估 `otel-symbols` 的独立取件和明确授权。共用原托管能力，禁止按文件名回落到旧件。仅此分支需要发送相关开发 |

### 剩余组件准入与场景

C0 改为核本批范围、有效实物、前置、在途、工作流、签发及授权。不再要求用同一读者重建 1–14。按[共用入口评估](../../openspec/changes/archive/2027-01-01-plan-106-successor-acceptance/design.md#普通组件入口的复用评估)切换前停用相交写入，禁止两路并发。未知先停查，独立范围需证明风险隔离并另获授权。

[逐件对照](106-standard-batch-plan.md#逐件对照)的 19 对有 34 条直接前置，10 对有多前置。受控图不依赖 MailKit 或观测包。[共用入口](../../eng/release_consumption.py)按包 ID 选择[单项场景](../../eng/ready-106/Single.cs)，复用[整线消费者](../../eng/ready-106/Scenarios.cs)的回环授权流程。15、16 验主符，19 核租户，23 同时核 1 和 17。C1–C5 用于查漏，不固定分批或增加人工决定。

| 范围 | 逐对核对的代表行为 |
| --- | --- |
| C1 到 20 | 15 Redis 适配器的键前缀、读写与删除，替身不证明真实服务。17 AjaxResponse 成功响应。19 租户标识、名称和实体 |
| C2 到 28 | 21 集合原位增删改，复用引擎只验不发。23 HTTP 工作单元范围。25 映射到已有对象和查询投影。27 SQLite 回滚与过滤 |
| C3 到 38 | 29 LDAP 默认关闭。31 同名用户的租户和权限记录。33 舍入边界。35 HTML 清理、保留子节点和禁用清理。37 请求日志只回调一次 |
| C4 到 50 | 39 SQLite 租户、权限记录隔离和软删除。41 本地客户端标识。43 回环授权码、PKCE、声明与刷新。45 自增标志未设和显式关闭。47 日期绑定。49 OpenIddict 客户端落库和回读 |
| C5 到 52 | 51 核 23、27、33、45 四个前置及默认分页。第 52 件后另核整线真实消费、升级与回退 |

#### 逐件隔离消费

使用 Python 3.11 以上、SDK 10.0.405 和 ASP.NET Core 共享运行时。在发行仓根断开外网，只允许本机回环。首条命令无需实物。第二条使用[本地组合的输入](../../eng/ready-106/README.md#输入和运行)，`FEED` 是包含候选主包、锁定第三方归档及测试驱动的本地平面源，`WORK` 是尚不存在的新目录。运行一次覆盖全部场景，无需逐件接力。

```sh
python3 -ESB -m unittest eng.tests.test_release_consumption eng.tests.test_observe_106 eng.tests.test_106_coverage -v
python3 -ESB eng/tests/test_release_consumption.py --work "$WORK" \
  --final "$FINAL" --revision "$REVISION" --versions "$VERSIONS" --feed "$FEED"
```

[隔离入口](../../eng/tests/test_release_consumption.py)逐项使用空缓存，仅直接引用当前受控主包。核对精确依赖、归档、编译和运行资产、实际加载及场景断言。对同版符号核对 DLL、CodeView、Portable PDB、嵌入文档和 Source Link 固定提交。调试工具只报告文件名，源码检查器仍核完整路径。每项保留 `graph.json`、`execution.json` 和 `receipt.json`，`results.json` 汇总标为 `isolated` 的本地结果。

27、39、43、49 另用 SQLite 内存库。首跑四项因本地源缺最低版本触发 NU1603，改用整线已验证驱动组合，显式锁定 Microsoft.EntityFrameworkCore.Sqlite 10.0.16、Microsoft.Data.Sqlite.Core 11.0.1、SQLitePCLRaw.bundle_e_sqlite3 和 SQLitePCLRaw.core 3.0.5。43 还引用 OpenIddict.EntityFrameworkCore 7.10.1。均仅用于测试，未改变产品依赖。

本地定稿的 19 对均通过，覆盖 34 条受控直接边和 603 份 PDB 文档（含 14 份生成文档）。43 以合成身份在回环完成授权、兑换和刷新，返回 302、200、200。Redis 仅替代存储，LDAP 只核默认设置，37 仅核日志回调，未验证真实外部服务、权限管理器或生产数据库。该阶段尚未核对公开签后消费、服务端符号和远端源码。后续 19 对均已通过[公开验收](106-batch-publishing.md#正式恢复与公开验收)。

正式执行时，[托管端](../../eng/release_hosted_batch.py)核发送前置。[验证端](../../eng/release_public_verify.py)独立核公开签名及冻结成员，主包从 nuget.org 冷还原，逐包核对公开签后摘要及第三方锁。符号件另核同版主包、服务 PDB 和远端源码。缺证即停，隔离结果不能关闭正式验收。

#### 19 和 23 的独立候选补验

原组合报告与[补充断言](../../eng/tests/106-candidate-supplement.patch)原样保留。新单项探针已直接核两个租户实体的标识和名称回读，以及同一请求内工作单元的完成和释放顺序。39 负责 SQLite 中同名用户与权限记录的查询隔离。旧组合补丁及报告复读无需重复执行。

中断先查原意向与回执。受理后仅在授权预算内续验，登记失败只凭确定回执补当前进度，因果不明即停。[批量托管路径](106-batch-publishing.md)每件核动态条件，等待公开索引只阻塞相关依赖，不逐件等凭据届期。本批普通余件按键恢复，不依赖原双账前缀。

## Release Notes

Du.Abp 10.6.0 的 11 款框架包面向 `net10.0`，保留 `Abp` 命名空间与程序集身份。14 款组件独立编号 0.2.0，集合包 11.0.2，映射引擎沿用 14.0.2。观测修订包含 `OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1`。详见[修订依赖](106-open-telemetry-revision-batch.md)。

27 个签后主包与 25 个符号包已验或复用。`Du.Abp.OpenTelemetry 0.2.0` 主包不含 PDB，公开调试符号未核验。[公开固定模板](106-stable-guide.md#公开固定模板实测)已验新装、标准 v10.5.4 升级和回切。另验[预览组合升级及恢复](106-stable-guide.md#预览组合升级实测)。[公开整线消费和六项验收](106-stable-guide.md#g6-整线消费与升级证据)已通过，[生产默认组合](106-stable-guide.md#生产默认组合)已切换至 `v10.6.0`。

[匿名回读](106-stable-guide.md#正式发行回读)确认 `v10.6.0` 已成为 GitHub Latest。[公开目标隔离](106-stable-guide.md#公开附件隔离方案)、发布、默认版本与生产切换分别核准。

## 安装说明草案（仅供隔离复核）

在独立 `net10.0` 测试项目中一次只选一行精确引用，放入项目的 `ItemGroup`。不要混用预览、本地候选或旧版缓存。

```xml
<PackageReference Include="Du.Abp" Version="[10.6.0]" />
<PackageReference Include="Du.Abp.AspNetCore.SignalR" Version="[10.6.0]" />
<PackageReference Include="Du.Abp.Castle.Log4Net" Version="[10.6.0]" />
<PackageReference Include="Du.Abp.OpenTelemetry" Version="[0.2.0]" />
```

使用 .NET 10 SDK、独立空缓存和仅含 nuget.org 的配置，禁用回落目录，在项目目录分别执行 `dotnet restore --no-http-cache`、`dotnet build -c Release --no-restore` 和 `dotnet run -c Release --no-build`。先准备实际调用代码，逐步核图、签后包、发布 DLL 与进程实载。SignalR 需验证连接及消息，观测需确认插桩输出。还原或编译成功只说明该步骤。[实际验收范围](106-stable-guide.md#公开固定模板实测)区分授权码与刷新、双进程和真实业务。失败时停止试用，恢复原精确依赖、配置和数据。
