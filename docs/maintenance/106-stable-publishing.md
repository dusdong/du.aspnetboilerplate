# 10.6 稳定版单件发行与失败查证

**2026-12-26 UTC（东八区 12 月 27 日）单库验收完成。** [Du.Abp.Castle.Log4Net 10.6.0](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/10.6.0) 的第 5、6 件分别受理并公开核验通过，禁止重发。见[安装、摘要和断点复核](106-release-readiness.md#log4net-单库验收)。原账仍为 **2/52，首阻 3**。独立已验 `[5, 6]`，没有下一件许可。

| 定稿位置 | 稳定仅登录 | 单件首次运行 | 受理与续验 |
| --- | --- | --- | --- |
| 5 主包 | [51968803283](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51968803283) | [52013775575](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/52013775575) | 一次 HTTP 201，按原意向从 404 续验至 `verified` |
| 6 符号 | [52014972760](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/52014972760) | [52016819075](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/52016819075) | 一次 HTTP 201，按原意向从 404 续验至 `verified` |

两件分别核准，使用[同一发行仓执行提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f570d51b77b4ba6f00f07d706d4ef3444869104a)和 SDK 10.0.405。重启复核第 6 件返回已验，前后 176 份文件的摘要清单一致，复用旧登录申请被拒。遇索引延迟时保留回执，先按[独立入口](#按前置先行的单库主符对)只读查看状态，确需续验时另获授权后对原末件执行 `reconcile`。本次未补发，未演练正式重投。

### 早期观察与原批限制

**2026-12-26 接续说明**　先看[当前公开观察与定稿队列](106-standard-batch-plan.md)。Du.Abp 和 SignalR 10.6.0 主包、符号包均可下载，OpenTelemetry 0.2.0 主包可下载。已占用版本只续验。当前可用性、某次上传是否受理、正式账本能否接续分别核实。[正式任务 3.2](../../openspec/changes/prepare-106-stable-publishing/tasks.md)仍未关闭。

[原首件运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51251262443)的一次 PUT 返回 HTTP 400，未保留明确拒绝响应。该次尝试的历史分类仍为 D。下文保留其查证与风险决定规则，不得对已公开首件再次发起恢复上传。不得用公开观察改写原尝试，也不得要求先补全旧尝试才能承认当前下载事实。

预览账本的本机预检仅说明对应输入。稳定登录、单件放行与异常恢复分别核准。保留原标签、草稿、附件及放行标记，禁止用上传探测受理状态。只读准备不运行会写本地账本的 `reconcile`。

[仅登录检查](../../eng/check_106_stable_login.py)分列两组指针。附注标签、索引和账本核生产提交 `9ef84628b`，工作流提交核执行指针 `a910ecf97`。两者 `src` 树相同。经典仓指针再变须重新核准。

**第 13、14 件（Du.Abp.OpenTelemetry 0.2.0）不得按原批申请。** [独立修订](106-open-telemetry-revision-batch.md)的符号单列待核。不得替换原附件、跳过连续序号、重发主包或重开原批账本。

先区分有无原意向。第 5、6 件按[单库例外](#按前置先行的单库主符对)单独复核。其他已公开件无原意向时使用[单件登记](#已公开且无原意向的单件登记)，已有意向才适用下表。

## 按前置先行的单库主符对

[顺序例外](../../openspec/changes/allow-fixed-pair-release/proposal.md)仅限定稿第 5、6 件 Du.Abp.Castle.Log4Net 10.6.0。第 5 件的发行前置为已验的第 1 件 Du.Abp 10.6.0，第 6 件只在第 5 件通过受理与公开核验后另评。两件使用同一冻结索引、原标签、草稿和托管作业，分别取得同提交的新稳定仅登录、独立底稿摘要和明确单件许可。核对第 5 件公开下载与实际消费，再申请第 6 件。顺序例外本身没有放行效力。

从发行仓根调用 [release_pair.py](../../eng/release_pair.py)。四个命令的 `--work` 始终指向原正式目录 `ledger`。只使用原持久路径，独占所有通道。先执行只读命令。

```sh
python3 -B eng/release_pair.py status --work "$LEDGER"
```

- `verifiedPrefix`、`total` 和 `firstBlock` 描述原连续进度，当前为 2/52、首阻 3。`pairVerified` 仅列独立已验序号。`records` 分行列出 5、6 的身份、状态、意向、登录、运行和受理依据。没有查账回执时 `accepted=null`，`false` 表示尚无该次受理依据，不能推断明确拒绝。
- `nextSequence`、`nextAction` 只给出待核动作。两件已验时均为空。状态输出不授予操作许可。缺账、来源变化、未明的在途请求、占用或冲突均须停发。

| 单步 | 除 `--work` 外的参数及判据 |
| --- | --- |
| `plan` | 传 `--archive` 精确文件名和 `--workflow-commit --tag-commit --tag-object --draft-id --asset-id --login-run` 各自的值。只核本地身份，将标准输出原样存为新底稿。另核远端附件 ID、占用、权限、在途、前置和授权 |
| `submit` | 仅获准后传 `--bundle --versions --approval --approval-sha256` 各自的值。先核全部定稿及草稿标记，记录意向后才派发。返回 0 只表示放行完成 |
| `reconcile` | 另获准后传 `--archive` 查独立末件，按原判据可配对传 `--proof` 和 `--proof-sha256`。写入本地证据，返回 0 表示已验，2 待查，1 停止。须分开核实际消费、符号服务、断点及凭据失效 |

单库 `submit` 提供 `GH_TOKEN` 时沿用原写入方式。未提供时，先用 `gh auth status --hostname github.com` 确认当前账户。工具在登记意向前通过 `gh api` 仅核登录名为 `dusdong`，再沿用现有 CLI 身份派发和放行。无需导出令牌。两种方式均只选一次，异常后不切换方式或重发。GitHub 身份检查不能替代稳定仅登录或单件授权。

写入沿用原 `ledger.lock`，在同级固定 `release-pair/ledger.json` 保存原序号的意向和查账索引。保留同目录回执、原账同级的门禁与证明原件。禁止另建、搬移、覆盖或重开目录。中断先看 `status`，未明只查原意向，禁止重复派发、放行或启动。仅有下文 A、B 的明确证明且另行获批时，才可在本入口的 `plan` 和 `submit` 分别附 `--not-accepted-sha256` 申请同件一次恢复。

原第 3、4 件继续按既存标准查证。独立记录未决时暂停登记，核实后按取证时的 `snapshots.pairRefs` 复核对应标记。早期快照不追认后来标记。原账本不得重复登记或发送已在独立记录中的件。原序列到 4 后仍须停下，未提供独立记录关联和第 7 件接续。停用入口时保留兼容读者及全部原件。

## 先查原件，再决定下一步

1. 停发并保留原账本、所有回执、草稿和放行标记。单一维护者独占窗口。获准后只查原账本末件，核唯一首次运行和历次事实。
2. 按下表分类。C 只续验，D 只查证，E 先停发核归属。A、B 可申请同件一次恢复，均须独立核实原件、来源与摘要。D 仅有原首件可按风险决定申请。
3. A、B 另获工程交付及新登录许可后，核后继提交，生成底稿，再单独批准本件和底稿摘要。新意向落盘后中断只查新意向，禁止重发。除[原首件的风险决定](#原首件的风险决定)外，风险评估不能代替证明。

| 类别 | 必须核实的事实 | 处置 |
| --- | --- | --- |
| A 未发送 | 唯一运行和对应作业明确失败，前置失败，唯一上传步骤明确 `skipped`，无其他发送通道 | 核放行状态后申请恢复 |
| B 受理前拒绝 | 官方原件明确确认该次完整上传尝试未受理 | 核实际放行和失败尝试后申请恢复 |
| C 已受理 | 原运行证实成功，或有针对该次上传的官方明确受理证明 | 仅补证和续验，索引迟滞也不重发 |
| D 未知 | 仅有旧 400、普通 403、404、429、缺项、超时、断流、5xx、跳转或缺 PDB | 保持待查，获准后核实该次请求 |
| E 已存在或冲突 | 409、目标已占用、出现同版实物或证据矛盾 | 主包和符号分查。仅归属确认、实物重验一致且无真实冲突时可接续 |

## 一次放行的范围

10.6 预览和正式分别核对审批、意向、账本、首次运行、OIDC 登录、前置及登录后写入条件。两路只共用[官方 CLI 调用入口](../../eng/r5_oidc.py)，不得互用放行或回执。

- **一个指定归档，最多启动一次 `dotnet nuget push`。** 核 SDK 10.0.405、文件名和 SHA-256。固定源 `https://api.nuget.org/v3/index.json`。主包加 `--no-symbols`，符号包单独指定 `.snupkg`。不跳重、不附送、不回退其他上传方式。只通过子进程环境提供临时 NuGet 凭据，不传 `GH_TOKEN`，不在参数、配置或日志中保存密钥。
- **一次进程可能发出多次 PUT。** 仅允许 SDK 内建的有限重试。放行在启动前消耗，启动失败或中断也不能复用。脚本和工作流不得补发。失败或结果不明时停发，保留原记录，获准后按对应批次的原意向查证。
- 分开核启动、退出码和目标请求结果。上传步骤须退出 0、可核对应端点的成功响应且无冲突。主包 `/api/v2/package` 只认 201 或 202，符号 `/api/v2/symbolpackage` 只认 201。服务索引成功或单独的退出码不足。保留可识别的失败，缺失结果记未知。受理、公开实物及消费须另核。

核对脱敏的 `NUGET_CLI` 行。先核意向、运行、归档、摘要与 `sdk`，再看 `started`、`exitCode` 及 `requests` 中依次出现的阶段与状态。`result=success` 只说明上传步骤通过。最终成功前的目标响应仅允许 408、429 或 5xx。遇 `failed`、`unknown`、`conflict` 或缺回执均停发查证。缺失或空值不能证明未发送。以下查账与恢复参数仅适用于正式账本。

## 定稿与离线复核

[固定索引](../../eng/stable_106_inventory.json)只列 26 对新归档。11 对框架为 10.6.0，14 对组件为 0.2.0，Du.AutoMapper.Collection 为 11.0.2。已签 Du.AutoMapper 14.0.2 和原符号只复取。生产提交、七个 gitlink、40 条精确受控边、逐件签前摘要、主包成员与 PDB 摘要均可由[定稿原件](106-final-materials.md)复算。

| 输入 | 独立 SHA-256 |
| --- | --- |
| 定稿 manifest.json | `40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41` |
| 版本表 | `03950c3955bf3ef74f7a5c7274676af374fec47c1309a7dfcf9e40c4a4e1994e` |
| 托管索引 | `66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d` |

在完整发行仓根使用 Python 3.12、Git、Ruby。定义 `BUNDLE` 为定稿目录，`VERSIONS` 为版本表，`OUT` 为仓外本批独占空目录。核对命令退出码及索引完整字节。

```sh
set -eu
python3 -E -S -B eng/stable_106_inventory.py "$BUNDLE" "$VERSIONS" > "$OUT/index.json"
cmp eng/stable_106_inventory.json "$OUT/index.json"
python3 -E -S -B -m unittest -v eng.tests.test_existing_106 eng.tests.test_106_stable_publishing eng.tests.test_106_stable_login eng.tests.test_next_major_hosted_titles eng.tests.test_release_ledger
python3 -E -S -B eng/tests/rehearse_106_hosted.py "$BUNDLE" "$VERSIONS" "$OUT/simulation" -v
```

历史 52 件离线回放仅在测试中模拟旧版选件限制。现行演练另核 50 个标准位置和两个修订引用，3、4、13、14 零派发和上传。既存路径使用合成证明，定稿和独立修订实物另验。演练隔离进程环境，GitHub、OIDC 结果、网络、NuGet 签名和调试标识检查均用替身。新件使用真实归档、成员和 PDB 字节。复用引擎用原已签主包，原符号摘要单列模拟。模拟记录标明 `offline-106-simulation`，禁止移入正式账本。

### 单独复跑真实 CLI 回环测试

本机 Docker 须可通过 `/var/run/docker.sock` 访问。将 `IMAGE` 设为已在本机的 Python 3.12 Linux 镜像完整 ID（`sha256:` 后接 64 位小写十六进制），`SDK` 设为同架构 Linux .NET SDK 10.0.405 的解压目录，内含 `dotnet`。沿用上文 `OUT`，每次指定尚不存在的输出子目录。

```sh
python3 -E -S -B eng/tests/rehearse_106_cli.py --sdk "$SDK" --image "$IMAGE" --output "$OUT/cli"
```

脚本不拉取镜像。断网容器只启用 HTTP 回环，使用临时 HOME 并禁用 ASP.NET 开发证书。主符合成包同目录，凭据使用占位值。超时用例缩短至 1 秒。核退出码与 `$OUT/cli/<种类>-<场景>/result.json`，分开看 `processes`、`gets`、`puts`、首次结果 `first` 和二次拒绝 `second`。回环实收次数不代表线上行为。未验真实 HTTPS 服务、托管身份、正式签后实物或公开消费。

## 已公开且无原意向的单件登记

**2026-12-26 仅完成隔离验收。** 原账本复核至 2，首件旧失败和后次恢复均保留。原账本没有该件意向不代表没有尝试。普通发送门禁会把最后一次 404 识别为当前不可见，故当前入口对 3、4 和原 13、14 的新底稿、提交、恢复及 runner 全部禁发。旧意向只按原绑定查证。

**当前停止在核实第 3 件。** 官方归属原件、完整渠道与在途、当前草稿和单件核准尚缺。首轮取件、账户访问、联系支持、正式登记、修订建账及关联均需分别授权。无授权不执行下列操作。已有原意向只走上文 A–E，不能转用无意向登记。公开下载和观察报告不能直接入账。

| 操作 | 适用位置 | 成功的唯一结果 |
| --- | --- | --- |
| `register` | 2–12、15–52 的首个缺位，首条必须为已验真实尝试 | 原账本追加一条 `existingEvidence`，保留旧受理事实，不生成上传意向 |
| `seal` | 已验至 12 且修订主包已公开时选 13，已关联 13 且同批符号也公开时才选 14 | 只在独立修订账本封存该键的绑定及完整凭据，不推进原序列 |
| `link` | 同一位置已封存且原序列确无该引用 | 另批关联一条 `revisionReference`，保留原附件和两本事实分工 |

### SignalR 两件各需准备什么

| 时点 | 单人维护者逐件核对 |
| --- | --- |
| 可提前整理，按原字节复验 | 第 3 件主包保留 201、退出 0 的 CLI 原文及退出文件。第 4 件符号分开保留首次 403、退出 1 和另次 201、退出 0。逐次核实际归档、提交摘要、请求与终态。仅复用能对应本件和相同输入的真实公开消费原件。取得官方历史原件后，人工核实每次请求的归属、首败终结无冲突及成功件与冻结批次的对应关系。 |
| 每件两轮，每轮重新取证 | 首轮取件结束后准备 `proof.json`，锁内第二轮取件结束后准备 `recheck.json`。每轮刷新官方当前状态和下列七类渠道，排除在途与冲突。每件单独核准窗口、底稿和末次核查摘要。第 3 件通过后，第 4 件须另开目录，重新执行两轮并另行核准。 |

不能假定官方提供逐次证明。历史原件可帮助核对归属，不能改写获取时间充当当轮复查。无法逐次证实或不能在独占窗口内完成复查和提交时停止。

### 每次一件，分步操作

在发行仓根使用 Bash。沿用上文 `BUNDLE` 和 `VERSIONS`，另设 `REVISION` 为[独立修订](106-open-telemetry-revision-batch.md)目录，`LEDGER` 为原正式目录，`CASE` 为本件本次独占、尚不存在、位于账本与材料之外的绝对路径。各目录不得含链接。每个操作开新目录。示例只选第 3 件。

```bash
set -euC
umask 077
mkdir "$CASE"
args=(--work "$LEDGER" --bundle "$BUNDLE" --versions "$VERSIONS"
      --revision "$REVISION" --sequence 3 --action register)
python3 -E -S -B eng/publish_106_stable.py observe-existing "${args[@]}" --output "$CASE/first"
```

首轮只读原账本及远端，使用原只读 GitHub 查询及匿名 NuGet GET。核标签、草稿、52 个附件和标记、实物与前置，独立保存工具及服务回执。需可用的 .NET SDK 10.0.405。未覆盖账户操作授权，不办理身份交换。失败保留目录，不在原目录重跑。签后主包须精确 Listed、仓库验签、时间戳、所有者、生产来源及成员对账。符号必须同时取得同版归档与公开 DLL 指向的服务 PDB，核 CodeView、校验和、嵌源及 Source Link。仅本地 PDB 匹配不能通过。

按下节保留原件，人工独立核对 `$CASE/proof.json` 的 SHA-256 并提供 `PROOF_SHA`。缺证时停止。离线计划只读，禁止从输出自动生成授权。

```bash
args+=(--proof "$CASE/proof.json" --proof-sha256 "$PROOF_SHA")
python3 -E -S -B eng/publish_106_stable.py plan-existing "${args[@]}" > "$CASE/plan.json"
```

独立核准该件、操作、批次、窗口、原件、账本快照和底稿原始字节摘要 `PLAN_SHA`。独占窗口须覆盖提交结束，前提是其他主体或系统都不会发送。中断或遗漏时停止。以下命令**写本地账本**，对外只读。登记、封存、关联均不得借用上一步许可。

```bash
python3 -E -S -B eng/publish_106_stable.py record-existing "${args[@]}" \
  --approval "$CASE/plan.json" --approval-sha256 "$PLAN_SHA" --recheck "$CASE/recheck.json"
```

锁内再次独立取件。见第二轮摘要后，另在同一私有目录刷新全部通道及官方原件，形成下述 `recheck.json`，独立核准后只向终端输入该文件的 64 位小写十六进制 SHA-256 并按回车（LF 或 CRLF）。等待上限为本次核准窗口剩余时间，分段输入不续期。到期、EOF 前缺换行、过长、无输入或取消均停止并释放锁，不提交账本。提交前再读账本、证据、标签及全部附件标记。任一轮不符即停。返回 0 只说明该项操作通过，不会启动下一件。非零须保留首败、回执和孤证，先查是否已落盘，禁止立即重跑。

### 证据字段与人工界限

JSON 使用 UTF-8，以下字段均必填，禁止额外字段、重复键、链接、越界、重复引用和含凭据原件。时间为 UTC ISO 8601，摘要为 64 位小写十六进制。原件引用均为 `{reference, bytes, sha256}`，按索引所在目录的相对路径、实际字节数和独立 SHA-256 核准。不同原件分开存放。路径段限英数开头及英数、点、短横线、下划线。字段细节见[证明校验器](../../eng/existing_106_proof.py)。

1. `proof.json` 含 `schemaVersion` 数字 1、`action`、`operator` 核准人、`subject`、`window`、`first`、`official`、`channels`、`attempts`、`consumption`。核准 `first/observation.json` 原始字节并用 `first` 引用。精确核实其中 `binding.subject` 后作为 `subject`，含序号、包 ID、版本、种类、文件名、有效长度、归档和清单摘要。首次 `seal` 13 另加 `initialization` 原件引用，须独立确认固定根、从未建账且无其他意向，并专门批准建立该修订账本。
2. `window` 列 `historyFrom, exclusiveFrom, checkedThrough, expiresAt`。覆盖最早可能发送之前至当轮核查截止。独占开始不得晚于首轮，截止不得早于该轮结束。已过期或不能保证独占即停。
3. `attempts` 按时间逐进程列 `channel, operation, at, sha256, stdout, exitCode, exitFile, requests`。操作与请求标识分别唯一，逐件核实际提交摘要、精确 UTC 和主包禁附带符号。原始 CLI 输出及退出码文件用 `stdout`、`exitFile` 引用。每次目标请求按序列 `{id, status}`，状态为 HTTP 整数。保留索引 GET 及 SDK 内部重试原文。每个进程的首个 PUT 前须有且仅有一行 `Pushing <fileName> to 'https://www.nuget.org/api/v2/package'...`，符号端点改为 `/api/v2/symbolpackage`。逐次核完整文件名（含精确版本、扩展名）和目标。缺行、重复、混入其他归档或目标不符均拒绝。仅文件名无法证明实际送出的字节，须另核提交摘要与官方原件。3、4 和修订主包的已知外部历史必须保留，修订主包亦为 201、退出 0。协议仍按上文判定。现入口仅支持有可核 CLI 原件的历史，未知、历史冲突、其他类型请求无法对账均停止。
4. `official` 包含 `source`（仅 `nuget.org-publisher` 或 `nuget.org-support`）、`locator` 可复查定位、`obtainedAt`、`subject`、`publisher`、`events` 和 `original` 原件引用。事件逐一对应目标请求 `{id, status, outcome}`，此前各次须可证 `closed-no-conflict`，末次须唯一指向当前公开件 `current`。403 本身不能证明整次未受理。旧符号可用时仍可能有新请求，必须另核。官方身份须确指该类归档，不能只用所有者、主包关联用户、邮件署名或工单号。
5. `channels` 必须分别列 `local-cli, other-cli, web, actions-oidc, automation, other, nuget`。每项含完整主体列表 `subjects`、`locator`、`from`、`through`（统一为本轮核查截止）、从 1 到 `totalPages` 的整数 `pages` 数组、`totalPages`、布尔 `complete`、空数组 `pending` 和 `conflicts`、按尝试顺序列出的 `requestIds` 及 `original` 原件引用。服务端列全部请求，客户端分别列本渠道请求。覆盖所有设备、发件人、权限、审批、排队、重跑、定时、重试、暂存、处理及索引状态，不能只查一个工作流。
6. `consumption` 列 `subject`、`original` 实际消费原件引用、`checks`。依次核实 `official-cold-restore, graph, loaded, behavior`，修订再核 `hangfire, otlp`。维护者须确认实际来源、闭包、进程实载和调用，不能以替身、本地消费或检查名称代替原件。
7. `recheck.json` 含 `schemaVersion` 数字 1、`planSha256, secondSha256, checkedThrough, official, channels`。按同一历史起点延长至第二轮结束后的共同截止点，独立留存本次官方和通道原件。新事件、任何在途、覆盖或主体变化均停止。

两轮均按以下口径填写七类渠道。

- 服务实际分页时保留全部页。无分页的完整单份响应按一份记 `pages=[1]`、`totalPages=1`，在 `locator` 注明实际无分页并保留可复查定位，不能虚构服务页。
- 未使用的渠道也要有可复核的完整空查询，或能证明整个核查窗口内该渠道无法发送的控制或授权原件。列明有依据的实际核查责任主体 `subjects`，填 `requestIds=[]`。无从核查、主体无依据或缺原件均停止。
- 各渠道 `through` 统一填本轮 `checkedThrough`，只能取各方实际覆盖区间的交集。覆盖须连续追溯至 `historyFrom`。本轮取件结束后取得官方原件，`obtainedAt` 不得晚于共同截止。任一渠道覆盖不足就重新核实或停止，不得把最后查询时间套用于其他渠道。

**维护者负责真实性与完整性。** 程序核时间、原始字节和结构绑定、CLI 请求及处理对应、历史下限和实际回读，不能证明后台文件真实、所有通道均已披露或最后一次读取到提交之间无人发送。必须直接核实官方原件和唯一事件如何连接实际提交件、冻结批次和当前公开件。不能预设后台提供本地批号、事件标识、留存范围或跨通道否定证明。缺必要原件即保持阻断。

### 重启与下一件

- 标准登记先存同级 `continuation-*` 目录，再仅追加一条凭据。新行不能走旧查账或恢复。3 通过后只核 4，4 通过后仅可重评 5，5 未验不得申请 6。
- [独立修订](106-open-telemetry-revision-batch.md)固定使用同级 `106-open-telemetry-revision-20261224-ledger`。保留草案不变。先锁原账本再锁修订账本，非阻塞独占。按 13 封存、13 另批关联、14 封存、14 另批关联逐步执行。每步重新完成全部取证和核准。封存对象与关联索引 `link-*.json` 及凭据均须保留，原账本仅保存七字段顺序引用。14 绑定 13 的封存摘要。符号未公开或仅有 404 时不能登记或发送。两份引用均可重验才重评 15。
- 写入中断先使用兼容读取器复核两本及同级原件。孤立文件不计已验。已封存且确无引用时只允许另批同一凭据的关联。若已留下首份 `link-<引用行摘要>.json`，须连同各次孤立凭据原封保留，复核完整索引链。另批时核新底稿 `snapshots.previousLinkSha256` 等于上次索引原字节摘要，重新核实并另存 `link-<引用行摘要>-<上次索引摘要>.json`。禁止手动改名、删除或覆盖。已有相同引用不再写。首键初始化只留下目录、证据丢失、状态不明或损坏均冻结，不创建替代账本。可停用新入口并修复读者，禁止删行、覆盖原件、降级写入、重派或更换附件。

## 查账与接续

[正式入口](../../eng/publish_106_stable.py)的 `--work` 指向原正式账本目录，下文记作 `LEDGER`。禁止新建、清空或改用副本提交。保留同级 `gate-*` 取证目录。目录、回执或运行身份不完整时停止。

获准后用 `reconcile --work <原账本目录> --archive <末件文件名>`，首次查证不加证明。缺运行号时按同一提交和意向标题查唯一首次运行。查账对外只读，**会写本地查证记录并更新原账本**。核对末件的 `status` 和 `<receipt>/<observation>/result.json`，不要只看退出码。

| 查账结果 | 退出码 | 下一步 |
| --- | --- | --- |
| `pending` | 2 | 继续查证。即使已受理，也要等公开核验通过 |
| `matched` | 1 | 公开实物匹配，原尝试未证实受理。按 E 核归属或按 C 补证 |
| `conflict` 或检查失败 | 1 | 停止并核历史。仅下述旧记录可按 E 复核 |
| `verified` | 0 | 本件已验，下一件仍须另批。已验件再次查账不会重新上传或下载 |

### C 与 E 的补证步骤

两者都只在查账时同时提供 `--proof <证明记录文件>` 和 `--proof-sha256 <独立核准的该文件摘要>`。`source` 只接受 `nuget.org-support` 或 `nuget.org-publisher`。先独立核实官方来源和明确结论，再核摘要。工具能校验字节和关联，不能鉴定来源。不得重新派发、放行或上传。

**C 已受理。** 原运行成功只续验。若已尝试放行、上传前步骤成功、上传步骤失败、取消或超时，且官方明确确认该次上传受理，可补证。记录含本次完整 `binding`、`source`、`outcome=confirmed`、`reference` 和 `referenceSha256`。原件为证明文件同目录非空的 `<原意向>.txt`，引用只写文件名。

**E 已存在。** 主包 409 查精确 ID 和版本。符号 409 另查符号服务及对应 PDB，主包可取不能证明符号已受理。

1. 首次查账须有 `matched`，或旧 `conflict` 且实际只有实物匹配待确认。核前次回执 `public.status=verified`、`accepted=false`、`proofSha256=null` 和原运行未成功。任何历史实物不符、验签失败或归属不明均停止。
2. 独立核实官方原件、本批归属和发布记录。按下表九字段写 `outcome=existing`，绑定**前次匹配回执**及其摘要。用 `--proof` 指定 `LEDGER` 同级的 `existing-<原意向>/proof.json`，同时传其独立摘要。
3. 查账会再在线核验实物，须与前次及历史匹配记录一致。成功后新回执仍为 `accepted=false`、`proofSha256=null`，另在 `existing` 内保存 `proofSha256`、前次 `observation` 和 `receiptSha256`。接续不能证明原 PUT 成功。

## A 与 B 的恢复证明

原末件及历次公开核验均须为 `pending`，没有受理、占用、冲突或恢复历史。核唯一首次运行和作业的失败终态。七个登记步骤顺序完整，仅一处失败，此前全成功，此后全明确跳过。独立核实原件来源、唯一性和结论。不得用本地自述、缺项截图或演练样例补证。

| 原件 | `source` | `outcome` |
| --- | --- | --- |
| A 原运行作业记录 | `github-actions` | `not-sent` |
| B 官方支持或发布者后台对该次主包或符号上传明确未受理的原件 | `nuget.org-support` 或 `nuget.org-publisher` | `not-accepted` |
| 原首件的维护者风险决定 | `maintainer-decision` | `risk-accepted` |

**A 未发送。** 原件须为原仓库 `actions/runs/<runId>/attempts/1/jobs` 返回的完整原始 JSON。核三作业各自的 `run_id`、`run_attempt=1`、`head_sha` 及失败作业 ID。两个互斥作业跳过且无步骤。上传步骤明确跳过，维护者独立排除同一提交其他发送通道和相反记录。缺步骤、取消、超时、上传已启动或没有日志均不足。

- `permitAttempted=false` 时，失败最迟发生在“核对单件放行和冻结实物”，附件须无标记，底稿 `priorPermit` 为空字符串。
- `permitAttempted=true` 时，只认绑定原意向和运行的旧标记。状态不明即停。

**B 受理前拒绝。** 须核实际放行和旧标记，上传前步骤全部成功且上传明确失败。单有 `permitAttempted=true` 不足。独立核实官方原件明确指向本件、版本及完整上传尝试。SDK 可能发出多次请求，其中一次拒绝不能证明整次尝试未受理。

**旧协议证明只核历史。** 按原提交、原运行及摘要复核既有 `STABLE106_PUT` 与 `nuget.org-protocol` 记录。不得用于新恢复计划、审批或提交，也不得从 CLI 输出或回环测试补造旧记录。旧首件缺协议头的缺陷已复现，原响应正文缺失。

### 原首件的风险决定

> 以下仅用于解释原运行的历史处理。目标版本已可下载，不得复用原决定或再次提交。

仅适用于运行 51251262443 的原意向。入口固定其绑定摘要，并核原提交使用的是漏协议头的发送入口。换成其他件、意向或发送入口都会拒绝。

缺协议头很可能是 400 的原因，[依据与未知项](../../openspec/changes/prepare-106-stable-publishing/design.md#原首件的风险决定)另列。原尝试仍记为受理未知，不得改写成 `not-accepted`。原件 `<原意向>.txt` 写明维护者的决定、依据、未知项和日期，其余字段与 B 相同。

核准后仍须完成下文全部恢复步骤。目标已占用时停止。恢复后再失败或返回 409，只查新意向，不能再恢复。

## A、B、E 证明文件

以当前末件 `binding.intent` 为 `<原意向>`。在 `LEDGER` 同级保留 A、B 或首件风险决定的 `recovery-<原意向>/` 或 E 的 `existing-<原意向>/`。内含 `proof.json` 与非空原件 `<原意向>.txt`，目录及文件不得经符号链接替换。B、E 和首件风险决定恰含以下九字段，**A 另加第十项 `otherChannelsExcluded`，值为布尔 `true`**。不要增删字段或重复键。

| 字段 | 取值 |
| --- | --- |
| `binding` | 原末件完整绑定，所有字段及类型原样保留 |
| `runAttempt` | 数字 `1` |
| `facts` | 末件当前 `<receipt>/<observation>/result.json` 的完整 `facts`，含原作业 ID、结果及有序步骤 |
| `approvalSha256`、`receiptSha256` | 末件记录的审批摘要和该份 `result.json` 摘要，E 使用前次匹配记录 |
| `source`、`outcome` | 按对应分支严格配对 |
| `reference` | 同目录文件名 `<原意向>.txt`，只填文件名 |
| `referenceSha256` | 原件实际字节的 SHA-256 |

原件摘要、`proof.json` 原始字节摘要及适用的新审批底稿摘要分别独立核准，均用 64 位小写十六进制。保留原始目录供重启复核，证据变化即停。

## 获准后如何申请一次恢复

1. **核原件与新身份。** 原附注标签 `v10.6.0` 的对象和目标提交不动。原草稿仍须 `draft=true`、`prerelease=false`，`target_commitish` 等于原标签目标完整 SHA。核全部 52 件附件 ID、文件名、大小、摘要、状态和该件原标记状态。核对[本地签后消费](../../openspec/changes/archive/2026-12-23-finalize-106-package-materials/tasks.md#2026-12-23-主审独立复核与联合验收)、许可、26 个精确 ID 的所有者及策略、主符权限、在途状态、前置和目标未占用。禁止试传。
2. **核后继提交。** 未来获批的 `main` 必须接续原标签目标，保持[工作流文件](../../.github/workflows/publish-next-major-preview.yml)不变，七个 gitlink 符合执行表。标签目标仍核生产表。以 `dusdong` 在 `nuget-r5` 对该后继提交另行取得[全新的稳定仅登录](106-stable-login.md)，核首次运行、环境和两个写入作业均跳过且零步骤。原登录只覆盖原提交。准备好与审批一致的 GitHub CLI 身份和 .NET SDK 10.0.405，不在命令或记录中填写凭据。
3. **核底稿再单独审批。** 单一维护者须独占整个发布窗口。下面两步都要求 `--work` 和 `--not-accepted-sha256`，两步之间必须停下独立审核。表格仅说明参数，当前没有恢复上传许可。

| 步骤 | 参数与核对 |
| --- | --- |
| `plan` 生成恢复底稿 | `--work` 指向原账本，`--not-accepted-sha256` 传核准的 **proof.json 摘要**。沿用原 `--archive` 文件名、`--tag-object`、`--tag-commit`、`--draft-id`、`--asset-id`。仅 `--workflow-commit` 和 `--login-run` 换为后继提交完整 SHA 及其新登录运行号。成功时将标准输出原样存为新文件 |
| 人工核准 | `plan` 只核本地输入，不能证明远端状态。核对底稿的 `recovery.prior` 原完整条目、`priorPermit` 原放行标记状态、`proofSha256` 证明记录摘要，以及新提交与登录。A 还须核 `recovery.source=github-actions`，首件风险决定核 `maintainer-decision`，B 保留官方原件结构。单独核准本件、操作和新底稿文件摘要 |
| `submit` 仅在另获批准后执行一次 | 传相同的 `--work` 和 `--not-accepted-sha256`，另传 `--bundle` 定稿目录、`--versions` 版本表、`--approval` 新底稿、`--approval-sha256` **新底稿摘要**。不得使用旧底稿、修改底稿或自动串联两步 |

`plan` 返回 0 仅表示底稿生成成功，`submit` 返回 0 仅表示已放行，仍须查账。普通新件不带恢复证明。仅在上件已验时，按索引选下一件，`plan` 使用该件的七项身份参数，省略 `--work` 和 `--not-accepted-sha256`。独立获批后的普通 `submit` 仍须使用原账本，省略 `--not-accepted-sha256`。普通提交不能绕过未决末件。

## 放行、中断与验收

- 提交和恢复后的未决查账均复核原失败运行、回执及工作流。提交前另核新登录、原标签、附件和实物。按 A、B 复核原附件标记状态。已有标记须绑定运行号、意向和完整绑定摘要。不得清空或手动改写。工具将旧条目保存在 `recovery.prior`，在**同一序号**持久化新意向和收据位置后才派发。每件最多一次人工恢复。
- 绑定全新首次运行后，先记录可能已放行，紧邻写入前再读草稿和附件，确认标记状态未变，再 PATCH 一次并核对返回的附件 ID 与新标记。runner 只接受与本次运行匹配的新标记。文件锁只保护同一账本，写前读取与 PATCH 之间仍可能有外部改动，**未证明服务端提供原子条件写入**。不得并行操作，响应不明立即停发。
- 新意向一旦登记，中断后只按该件**新意向**查账，重验原失败、证明和两次尝试的关联。不得回退账本、重派、重跑、重复 PATCH 或再次恢复。无唯一运行、标记不符、403、409、超时或索引延迟均停止。恢复运行已进入上传步骤时只认新专用标记。未进入时须核写入前的标记状态，已尝试新放行时也可核新标记。不得自行修补。
- 主包须匿名复取并核验仓库签名、时间戳、所有者、生产来源及除新增签名外的全部成员。符号另核同版 DLL 调试标识、校验和及 PDB 冻结摘要。全部已验后另行核公开源冷还原、构建和实际消费。移除暂存件、公开 Release、切换默认或生产均需另决。
