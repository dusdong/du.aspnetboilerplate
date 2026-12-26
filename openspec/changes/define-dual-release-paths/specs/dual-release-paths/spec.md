# 双发行路径治理规范增量

## Purpose

让单人维护者可以用一份可追溯清单管理普通发行和异常恢复。每件新发包都能从计划、预检、授权、上传、官方受理、公开回读、真实消费追溯到关闭。发生中断或结果不明时，系统保持阻断并沿用原意向查证，避免由状态码或文件缺失推断新的上传许可。

## ADDED Requirements

### Requirement: 日常发行路径必须使用固定状态模型

新批次的上传件 SHALL 按 `PLANNED`、`PREFLIGHTED`、`AUTHORIZED`、`UPLOADING`、`ACCEPTED`、`PUBLIC_VERIFIED`、`CONSUMER_VERIFIED`、`CLOSED` 的顺序推进。每次状态变化 SHALL 记录清单版本、包身份、kind、时间和证据引用。跳过状态、回写历史状态或跨批次续作均须拒绝。

#### Scenario: 普通主包完成一件发行

- **WHEN** 维护者为一个精确的包 ID、版本和主包文件生成清单并完成预检
- **THEN** 该件先进入 `PREFLIGHTED`，记录来源提交、文件大小、SHA-256、依赖闭包、PDB 与 Source Link 检查结果
- **AND** 通过独立批次授权检查并取得本件所需短期运行时凭据后才进入 `AUTHORIZED`，凭据值不进入清单、日志或参数
- **AND** 固定 SDK 的官方 `dotnet nuget push` 进程退出 0，目标响应序列可核无冲突（主包末次 201 或 202，符号末次 201），另核受理事实才进入 `ACCEPTED`。公开 Registration、下载、仓库签名和内容对账通过后进入 `PUBLIC_VERIFIED`
- **AND** 独立空缓存消费成功后进入 `CONSUMER_VERIFIED`，撤销临时凭据并保存关闭证据后才能进入 `CLOSED`

#### Scenario: 日常路径遇到失败

- **WHEN** 预检、授权、CLI、受理、公开回读或消费任一阶段失败
- **THEN** 当前件按事实进入 `BLOCKED`、`CONFLICT`、`PENDING_PUBLIC_INDEX` 或 `UNKNOWN`，后续件保持未启动，原清单和证据保持可查
- **AND** 日常路径不得自行重试、跳过重复、改用旧上传器或把未完成状态标成 `CLOSED`

### Requirement: 异常恢复必须沿用原意向并单独授权

异常恢复 SHALL 使用 `UNKNOWN`、`CONFLICT`、`PENDING_PUBLIC_INDEX` 或 `RECOVERY_REQUIRED` 作为查证入口。恢复流程 SHALL 先进入 `INSPECT_HISTORY`，再进入 `RECONCILE`。只有确认原次尝试未受理、目标未占用、无在途或冲突、原摘要仍匹配并取得同件一次性恢复授权后，才可进入 `RECOVERY_AUTHORIZED` 和 `UPLOADING_ONCE`。

#### Scenario: 结果不明时只查证

- **WHEN** 进程中断、HTTP 结果缺失、服务索引延迟、主包或符号包返回 404，或本地账本与远端事实矛盾
- **THEN** 原状态保持 `UNKNOWN` 或 `PENDING_PUBLIC_INDEX`，系统只读取原意向、CLI 回执、Registration、下载和发布者事实
- **AND** 未取得官方事实或明确的既有实物归属前，不得重新启动上传，不得创建第二份意向，不得覆盖原账本

#### Scenario: 已确认受理的项目续验

- **WHEN** 原运行或官方事实明确证明本次尝试获受理
- **THEN** 项目进入 `ACCEPTED`，继续完成公开下载、签名、符号和消费验收，上传调用次数保持不变
- **AND** 主包和符号包分别验收，符号包必须引用同版主包的公开身份

