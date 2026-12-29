# 10.6 已受理单件续验与报告

[原手动查账](106-stable-publishing.md#查账与接续)继续可用。新增[入口](../../eng/stable_106_verify.py)仅处理原定稿普通单件。无默认动作，正式续验须单独获准。该入口没有派发、改标记、发送、恢复、补证和推进队列的命令。独立件、既存登记、修订和恢复按原专门流程处理。

从发行仓根运行，使用 Python 3.12 和原查账支持的 POSIX 环境。以下变量均指已核过的原件或独占新目录。用 `umask 077` 和 `set -C` 避免公开或覆盖原件。不要把运行材料放入源码、原账目录或本次输入目录。

## 原第十件专用记录

当前只有原意向，首次派发失败，未受理，不能启动受理后等待。下文仅适用于未来另批且已实际登记的专用记录。[登记停用](../../openspec/changes/bind-106-recovery-authorization/design.md)后应保留历史复读，禁止新增操作。

[专用恢复](106-stable-publishing.md#原第十件未发送例外)登记后，原入口只查新意向。新进程从原址校验十行原账快照、独立账、两次尝试、原始审批、全部观察、旧读者及新登记。首次未派发或响应不明时，缺唯一可核的首次运行即停。两条上传路径均核，旧路径必须明确跳过，限定步骤已启动时必须有新标记。不接受通用恢复或补证改写受理。

查账和续验在请求原运行之前各自消耗一次许可。发现矛盾即停，保留证据，不得用原许可重查。一次有限续验内允许按已批预算逐轮复核，重新启动须另批。

- `publish_106_stable.py reconcile` 仍用原账和件名。须独立登记本次意向和当前账本摘要对应的查账许可。只读远端，另写本地回执与指针。先写回执后切指针，保留未指向的完整观察，账外中断材料须先独立核清。
- `stable_106_verify.py wait` 须另批同一新绑定、原账摘要、总秒数与轮数。仅新首次已成功且已放行才可续验。只对明确索引 404 等待，错绑、失败、撤销或超时均停止。查账和续验各消耗自己的许可，均不得重试发送。
- `report` 必须核新登录和上传两次限定签发步骤、单次 CLI、各次请求、符号最终 201 和全部匿名实物。另核两次签发来源及可信期限。报告中的位置提示不产生后件许可。

## 绑定输入

- `WORK` 指原 `ledger` 目录，含既有 `ledger.lock`，保留同级独立账、修订和历史证据。独立核对 `ledger.json` 的当前 SHA-256、末件位置、归档、意向、运行号、已放行及原运行结果。
- `BINDING` 是该行完整 `binding` JSON，包含运行号。已有派发后原件可直接使用。若需从已核原账提取，使用 `jq -e '.records[-1].binding' "$WORK/ledger.json" > "$BINDING"`，再核对身份和原始字节摘要。
- 所有 `*_SHA` 都是各自文件的独立 SHA-256，用小写十六进制。核对证据来源和完整性后固定，不能用待查目录自报的摘要替代。报告只核验所供材料，不鉴定原件来源或证明没有别处的尝试。

## 可选续验

仅在原运行已明确成功且允许写本地查账记录时执行。需要原只读 GitHub 查询环境、匿名 NuGet 访问和固定 SDK。首轮即查原意向，不要求事先手动执行一次查账。

```sh
python3 -ESB eng/stable_106_verify.py wait \
  --work "$WORK" --ledger-sha256 "$BEFORE_SHA" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --seconds 1800 --rounds 12
```

每轮持原锁及已存在的修订锁，重核原账、完整绑定和唯一首次运行，再执行原 `reconcile`。只有本件主包地址或已验主包指向的符号服务全部候选地址明确 404，才释放锁等待。每轮打印原账摘要，原回执与账外中断现场按原规则保留。

总时限 1–1800 秒，包含首次检查和取件，轮数 1–60。上例适用于曾观察到的约 26 分钟符号索引延迟。预留总预算的 10%（最多 120 秒）给末轮，按剩余时间和剩余轮数动态平分等待。若忽略取件耗时，上例每隔约 153 秒查一次，第 12 轮约在第 28 分钟开始。两次检查间至少等待 15 秒，剩余时间不足则在总时限处停止。取件过慢时可能提前到达时限。

| 退出码 | 处理 |
| --- | --- |
| 0 | 本件账本已验。按当前摘要再次查验同一末件不取件。下一件另评 |
| 2 | 轮数耗尽，仍待索引 |
| 124 / 130 | 总时限耗尽 / 取消。先查当前指针和未完成原件，不能推断查账未落盘 |
| 1 | 锁占用、证据不明、其他响应、身份变化或冲突等。保留原件，按原流程人工核查 |

中断或耗尽后，核实本次全部观察和当前账本摘要，获准后仅按同一绑定接续。未知、失败和冲突不能自动转为等待。不得重发。

## 匿名取件与源码

两个命令都只向外部发起读取。输出须为输入目录外、不经链接的新目录，父目录须已存在。拒绝原账、独立账及修订账内的输出。保留失败目录。已有完整原件时可直接离线报告。

```sh
python3 -ESB eng/stable_106_verify.py capture \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --bundle "$BUNDLE" --output "$PUBLIC"

python3 -ESB eng/stable_106_verify.py sources \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --public "$PUBLIC" --public-sha256 "$PUBLIC_SHA" --output "$SOURCE"
```

`BUNDLE` 为原定稿入选目录。首条命令使用原匿名取件、SDK 10.0.405 验签与检查器，核直接前置、登记、签后主包和载荷。符号另核归档和服务 PDB。保留整个目录并独立固定 `observation.json` 摘要为 `PUBLIC_SHA`。第二条仅适用于符号，按核过的 Source Link 逐一 GET 固定提交的非生成文档，拒绝跳转，核源码字节。固定 `remote.json` 的摘要为 `REMOTE_SHA`。

## 固定脱敏运行证据

已有独立核准的原件时跳过本节。另获只读查询许可后，在 Bash 中指定账外新文件 `RUN`、`CLI`，使用已确认的 GitHub 身份。按绑定中的运行号取首次成功运行，保留三份作业及步骤。只把上传作业日志送入过滤器，不写完整日志，不启用调试或命令跟踪。零条、多条或格式不符时停止。

```bash
set -euo pipefail
set -C
umask 077
REPO=dusdong/du.aspnetboilerplate
FIELDS=attempt,conclusion,createdAt,displayTitle,event,headBranch,headSha,jobs,status,updatedAt,url
RUN_ID=$(jq -er '.runId | select(test("^[1-9][0-9]*$"))' "$BINDING")
gh run view "$RUN_ID" --repo "github.com/$REPO" --json "$FIELDS" > "$RUN"
shasum -a 256 "$RUN" "$BINDING" "$WORK/ledger.json" "$PUBLIC/observation.json"
```

**原批[限定续接](106-component-acceptance.md#原批限定续接)三件。** 独立核准绑定和本件运行文件的摘要后，用下列命令读取已核作业。命令只输出通过原 `report.upload` 复核的唯一脱敏行，已带 `stable-publish` 和“核验签发期限并上传单个冻结归档”两个制表符分隔的字段，直接供下节的 `--cli` 使用。退出非零时停用本轮输出。另取同件仅登录与签发依据。

```bash
python3 -B eng/stable_106_verify.py cli --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --run "$RUN" --run-sha256 "$RUN_SHA" > "$CLI"
shasum -a 256 "$CLI"
```

单条 CLI 取证和签发期限取证共用内存过滤器。先通过本机 `gh api --help` 判断选项支持，只在内部管道按需使用 `--allow-escape-sequences`。每次核验只请求该作业日志一次。其他行可有终端转义，目标行包含控制字符、额外字段、重复标记或时序错绑时拒绝。不把带该选项的命令输出到终端、文件或调试日志。

**原步骤的历史示例。** 仅旧步骤“上传单个冻结归档”适用。若 CLI 拒绝日志则停止，不要取消终端保护。上面三件跳过本段。

```bash
JOB_ID=$(jq -er 'select(.attempt == 1 and .conclusion == "success")
  | [.jobs[] | select(.name == "stable-publish" and .conclusion == "success")]
  | select(length == 1) | .[0] | select([.steps[] | select(.name == "上传单个冻结归档"
    and .conclusion == "success")] | length == 1) | .databaseId | numbers' "$RUN")
LINE=$(gh api --hostname github.com "repos/$REPO/actions/jobs/$JOB_ID/logs" |
  awk '/NUGET_CLI / { n++; sub(/\r$/, ""); line=$0 }
       END { if (n != 1 || line !~ /^[0-9T:.-]+Z NUGET_CLI \{.*\}$/) exit 1
             print line }')
printf 'stable-publish\t上传单个冻结归档\t%s\n' "$LINE" > "$CLI"
shasum -a 256 "$RUN" "$CLI" "$BINDING" "$WORK/ledger.json" "$PUBLIC/observation.json"
```

作业日志原行从 UTC 时间开始。上述历史命令按已核作业名和步骤名加上 `gh run view --log` 的展示前缀，保留时间及 CLI 原文。若需同时复核本件的仅登录运行，在同一环境另取 `LOGIN`。符号件还需固定 `remote.json`。

```bash
LOGIN_ID=$(jq -er '.loginRun | select(test("^[1-9][0-9]*$"))' "$BINDING")
gh run view "$LOGIN_ID" --repo "github.com/$REPO" --json "$FIELDS" > "$LOGIN"
shasum -a 256 "$LOGIN"
shasum -a 256 "$SOURCE/remote.json"  # 仅符号件
```

在取得原件时分别核对来源、内容和摘要，独立保存核准值。离线复验时从已核记录填入下面各摘要，不能临时重算后直接作为信任依据。

## 离线报告

`RUN` 是原 GitHub 运行的脱敏 JSON，字段沿用 `gh run view` 的 `attempt,conclusion,createdAt,displayTitle,event,headBranch,headSha,jobs,status,updatedAt,url`，保留全部作业和步骤。`CLI` 仅含该运行上传步骤唯一的脱敏 `NUGET_CLI` 原行，保留作业名、步骤名、制表符和 UTC 时间。不得传入密钥或完整运行日志。先独立确认提取覆盖整个原运行。以下示例用于符号，主包省略最后三个源码参数。

```sh
python3 -ESB eng/stable_106_verify.py report \
  --work "$WORK" --ledger-sha256 "$CURRENT_SHA" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --run "$RUN" --run-sha256 "$RUN_SHA" --cli "$CLI" --cli-sha256 "$CLI_SHA" \
  --public "$PUBLIC" --public-sha256 "$PUBLIC_SHA" \
  --sources-root "$SOURCE" --remote "$SOURCE/remote.json" --remote-sha256 "$REMOTE_SHA"
```

报告只读，不执行下载或验签工具。可追加 `--login "$LOGIN" --login-sha256 "$LOGIN_SHA"` 复核同提交的原仅登录运行。历史源码回执可单独指定 `--remote`，其 `evidence` 相对 `--sources-root` 解析。原件缺失、绑定或实物不符即非零退出。成功时标准输出为 JSON。

- `accepted` 与 `ledgerStatus` 分列原运行受理与原账终态。`upload` 按所供原件列运行、CLI 启动数、目标请求数、逐请求 HTTP 和退出码。
- 续接三件必须同时指定 `--login` 及独立摘要。报告记录签发步骤时段，`issuer=unchecked`，另用 [issuer 命令及验收入口](106-component-acceptance.md#原批限定续接)核实来源、届期和关闭。
- 旧版 `upload.credential` 与可选的 `login.credential` 分别按成功交换步骤完成时间加一小时，给出[NuGet 受信发布政策](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing)下的保守上界 `policyUpperBound.latestExpiry`。该值未经实测，实际到期时间 `expiresAt` 仍为空，不读取凭据或根据本机时钟判断失效。
- `public` 分列公开验签、符号归档、服务 PDB 与调试身份。原 `sourceLink.remoteSource=unchecked` 保持不变，顶层 `remoteSource` 独立报告远程源码结果。未覆盖 IDE、实际消费或生产验收。
- `sha256` 索引关键原件，公开原件的逐文件摘要见已核 `observation.json`。当前连续进度和 `nextToCheck` 仅提示复核，`actionsAllowed=false`。

以第 9 件为例，`ledgerStatus=verified` 后还要核实用户能从公开源安装组件并实际执行后台作业。见[两组公开消费](106-component-acceptance.md#两组公开消费)。[账外汇总](106-component-acceptance.md#公开验收命令模板)独立于本命令，不改历史报告字段。
