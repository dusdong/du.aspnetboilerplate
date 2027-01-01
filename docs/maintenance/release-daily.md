# 日常进度与隔离执行

本文仅供原主符隔离接口及旧证据复验。尚未冻结的新版本另见[新批 NuGet 规则](nuget-batch-policy.md)，第三版入口见[交接契约](release-contract.md#第三版批量推送接口)。

[交接契约 v1](release-contract.md) 的 P2.5 只处理已冻结的隔离批次，沿用[独立主符](release-candidate.md)和原计划。可先单独用[日常读者](../../eng/release_progress.py)核连续性，再用[执行器](../../eng/release_publish.py)演练。旧批授权、账本、工作流及正式工具不接收这些材料。

## 读进度

发行仓根执行以下命令，分别验证[独立读者样例](../../eng/tests/test_release_progress.py)与[执行样例](../../eng/tests/test_release_publish.py)。

```sh
python3 -B -m unittest discover -s eng/tests -p test_release_progress.py -v
python3 -B -m unittest discover -s eng/tests -p test_release_publish.py -v
```

读者样例的 `fixture(root)` 在测试临时目录生成可复核的原件，停在临时权限取得后。输入和登记由样例生成，仅用于测试。日常调用方使用独立登记的根与原始字节摘要，在受控模块路径中固定导入工具。

```python
import release_progress
from release_contract import require_entry

status = require_entry(release_progress, "status")
view = status(view_inputs, view_pins, roots={"ledger": state})
```

- 必需角色为 `manifest, plan, policy`。有独立账本快照时加 `ledger` 并传对应目录，读者核对快照与原账、事件回执和隔离归档。另传 `evidence` 时给出相应根，逐字核对本地预检与批准的绑定。仅读冻结范围时用 `roots={}`，不传账本，两个前缀均为 `null`。缺原件、异批、空账、时间倒序、跳步、孤证或同位置不同字节均阻断，不会重建。
- `attempts` 按包键列意向、相对目录、事件和分阶段事实。每条事件有 UTC 时间、状态、序号、摘要、意向、回执路径和原字节 SHA-256。阶段依次为 `preflight, intent, dispatch, credential, permit, start, cliReceipt, revoked, acceptance`，索引延迟另记 `pending`，验收依次为 `observation, signature, consumer, closure`。启动或响应不明时可只剩撤销事实，禁止补造 CLI 结果或受理。出错后按最后有证据的阶段和阻断原因查原件。
- `acceptance, availability, consumption` 给出隔离范围和时间，`simulatedPrefix` 只数逐件闭合的连续段。`firstBlock` 定位首件，`nextAction` 仅供选择查证、续验或显式接续。正常查看返回同一报告，严格查看遇阻断退出 1。无正式进度，`verifiedPrefix` 恒为 `null`。隔离消费按已核对的本地联合回执覆盖各件，未验公开消费、账户策略、仓库签名和真实符号服务。

## 一次批准与一次发送许可

沿用 P2.3 的七角色和 `plan, candidate, manifest`，另加原字节 `evidence`（验收根的 `evidence/preflight.json`）、独立 `approval` 与 `authorization`。各角色都需登记原始 SHA-256，两个新文档用 `release_contract.encode` 编码。调用方独立核实维护者决定、工具来源、目录唯一性和批准摘要。执行器不提供自行批准入口。

两个文档共有 `schemaVersion=1, target="isolated", publisher="isolated-maintainer", batchId, manifestSha256, policySha256, executionCommit`，执行提交来自登记的发行仓。字段样例见测试的 `registration`。

| 文档 | 额外字段 |
| --- | --- |
| 候选批准 `approval` | `preflightSha256` 绑定本地实测原件，`tools` 列[执行工具集合](../../eng/release_daily.py) `DAILY_TOOLS` 各相对路径和独立摘要。制备工具仍用原计划登记，不改写已验输入 |
| 操作许可 `authorization` | `approvalSha256, action, items, validFrom, validUntil`。UTC 秒格式，左闭右开。正常 `publish` 一次覆盖精确有序的全部拟发件，各行仅有 `sequence, packageId, version, kind, sha256`。也可限连续部分，失效或越界后须显式另批。续验 `verify` 单独绑定已受理的那一件 |

登记的五个只读根为 `source, baseline, feed, candidate, evidence`，后两个分别是制备与本地验收目录。所有根及 `state` 都使用无链接、互不包含的绝对路径。每批只登记一个预建空目录 `state`，末段等于 `manifest.batchId`。后续必须沿用，不能换目录或清空。每次 `work` 都是另一个尚未创建的新目录。

```python
import release_publish

publish = require_entry(release_publish, "publish")
result = publish(execution_inputs, execution_pins, roots=roots, work=attempt_dir, state=state)
```

执行器对批次目录加非阻塞排他锁，当前须有 POSIX 目录锁能力。锁内重读原账，复核原计划、工具、制备、主符归档、冷验与回退的命令、缓存、实载和行为。每件核当前许可、执行指针、工具及实物，先持久化唯一意向和回执位置，再分派首次运行。启动前复核，临时权限只在进程内产生，按件释放。未决在途、冲突、已占用、丢失回执和未完成前置阻断后件。回执独占写入，账本用同步落盘的追加快照原子替换。写入不明或出现未引用原件时保留现场，停止写入。

共享 `r5_oidc.push_archive` 构造官方命令、核 SDK、主包禁附送符号、核逐请求和退出。只允许本地执行 `dotnet --version`，上传进程由隔离目录收件替代，无正式开关。分别核 CLI 完整结果、替身受理登记和回读字节，按主符核 DLL、PDB 及本地实测原件。演练的 `signature` 只表达离线固定摘要和公开验签未核，不能解释为正式签名通过。`result.json` 或 `failure.json` 在本次工作目录，`events` 只列本次新增记录，`ledgerSha256` 供调用方另存。硬中断可能只留下原件，应先只读核账。

## 索引延迟和重入

已受理后可显式运行隔离续验。将操作许可换为单件 `verify`，给出固定账本目录。此函数只读原账并另存 `continuation.json`。正式 `release_verify.verify(scope="public")` 保持阻断。需要演练延迟时，仅在测试的首次调用中替换 `release_publish.indexed` 让索引暂不可见，见 `Publishing.pending`。

```python
verify = require_entry(release_publish, "verify")
proof = verify(read_inputs, read_pins, roots=roots | {"ledger": state},
               work=check_dir, scope="isolated")
# 调用方另存并核对续验原件及摘要，重入时使用仍有效的 publish 许可。
resumed = publish(resume_inputs, resume_pins, roots=roots | {"continuation": check_dir},
                  work=resume_dir, state=state)
```

重入另传角色 `continuation` 的原件和独立摘要，锁内核原意向、受理回执、续验许可、时间、字节和本次操作许可。只补缺失记录，已补的同一结果重入不会追加。未开始件仍须满足当前许可和全部前置。没有明确受理的原意向只查证，不能用另一次日常许可重发。P3 可直接读取 `attempts[].facts` 和原始回执定位首败，另行核恢复条件。恢复与历史分型见[旧账和隔离恢复](release-recovery.md)。

## 索引延迟时的边界

不带等待参数的 `verify` 仍只做一次隔离核验。显式等待使用同一件有效的 `verify` 许可。开始时记下 `started_ns = time.monotonic_ns()` 和 `started_at = release_daily.now()`，包括初次核账及随后取锁的耗时。固定导入下列能力，缺失立即阻断。调用方先在批次锁内核对当前登记、原件、已受理末件、许可、工具和原账摘要。已有证明或引用断裂时不得启动。

```python
wait_for_index = require_entry(release_publish, "wait_for_index")
verify = require_entry(release_publish, "verify")
read_roots = roots | {"ledger": state}
# 已释放批次锁。wait_dir 和 check_dir 均为 state 同级的独占新目录。
report = wait_for_index(read_inputs, read_pins, roots=read_roots, work=wait_dir,
                        scope="isolated", wait_seconds=seconds, ledger_sha256=ledger_sha256,
                        started_ns=started_ns, started_at=started_at)
if not report["blocked"] and report["wait"]["status"] == "ready":
    with release_publish.exclusive(roots["candidate"].parent), release_publish.exclusive(state):
        # 调用方在两把锁内重读全部登记、原账、输入、许可和证明位置，与启动快照比对。
        # 仅在全部一致时使用重读后的原件，禁止直接信任等待报告。
        proof = verify(read_inputs, read_pins, roots=read_roots, work=check_dir,
                       scope="isolated", wait=report)
        # 锁内核返回绑定、原账未变和 continuation.json 原字节，再独立保存证明引用。
```

只有 `indexed` 明确返回 `False` 或符号归档可见后 `symbol_visible` 明确报告延迟，且原件仍完好，才按 5、10、20、40、60 秒退避，此后每次最多 60 秒。每轮检查受理原件、工具与当前绑定，按请求时限和许可右端点中更早者截断，时钟回拨、取消、缺件、冲突、未知响应及消费检查失败均停止。错误码不能证明延迟。`symbol_visible` 默认读取本地 PDB，测试可替换其可见性，公开符号服务仍未核验。

每次独存 `start.json`、`round-00000001.json` 等原件，最终 `index.json` 逐条引用摘要。`wait.rounds` 是可复核的观察轮次，`queries` 按实际索引查询和符号服务替身查询计数。最终锁内重验另计一次，主包查索引，符号先查索引再查服务替身。超时或受阻不生成证明。观察独存可核原件后另启一次，禁止复用上次就绪报告。若证明或其引用只落一边，保留现场并查证。成功也须显式另行 `publish` 才能补记。停用等待后，原单次入口和进度读者继续可用，旧批及恢复入口不接受等待参数。

## 有界续验实物对照

2026-12-27，发行仓基线 `86e7df61f`、经典仓 `a910ecf97`，macOS ARM64、Python 3.14.7、SDK 10.0.405。[执行器摘要与回归结果](../../openspec/changes/archive/2026-12-31-bound-release-verification/tasks.md#发行侧定向验收)对应本次候选。使用真实本地包、独立冷验和实际命令入口，时钟及离线服务用替身。

日志补丁制备 `10.6.1` 主符一对，复用核心 `10.6.0`。单次和等待模式使用相同候选字节，各自验收、核准和建账。联动组制备核心、SignalR、日志 `10.6.2` 三对。三组的候选与 `10.6.0` 回退均独立冷还原、编译、运行。补丁各还原 34 包，联动各 35 包。核对主符、依赖图、缓存、程序集实载、工作单元、租户切换与日志。联动组另核 SignalR 回环收发、关闭及重连。

| 补丁主符 | 单次续验 | 有界等待 |
| --- | ---: | ---: |
| 显式启动次数，主包 + 符号 | 2 + 4 | 1 + 1 |
| 观察轮次，主包 + 符号 | 2 + 4 | 2 + 4 |
| 观察查询，主包 + 符号 | 2 + 6 | 2 + 6 |
| 双锁复核次数 / 额外查询 | 0 / 0 | 2 / 3 |
| 候选核准 / 许可确认 | 1 / 3 | 1 / 3 |
| 隔离前缀 | 2/2 | 2/2 |
| 完成后重入新增事件 | 0 | 0 |

主包索引延迟一轮。符号索引延迟两轮，第三轮归档可取但服务替身仍未就绪，第四轮才通过。等待模式模拟休眠 5 + 35 秒，续验查询从 8 次增至 11 次，不能据启动次数推断真实耗时。两种模式在显式 `publish` 内各另查索引 4 次。续验不改账，主符各显式补记 4 条，手写证明 0 份。

联动组首件依次注入超时、409 和取锁失败，三次均保留观察，未占用证明位置。显式重启后两轮就绪。四次启动共查 5 次，锁内另查 1 次。首次补记 `observation`、`signature` 后许可到期，余件未启动。用过期许可重入新增 0 条。另行确认新许可后只补 `consumer`、`closure`，余五件各启动一次，隔离前缀达到 6/6，再入新增 0 条。

三组逐件核对，受理后新增意向、派发、凭据、放行、上传进程和目标 PUT 均为 0。正式 `verifiedPrefix` 均为 `null`。未外联，未验证公开签名、真实符号服务、IDE、公开消费或正式交付。

## 两组实物隔离联验

2026-12-26，发行仓 `a22aee443` 工作树、经典仓 `a910ecf97`，macOS ARM64、Python 3.14.7、SDK 10.0.405。两组使用相同的制备工具登记和独立执行工具摘要。新工具尚未提交，执行时核原字节。沿用各自的[候选与冷验](release-candidate.md)原件，重新核对生产来源、实际包内依赖、主符与调试身份、还原缓存、输出和进程实载。未重新打包或重跑宿主。下表仅列完成的两次隔离演练。

| 实物 | 原制备与复用 | 候选及回退各自冷还原 | 隔离进度 | 替身进程与模拟请求 |
| --- | --- | --- | --- | --- |
| 日志补丁 `10.6.1` | 日志打包一次，核心 `10.6.0` 主符仅复用 | 34 包 | 2/2 | 2 次进程、4 次请求 |
| 核心联动 `10.6.2` | 核心、SignalR、日志各打包一次 | 35 包 | 6/6 | 6 次进程、12 次请求 |

每次完整演练分别使用一份独立候选批准和一次有界批次发送许可，逐件人工审批、手工造账和额外制备均为零。每件先查服务索引，再模拟调用主包或符号端点，依次记录 200、201 和进程退出 0。逐件对照意向、首次运行、放行、受理登记、撤销、回读与本地联合消费。两组既有冷验均覆盖工作单元、租户和日志，第二组另核 SignalR 两次回环连接。

多件批次另保留首次未完成的隔离现场。错误清单摘要在写入前被拒绝。随后首次演练的首件已放行，SDK 版本检查后没有上传启动记录，30 秒后记录撤销。回执只显示通用失败，无法确认底层异常。独立同配置查询成功。原账为 `UNKNOWN`，同账重入零新增、零启动，下一步为查证。不得在该环境重发或换账接续。

为测试索引延迟，另在独立的离线环境对原冻结实物重新核准演练，未沿用首次运行或接管原账。核心主包获受理后索引暂不可见，模拟前缀为 0，首阻断为 `PENDING_PUBLIC_INDEX`。无续验证据的重入保持原账。另批单件读取许可，`verify` 单独保存回执，原账字节不变。重入 `publish` 只给首件补齐四条核验记录，后五件各启动一次。再次重入没有新增事件。所有进度仅限隔离目标，正式前缀仍未知，未核账户、公开验签、真实符号服务、公开消费或正式发送。

## 普通日志补丁的一对隔离验收

[成对入口](../../eng/release_component.py)只接受新制 `Du.Abp.Castle.Log4Net` 补丁和已验的 `Du.Abp` 前置，目标固定为 `isolated`。归档、命令、冷验、日志和实载均核原件。SDK 只实际执行 `dotnet --version`，上传进程、凭据、占用与索引均为本地替身。没有正式模式、外联、工作流派发或真实登录。10.6 原定稿仍按原工具处理，第 10 件已独立关闭，先验[后继重启兼容](106-next-release-preparation.md#第-10-件开发顺序)，原 13、14 禁发，现行选版见[生产默认组合](106-stable-guide.md#生产默认组合)。

### 凭登记接手

在发行仓根使用原候选的 Python 和 SDK，本次样本为 Python 3.14.7 和 SDK 10.0.405。需要可用的目录排他锁和同一台机器的单调时钟。先从独立交接取得候选根 `RUNS`、登记根的父目录 `BASE`、本组目录名，以及该组的 `BATCH REG ANSWER` 三项。三项分别是完整批号、登记原文字节的 SHA-256、两行答复原文字节的 SHA-256。禁止从待验目录现算摘要替代独立依据。三组分别使用不同的新登记，原候选完全只读。已运行过的目录不能再当新批。

以下以交接中每行 `组名 BATCH REG ANSWER` 的 `inputs.txt` 为例。由登记方独立交付并核对该文件。每次切换组先选对应的一行，核批号及两份摘要，`RUNS` 固定为原制备输入根。用 Bash 或 zsh，在同一组内保持参数不变，每条命令都是独立 Python 进程。

```sh
umask 077
export GIT_ALLOW_PROTOCOL=file GIT_NO_LAZY_FETCH=1 GIT_TERMINAL_PROMPT=0
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
# 正常取第 1 行。仅主包改用 2p，中断改用 3p。
read -r GROUP BATCH REG ANSWER < <(sed -n '1p' "$BASE/inputs.txt")
args=(--directory "$BASE/$GROUP" --runs "$RUNS" --batch "$BATCH" --registration-sha256 "$REG" --answer-sha256 "$ANSWER")
python3 -ESB eng/release_component.py status "${args[@]}"
```

`status` 在未完成时退出 1，核两行的 ID、版本、种类、前置、归档相对位置、长度和摘要、许可及预算。初次无事件时进度未证，核对 `reviewCandidate` 指向主包，核对 `identity`、诊断记录、`diagnosticCurrent=true`、本次 UTC 许可及独占窗口仍有效。已授权正常路径只需一次 `run`，不手填归档、不传递中间回执、不逐件再问。

| 组 | 依次执行的动作 | 预期退出及原件 |
| --- | --- | --- |
| 正常 | `run`、`status` | 0、0。两行独立核准，主包及符号各一意向、首次运行、交换、放行和进程。模拟前缀 2 |
| 仅主包 | `run`、`status` | 1、1。符号 `actions=[]`，仅主包关闭，模拟前缀 1，符号所有发送阶段均为 0 |
| 受理后中断 | 下方中断组命令 | 1、1、1、1、0、0。原意向不变，只补主包，重复补记零新增。独立复核通过后显式评估符号 |

正常或仅主包组执行以下命令。不要用 `&&` 跳过受阻后的复读。

```sh
python3 -ESB eng/release_component.py run "${args[@]}"
python3 -ESB eng/release_component.py status "${args[@]}"
```

中断组使用第 3 行的新目录。仅此组在主包受理和计时起点已落盘后主动返回。重启先查 `status`，核原受理、意向、处置和剩余预算。只在原许可、窗口和原件均有效时执行下一条。实际中断位置不明时先查证。

```sh
python3 -ESB eng/release_component.py run "${args[@]}" --interrupt-after-acceptance
python3 -ESB eng/release_component.py status "${args[@]}"
python3 -ESB eng/release_component.py resume-main "${args[@]}"
python3 -ESB eng/release_component.py append-main "${args[@]}"
python3 -ESB eng/release_component.py symbols "${args[@]}"
python3 -ESB eng/release_component.py status "${args[@]}"
```

`resume-main`、`resume-symbols` 只续验原受理件。`append-main`、`append-symbols` 要求已有完整证明及独立引用，不发起等待、查证或派发。遇到未知、409、孤立原件、登记或锁变化、查证失败、撤销及预算耗尽立即停止。不得清空、换目录、重起计时或改用旧整批命令。停用时设置 `DU_RELEASE_DISABLE_COMPONENT=1`，或由登记方在本组放置 `revoked`、`disabled` 或 `conflict` 标记。保留全部原件，复读仍可查交付事实，禁新动作。

### 按停点处理

- 每件按账中原上传启动时点核独立诊断的适用性，保留已证实的关闭。当前 `diagnosticCurrent` 只说明本次复核时诊断是否仍有效。过窗、撤销或诊断超龄时不再启动动作。缺历史诊断原件或当时绑定不符时保留能核实的受理，独立关闭未证。不要把账本前缀当作处置依据。
- `NOT_APPROVED` 先查具体行的动作。发送前至少需 `send, audit`。受理后查证需 `verify, wait, observe, consume, audit`，已有续验证明时另核 `append, close`。只批发送和处置时，受理后等待另批。不能直接续验。不得把旧的建议或已落证明作为许可。
- `PROOF_ORPHAN`、`WAIT_ORPHAN` 或 `WAIT_STOPPED` 时只查证原件。`DIAGNOSTIC_EXPIRED` 时先停，另核诊断及适用范围。缺少当前证据时不推荐新件。停用、撤销或窗口到期时，先按当前限制处理，不用历史诊断更新现行授权。

### 登记方准备及证据

- 依据[交接契约](release-contract.md)，独立核来源、工具、候选批准、策略、受信时钟和唯一位置。运行目录与候选、工具分离，仅允许核准者管理。登记目录下预建批号同名空目录存放原事件账。该账按 [日常读者](../../eng/release_progress.py) 重放。登记、许可及佐证不进入原候选。禁止复制现行许可或旧批证据生成新批准。
- `registration.json` 固定 `schemaVersion=1`、`batchId`、`target=isolated`、`runsSha256`、`directorySha256`（各自规范绝对路径的文件系统字节摘要）、`reviewSha256`、`requestSha256`（独立输入登记原件）、`tools`、`identity`、`source=isolated-audit-A`、`allowEquivalent`。工具集及身份见 [TOOLS、IDENTITY](../../eng/release_component.py)。工作流、固定动作、策略、来源或身份不明先停。原审阅和输入登记分别解析冻结角色、离线源与候选位置。
- 首次须另批零上传隔离诊断。`diagnose.json` 与后续答复均含 `schemaVersion=1, registrationSha256, validFrom, validUntil, exclusiveUntil`，时点使用 UTC 秒。诊断另含 `action=diagnose`，用其独立摘要替换命令中答复摘要，运行 `diagnose`。先核独立诊断及处置原件再核准两行，预置组三份诊断已分别完成，不能重做。过期、异常、身份变化或无等价批准时停下另决，不得挪用运行或自行续期。
- `answer.json` 另含 `diagnosticSha256` 和顺序固定的两行 `items`。每行精确绑定 [row](../../eng/release_component.py) 的身份和件信息，逐项决定 `actions` 内的 `send, verify, wait, append, observe, consume, audit, close`，分别指定 `skipDiagnostic`、正整数 `seconds`、`rounds`。空数组拒绝该行。候选批准和答复分存，原文摘要由独立渠道固定。省诊断仍须验证先前单独核准的等价诊断及处置。仅发送而缺处置权限不启动。
- 受理后保存原绑定、账本摘要、UTC 和单调计时起点，等待不持写锁，取批次和原账锁后重核。只有本地明确延迟可退避。预算包含首次观察、取锁与复验，重启保留原截止。等待未闭合、证明与引用只落一方、时钟或独占窗口异常均停查。敏感凭据不落盘。替身 A 采集器只观察本次进程临时值已清空，分别固定角色、运行、时序和摘要。真实实测字段始终为空，[B 和 C](release-credential-evidence.md) 均不能填补。
- 机器结果和 `summary` 同源。分开读 `firstBlock`（原事件账）、`firstUnclosed`（逐件独立依据）、`reviewCandidate`（仅可另评）、`reason`、`nextAction`、`items[].refs` 及 `cost`。相对引用从登记目录解析。原账闭合不替代独立关闭。`actionsAllowed=false`、`verifiedPrefix=null`。记录每次命令、退出和首败，保留个人有效用时未知值。CLI 退出 0 表示本动作范围通过，1 表示受阻或仍有未关件，2 表示命令格式错误。

## 第二版有序推进

仅对新建的隔离批次使用 [release_version](../../eng/release_version.py)。沿用[第二版登记](dual-release-paths.md#p5-隔离实物与中断)，从上层传入独立核准的原件及摘要。一个完整主符对有两条发送明细和两份独立的单件查验许可。只批主包时可只给该行及对应查验许可。已有的全量逐件查验清单也可配连续的部分发送许可。主包关闭后想单独处理符号，须另行提供覆盖符号的有效范围。活动意向不得换授权、刷新预算或借用另一件的许可。

```python
import release_version

# recheck 由调用方固定提供，重新检查停写、来源登记、目录和独立摘要。失配须抛错。
result = release_version.publish(inputs, pins, roots=roots, work=work, state=state, recheck=recheck)
# 独立新进程可从原位置复核。不要把上行的输出作为授权或续验原件。
report = release_version.status(inputs, pins, roots=roots, state=state)
```

- 保留 `state`、同级的 `<批号>-control` 及本次独占 `work`。批次根与原账各取一把目录锁，等待时释放。外层调用不重复持锁。`recheck` 为可选无参检查，返回值不能授予权限。设置 `DU_RELEASE_DISABLE_WRITES=daily` 或 `all` 停止新增操作。原位置放置 `authority/revoked` 表示撤销，停写和撤销均保留只读入口。
- `firstBlock` 表示已登记的进度，`blockers` 另列当次受阻原因。只读入口只对首阻件核当前限制。发送或查验许可过窗时分别显示 `authorization.window`、`verification.window`，预检超龄显示 `version.preflight.age`。这些情况以及范围或绑定不符都建议 `inspect`，保留已关闭前缀和逐件缺项。全部已关后复读不受当前时窗影响，报告不能授权。
- `items[].wait` 列每件的观察，顶层 `wait` 只列首阻件。按 `object` 区分索引、符号服务和凭据替身处置。核对 `startedAt`、`deadline`、`nextCheckAt`、`elapsedSeconds`、`reason` 和 `observations`。已等时长只计算到最后一条完整观察。查索引与查服务均计入 `queries`，处置复核另计 `dispositionChecks`。未取得结果的轮次占预算，不能据此推断请求数。
- 从原受理 UTC 到发送许可、单件查验许可和等待预算中最早的截止点为限，另从首次探查保留单调时钟预算。按 1、2 秒退避，最多三轮。仅对已受理且注册、归档仍完好的本地可见性探针，整数 404 和 200 分别表示延迟和可见。任何上传结果未明、冲突、处置缺证或时钟异常都停止。重启重核原账、授权和同机时间，禁止重置计时。锁外若已有其他调用推进，重入返回重读的进度，本次不追加后件。
- 替身的 `revoked` 记录只表示本件进程临时值已清空。`dispositionAt` 表示该隔离处置依据的可见时点。延后可见只在测试中注入。未见依据不得关闭。没有真实签发期限、失效或撤销结论，不能用政策上限推算。
- `pendingReference` 指明原件已齐、原账尚未引用的那一条，正式计数与隔离前缀均不提前推进。仅允许在原范围内显式重入 `publish`，核实同一意向、完全一致的前缀、相邻的 `.pending` 快照与独占回执后切换引用。适用于替身释放、受理、延迟和四个核验阶段。派发、放行或 CLI 响应不明时只查证。只有快照、回执不全或原件相互冲突时保留现场，禁止覆盖或重造。此前成功 CLI 原件、替身撤销、注册与归档均已登记但未开始保存受理的情形，仍可按原许可补受理。
- 只读复核只依赖已核原件，不轮询、不补引用、不重建候选。工具摘要已变化，旧登记仍按原工具读回。第二版不接受原批例外。控制记录和账本一起被还原的情况仍需独立保管的快照校验。

在发行仓根运行 `python3 -ESB -m unittest discover -s eng/tests -p test_release_version.py -v`。测试使用合成归档、时钟与本地进程替身。主符每件一次 CLI 启动，成功时各有一次索引请求和一次目标请求。中断样本按实际启动和逐请求回执另计。

### 分段许可与请求计数

[两组实包对照](dual-release-paths.md#p6-实包与分段推进)使用相同的隔离传输。日志补丁一次批准主符，两个目标请求。四包联动先只批准核心主包，关闭后首阻是同版符号，账面为 `NOT_STARTED`，另报 `authorization.scope`。只读预览不推进。另行确认连续范围 2–8 后，原主包意向和回执保持不变，余七件各启动一次。

从 `attempts[].events` 的 `start` 计启动，从 `attempts[].facts.cliReceipt.requests` 按阶段分别计服务索引和目标请求。每次模拟索引返回 200，目标返回 201。每件 13 条事件，合计 130 条。两组均无外部读写，`verifiedPrefix=null`。

| 隔离范围 | CLI 启动 | 服务索引请求 | 目标请求 | 重发 |
| --- | ---: | ---: | ---: | ---: |
| 日志主符 | 2 | 2 | 2 | 0 |
| 四包主符，两段合计 | 8 | 8 | 8 | 0 |

缺少 CLI 回执时请求数仍属未知，不能从启动次数补算。分段执行时应逐段核对账本及计量覆盖，缺少任何区间均不推算全程工时。