#### Scenario: 已受理主包在索引延迟后续验

- **WHEN** 原意向已证实受理，因索引延迟停发，随后公开实物可核
- **THEN** 显式 `verify` 另存公开核验和消费原件，正式账本不变。`status` 与恢复只读操作均不推进进度
- **AND** 显式重入 `publish` 在独占窗口内核原账、原意向、续验原件及适用许可，只补记缺失的核验结果。补记前后分别中断再进入，同一结果至多追加一次，该件新增意向、派发、放行和上传均为零
- **AND** 仅在前置通过、当前许可明确覆盖且仍有效时才继续从未开始的余件。过期另批，记录不明或冲突则停，禁用恢复上传处理已受理件

#### Scenario: 明确未受理后一次恢复

- **WHEN** 原完整尝试有可核验的官方未受理结论，原摘要、目标和失败记录均匹配，且维护者取得同件一次性授权
- **THEN** 创建一次 `RECOVERY_AUTHORIZED` 意向，只允许启动一次官方 CLI 进程
- **AND** 恢复再次失败、超时或结果不明时立即停止，回到查证状态，不得自动进行第二次恢复

### Requirement: 发行清单必须满足稳定字段契约

机器清单 SHALL 使用 `schemaVersion`、`batchId`、`mode`、`product`、`releaseLine`、`createdAt`、`source`、`toolchain`、`sourcePolicy`、`packages` 和 `policies` 字段。`mode` 只能为 `daily` 或 `recovery`。`packages` 中每个条目 SHALL 包含 `sequence`、`packageId`、`version`、`kind`、`fileName`、`bytes`、`sha256`、`sourceCommit`、`repository`、`dependencies`、`status` 和 `evidence`。

#### Scenario: 清单登记主包与符号包

- **WHEN** 清单登记一件主包或符号包
- **THEN** `kind` 只能是 `main` 或 `symbols`，`sha256` 必须是 64 位小写十六进制，文件名必须与包 ID、版本和 kind 一致
- **AND** 符号条目必须提供 `mainPackage`、PDB 路径、PDB SHA-256、调试 GUID、stamp 和 age，并引用同版主包条目
- **AND** 每个条目有独立的状态和证据引用，主包验收通过不会自动把符号包标记为通过

#### Scenario: 清单不携带秘密或不可追溯名称

- **WHEN** 工具写入或读取清单
- **THEN** 清单不得包含 API key、OIDC token、私有路径、自由文本响应正文或未固定的 `latest`、`new`、`final` 文件名
- **AND** 证据使用相对于批次证据目录的路径或摘要引用，账本、草稿和运行原件分别保存

### Requirement: 入口必须薄且可区分只读与写入

发行仓 SHALL 唯一定义通用选件、依赖闭包和拓扑排序，提供独立可用的 `plan/build/verify/publish/status/recover` 能力。调用方只提供输入与证据、路由和展示。原 `plan/preflight/status/final-audit/evidence-index` MUST 保持只读。`publish` MUST 核实独立有效的授权，上传前另核运行时凭据，`release recover inspect` 与 `release recover prepare` MUST 保持只读，恢复上传必须使用显式的 `release recover publish` 并绑定一次性恢复意向。

#### Scenario: 统一入口委托现有实现

- **WHEN** 维护者调用统一入口
- **THEN** 入口只传递输入与证据、路由并展示结果，发行仓执行策略门禁。NuGet 上传继续委托 `r5_oidc.py`，10.6 历史账本和恢复规则继续委托 `publish_106_stable.py`
- **AND** 入口不得复制 HTTP 上传、OIDC 交换、账本解析、公开回读或消费验证实现

#### Scenario: 只读契约不因接入新能力而改变

- **WHEN** 调用方请求计划、预检、状态、最终审计、证据索引或恢复查证和准备
- **THEN** 仅消费已有输入，禁止联网、加写锁、构建、生成本地文件、更新账本或申请凭据。索引只向标准输出提供
- **AND** 保持原参数、结构和退出码。合法状态查看为 0，严格模式同内容遇阻断为 1，其他检查通过 0、阻断 1，非法输入 2。原工具仍按各自契约解释

