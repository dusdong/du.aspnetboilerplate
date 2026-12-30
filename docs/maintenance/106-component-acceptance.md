# 10.6 第 9–12 件验收指南

**第 9–12 件已按各自规则关闭，不再发送。** [第 9 件例外](#第-9-件独立历史例外)不扩用。[第 10 件恢复](#原第十件恢复关闭)和首次失败分别保留。第 11 件已验签后主包、实载及 MIME。[第 12 件](106-stable-publishing.md#第-12-件与第-1552-件托管通道)已验服务 PDB 和 6 份源码。以下为原流程及分时点记录，余件按[当前准备](106-next-release-preparation.md)办理。

[第 10 件最小恢复](106-stable-publishing.md#原第十件未发送例外)经单件核准，已独立复核签后主包与同版符号、服务 PDB、远程源码、[实际消费](../../eng/stable_106_consume.py)及两次签发期限。仅有账本进度或隔离结果不能关闭。第 10 件关闭后停下复盘，不自动选择第 11 件。以下普通[准入规则](#只读准入与独立索引)继续保留。

## 每件怎样验

| 次序 | 操作与依据 | 通过或停止 |
| --- | --- | --- |
| 1. 选件 | 由[冻结索引](../../eng/stable_106_inventory.json)核首阻、精确件键、归档、依赖和两个账本。核上一件的报告、消费和关闭结果 | 已有意向只查原件。进度与验收缺口冲突时先补证 |
| 2. 准备 | 按[登录前后预检](106-next-release-preparation.md#原定稿下一件只读预检)复核当前条件。维护者另核账户签名策略、所有者与权限、全部渠道在途和独占窗口 | `observed` 仅是当轮观察。仅登录另批。新运行与原报告绑定，`planned` 后仍须独立核准本件操作和底稿摘要 |
| 3. 受理 | 按[一次放行的范围](106-stable-publishing.md#一次放行的范围)核唯一意向、首次运行、放行、CLI 退出码及全部请求 | `submit` 成功只说明放行。核退出 0、无冲突、主包目标末次 201/202 或符号 201 和原运行受理事实。结果未知立即停止 |
| 4. 续验 | 原运行已证实成功并获本地查账写入许可时显式启动 [`wait`](106-item-verification.md#可选续验)。记录预算、轮数、首个响应和最终状态 | 仅已知目标 404 可等待。退出 2、124、130 或 1 分别按耗尽、超时、取消或异常处理，重读原指针，禁止重发 |
| 5. 实物 | 独立固定运行及 CLI 脱敏原件。按需另获准执行 [`capture`、符号 `sources`](106-item-verification.md#匿名取件与源码) 和[离线 `report`](106-item-verification.md#离线报告) | 主包核精确 Registration、Listed、匿名下载、可信签名、时间戳、所有者与冻结内容。符号另核归档、同版 DLL、服务 PDB、CodeView、校验和及远程源码 |
| 6. 关闭 | 核下表消费结果、临时凭据撤销或失效依据、范围外写入为零及历史不变性。重新启动只读复核 | 缺项时指出原因和补验范围。`policyUpperBound` 只给时间上界，实际到期未测时保留未知。全部必要证据齐备后才另评下一件 |

## 两组公开消费

每组使用独立的 `net10.0` 项目、SDK `10.0.405`、全新缓存和只含 nuget.org 的配置。禁用回退，按[独立还原、构建及运行](106-next-release-preparation.md#安装说明草案仅供隔离复核)逐步核实实际来源与依赖。主包对照签后下载，输出和实载 DLL 对照冻结成员。测试驱动单列，禁止混入产品的项目引用或本地包。

| 位置 | 直接引用及验收动作 | 需保存的结果 |
| --- | --- | --- |
| 9 | `Du.Abp.HangFire.AspNetCore [0.2.0]`，测试另引 `Hangfire.InMemory [1.0.0]`。通过组件的 [`HangfireBackgroundJobManager`](../../eng/ready-106/Scenarios.cs#L259) 入队 | 非空作业号、同一作业成功终态、参数 `42` 的执行结果和耗时。超时或只证明底层客户端可用均失败 |
| 10 | 同版独立符号，另核前置主包。预检时归档和所有适用 PDB 地址必须都明确为 404，仍须排除在途 | 独立报告、公开 PDB 与源码结果，引用第 9 件有效消费回执 |
| 11 | `Du.Abp.MailKit [0.2.0]`，通过[邮件转换](../../eng/ready-106/Component.cs)生成 MIME 消息 | 核对主题、收件人及正文。无 SMTP 连接，不声明真实邮件投递 |
| 12 | 采用第 10 件相同的符号检查，绑定 MailKit 自身运行和同版主包 | 独立报告和第 11 件消费依据。到 12 后停下，转入[独立修订](106-next-release-preparation.md#第-13-位修订主包) |

两组都要实载并核对 `Du.Abp [10.6.0]` 和对应组件。复用消费结果须同批同版、主包和 DLL 摘要一致，依赖图、环境、场景及证据仍适用。条件变化时重验受影响部分。主包不等待尚未发布的符号，符号不得借用主包的登录、许可或受理结果。

## 运行与离线复算

在完整发行仓根使用 POSIX、Python 3.12+ 和 SDK 10.0.405。下文每个目录都是无链接的真实路径。命令输出保留在仓外，先设 `umask 077` 和 `set -C`。不要将任何运行目录放入输入、旧批或账本。每次 `run` 的输出目录须尚不存在，父目录须已存在。还原最多 180 秒，其他 SDK 步骤各 90 秒，后台作业限 15 秒。失败、中断或超时都保留本轮原件，在新目录补验。

### 隔离样例

`BUNDLE` 为[已核定稿入选目录](106-stable-publishing.md#定稿与离线复核)，`EXTERNAL` 为按该清单 `inputs.external` 核准的第三方平面源，作业另含[已登记驱动](../../eng/consume_106_ready.py) `hangfire.inmemory.1.0.0.nupkg`。可只提供实际解析到的子集，缺件时还原失败。以下两件分开执行，分别核退出与原件后再继续。

```sh
python3 -ESB eng/stable_106_consume.py run --sequence 9 \
  --bundle "$BUNDLE" --external "$EXTERNAL" --output "$JOB_DIR"
python3 -ESB eng/stable_106_consume.py replay --sequence 9 \
  --bundle "$BUNDLE" --receipt "$JOB_DIR" --receipt-sha256 "$JOB_SHA"

python3 -ESB eng/stable_106_consume.py run --sequence 11 \
  --bundle "$BUNDLE" --external "$EXTERNAL" --output "$MAIL_DIR"
python3 -ESB eng/stable_106_consume.py replay --sequence 11 \
  --bundle "$BUNDLE" --receipt "$MAIL_DIR" --receipt-sha256 "$MAIL_SHA"
```

`JOB_SHA`、`MAIL_SHA` 均为独立核准的 `receipt.json` SHA-256。用 `shasum -a 256 "$JOB_DIR/receipt.json" "$MAIL_DIR/receipt.json"` 与交接值逐项对照。`files` 为相对原目录的摘要索引，保留整个目录和原路径。复核重算探针、命令、时序、日志和退出码、实际还原图、归档、运行图、输出、进程实载和调用断言。不得将待验目录自报的摘要直接当作信任依据。隔离结果始终为 `scope=isolated`。

### 隔离主符配对

复用上面的第 11 件消费目录与独立摘要。同一[配对测试入口](../../eng/tests/inspect_106_component.py)也支持第 9 件。按主包序号从冻结索引取紧邻符号，不接收自选归档。使用禁网环境、含生产提交 Git 对象的经典仓和新建目录。仅 `inspect` 编译两份固定检查器。完成后独立核对 `PAIR_DIR/proof.json` 与原件，另行固定 `PAIR_SHA`，再启动新进程复读。

```sh
python3 -ESB eng/tests/inspect_106_component.py inspect --sequence 11 \
  --bundle "$BUNDLE" --receipt "$MAIL_DIR" --receipt-sha256 "$MAIL_SHA" --output "$PAIR_DIR"
python3 -ESB eng/tests/inspect_106_component.py replay --sequence 11 \
  --bundle "$BUNDLE" --receipt "$MAIL_DIR" --receipt-sha256 "$MAIL_SHA" \
  --proof "$PAIR_DIR" --proof-sha256 "$PAIR_SHA"
```

2026-12-29 UTC，macOS ARM64、SDK 10.0.405、.NET 10.0.16。第 11 件空缓存还原 37 个包，运行清单 36 个包，另一个由共享框架提供。编译零警告、零错误。[固定探针](../../eng/ready-106/Component.cs)实际加载核心库与邮件组件，内存转换的主题、正文及唯一收件人分别为 `probe`、`body`、`b@example.invalid`。未连接 SMTP。第 12 件归档的 PDB 与实载 DLL 的 CodeView、age 和校验和一致，6 份嵌源与 Source Link 映射的 8 个 Git 对象均核至生产提交 `9ef84628b87b93579accc0766de9cf542bc49cd8`。两次复读同文。签前隔离结果不抵扣公开签名、符号服务、远端源码或签后消费。

### 公开验收命令模板

仅在本件获准后使用。先按[离线单件报告](106-item-verification.md#离线报告)生成含 `--login` 的报告。在账外为主包和符号各建独立目录，分别称为 `MAIN`、`SYMBOL`。按原样保留下列文件，不重排 JSON 或刷新摘要。

| 文件 | 来源及复核 |
| --- | --- |
| `report.json`、`snapshot.json` | 单件报告标准输出及其 `sha256.ledger` 指向的原账快照。取连续已验时点，无未决尾行。逐行核至报告前缀，后续合法追加无需重做报告 |
| `binding.json`、`login.json`、`run.json`、`cli.txt` | 同一件的完整绑定、仅登录、首次上传运行及 CLI 脱敏原行 |
| `public/` | 本次匿名取件的完整目录，含 `observation.json` 和签后主包。符号件须另有本件的归档和服务 PDB |
| `sources/` | 仅符号件，含 `remote.json` 和逐文档原件 |
| `approval.json`、`scope.txt`、`login-observation.txt`、`upload-observation.txt`、`close.json` | 汇总时核本件核准底稿、范围与历史检查、两次凭据处理的独立脱敏原件及关闭索引 |

`WORK` 为原账的 `ledger` 目录。`CURRENT_SHA` 为本次复核的当前 `ledger.json` 独立摘要，`MAIN_SHA` 和 `SYMBOL_SHA` 分别为两份历史 `report.json` 的独立摘要。每次重启重新核实两账、当前指针和适用范围。工具重用原报告读者校验原件，再对照历史报告。

```sh
# 9 或 11，一次仅选已获准的主包。仅 run 发起公开还原。
python3 -ESB eng/stable_106_consume.py run --sequence "$N" \
  --work "$WORK" --ledger-sha256 "$CURRENT_SHA" --main "$MAIN" --main-sha256 "$MAIN_SHA" \
  --output "$OUT"

# 固定并核准 OUT/receipt.json 的摘要为 CONSUMPTION_SHA。下列命令离线只读。
python3 -ESB eng/stable_106_consume.py replay --sequence "$N" \
  --work "$WORK" --ledger-sha256 "$CURRENT_SHA" --main "$MAIN" --main-sha256 "$MAIN_SHA" \
  --receipt "$OUT" --receipt-sha256 "$CONSUMPTION_SHA"
```

**先核[凭据证据来源](release-credential-evidence.md#证据与决定)。** 以下为现行规则，仅接受实际观察。若只有签发到期值、政策上界或无法定位的页面提示，省略相应关闭摘要，保留原状态。不能为了完成格式填写 `expired` 或 `revoked`。单件报告不能证明整线公开消费、其他组件或实际宿主通过。

每件的 `close.json` 使用以下字段。替换所有示意值后，独立核准整文件 SHA-256 为 `MAIN_CLOSE` 或 `SYMBOL_CLOSE`。两件均须逐项重新核准，只有 `consumptionSha256` 指向同一份主包消费回执。

```json
{
  "intent": "<本件意向>",
  "reportSha256": "<本件报告摘要>",
  "consumptionSha256": "<主包消费回执摘要>",
  "approvalSha256": "<原账本件审批底稿摘要>",
  "authorized": true,
  "outsideWrites": 0,
  "historyUnchanged": true,
  "applicable": true,
  "scopeSha256": "<scope.txt 摘要>",
  "login": {
    "runId": "<仅登录运行号>",
    "observation": "revoked",
    "observedAt": "<实际观察 UTC 时间>",
    "sha256": "<login-observation.txt 摘要>"
  },
  "upload": {
    "runId": "<上传运行号>",
    "observation": "expired",
    "observedAt": "<实际观察 UTC 时间>",
    "sha256": "<upload-observation.txt 摘要>"
  }
}
```

`scope.txt` 保留该件授权和范围、历史比对结果、主包签后件与 DLL、图、工具、场景及适用环境的复核依据。逐项确认后才能填写上述布尔值。凭据各按实际撤销或已失效观察选 `revoked` 或 `expired`，时间使用完整 UTC 如 `2026-12-27T12:00:00Z`。严禁保存凭据本身。

两份 `*-observation.txt` 使用 UTF-8，首行写 `runId=<本次实际运行号>`，仅登录对应 `loginRun`，上传对应 `runId`。下一行起保留这次核查的来源和实际脱敏依据。每份只定位一个运行。主符四次运行的原件摘要必须各不相同，不能给同一份依据换运行号或角色。工具复核原件定位、时序和摘要，材料出处、授权和内容真实性仍由维护者独立核实。政策上界不能代替依据，未核实时省略对应关闭摘要，保留待验。

```sh
# 主包。无需等待尚未公开的符号。
python3 -ESB eng/stable_106_consume.py summary --sequence "$N" \
  --work "$WORK" --ledger-sha256 "$CURRENT_SHA" --main "$MAIN" --main-sha256 "$MAIN_SHA" \
  --receipt "$OUT" --receipt-sha256 "$CONSUMPTION_SHA" --main-close "$MAIN_CLOSE"

# 10 或 12，须在符号件独立获准并完成后才可复核。更新 CURRENT_SHA，保持主包历史摘要。
python3 -ESB eng/stable_106_consume.py summary --sequence "$SYMBOL_N" \
  --work "$WORK" --ledger-sha256 "$CURRENT_SHA" --main "$MAIN" --main-sha256 "$MAIN_SHA" \
  --receipt "$OUT" --receipt-sha256 "$CONSUMPTION_SHA" --main-close "$MAIN_CLOSE" \
  --symbol "$SYMBOL" --symbol-sha256 "$SYMBOL_SHA" --symbol-close "$SYMBOL_CLOSE"
```

退出 0 表示指定范围通过，1 为输入或核验失败，2 为汇总仍缺材料或原意向待查，130 为取消。汇总时可省略尚未取得的材料参数。查看 `verifiedPrefix`、`items`、`consumption`、`firstFailure` 和 `next`。`missing` 表示未提供，`unchecked` 表示前置不足，`failed` 表示冲突、材料断链或不符，`pending` 表示先按原意向查证。

原账末件未验时，区分 `ledgerStatus`、原回执中的 `accepted` 和 `publicStatus`。以下退出码以其余输入无失败为前提。

| 原账 | 处理 |
| --- | --- |
| `intent` | 尚无已登记回执，受理未知，返回 2 |
| `pending` | 原回执已证实受理时保留 `accepted=true`，公开待核。为假只表示受理未证实。返回 2，不自动等待 |
| `matched` | 公开实物匹配，原意向对应的归属仍待核，返回 2 |
| `conflict` | 原受理事实单列，报告失败并列入 `firstFailure`，返回 1。人工核查冲突，不用后续成功覆盖 |

上述情形都禁止重发和操作后件。失败和重跑分目录保存。即使 `complete=true`，`actionsAllowed` 仍为假，`effort` 另行记录。停用时保留原报告和逐项核对依据，暂停新操作，不回退原账。

## 只读准入与独立索引

在发行仓使用 [stable_106_acceptance.py](../../eng/stable_106_acceptance.py)。先核准执行提交及其读者、冻结索引和两账摘要。将本次复核的原件相对路径与独立摘要写入**新的账外索引**，原索引和历史报告保持原样。下例只展示第 9 件待关时的结构。以实际核准值替换占位，禁止从输出反填通过状态。

```json
{
  "schemaVersion": 1,
  "inventorySha256": "<本批冻结索引摘要>",
  "ledgerSha256": "<当前原账摘要>",
  "pairLedgerSha256": "<独立账摘要>",
  "items": {
    "9": {
      "report": "job/main",
      "reportSha256": "<报告摘要>",
      "consumption": "job/consumer",
      "consumptionSha256": "<消费回执摘要>",
      "closeSha256": null,
      "missingDisposition": {
        "reference": "job/review.txt",
        "sha256": "<独立复核原件摘要>",
        "runs": {"login": "<仅登录号>", "upload": "<上传号>"}
      }
    }
  }
}
```

- 索引仅列已登记的第 9–12 件。每个序号使用唯一对象，精确件键由冻结索引给出。缺整件原件时省略该序号。未取得消费时把两项消费字段都设为 `null`。符号对象省略这两个字段，程序仅复用同批同版主包的签后件和消费回执。路径相对已核准的 `EVIDENCE_ROOT`，每段以英文字母或数字开头，只含字母、数字、点、下划线和连字符，禁止链接及上跳。
- `missingDisposition` 仅用于定位已另核的缺证角色。引用脱敏的核查记录，`runs` 只列明确缺证的角色。工具复核原件摘要、角色和其中的运行号，核查结论的语义和来源由维护者在核准索引前确认。没有逐角色材料时设为 `null`，此时缺关闭只报 `close`。取得实测依据后另批 `close.json` 的完整摘要，填入 `closeSha256`，同时将 `missingDisposition` 设为 `null`。
- `ACCEPTANCE_SHA` 是独立核准的索引原文字节摘要。禁止以当前目录自报摘要代替，禁止只凭旧底稿重新批准。维护者须先确认原意向、两份运行事实、实测时钟、适用性及决定仍有效。时钟或依据不可信时停用该索引。新记录按新时点另立索引，重用历史报告及其原始快照。新旧目录都应只读保留。

```sh
python3 -ESB eng/stable_106_acceptance.py --work "$WORK" \
  --ledger-sha256 "$CURRENT_SHA" --pair-ledger-sha256 "$PAIR_SHA" \
  --evidence-root "$EVIDENCE_ROOT" --acceptance "$ACCEPTANCE" --acceptance-sha256 "$ACCEPTANCE_SHA"
```

退出 0 表示已登记的适用范围关闭，2 表示待补验或未决，1 表示输入、冲突或复核失败，130 表示中断。核对 `batch`、`inventorySha256`、两账、索引及读者摘要，分开读 `firstBlock` 和 `firstUnclosed`。`checkedRange` 仅描述本次第 9–12 件中已查范围，超出部分未核。具体件的 `credentials` 保留原报告的交换时段、作业、提交与政策上界，`disposition` 单列观察结果或缺口，`effort` 仍为 `unchecked`。按该索引复读第 9 件仍缺两项实测处置及旧格式关闭依据，`reviewCandidate=null`。补齐后只可另评唯一后件，`actionsAllowed` 始终为假。到 12 转独立修订评估，原 13、14 禁发，其他普通件须先定义适用规则。

第 10–12 件的登录前后预检、直接 `plan` 和 `submit` 都须携带以上同组五个选项及 `--work`。第 9 件直接计划也须提供原账。前后两次预检的 `scope.acceptance`、新底稿及新增普通意向的 `acceptance` 固定两账、索引与读者摘要。这个本地字段不进入托管事件或放行标记。登录前核对最新结果，另批本件仅登录，后检再次核实。历史登录不携件号，续接登录须填本件归档名。平台手动派发须人工遵守停点。独占窗口、权限、当前队列、前置、实际登录及逐件发送批准仍须另核。

提交按原锁顺序重读，登记前变化时停止。意向落盘后、派发和标记前复核原前缀及已落意向。发现变化只查原意向，已经发出的请求无法撤回。历史查账、同件补证和按原规则的恢复不依赖新索引。停用时停止新的普通件操作，保留索引、原报告和两账，沿用原读者查证。不得借旧命令绕过准入。

## 原批限定续接

仅限原定稿顺序的 HangFire.AspNetCore 0.2.0 符号、MailKit 0.2.0 主包和同版符号。[续接读者](../../eng/stable_106_continue.py)在同一原账上核验批准时点的前九件，另核每个追加意向的前缀、原索引、读者与审批摘要。第 9 件的两项处置和旧关闭缺项仍在 `items.9.missing` 中，`exception` 保留原决定。只有本次重验全部成立才从后件起判断 `firstUnclosed`。不能用第 9 件的例外关闭任何后件。

沿用上节五个选项和原账目录，先独立固定本轮两账、执行提交、读者和账外索引。新索引用 `publish_106_stable.encoded` 编码，按键排序、两空格缩进、UTF-8、末尾换行。每次追加后另建新索引，保留原相对位置和已核条目。不得改写已核的文件。初始形状如下。

```json
{
  "history": {
    "approval": "decision/approval.json",
    "audit": "audit/files.json",
    "close": "decision/close.json",
    "evidence": "decision/evidence.json",
    "index": "archive/index.json",
    "post_scope": "audit/observed-after.json",
    "rule": "decision/rule.json",
    "summary": "audit/summary.json"
  },
  "inventorySha256": "<原定稿索引摘要>",
  "items": {},
  "ledgerSha256": "<本轮原账摘要>",
  "pairLedgerSha256": "<原独立账摘要>",
  "schemaVersion": 2
}
```

- 示例路径均为占位。按独立登记的原件位置，相对证据根填写。证据根为原账批次目录与核准文件的共同上级。核准答复及其相对位置由读者独立固定，原索引可在证据根内保留逐字节副本。原目录的 `revoked`、`conflict`、新增观察或原关闭记录都阻断例外。原两账的完整文件清单、原账前缀及旧汇总均重算。
- `items` 只追加已登记的 10–12，沿用旧单件字段，`missingDisposition=null`。关闭时仍须核准范围、独立底稿、报告、消费及 `scope.txt`。新 `close.json` 沿用旧版其余字段，移除 `login` 和 `upload`，增加 `rule="stable-106-10-12-issuer-v1"` 和 `issuerSha256`。两项凭据分别由同目录的 `issuer.json` 取证，不接受自填时限或旧观察文件。符号只复用同版主包消费，仍核整包、PDB、源码及签后主包一致。
- 每件[仅登录](106-stable-login.md)独立指定冻结归档名。获准后，登录前后预检、计划和提交都使用同一轮索引，后检重核登录来源。提交在原锁内、保存意向前后、派发和标记放行前重核，已落意向只按原绑定查证。任何失败、取消或不明都不得重发。第 12 件后只转独立修订评估。
- 另获只读授权后，用 `python3 -B eng/stable_106_verify.py issuer --binding "$BINDING" --binding-sha256 "$BINDING_SHA"` 核两次成功交换和独立时钟。仅成功时将脱敏输出保存为新 `issuer.json`，另行核准摘要。两次期限均届满后才可形成依据。保持原运行和原件可读，不导出完整日志。
- `issuer` 退出 1 且标准输出为空时，只有标准错误明确提示“签发期限尚未届满”并列出最早复核 UTC 才可按等待处理。时间取两份已核期限中较晚者，七位小数向上取整至微秒。到时另获只读许可后重核原件。其他错误停下查证，不估算时点、不补发。等待期间不生成 `issuer.json`，不关闭或续办下一件。
- 离线 `stable_106_acceptance.py` 会核本地记录和绑定，后件签发来源仍为 `unchecked`。另获远端读取许可后追加 `--verify-issuer`，每次重读首次运行、作业、步骤、唯一交换事件及独立时钟。受控前置同样重读。只有 `term-elapsed` 表示按签发期限已届期，`observation=null` 表示实际失效或撤销未知。旧版 `summary` 和旧例外读者不处理这项新决定。证据超出保留期、无法确认来源或时钟时停下查证。

本次只验证本地复核和隔离替身。实际 GitHub 作业、签发和新增公开消费未执行。详见[提案与验证](../../openspec/changes/archive/2026-12-31-continue-106-approved-items/tasks.md)。

## 普通主符接入前的缺口

**正式仍停在第 10 件。** [接入设计](../../openspec/changes/archive/2026-12-31-continue-106-approved-items/design.md#恢复后普通主符对接入)保留工作流、三件签发规则与单次写入顺序。以下两处阻塞来自基线 `295a98f7`。本地候选已在隔离账通过，正式接入仍待单独核准。

1. [预检选件](../../eng/stable_106_preflight.py)和 [Ledger.plan、_submit](../../eng/publish_106_stable.py)都经 `acceptance_binding` 调用 [prerequisite](../../eng/stable_106_acceptance.py)。第二版索引走 [continue.review](../../eng/stable_106_continue.py)。用已恢复十行的合成第二版索引实测，九行历史复算只剔除恢复意向的目录，首次失败目录仍在，先报“两账原始清单不符”。其后逐行规则也明确排除恢复行。直接传隔离第三版也拒绝。禁止改签旧索引。
2. 基线保存第 11 行后重开 `Ledger` 会在十行限制停止。候选的 [retry.recovery](../../eng/stable_106_retry.py) 在第十位重核唯一关联，[历史复算](../../eng/stable_106_resumed.py)核对首败、原作业、诊断和原决定，另验完整当前账和独立账。创建仍限原十行首败，禁止再次恢复。正式读者须显式接收另行登记的前件索引及工具来源。保存后只认同一意向，不重选。锁内、保存前后、派发和放行前继续复核，禁止把隔离读者直接接入写路径。
3. 第 11 件须验第 10 件独立关闭及第 1 件 `Du.Abp [10.6.0]` 签后归档。第 12 件须验第 11 件独立关闭、同版主包签后摘要和适用消费回执。两个签发角色各核首次和当前运行、作业、步骤及期限，另取可信时间。[签发读者](../../eng/stable_106_issuer.py)的 `source` 对照原执行提交的工作流、签发、发布及登录检查四份文件与本地内容。若后续改动这些文件，须按原提交单独重验历史来源，不能用新执行文件冒充旧文件。
4. 保持[工作流有向过渡](106-stable-publishing.md#原批三件工作流过渡)与两套七针。原标签的工作流对象 `08d6ad83`、本地执行树的 `6d427c69` 符合限定过渡。仍缺当前托管身份、队列、草稿、权限、独占窗口、逐件登录与审批等现场证据。标题迟到、日志不可读或写响应未知都只查证原意向。到 12 停，原 13、14 禁发。

**内部第四版索引。** 沿用[第三版原件字段](106-next-release-preparation.md#后继隔离复核)和原有五个验收选项。第四版另有 `readerSha256`，绑定当次工具。旧二版缺少首败、诊断和独立关闭回执的定位及两账完整清单，隔离第三版不提供操作资格。须另行核准新索引原文字节和读者来源。不能改号、复制旧许可或从测试输出反填。已登记的意向绑定写前索引，重启时逐件复算原绑定。离线 `historicalClose=verified` 只表示当时关闭复算相符，当前签发来源仍为 `unchecked`。写前重核首次与当前运行和时钟，始终区分期限已届满与实际失效。

### 按时点生成候选索引与离线复核

仅供本地候选对照。原件、旧索引和所有历史回执只读。没有自动登记命令。每个时点在账外独占目录用新文件名创建一份索引，若已存在即停。沿用 [`publish_106_stable.encoded`](../../eng/publish_106_stable.py#L56) 的排序键、两空格缩进、UTF-8 和末尾换行。原账按原字节核摘要，不能用这一编码重排。

1. 从独立核对的来源取本轮工具和冻结索引摘要。令 `schemaVersion=4`，`readerSha256` 对应 [reader_sha()](../../eng/stable_106_resumed.py#L17)，`inventorySha256` 对应 [定稿索引](../../eng/stable_106_inventory.json)。只读定位 `work`、`failure`、`jobs`、`priorIndex` 和 `diagnosis`。均相对 `EVIDENCE_ROOT`，保留原十行首败所引用的第二版索引及其读者绑定。
2. 逐次核实原账与独立账的 `ledger.json` 原文字节，分别填 `ledgerSha256`、`pairLedgerSha256`。按 [两账完整清单](../../eng/stable_106_exception.py#L36) 计算 `filesSha256`。对 `ledger/`、`release-pair/` 下包括空锁、首败和所有观察在内的每个文件，以相对原账父目录的路径为键、文件 SHA-256 为值，对整张映射按上述编码再取 SHA-256。与独立清单或当次唯一允许的增量不符即停。
3. 已关 10 时，`attempts`、`items` 和 `closures` 均只含键 `"10"`。三项分别记录尝试目录、[单件条目](#原批限定续接)和独立复核回执的 `reference` 与 `sha256`。第 9 件经 `priorIndex` 复核。每次按下表从可信原件新增当轮字段，保留已关闭前件条目和原相对路径。

| 复核时点 | 11 或 12 本件的索引内容 |
| --- | --- |
| 意向已登记、已保存运行号、已记放行尝试或已受理待验 | 在 `attempts` 增加本件目录，含原审批，已受理时另有运行与 CLI 原件。各次均重算当时两账与完整清单，不能据此继续派发 |
| 已验未关 | 报告可核后增加 `items`，`closeSha256=null`。11 另核消费目录和摘要，12 引用 11 已验的同版消费，均无本件 `closures` |
| 独立关闭 | 核签发、范围及关闭依据，填本件关闭摘要和 `closures` 引用。11 已关后才可另评 12，12 已关即停 |

独立固定新文件原文字节摘要为 `ACCEPTANCE_SHA`。原提交进程登记后仍复核其写前快照，重启查账使用对应时点的新索引。下例在发行仓根运行，`WORK` 指向该索引定位的原账目录，`CURRENT_SHA` 和 `PAIR_SHA` 取对应时点独立确认的值。仅使用本地原件，无需登录，禁止追加远端查询选项。

```sh
python3 -ESB eng/stable_106_acceptance.py --work "$WORK" \
  --ledger-sha256 "$CURRENT_SHA" --pair-ledger-sha256 "$PAIR_SHA" \
  --evidence-root "$EVIDENCE_ROOT" --acceptance "$ACCEPTANCE" --acceptance-sha256 "$ACCEPTANCE_SHA"
```

退出 0 表示已登记范围的历史关闭复算通过，2 表示仍有未关闭件，1 表示无法复核，130 表示中断。查看 `verifiedPrefix`、`firstBlock.sequence` 和 `firstUnclosed`。已关 10 的原件对照结果为 10、11、空，`actionsAllowed=false`、`reviewCandidate=null`。不得将本地结果、索引或测试身份用于现场授权。

### 普通入口的验收顺序

沿用已验的[签前实包与本地配对](#隔离主符配对)。[接入任务](../../openspec/changes/archive/2026-12-31-continue-106-approved-items/tasks.md#7-恢复后普通主符对接入)新增一条完整成功用例，复用原 13 个状态及工作流异常用例。不得以正式账试写。

1. 在已关闭恢复行的隔离账上，用普通预检、计划和锁内提交依次登记主包与符号包。外部服务使用替身。每件须单独给出决定，核一次派发、一次放行、一次目标上传请求及原意向查账。每件独立关闭后重启，主包已验未关时符号零启动。到 12 只交接修订。
2. 逐件记录从派发到放行的复核位置、本地读取、Git 子进程、远端调用、日志和等待。重入时核未知不重发、受理只续验。隔离结果单列，真实签发、公开签后消费、服务 PDB 和远端源码仍待现场验证。
3. 候选通过后，另核交付提交可取、正式来源与批准索引。现场按[分件核准](106-release-approvals.md)执行，验收及授权逐件独立。停用时保留已落盘意向，按对应版本查证。

2026-12-30 UTC，在 macOS ARM64、Python 3.12.14 上运行 `python3 -ESB -m unittest discover -s eng/tests -p test_106_ordinary.py -v`。[演练驱动](../../eng/tests/ordinary_106_fixture.py)默认使用合成归档，另以冻结定稿和版本表只读复验同一流程。两次均从已关 10 开始。每件分别登记、派发、放行、启动 CLI 和请求目标各一次，两次重入零追加。登记、保存运行号、记录放行尝试、受理、已验未关及独立关闭后各由新进程只读复核。到 12 后首阻 13，首未关为空，候选为空。工作流、签发、公开服务和消费进程均在隔离环境模拟，真实外部写入为零。

| 实际定稿输入的隔离演练 | 11 主包 | 12 符号 |
| --- | ---: | ---: |
| 准备至首次落盘耗时，秒 | 1.763 | 1.947 |
| 只读打开次数 / 分段内同路径再次打开 | 7654 / 7411 | 9230 / 8957 |
| 文件摘要调用 / 分段内同路径再次计算 | 1542 / 1481 | 1794 / 1721 |
| 本地只读 Git 子进程 / 模拟 Git 调用 | 60 / 97 | 60 / 133 |
| POST 至 PATCH 回读，秒 | 0.264 | 0.364 |
| 该段只读打开 / 文件摘要调用 | 2946 / 656 | 3642 / 768 |
| 该段模拟托管 GET / 日志 / 校时 / Git | 66 / 9 / 4 / 20 | 106 / 17 / 8 / 36 |
| 四处前置复核各耗时，毫秒 | 54、53、54、57 | 70、79、85、76 |

计时来自单调时钟，排除暂停等待独立进程的时间。复核位置为 [普通提交](../../eng/publish_106_stable.py#L814)第 814、822、825、829 行。第 12 件多复查同版主包，增加 40 次托管 GET 和 8 次日志读取。该段两件实际 Git 子进程、标题等待轮次均为零。每件一次目标 404 后仅续验一次，签发期限各用模拟时钟推进一小时。重复打开和摘要按同路径计，不能认定输入未变或据此取消写前检查。保留现有重试及等待策略。新增历史复算、入口分流和测试，无新增工作流、消费探针、包清单或逐件操作步骤。首次接入有临时验收脚本，人工有效秒和现场等待未测，不判断效率达标或托管窗口余量。

## 原第十件恢复关闭

2026-12-29 UTC，[恢复运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/52492318173)首次成功，限定上传步骤启动一次，符号请求一次，HTTP 201。独立下载的 `Du.Abp.HangFire.AspNetCore.0.2.0.snupkg` 共 16,592 字节，SHA-256 为 `53d76348d50b7e505e26ff1c4c1de86e2f9b4723d92701e74435e77586a8f8ac`，与冻结实物相同。

同版主包签名、DLL 和 CodeView 核对通过。前五次查账均为已受理、PDB 待索引。第六次服务 PDB 返回 200，与归档内 PDB 摘要一致。按 Source Link 取回五份源码，逐份与嵌源及[生产提交](https://github.com/dusdong/aspnetboilerplate/tree/9ef84628b87b93579accc0766de9cf542bc49cd8)相符。主包复用第 9 件同版公开消费回执，另从空缓存隔离还原 40 项依赖，内存作业输入和结果均为 42。没有重发主包。

仅登录与上传的签发到期时间分别为 10:26:25.4633743 和 10:35:30.4781449 UTC。10:38:01 以 GitHub 独立时钟核实两者均已届期。10:38:41 由新进程按[单件关闭规则](../../eng/stable_106_continue.py)重读两账、同版消费回执、原运行和签发事件，`close.status=verified`，无缺项。`term-elapsed` 只表示签发期限已过，未试用过期凭据或验证主动撤销。第 11 件未授权。

## 第 9 件独立历史例外

**只认原时点。** [独立读者](../../eng/stable_106_exception.py)要求原账记录数和已验前缀都等于 9，且两账全部文件（含空锁文件）的相对路径和摘要与原清单一致。即使前缀仍为 9，只要追加第 10 件意向就不再匹配。此前决定随原件保存，禁止用更新清单、裁剪账本或回填旧汇总使它继续生效。[续接入口](#原批限定续接)另验批准时点和完整追加部分。

读者没有发行命令。仅由获准的离线程序用原 `book` 和 `args`（同 `stable_106_acceptance.review`）另行复核。

```python
decision = stable_106_exception.review(
    book, args, batch=batch, approval_sha256=trusted_pin,
    approval=approval, rule=rule, close=close, evidence=evidence,
    summary=summary, audit=audit, post_scope=post_scope,
)
```

- `batch` 是调用方独立登记的原批号。其余文件参数均为无链接的 `Path`。`approval` 为独立核准记录，须由核准者先确认启用规则、两次原运行均采信、批准本件关闭及适用条件仍成立，才能登记整份肯定答复的 SHA-256 为 `trusted_pin`。无可信 UTC、来源不能确认或存在新冲突时停用。禁止用文件自算值替代登记，程序不解读自然语言授权。
- `rule`、`close`、`evidence` 分别为规则底稿、本件关闭底稿与证据清单。核准记录固定三份摘要，关闭底稿另核规则和清单，规则限定原件和两个角色。`summary` 为未改的旧汇总，`audit` 为两账全部文件的相对路径与 SHA-256 对照，`post_scope` 为原操作后范围观察。程序按原索引重验签后件及消费，核原审批、放行标记、唯一目标、队列、历史与交换时点。原授权和范围外写入为零的判断还依赖核准者对原记录和所查渠道的核实。
- 成功返回 `status=closed-by-exception`。每个角色保留 `evidence=C`、`disposition=missing` 和政策上界。旧 `replay` 退出 0、`summary` 退出 2，仍为 `complete=false`、`close.status=missing`、`effort=unchecked`。独立结果保持 `pausedSequence=10`、`reviewCandidate=null`、`actionsAllowed=false`。不得把例外摘要作为 `--main-close`，不得据此启动预检、登录或提交。
- 撤销时从调用方停用受信摘要，在独立核准记录同目录追加 `revoked` 标记。冲突时追加 `conflict`。保留历史决定和全部原件。任一标记、另有观察或旧格式关闭原件、绑定不符、时钟回退都会阻断复核。调用方捕获 `stable_106_consume.ERRORS` 后只保留可独立证明的旧事实，禁止沿用缓存结论。沿用旧读者不解除后件暂停。

### 同次只读复核

需要同时查看普通缺项和历史决定时，调用方先独立核准新版读者、原批与输入，再在同一离线进程中调用一次。参数沿用上节的七份原件路径、批号和独立摘要。缺肯定答复时仍指定应在的位置，传入 `approval_sha256=None`。不得从原件自算核准值。

```python
ordinary, decision = stable_106_exception.review_joint(
    book, args, batch=batch, approval_sha256=trusted_pin,
    approval=approval, rule=rule, close=close, evidence=evidence,
    summary=summary, audit=audit, post_scope=post_scope,
)
```

- `ordinary` 保留 [普通验收](../../eng/stable_106_acceptance.py)原结果。仅由读者内部执行一次 `gate.review`。独立判断仍从原报告和签后消费重算旧汇总，补入两账摘要，按原编码逐字节比对。原批第 9 件有效路径合计两次 `consume.summary`。不得向接口传验收结论、回调或缓存。
- `decision` 成功时与原独立结果相同。初始缺核准、错绑、撤销或冲突时返回 `status=unchecked` 与脱敏 `reason`。不得由普通结果补出独立决定。读中检测到变化、时钟回拨或两次复核冲突时抛错，整次作废。无锁复读无法排除未观察到的瞬时变化。两种结果都不授权，后件仍暂停。
- 调用方须在加载前从独立登记取得精确提交、接口、工具及依赖摘要，在返回前再次核实实载来源与输入。包括动态导入、读取的配置、定稿索引、消费探针及全部 `READERS`，其中 `stable_106_preflight.py` 只参与摘要。调用方另核原批、完整原件、可信时钟和核准有效性。读者核两账全清单、直接原件、缺失项和停用标记，保留原 `readerSha256` 口径。等待后、写前及锁内仍走原入口独立重验。
- 未提供联合接口或明确停用时，仅在原提交及原指纹仍可独立验证时，按原绑定分别调用 `gate.review` 和 `stable_106_exception.review`，共两次验收、三次汇总。原指纹不能认可新版。发现漂移不得换版本重试。初始仅例外来源不符时禁用该读者，只展示独立可证的普通结果。普通验收依赖不符时两项均未核。

## 隔离实测与限制

2026-12-27 在 macOS 27.2.1 Arm64、Python 3.14.7、SDK 10.0.405、.NET 10.0.16 以定稿清单 `40ed1967…bc41` 和两组独占空缓存运行并分别重启回放。按 [固定探针](../../eng/ready-106/Component.cs) 和[图与实载复核](../../eng/component_106_probe.py) 核对。

| 组件 | 还原包 / 运行清单包 | 隔离调用 |
| --- | --- | --- |
| HangFire.AspNetCore | 40 / 36 | 同一作业号 `1`，终态 `Succeeded`，参数与回读均为 `42` |
| MailKit | 37 / 36 | 主题 `probe`，正文 `body`，收件人 `b@example.invalid` |

首轮编译发现整线用的 `DecimalExtension` 不随核心包提供，改调核心 `StringExtensions.Left` 后构建通过。首次按包集合完全一致核运行图时失败。宿主实际由共享框架提供 `System.ComponentModel.Annotations`，作业另有 `Microsoft.Extensions` 的 Hosting、Configuration 和 FileProviders 三个 Abstractions 库。按这两组精确差集、宿主提供路径和实际解析边重新核验通过。SDK 提示工作负载检查异常，未更新工作负载，两组构建均零警告、零错误。

[定向测试](../../eng/tests/test_106_consume.py) 用脱敏替身验证缺证、中断、追加和复用。原件副本演练首次发现替身核心包签后摘要与前置不符，改用已核前置后重新启动复验通过。未执行正式登录、上传、联网还原、签名与符号服务取件、远程源码获取或凭据处理。配置与还原元数据不描述 CDN 跳转。未测其他平台、生产存储、真实邮件投递、IDE 或实际操作成本。

## 判例和复核

- **第 9 件已入账，作业超时。** 保留 9/52 和首次失败，停止第 10 件。获准后用同一签后包在新目录补验。不能重发、重新打包或复写回执。
- **第 10 件一次等待即取到 PDB。** 如实记录一轮。长延迟和中断仍引用[隔离用例](../../openspec/changes/archive/2026-12-28-verify-106-accepted-item/tasks.md)，不在正式环境注入故障或宣称已实测该分支。
- **第 11 件交付通过，临时写了取证脚本。** 保留交付结果，单列未达标的操作成本。对比相同环节，记录原因和可复用的改进。只有正式单件门槛决定能否另评第 12 件。

每件保留身份、来源、摘要、UTC 时间、命令与退出码、回执引用、首败及复验。按[单件询问范本](106-release-approvals.md)分别留存声明和许可。按[成效对照](../../openspec/changes/archive/2026-12-31-streamline-106-release-approvals/design.md#成效对照)统计交互、决定、派发、交换、进程、请求和用时，主包比 9 与 11，符号比 10 与 12。无证据记未核，不能按零统计。公开材料只留脱敏结论。两组样本只覆盖普通单前置组件，[多依赖与换版](dual-release-paths.md#1-目标流程)另验。
