# 双发行路径治理规范增量

## Purpose

让单人维护者可以用一份可追溯清单管理普通发行和异常恢复。每件包都能从计划、预检、授权、上传、官方受理、公开回读、真实消费追溯到关闭。发生中断或结果不明时，系统保持阻断并沿用原意向查证，避免由状态码或文件缺失推断新的上传许可。

## ADDED Requirements

### Requirement: 日常发行路径必须使用固定状态模型

日常发行 SHALL 按 `PLANNED`、`PREFLIGHTED`、`AUTHORIZED`、`UPLOADING`、`ACCEPTED`、`PUBLIC_VERIFIED`、`CONSUMER_VERIFIED`、`CLOSED` 的顺序推进。每次状态变化 SHALL 记录清单版本、包身份、kind、时间和证据引用。跳过状态、回写历史状态或跨批次续作均须拒绝。

#### Scenario: 普通主包完成一件发行

- **WHEN** 维护者为一个精确的包 ID、版本和主包文件生成清单并完成预检
- **THEN** 清单先进入 `PREFLIGHTED`，记录来源提交、文件大小、SHA-256、依赖闭包、PDB 与 Source Link 检查结果
- **AND** 取得包范围的短期运行时凭据后才进入 `AUTHORIZED`，凭据值不进入清单、日志或参数
- **AND** 固定 SDK 的官方 `dotnet nuget push` 进程完成且主包收到 HTTP 201 或 202 后进入 `ACCEPTED`，符号包只接受 HTTP 201。公开 Registration、下载、仓库签名和内容对账通过后进入 `PUBLIC_VERIFIED`
- **AND** 独立空缓存消费成功后进入 `CONSUMER_VERIFIED`，撤销临时凭据并保存关闭证据后才能进入 `CLOSED`

#### Scenario: 日常路径遇到失败

- **WHEN** 预检、授权、CLI、受理、公开回读或消费任一阶段失败
- **THEN** 当前件进入 `BLOCKED` 或 `UNKNOWN`，后续件保持未启动，原清单和证据保持可查
- **AND** 日常路径不得自行重试、跳过重复、改用旧上传器或把未完成状态标成 `CLOSED`

### Requirement: 异常恢复必须沿用原意向并单独授权

异常恢复 SHALL 使用 `UNKNOWN`、`CONFLICT`、`PENDING_PUBLIC_INDEX` 或 `RECOVERY_REQUIRED` 作为查证入口。恢复流程 SHALL 先进入 `INSPECT_HISTORY`，再进入 `RECONCILE`。只有确认原次尝试未受理、目标状态不冲突、原摘要仍匹配并取得同件一次性恢复授权后，才可进入 `RECOVERY_AUTHORIZED` 和 `UPLOADING_ONCE`。

#### Scenario: 结果不明时只查证

- **WHEN** 进程中断、HTTP 结果缺失、服务索引延迟、主包或符号包返回 404，或本地账本与远端事实矛盾
- **THEN** 原状态保持 `UNKNOWN` 或 `PENDING_PUBLIC_INDEX`，系统只读取原意向、CLI 回执、Registration、下载和发布者事实
- **AND** 未取得官方事实或明确的既有实物归属前，不得重新启动上传，不得创建第二份意向，不得覆盖原账本

#### Scenario: 已确认受理的项目续验

- **WHEN** 官方事实或公开实物证明目标已受理
- **THEN** 项目进入 `ACCEPTED`，继续完成公开下载、签名、符号和消费验收，上传调用次数保持不变
- **AND** 主包和符号包分别验收，符号包必须引用同版主包的公开身份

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

长期统一入口 SHALL 采用 `eng/du.py` 的命令契约。`release plan`、`release preflight` 和 `release status` MUST 只读。`release publish` MUST 发现有效的包级授权和运行时凭据，`release recover inspect` 与 `release recover prepare` MUST 保持只读，恢复上传必须使用显式的 `release recover publish` 并绑定一次性恢复意向。

#### Scenario: 统一入口委托现有实现

- **WHEN** 维护者调用统一入口
- **THEN** 入口只做参数校验、批次路由、状态读取和策略门禁。NuGet 上传继续委托 `r5_oidc.py`，10.6 历史账本和恢复规则继续委托 `publish_106_stable.py`
- **AND** 入口不得复制 HTTP 上传、OIDC 交换、账本解析、公开回读或消费验证实现

#### Scenario: 写入边界被显式保护

- **WHEN** 命令缺少包级意向、授权、目标或运行时凭据，或试图修改标签、草稿、Release、默认版本或生产指针
- **THEN** 命令返回非零并列出缺失条件，不执行外部写入
- **AND** 命令行不得接受 API key、token 或凭据文件路径参数，凭据只能通过运行时环境注入并在命令结束后撤销

### Requirement: 工具、工作流和文件命名必须可追溯

新增 Python 工具 SHALL 使用 `snake_case.py`。表示阶段的名称 SHALL 使用 `prepare`、`verify`、`publish`、`reconcile` 或 `close` 等已有动作词。测试 SHALL 使用 `test_<subject>.py`。批次证据目录 SHALL 使用 `<batch>-<package>-<kind>-<timestamp>/`，机器清单 SHALL 使用 `<batch>-manifest.json`，账本 SHALL 使用 `<batch>-ledger.json`，草稿 SHALL 使用 `.draft.json`。

#### Scenario: 历史脚本保持兼容

- **WHEN** 维护者处理现有 10.6 批次
- **THEN** `prepare_106_stable_packages.py`、`release_plan.py`、`verify_106_signed_consumption.py`、`zero_workspace.py`、`r5_oidc.py` 和 `publish_106_stable.py` 保持原路径和命令兼容
- **AND** `r5_oidc.py` 作为历史兼容入口保留。新公共入口不再增加 `rN_` 前缀，新增功能优先使用 `release_*.py` 或统一 `du.py`

#### Scenario: 文件名表达唯一生命周期

- **WHEN** 新增计划、证据或脚本
- **THEN** 文件名能表达批次、对象、kind 和阶段，主包与符号包使用明确字段或目录区分
- **AND** 不使用 `final.py`、`new.py`、`fix2.py`、`latest.json` 或含义不稳定的缩写。历史材料不因本规范被批量重命名

### Requirement: 发行完成必须通过分层验收矩阵

日常路径 SHALL 分别验证清单和来源、依赖闭包、CLI 目标与响应、NuGet 受理、Registration、公开下载、签名、主包内容、符号包、PDB 调试标识、干净缓存真实消费和凭据撤销。异常恢复 SHALL 额外验证原意向不可覆盖、一次性恢复授权、原失败绑定、目标占用、再次失败阻断和后续件未启动。

#### Scenario: 日常路径关闭

- **WHEN** 主包或符号包完成上传并取得公开实物
- **THEN** 清单中 `cliReceipt`、`acceptance`、`consumer` 和 `closure` 证据均存在且摘要可核对，主包和符号包的状态分别达到 `CONSUMER_VERIFIED`
- **AND** 真实消费使用干净缓存和受控包源，实际还原资产与公开下载摘要相符。凭据撤销和无外部范围外写入均有记录后，批次才可关闭

#### Scenario: 异常路径关闭

- **WHEN** 恢复件完成公开和消费验收
- **THEN** 清单同时保留原尝试、恢复意向、恢复授权、每次 CLI 启动事实和公开验收证据，原账本的历史字段不被覆盖
- **AND** 只要存在受理未知、冲突、目标归属未决、摘要不符、符号未验或消费未验，批次保持阻断并不得进入 `CLOSED`