#### Scenario: 写入边界被显式保护

- **WHEN** 上传前缺少逐件意向、授权、目标或运行时凭据，或试图修改标签、草稿、Release、默认版本或生产指针
- **THEN** 命令返回非零并列出缺失条件，不执行外部写入
- **AND** 命令行不得接受 API key、token 或凭据文件路径参数，凭据只能通过运行时环境注入并核撤销或失效

### Requirement: 只读观察与发行状态分别表达

日常及恢复路径 SHALL 按批次、精确包版本及种类分别列材料、公开观察、可信核验、真实消费和正式动作。只读入口 MUST 复用已取得的证据，不持久化清单或意向，不调用会更新正式账本的查账命令。

#### Scenario: 已有同版但上传记录不完整

- **WHEN** 可独立证明精确版本已公开下载，但某次发送的记录不完整
- **THEN** 保留当前观察和未核项，不从下载事实推断是哪次请求获受理。禁止重复发送、伪造回执或自动关闭

#### Scenario: 按新版本重算

- **WHEN** 后续版本的包数、复用关系、版本线或符号决策变化
- **THEN** 从本批清单重新计算各范围，复用件只核验。不得套用上次覆盖率或授权，不得将未知项自动记为延期或成功

### Requirement: 工具、工作流和文件命名必须可追溯

新增 Python 工具 SHALL 使用 `snake_case.py`。常规工具 MUST NOT 带产品版本号或按版本复制脚本。表示阶段的名称 SHALL 使用 `prepare`、`verify`、`publish`、`reconcile` 或 `close` 等已有动作词。测试 SHALL 使用 `test_<subject>.py`。单件证据目录 SHALL 使用 `<batch>-<package>-<kind>-<timestamp>/`，机器清单 SHALL 使用 `<batch>-manifest.json`，账本 SHALL 使用 `<batch>-ledger.json`，草稿 SHALL 使用 `.draft.json`。

#### Scenario: 历史脚本保持兼容

- **WHEN** 维护者处理现有 10.6 批次
- **THEN** `prepare_106_stable_packages.py`、`release_plan.py`、`verify_106_signed_consumption.py`、`zero_workspace.py`、`r5_oidc.py` 和 `publish_106_stable.py` 保持原路径和命令兼容
- **AND** `r5_oidc.py` 作为历史兼容入口保留。新公共入口不再增加 `rN_` 前缀，新增功能按职责命名

#### Scenario: 文件名表达唯一生命周期

- **WHEN** 新增计划、证据或脚本
- **THEN** 文件名能表达批次、对象、kind 和阶段，主包与符号包使用明确字段或目录区分
- **AND** 不使用 `final.py`、`new.py`、`fix2.py`、`latest.json` 或含义不稳定的缩写。历史材料不因本规范被批量重命名

### Requirement: 发行完成必须通过分层验收矩阵

日常路径 SHALL 分别验证清单和来源、依赖闭包、CLI 目标与响应、NuGet 受理、Registration、公开下载、签名、主包内容、符号包、PDB 调试标识、干净缓存真实消费和凭据撤销。异常恢复 SHALL 额外验证原意向不可覆盖、一次性恢复授权、原失败绑定、目标占用、再次失败阻断和后续件未启动。

#### Scenario: 日常路径关闭

- **WHEN** 主包或符号包完成上传并取得公开实物
- **THEN** 关联冻结清单的账本中 `cliReceipt`、`acceptance`、`consumer` 和 `closure` 证据均存在且摘要可核对，主包和按规范要求的独立符号包的状态分别达到 `CONSUMER_VERIFIED`
- **AND** 真实消费使用干净缓存和受控包源，实际还原资产与公开下载摘要相符。凭据撤销和无外部范围外写入均有记录后，批次才可关闭

