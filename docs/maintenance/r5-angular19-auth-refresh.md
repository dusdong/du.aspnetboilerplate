# AUTH-02 Angular 19 只读请求刷新

2026-11-30，公开锁与封存双包的 Chrome 夹具均通过默认 401 交付和共享刷新成功。两个刷新失败场景各完成单请求观察。双请求失败后在同一实例独立恢复的完整验收仍缺回执，活动变更完成 2/4。[兼容清单](../compatibility/angular-ecosystem.md#72-首轮验收用例) · [验收规范](../../openspec/changes/validate-r5-angular19-auth-refresh/specs/template-maintenance-package-consumption/spec.md) · [实施任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md)

## 双侧实测

两侧使用 Angular `19.2.1`、`abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`。公开侧核对冻结锁、公开归档 SRI 和实装文件，双包侧核对冻结锁、封存原件摘要和包内外逐文件内容。两侧构建实际采用的 FESM 摘要均为 `ba8cbe2796be3dd058029d8c70041881054d5b3551db68698ed254b9fc1662ec`。固定模板 `870828ac` 的入口注册 `AbpHttpInterceptor`，固定树内未发现具体的 `RefreshTokenService` 注册。提供刷新服务的读数归属注册该扩展的包级消费者。[固定模板入口](../../module-zero-core-template/angular/src/main.ts) · [固定双包输入](r5-angular19-package-pair.md#固定输入)

| 验收场景 | 公开锁执行与行为 | 封存双包执行与行为 |
| --- | --- | --- |
| 无刷新服务 | 已执行，通过 | 已执行，通过 |
| 共享刷新成功 | 已执行，通过 | 已执行，通过 |
| 共享刷新返回 `false` | 单请求已执行并实收 HTTP 401。完整行为未验证 | 单请求已执行并实收 HTTP 401。完整行为未验证 |
| 共享刷新 Observable 报错 | 单请求已执行并实收服务错误。完整行为未验证 | 单请求已执行并实收服务错误。完整行为未验证 |

默认配置中，`first` 的后端返回 401，调用方实收一次状态 401 的 `HttpErrorResponse`，零业务结果、零重试。随后同一实例的 `following` 实收自己的 HTTP 200 结果并完成，两个请求各实发一次，均含唯一的旧会话 Bearer。

成功场景中，`first` 和 `second` 各收到首次 401 输入。释放刷新前，已看到两项后端请求、一次刷新调用以及两个待决订阅。释放后，每项各实发一次新会话 Bearer 重试，各收到一份与自己对应的 HTTP 200 结果并自然完成。两种单请求失败各实发一次 GET、调用一次刷新、自然交付一次错误，均为零结果、零重试。夹具使用合成会话值和环回页面，HTTP 业务操作由内存后端应答。报告仅记录请求标记、顺序、状态码、订阅通知及 Bearer 来源类别。

正式报告位于验收机 `.git/r5-auth-refresh/implementation/formal/report.json`，SHA-256 为 `0ae220d96dc160959c24dc4e92f5c4389c4a465d16c4c0939d4b65e8814b7b9c`。本次使用 macOS ARM64、Chrome for Testing `158.0.8127.88`、Node.js `22.22.0`、Python `3.14.7` 与 Playwright `1.59.0`。实跑退出 0。两侧 TypeScript 检查和构建退出 0，Chrome 实收脚本与本侧构建摘要一致。订阅外等待设为 750 ms，实测 750–752 ms，八例截止时均无待决订阅。Chrome 已退出，两个端口释放，临时目录清空。验收机原目录保存构建、类型检查日志和 stats。主仓随附与正式原件逐字节相同的 [live-scope.json](r5-angular19-auth-refresh/live-scope.json)。从主仓根目录可离线复核既有局部实测，预期退出码为 `2`，两侧各四项通过、各两项缺回执。

```sh
python3 -E -S -B eng/r5_angular_auth_refresh.py replay --report docs/maintenance/r5-angular19-auth-refresh/live-scope.json --sha256 0ae220d96dc160959c24dc4e92f5c4389c4a465d16c4c0939d4b65e8814b7b9c
```

## 尚缺的完整回执

2026-12-01 复核 11 月 30 日的本地收尾。两份候选清单的摘要及依次应用后的八份文件均与收尾记录一致。按独立登记的 SHA-256 重放原始正式报告，退出码为 `2`。公开锁和封存双包各四项局部观测仍可判定，四组跨轮实包回执仍为 **0/4**。下表分别标出 `formal/report.json` 中已有的单请求记录和仍缺的跨轮记录。

| 包来源 | 失败类型 | 已取得的实测及原件位置 | 跨轮执行状态 / 行为判定 |
| --- | --- | --- | --- |
| 公开锁 | 返回 `false` | `sides.public.cases.single-false`，一个调用方收到 HTTP 401 | `sides.public.cases.shared-false` 缺原件及独立摘要，`unverified / unverified` |
| 公开锁 | Observable 报错 | `sides.public.cases.single-error`，一个调用方收到服务错误 | `sides.public.cases.shared-error` 缺原件及独立摘要，`unverified / unverified` |
| 封存双包 | 返回 `false` | `sides.pair.cases.single-false`，一个调用方收到 HTTP 401 | `sides.pair.cases.shared-false` 缺原件及独立摘要，`unverified / unverified` |
| 封存双包 | Observable 报错 | `sides.pair.cases.single-error`，一个调用方收到服务错误 | `sides.pair.cases.shared-error` 缺原件及独立摘要，`unverified / unverified` |

收尾复核时，主仓 `main`（`bc8c098`）、模板 `master`（`870828ac`）和适配器 `master`（`24adbe2`）与各自远端一致，三仓各有一个本地分支和工作树，暂存区均为空。AUTH-02 候选及实包证据保存在验收机，本轮两次浏览器运行登记的四个端口均无监听。验收机上的复核记录位于 `.git/r5-auth-refresh/record.md`，两批候选的清单分别位于其同目录下的 `overlap-implementation/candidate.json` 和 `receipt-intake/candidate.json`。

### 已核查的回执来源

下表记录截至 2026-11-30 的检索范围。12 月 1 日交接时再次列出两仓工作流、11 月 29 日起的运行和当前全部制品。与前次清单逐项比对，运行和制品的 ID、名称以及制品摘要均一致。主仓 39 份制品均为 R0，模板 7 份均为 Karma 日志。本机 AUTH-02 证据目录中的两份实包原件仍均为 `live-scope`。当前未定位到能交付完整回执的采集端。后续有新采集运行或原件时，从对应行接续登记。[下一轮工作计划](r5-angular19-auth-refresh-plan.md)

| 来源 | 可提供的观测及范围 |
| --- | --- |
| 本项目本地证据 | 在主仓证据根、验证目录和已关联模板、适配器、示例仓目录检索。命中两份 AUTH-02 实包报告 `implementation/browser/report.json` 与 `implementation/formal/report.json`，均为双侧 `live-scope`，各有默认、共享成功及两类单请求失败。双包准备记录可核对包及构建来源。AUTH-01 正式记录可核对正常请求认证头和 Users 查询。这些现有记录均缺两项请求共同等待首轮失败后的跨轮读数。[双包准备](r5-angular19-package-pair.md#固定输入) · [AUTH-01 记录](r5-angular19-request-authorization.md) |
| 主仓 GitHub Actions | 核查 2026-11-29 起的 43 次运行和仓库可列出的 39 份制品元数据。固定主仓提交的维护 Python 和匿名作业无制品，R0 作业的制品为 `verify-r0-1`。三种工作流分别提供 Python 回归、匿名回归和 R0 基线，未定位到共享失败的实包采集运行或制品。[维护 Python](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121610) · [匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121605) · [R0 基线](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121588) |
| 模板 GitHub Actions | 核查同日起的 7 次运行及可列出的 7 份制品，全部为 Angular Karma 作业及 `angular-karma-log`。固定模板及其对应 PR 的已登记作业运行模板组件测试，未提供三项请求、同实例续期或首轮重试累计的实包回执。[固定模板运行](https://github.com/dusdong/module-zero-core-template/actions/runs/46349426683) · [模板 PR 运行](https://github.com/dusdong/module-zero-core-template/actions/runs/46349107233) |

12 月 1 日首份单侧核验补充了本机只读取证检查。两份已登记的局部报告及随仓副本均与原摘要一致。两个登记的浏览器进程已退出，四个端口无监听，未识别到可续接的项目消费者进程。该次检查在固定模板及当时核查的关联示例中未找到具体刷新服务注册，夹具入口只返回局部观测。当时也未找到能关联刷新服务输出、两个原订阅和第三项独立续期的采集接口。仅凭 HTTP 响应无法核对同一应用、HttpClient 与拦截器实例，也无法确认订阅是否仍待决、有无迟到重试。该次检查没有启动新的浏览器运行或取得新实包原件。本机检查的来源、时间及退出码保存在验收机 `.git/r5-auth-refresh/first-side-20261201/local-intake.json`。[夹具覆盖范围](#本地复跑与离线判定) · [单侧核验](#先核验一份单侧原件)

**2026-12-01，独立的样例运行。** 本项目维护的 SimpleTaskSystem 已接入自己的可选 Identity 会话。公开锁和封存双包分别实装，以真实 Host 和 SQL 验证单个任务请求在访问令牌自然到期后从 401 经续期 200、重试 200 恢复同一任务。两侧也通过普通会话重载及 Host 单侧关闭后的本地退出。样例的刷新服务将运行故障转为 `false`，两类共享失败的跨轮原件均仍缺失。[样例双侧实测](../validation/samples.md#simpletasksystem-identity-会话续期实测)

当前最少需要可定位的可信采集运行、脱敏原件以及可独立取得的原件 SHA-256。可提供一份双侧完整回执，或先提供任一侧包含本侧四个契约场景的原件及摘要。每组须保留包与构建及实收脚本对应、首轮两项共同等待和对应失败输入、第二轮前的订阅终态和业务结果数、同一实例第三项请求的独立续期结果，以及第二轮结束或截止时首轮两项**各自**的重试累计。四组未取得前，基线和维护决定待定。[活动任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [可信报告的交付方式](#交付可信双侧报告) · [下一轮工作计划](r5-angular19-auth-refresh-plan.md)

**本地回归通过。** 12 月 1 日复验 AUTH-02 定向 59/59、AUTH-01 定向 19/19，维护工具全套 387/387。命令行用例验证了单侧原件重放、双侧原件直接重放、索引准入和重放。明确标记的合成材料实测结论均为 `unverified`，完整构造证据的行为分类保留在构造判定中。单侧重放与索引准入使用相同的缺证拒收判据。[单侧原件](#先核验一份单侧原件) · [双侧原件](#交付可信双侧报告) · [双侧索引](#从两份单侧原件交付索引)

同日修正清理端口校验和场景缺字段诊断后，AUTH-02 定向 63/63，维护工具全套 396/396，含样例新增的 5 项。四条离线入口均通过构造回归。历史正式原件按独立摘要重放仍退出 `2`，输出与原记录逐字节一致。

| 可复核的证据 | 执行状态 / 行为判定 |
| --- | --- |
| 只有检查点、截止与清理，缺少可关联的原请求订阅或首次 401 | `incomplete / unverified` |
| 一项首次 401 晚于首轮刷新结果，或缺少两项共同等待同一次刷新的证据 | `incomplete / unverified` |
| 首轮输入缺失、出现在后轮，或与声明的失败类型相反 | `incomplete / unverified` |
| 已证实两个请求共同等待首轮刷新，失败输入与声明一致，观察完整且应当结束的请求在截止时仍待决 | `observed / nonconforming` |
| 该场景的回执整份缺失 | `unverified / unverified` |

### 首轮两项请求的重叠复核

两类共享失败均保留了成对构造回执。旧判定器把首次 401 晚于首轮刷新结果的回执判为 `observed / nonconforming`。修订后两例均为 `incomplete / unverified`，带有 `receipt:overlap:401-after-result`。另一对照证实两项共同等待及首轮失败输入，观察截止时仍待决，判定保持 `observed / nonconforming`。

触发方从实际首个 401 确认。交换触发请求或独立交换无重复待决成员的顺序，判定相同。当前事件格式无法关联首个结果之前的多次刷新调用时，回执记为缺证；后续刷新结果也不能补足首轮重叠证据。原始正式报告的四组跨轮场景仍均为 `unverified / unverified`。[场景设计](../../openspec/changes/validate-r5-angular19-auth-refresh/design.md) · [判定器](../../eng/r5_angular_auth_refresh_evidence.py) · [定向用例](../../eng/tests/test_r5_angular_auth_refresh.py)

## 本地复跑与离线判定

在主仓根目录运行。沿用 AUTH-01 实包夹具准备的 `NODE22`、`CHROME`、公开实装与归档、封存双包实装与归档，以及含 Playwright 的 Python。子模块处于本轮登记的模板与适配器提交。夹具为各场景创建单独的浏览器上下文，按同一场景内的实际对象身份给应用、HttpClient 和拦截器编号。回执把订阅外截止与主动清理作为专有事件。[实装及浏览器准备](r5-angular19-request-authorization.md#复跑实包夹具)

```bash
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-auth02.XXXXXXXX")
python -B eng/r5_angular_auth_refresh.py run \
  --node "$NODE22" --chrome "$CHROME" \
  --public-install "$PUBLIC_INSTALL" --public-archives "$PUBLIC_ARCHIVES" \
  --pair-install "$PAIR_INSTALL" --pair-archives "$PAIR_ARCHIVES" \
  --output "$WORK/browser"
python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_auth_refresh.py -v
```

`run` 固定执行默认、共享成功和两个独立单请求边界。退出 `0` 表示这四项在两侧均符合各自判据，`1` 表示至少一项完整观测显示行为不符合，`2` 表示执行、采集或回收未达到判定条件。调阅 `report.json` 的 `cases`、`requiredFailureCases` 和 `cleanup` 可见实跑范围与缺项。[实跑入口](../../eng/r5_angular_auth_refresh.py) · [浏览器夹具](../../eng/r5_angular_auth_refresh.ts)

## 交付可信双侧报告

优先请已有可信自然观测的采集端导出一份双侧脱敏原始 JSON。根记录使用 `workflow: angular19-auth-refresh`、`mode: real-browser-controlled-backend`、`purpose: full-contract`、`execution: completed`，保留 `sourceInput`、`browser`、`cleanup` 与 `sides`。交付时同时提供从可信记录独立取得的原件 SHA-256，例如采集任务另行发布的摘要。摘要核验用于确认收到的原件，采集来源仍须可追溯。

| 位置 | 需要保留的原始信息 |
| --- | --- |
| `sides.public`、`sides.pair` | 固定实装 `input`、类型检查 `types`、构建 `build`、执行与输入完整性记录 |
| 每侧 `cases` | `default`、`shared-success`、`shared-false`、`shared-error` 四个组，与该侧同一次可核对构建对应 |
| 每个场景组 | `observed` 有序事件、`receivedScripts` 中实收的 `fixture.js` 和 `abp.js` 摘要及状态、`pageErrors` |

每个已列出的场景组都须包含这三个字段。缺字段时离线入口报告包来源、场景位置和字段名。整组未提供时，按各入口既有的缺回执规则判定。

逐组登记原件位置、独立摘要和 JSON 组位置，例如 `sides.public.cases.shared-false`，并保留本侧的实装、原始构建记录及浏览器实收对应。实包采集来源、数据及构建信息须与交付的原件可核对。禁止通过修改 `live-scope` 标签或包装构造数据来登记实包观测。

在主仓根目录使用 Python 标准库离线核对完整报告。将 `REPORT` 和 `REPORT_SHA256` 分别设为采集端原件和独立摘要。

```bash
python3 -E -S -B eng/r5_angular_auth_refresh.py replay \
  --report "$REPORT" --sha256 "$REPORT_SHA256"
```

离线入口核对摘要、固定实包身份、两侧实收脚本及逐请求记录。对真实回执，退出 `0` 表示双侧完整场景均符合，`1` 表示至少一项完整观测显示行为偏差，`2` 表示回执无效或完整验收缺项且没有已确认的行为偏差。本轮正式回执离线核对的退出码为 `2`。对明确标为 `syntheticRegression: true` 的原生报告或索引，重放以 `behavior: unverified` 和退出 `2` 表示实测未验证，并将可判定的构造结论单列在 `syntheticBehavior` 中，逐场景结果仍可检查。

### 先核验一份单侧原件

两侧分别采集时，每份单侧原件使用上文的 `full-contract` 根结构，`sides` 仅含本次实际采集的 `public` 或 `pair`，并包含该侧四个场景的完整观测。根层 `browser` 和 `cleanup` 来自本次运行。`cleanup.chromeStopped` 须为 `true`，`portsReleased` 列出本次运行使用并已释放的环回端口，至少一项且各值均为 `true`，`temporaryDirectoriesRemaining` 须为空数组。各离线入口均按采集器格式核对端口键，使用 1 至 65535 的十进制端口号，无前导零。保留各自从可信来源取得的原件摘要。结构完整且显示行为偏差的观测也可交付。

```bash
python3 -E -S -B eng/r5_angular_auth_refresh.py replay \
  --side "$SIDE" --report "$SIDE_REPORT" --sha256 "$SIDE_REPORT_SHA256"
```

`SIDE` 取 `public`（公开锁）或 `pair`（封存双包）。使用采集端原件和独立摘要。重放核对与双侧索引相同的单侧准入条件。输出给出 `side`、原件 SHA-256、`source` 中的原件路径、JSON 组位置及本次浏览器和清理记录，以及该侧逐组判定。真实原件的 `sideBehavior` 为 `passed`（退出 `0`）或 `nonconforming`（退出 `1`），双侧总判定 `behavior` 保持 `unverified`。摘要、身份、覆盖或清理不符时退出 `2`，错误输出给出拒收原因，缺证的场景同时给出组定位和判定器诊断。构造回执的 `sideBehavior` 和双侧总判定均为 `unverified`，本侧构造判定保留在 `syntheticBehavior`，退出 `2`。

取得可信单侧原件后，在四格表登记该侧可判定的两组跨轮实测。另一侧仍待核验，获得两侧证据后用双侧原件或索引核验。

### 从两份单侧原件交付索引

```bash
python3 -E -S -B eng/r5_angular_auth_refresh.py export-index \
  --public-report "$PUBLIC_REPORT" --public-sha256 "$PUBLIC_REPORT_SHA256" \
  --pair-report "$PAIR_REPORT" --pair-sha256 "$PAIR_REPORT_SHA256" \
  --output "$INDEX"

python3 -E -S -B eng/r5_angular_auth_refresh.py replay \
  --report "$INDEX" --sha256 "$INDEX_SHA256"
```

`INDEX` 指向一个新文件。导出退出 `0` 表示索引已创建，从输出取得 `INDEX_SHA256` 并与验收记录一并交付。索引只引用相对路径、原件 SHA-256 和组位置，迁移时须保持索引与两份原件间的相对路径。重放逐份重新核对摘要、场景、构建及清理证据，分别输出两个运行的浏览器和清理记录。行为结论以重放结果为准。来源中有 `syntheticRegression: true` 时，索引和重放均保留该标记，并按同一构造材料口径判定。

每个应观察的请求都须有可关联的订阅与首次后端记录，续期涉及的请求首次状态须为 401。共享失败组须证明首轮两项请求在同一次刷新结果前共同待决，并将 `refresh-result` 输入归到首轮相应刷新调用。若缺少关联证据或输入与场景声明不符，双侧原件重放报告缺证原因，索引准入和重放均拒绝将该组计为完整观察。

声明窗口与实测时长比较时，容许偏差为 2 ms 与声明窗口 10% 中较大者。启动和观察证据齐全时，截止仍待决、应有刷新或重试实际未发生、迟到响应等行为偏差均按契约判为 `observed / nonconforming`。实包、事件顺序和实例编号的真实性依赖可信的原始采集与构建证据。构造回归以 `syntheticRegression: true` 标记，离线输出保留该标记。[离线判定器](../../eng/r5_angular_auth_refresh_evidence.py) · [构造记录回归](../../eng/tests/test_r5_angular_auth_refresh.py)
