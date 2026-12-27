# 10.6 第 9–12 件验收指南

**先看[两账状态](106-next-release-preparation.md)，再核上一件的关闭证据。** 原账已验、用户可以实际使用、操作成本达标分别记录。第 9 件可验证普通主包发布，第 10 件才补齐组件符号。第 11、12 件用另一组件复验同一流程。

现有[单件操作](106-stable-publishing.md#原定稿单件操作索引)可以预检、提交、续验和生成报告。[共用消费工具](../../eng/stable_106_consume.py)提供运行、离线复核与逐件汇总，缺项保留待验。不要用整线本地消费、隔离批次或底层 Hangfire 的运行结果填补公开证据。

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
| 11 | `Du.Abp.MailKit [0.2.0]`，通过[邮件转换](../../eng/ready-106/Scenarios.cs#L202)生成 MIME 消息 | 核对主题、收件人及正文。无 SMTP 连接，不声明真实邮件投递 |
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

上述情形都禁止重发和操作后件。失败和重跑分目录保存。即使 `complete=true`，`actionsAllowed` 仍为假，`effort` 另行记录。停用时不调用本入口，沿用原报告及本页逐项人工验收，不回退原账。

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
- **第 10 件一次等待即取到 PDB。** 如实记录一轮。长延迟和中断仍引用[隔离用例](../../openspec/changes/verify-106-accepted-item/tasks.md)，不在正式环境注入故障或宣称已实测该分支。
- **第 11 件交付通过，临时写了取证脚本。** 保留交付结果，单列未达标的操作成本。对比相同环节，记录原因和可复用的改进。只有正式单件门槛决定能否另评第 12 件。

每件保留身份、来源、摘要、UTC 时间、命令与退出码、回执引用、首败及复验。按[单件询问范本](106-release-approvals.md)分别留存声明和许可。按[成效对照](../../openspec/changes/streamline-106-release-approvals/design.md#成效对照)统计交互、决定、派发、交换、进程、请求和用时，主包比 9 与 11，符号比 10 与 12。无证据记未核，不能按零统计。公开材料只留脱敏结论。两组样本只覆盖普通单前置组件，[多依赖与换版](dual-release-paths.md#1-目标流程)另验。