#### Scenario: 异常路径关闭

- **WHEN** 恢复件完成公开和消费验收
- **THEN** 账本同时保留原尝试、恢复意向、恢复授权、每次 CLI 启动事实和公开验收证据，原账本的历史字段不被覆盖
- **AND** 只要存在受理未知、冲突、目标归属未决、摘要不符、必需符号未验或消费未验，批次保持阻断并不得进入 `CLOSED`

### Requirement: 同一工具按受控数据选择制备和验收范围

新批次 SHALL 由版本计划和已验基线计算变化、受影响的下游及完整消费闭包。工具 MUST 独立核实来源、包身份、数量、依赖、符号策略和实物摘要，禁止由清单选择历史特例、授权自身或关闭强制门禁。

#### Scenario: 普通补丁与另一版本使用同一工具

- **WHEN** 同一工具提交分别接收不同版本、不同包数的计划，其中普通补丁仅一个叶包变动，原依赖仍满足
- **THEN** 无需改源码或复制命令。只制备该叶包及规定符号，复用依赖进入验证范围且零重建、零上传。第二版按各自数据重新计算
- **AND** 相同输入和合格材料重复核验不重制。无发行变化时列明原因，上传集合为空

#### Scenario: 受控依赖变化或材料被替换

- **WHEN** 核心换版使下游精确引用失效
- **THEN** 递归纳入需改版的下游并按前置排序，分别比对主符 nuspec、发行前置和消费图。缺项或冲突定位到包和字段
- **AND** 更换同版摘要、冒用旧例外、重复键、未知格式或配置跳过验签、消费、符号等强制项均拒绝，原件与历史不变

#### Scenario: 评估主包携带调试信息

- **WHEN** 拟以主包含 PDB 和 Source Link 替代独立符号交付
- **THEN** 先比较同源主包和总大小、实际断点与源码定位、符号服务可用及缺失时的表现和消费者需求。未有实测、决策和适用规范依据前不得取消独立符号，既有批次保持原约束

### Requirement: 新批日常授权一次限定冻结范围

新批次 SHALL 由维护者一次明确核准冻结清单独立摘要、批次、发布身份、执行提交、目标、动作、精确有序包键与摘要和有效窗口。冻结清单 MUST 保持原字节，状态及证据在独立账本追加。工具 MUST 将人工授权、逐件放行和运行凭据分开，不能继承到其他批次或恢复操作。

#### Scenario: 正常批次只有一次人工发送授权

- **WHEN** 预检通过且范围内的多件主符按序满足写入及回读条件
- **THEN** 只需一次日常批次授权，逐包人工审批和手工造账均为零。每件单独复核前缀、目标、在途、权限、窗口和归档，先持久化唯一意向及收据位置，再绑定首次运行、消耗放行
- **AND** 通过官方 CLI 每件至多启动一次，主包禁附送符号。逐次记录请求、退出、受理和公开验收，按适用范围核消费及凭据失效，前置未验不得发下游

#### Scenario: 授权失效或写入中断

- **WHEN** 发生超范围、过期、顺序或摘要漂移、在途、占用、冲突、结果不明或进程中断
- **THEN** 自发现起停止当前写入和后续件，保留全部原件。重启只读列出首个受阻包键、原因、证据与下一动作，不能自动重派、重传、改账或从头构建
- **AND** 已受理只续验，历史不可证只报告已知范围。日常授权不允许恢复，原授权失效时剩余未发送件重新核准

#### Scenario: 旧批不迁移许可与特殊规则

- **WHEN** 使用旧命令、Actions、原件或混合前缀复验 10.6 定稿
- **THEN** 保留原单件授权、登录和工作流隔离。3、4 与原 13、14 禁发，独立修订分账和顺序引用继续生效。普通补丁不需这些特定位置的历史证明
- **AND** 停用新工具后旧批按原提交复验，新账本保留兼容读者，禁止旧写者接管、覆盖或降级写入
