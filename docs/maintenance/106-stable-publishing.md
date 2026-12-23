# 10.6 稳定版单件发行与失败查证

**Du.Abp 10.6.0 主包仍待查证，禁止重发。** [首件运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51251262443)只发出一次 PUT，返回 HTTP 400，未保留明确拒绝响应，仍归 **D 未知**。原意向为 `pending`，`accepted=false` 仅表示尚未证实受理。原放行标记保留，符号及其余归档共 51 件未放行。[任务 3.2](../../openspec/changes/prepare-106-stable-publishing/tasks.md)未完成。

本轮只交付离线验证的工作树和补丁。保持原提交、指针、标签、草稿、正式账本和附件不变。以下只执行离线复核。真实查证、后继提交交付、登录、恢复及后续发行均须另行获准。

## 先查原件，再决定下一步

1. 停发并保留原账本、所有回执、草稿和放行标记。单一维护者独占窗口。获准后只查原账本末件，核唯一首次运行和历次事实。
2. 按下表分类。C 只续验，D 只查证，E 先停发核归属。只有 A、B 能申请同件一次恢复，均须独立核实原件、来源与摘要。
3. A、B 另获工程交付及新登录许可后，核后继提交，生成底稿，再单独批准本件和底稿摘要。新意向落盘后中断只查新意向，禁止重发。风险评估不能代替任何证明或授权。

| 类别 | 必须核实的事实 | 处置 |
| --- | --- | --- |
| A 未发送 | 唯一运行和对应作业明确失败，前置失败，唯一上传步骤明确 `skipped`，无其他发送通道 | 核放行状态后申请恢复 |
| B 受理前拒绝 | 官方原件明确拒绝该次上传，或主包原运行有符合下述严格条件的官方协议拒绝 | 核实际放行和失败尝试后申请恢复 |
| C 已受理 | 原运行证实成功，或有针对该次上传的官方明确受理证明 | 仅补证和续验，索引迟滞也不重发 |
| D 未知 | 仅有旧 400、普通 403、404、缺项、错误正文缺失、超时、断流、5xx、跳转或缺 PDB | 保持待查，获准后核实该次请求 |
| E 已存在或冲突 | 409、目标已占用、出现同版实物或证据矛盾 | 主包和符号分查。仅归属确认、实物重验一致且无真实冲突时可接续 |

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
python3 -E -S -B -m unittest -v eng.tests.test_106_stable_publishing eng.tests.test_106_stable_login eng.tests.test_next_major_hosted_titles eng.tests.test_release_ledger
python3 -E -S -B eng/tests/rehearse_106_hosted.py "$BUNDLE" "$VERSIONS" "$OUT/simulation" -v
```

演练隔离进程环境，GitHub、OIDC 结果、网络、NuGet 签名和调试标识检查均用替身。新件使用真实归档、成员和 PDB 字节。复用引擎用原已签主包，原符号摘要单列模拟。模拟记录标明 `offline-106-simulation`，禁止移入正式账本。该检查不能证明实际权限、服务协议可用性或真实签后结果。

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
| B 原运行中的官方主包协议拒绝记录 | `nuget.org-protocol` | `not-accepted` |

**A 未发送。** 原件须为原仓库 `actions/runs/<runId>/attempts/1/jobs` 返回的完整原始 JSON。核三作业各自的 `run_id`、`run_attempt=1`、`head_sha` 及失败作业 ID。两个互斥作业跳过且无步骤。上传步骤明确跳过，维护者独立排除同一提交其他发送通道和相反记录。缺步骤、取消、超时、上传已启动或没有日志均不足。

- `permitAttempted=false` 时，失败最迟发生在“核对单件放行和冻结实物”，附件须无标记，底稿 `priorPermit` 为空字符串。
- `permitAttempted=true` 时，只认绑定原意向和运行的旧标记。状态不明即停。

**B 受理前拒绝。** 两种来源均须核实际放行和原标记，上传前步骤全部成功且上传明确失败。单有 `permitAttempted=true` 不足。官方原件须明确指向该件、版本和这次请求。采用协议拒绝记录另核三点。

1. 从首次运行对应作业的上传步骤独立核取唯一的 `STABLE106_PUT` 行，去掉日志时间前缀，保留该行本身和末尾一个 LF。不转写 JSON，不用新工具重建旧记录。
2. 逐项核 `intent`、`workflowCommit`、`runId`、`runAttempt`、`packageId`、`packageVersion`、`kind`、`fileName`、`uploadSha256` 和 `bindingSha256`。只认主包 `PUT https://www.nuget.org/api/v2/package`，`method`、`endpoint` 必须对应，`sendCalled`、`responseReceived` 均为真，`httpStatus=400`，行内 `outcome=protocol-rejected`。证明文件仍用 `not-accepted`。
3. 核 `mediaType`、`encoding`、`contentLength`、`responseSha256`。完整正文须逐字节匹配入口固定的 `PROTOCOL_REJECTION`。仅接受 `text/plain` 或 `text/plain; charset=utf-8`，唯一且匹配的长度，无重复头、传输编码或内容编码。符号包、关键词、近似响应、错绑、多条、缺失或截断均不适用。

提交和恢复后未决查账会核原运行与工作流文件。采用协议记录时还核原提交的 `eng/publish_106_stable.py` 与本地受审文件的 Git blob 相同。工具版本不同或无法核实，不能使用机器证明，只能另核官方原件。旧首件没有该行，仍归 D。

## A、B、E 证明文件

以当前末件 `binding.intent` 为 `<原意向>`。在 `LEDGER` 同级保留 A、B 的 `recovery-<原意向>/` 或 E 的 `existing-<原意向>/`。内含 `proof.json` 与非空原件 `<原意向>.txt`，目录及文件不得经符号链接替换。B、E 恰含以下九字段，**A 另加第十项 `otherChannelsExcluded`，值为布尔 `true`**。不要增删字段或重复键。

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
2. **核后继提交。** 未来获批的 `main` 必须接续原标签目标，保持[工作流文件](../../.github/workflows/publish-next-major-preview.yml)和七个 gitlink 不变。以 `dusdong` 在 `nuget-r5` 对该后继提交另行取得[全新的稳定仅登录](106-stable-login.md)，核首次运行、环境和两个写入作业均跳过且零步骤。原登录只覆盖原提交。准备好与审批一致的 GitHub CLI 身份和 .NET SDK 10.0.405，不在命令或记录中填写凭据。
3. **核底稿再单独审批。** 单一维护者须独占整个发布窗口。下面两步都要求 `--work` 和 `--not-accepted-sha256`，两步之间必须停下独立审核。表格仅说明参数，当前没有恢复上传许可。

| 步骤 | 参数与核对 |
| --- | --- |
| `plan` 生成恢复底稿 | `--work` 指向原账本，`--not-accepted-sha256` 传核准的 **proof.json 摘要**。沿用原 `--archive` 文件名、`--tag-object`、`--tag-commit`、`--draft-id`、`--asset-id`。仅 `--workflow-commit` 和 `--login-run` 换为后继提交完整 SHA 及其新登录运行号。成功时将标准输出原样存为新文件 |
| 人工核准 | `plan` 只核本地输入，不能证明远端状态。核对底稿的 `recovery.prior` 原完整条目、`priorPermit` 原放行标记状态、`proofSha256` 证明记录摘要，以及新提交与登录。A 和机器 B 还须核 `recovery.source`，官方原件 B 保留原结构。单独核准本件、操作和新底稿文件摘要 |
| `submit` 仅在另获批准后执行一次 | 传相同的 `--work` 和 `--not-accepted-sha256`，另传 `--bundle` 定稿目录、`--versions` 版本表、`--approval` 新底稿、`--approval-sha256` **新底稿摘要**。不得使用旧底稿、修改底稿或自动串联两步 |

`plan` 返回 0 仅表示底稿生成成功，`submit` 返回 0 仅表示已放行，仍须查账。普通新件不带恢复证明。仅在上件已验时，按索引选下一件，`plan` 使用该件的七项身份参数，省略 `--work` 和 `--not-accepted-sha256`。独立获批后的普通 `submit` 仍须使用原账本，省略 `--not-accepted-sha256`。普通提交不能绕过未决末件。

## 放行、中断与验收

- 提交前复查原失败运行及回执、新登录、原标签、附件和实物。按 A、B 复核原附件标记状态。已有标记须绑定运行号、意向和完整绑定摘要。不得清空或手动改写。工具将旧条目保存在 `recovery.prior`，在**同一序号**持久化新意向和收据位置后才派发。每件最多一次人工恢复。
- 绑定全新首次运行后，先记录可能已放行，紧邻写入前再读草稿和附件，确认标记状态未变，再 PATCH 一次并核对返回的附件 ID 与新标记。runner 只接受与本次运行匹配的新标记。文件锁只保护同一账本，写前读取与 PATCH 之间仍可能有外部改动，**未证明服务端提供原子条件写入**。不得并行操作，响应不明立即停发。
- 新意向一旦登记，中断后只按该件**新意向**查账，重验原失败、证明和两次尝试的关联。不得回退账本、重派、重跑、重复 PATCH 或再次恢复。无唯一运行、标记不符、403、409、超时或索引延迟均停止。恢复运行已进入上传步骤时只认新专用标记。未进入时须核写入前的标记状态，已尝试新放行时也可核新标记。不得自行修补。
- 主包和符号分别发送单次 PUT，均声明 `X-NuGet-Protocol-Version: 4.1.0`。主包仅认 201 或 202，符号仅认 201。失败时保留 HTTP 状态或未获响应的事实。错误内容最多读取 4097 字节，超过 4096 字节按未知处理。发送事实限一条有界脱敏记录，未获响应也可能已经发出。错误诊断只输出固定类别和格式合规的单一 `X-Request-Id`，不回显正文或原始头。缺协议头是已复现缺陷，尚未证实是原 400 的唯一原因。
- 主包须匿名复取并核验仓库签名、时间戳、所有者、生产来源及除新增签名外的全部成员。符号另核同版 DLL 调试标识、校验和及 PDB 冻结摘要。全部已验后另行核公开源冷还原、构建和实际消费。移除暂存件、公开 Release、切换默认或生产均需另决。
