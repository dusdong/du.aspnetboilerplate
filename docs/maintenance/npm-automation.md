# Angular 适配器批次复核

[批次工具](../../eng/npm_batch.py)只准备本地文件、核对来源并执行消费，不提供暂存、发布、审批或修改标签的命令。自动化发行仅适用于高于 13.1.0 的 13 系稳定版。首发沿用[原清单](npm-13.1.0.md)和[原命令](npm-candidate.md)，各批的实测结果分开登记。

## 逐批顺序

2026-12-17，[配置回读](npm-package-release.md#后续版本的受控流程)仅确认当时已启用仅暂存信任。托管发行工作流尚无实跑。下列步骤适用于[补充开发](../../openspec/changes/automate-npm-package-publishing/tasks.md)完成并取得逐批授权之后。先复核两仓保护规则、审核环境、权限、开关及两天内首次成功发布的要求。若信任过期，关闭开关并按授权重建、回读后再启用。

1. 确认生产版本、组件提交 A 与 CI、发行仓制包提交 R 及其 gitlink。[组件工作流](../../abp-ng2-module/.github/workflows/npm-release.yml)从 master 请求 `prepare`，填 `release_sha=R`，留空 `prepare_run_id`。核对一次制包、六组隔离消费和证据，独立复算产物、归档、清单及检查摘要和 SRI。
2. Angular 21、22 代表性应用各自用同一归档试装并恢复原清单、锁、来源与资源，核对恢复结果。两侧均通过后才交接脱敏验收。首发未验 21 回退，不能沿用首发结果。
3. 请求 `stage`，填 `release_sha=R` 和成功的 `prepare_run_id`。只读预检成功后，受保护作业等待环境审批。取本次运行编号 `stageRunId`，由维护者查待审、未决尝试和公开状态，确认无待审、冲突或未知结果后生成许可草稿。此时尚未暂存。
4. 审查并登记许可 P，确认主线、原件、运行、信任和授权仍一致后才放行 `npm-stage`。只有绑定许可的首次尝试可通过 OIDC 暂存原件一次。记录实际读取的 P、运行链接及 npm 返回的待审 UUID。UUID 与 `stageRunId` 用途不同。
5. 维护者按 UUID 核实发布者、版本、目标、标签和最新公开状态，下载比对归档、清单、SHA-256 和 SRI。获具体公开授权后本人以 2FA 批准。确认批准结果后显式请求只读 `verify`，填 `release_sha=P`，留空 `prepare_run_id`。分别记录暂存、批准、匿名回读、六组公开消费和留证情况。

## 运行条件

- 在公开发行仓根目录运行。R 为制包提交，A 为 R 的 `abp-ng2-module` gitlink，P 为含许可的后续发行仓提交。全部使用 40 位小写 SHA。先从登记源取得历史，核实两仓受保护主线与实际检出。发行仓 origin 对应 `dusdong/du.aspnetboilerplate`，组件对应 `dusdong/abp-ng2-module`，均使用 GitHub HTTPS 地址。工具核对本地 origin 和 `origin/main` 历史，远端保护规则、运行归属和分支最新状态另查。
- 后续批次使用新的干净检出。发行仓 HEAD 为 R，组件 HEAD 为 A。保留 P 对象供验证。脚本按 Git 对象取得生产清单、原锁、独立校验器和消费夹具。核对 R 的工具文件，禁止以 P 的脚本替代 R 的工具。
- 准备 Python 3.11+、Git、Node 24.22.3、npm 11.21.2、Yarn Classic 1.22.22 和 Chrome。设置 `CHROME` 与 `CHROME_BIN` 为同一可执行文件绝对路径。运行目录和输出路径应独占且不属于项目源码，输出目录须未创建。本地独立保留原始输出和错误日志，不直接公开。命令退出 0 仅表示该步成功。

## 准备候选

下列命令用于本地核验，不能替代托管运行或把本地制品转为发行候选。在组件仓通过 `python3 -B scripts/npm_check.py "$WORK"` 完成一次组件检查。TGZ 为该次 `$WORK/tarballs/du-abp-abp-ng2-module-<生产版本>.tgz`，同级须有原始 `component.json`。在发行仓执行

```sh
python3 -B eng/npm_batch.py prepare "$R" "$TGZ" "$OUT"
```

保留 `$OUT.work` 的冻结输入、消费目录、锁和 `report.json`。交接仅含 `$OUT` 内的 `candidate.tgz`、`index.json`、`checks.json`。按[自动化设计](../../openspec/changes/automate-npm-package-publishing/design.md)核实同仓同工作流、事件、分支、A、成功的 prepare 运行与尝试、产物 ID、名称、归属、有效期和独立摘要。过期、缺件或来源不同即停，禁止重打或补签。

## 本地生成许可草稿

从已核实的产物取原件目录 CANDIDATE。按上文第 3 步在 stage 预检成功且仍等待环境放行时，维护者核实本批具体授权、待审队列和未决尝试，再准备 UTF-8 JSON 文件 REVIEW。以下字段均必填。

| 位置 | 内容 |
| --- | --- |
| 根对象 | `prepareRunId`、`prepareAttempt`、`artifactId`、`stageRunId` 为十进制正整数字符串。另含 `pendingReview` 和 `acceptance`。仅人工查清无待审件后可填 `pendingReview=clear` |
| acceptance | 数字 `schema=1`，从原验收取 `releaseSha`、`adapterSha`、`tarSha256`、`indexSha256`。另含 `applications`、ISO 日期 `reviewedOn`、非空 `firstFailure` 和 `limitations`，无则写“无” |
| applications | 两个对象，各含 Angular 21 或 22 的三段稳定版 `angular`、实际范围 `scope`、`trial` 和 `restore`。两项结果均须为 `passed` |

```sh
python3 -B eng/npm_batch.py record "$R" "$CANDIDATE" "$REVIEW" "$DRAFT"
```

工具重新计算原件清单，调用 A 的校验器检查三件候选和五件公开记录。DRAFT 包含 `current.json` 与 `<version>/{permit,index,checks,acceptance}.json`。原始 index 和 checks 逐字节保留。验收对象单独序列化后按最终文件字节登记摘要。不得带入私有材料。工具无法确认审核人、运行归属、产物有效期或试装真实性。仅在另获授权并完成审核后，才把这些文件按相对路径登记到 `docs/maintenance/npm/`，保留旧版记录。许可只绑定指定 stage 运行的首次尝试。暂存与人工 2FA 批准分开核实。

## 匿名回读和消费

人工确认批准结果后，在 R 检出中执行

```sh
python3 -B eng/npm_batch.py verify "$P" "$OUT"
```

P 必须包含 R，仍指向 A 且属于发行仓 main 历史。工具从 P 的普通文件读取许可、验收与原始清单，可在后续主线推进后复跑。三次匿名 HTTPS GET 各须返回 200，不接受跳转。分别核对包元数据、精确版本、latest、依赖与 peer、下载 URL、SRI、下载件 SHA-256 和按来源复算的完整清单。仅在全部匹配后，从 npmjs 严格安装。保留 OUT 的原始响应、下载件、各组目录和报告。

### 首发原件的现有复核入口

使用包含批次工具的发行仓提交（例如 `5a20adbec`），另记工具完整 SHA。首发制包提交本身没有此脚本。FIRST_R、T、I 分别取自[首发清单](npm-13.1.0.md)的制包提交、归档及清单 SHA-256，FROZEN 为原冻结目录。两仓须包含首发 Git 对象。此命令沿用历史来源验证，不生成许可。

```sh
python3 -B eng/npm_batch.py historical "$FIRST_R" "$FROZEN" "$T" "$I" "$OUT"
```

**现有限制。** 上述 `historical` 与 `verify` 共享严格的 [readback](../../eng/npm_candidate.py)。如果 `latest` 前移，两者都以“latest 标签不符”停止。保留原响应和失败记录，不能改标签、改响应或重传。发行仓主线推进与 registry 标签前移是两件事。

### 拟新增的历史复核（尚未实现）

- 首发拟在上文 `historical` 命令显式追加 `--allow-newer-latest`。默认命令和当批 `verify` 保持严格。
- 后续拟在原 R 和 A 检出中用 `historical-permit P OUT` 读取当批 P 的原许可与附件。旧 R 没有此入口时只记录原严格结果及限制，不替换工具。
- 仅允许标签相等或可核实的同包更高公开稳定版。保留实读值与匹配结论，仍须逐项核验精确版本、来源、原件、依赖及完整性并通过六组。历史成功不能替代当批通过。详见[判定和反例](../../openspec/changes/automate-npm-package-publishing/specs/npm-publishing-automation/spec.md)。

### 六组消费

| Angular | direct | alias | 限制 |
| --- | --- | --- | --- |
| 21.2.4 | 全名精确版本 | 旧名 npm 别名 | Angular 21 下限 |
| 22.0.0 | 全名精确版本 | 旧名 npm 别名 | 无 WASM 覆盖 |
| 22.3.3 | 全名精确版本 | 旧名 npm 别名 | 沿用夹具 WASM 覆盖 |

上述为必验组合，实际结论以当批回执为准。两轮复用[消费检查](npm-consumer.md)。prepare 仅为适配器启动回环 registry。公开复验使用全名 `@du-abp/abp-ng2-module` 或旧名 `abp-ng2-module` 对应的 `npm:@du-abp/abp-ng2-module@<version>`。各组独立生成锁和执行 npm ci，两步各用空缓存，保留最小消费库的 `^13.0.0` peer。检查 npm ls、唯一副本、实装六件、资源 6.1.0、类型、生产链接、Chrome 中的服务身份和七种拦截器路径。

## 留证与恢复

**当前。** 本地按上文保存工作目录。托管 prepare 成功只上传三件候选，`candidate.work/report.json` 与 `verified/report.json` 留在临时机。运行日志可能打印报告，早退、超时或取消时也可能没有报告，不能据摘要认定已取得独立证据。

**待实施。** 按[留证设计](../../openspec/changes/automate-npm-package-publishing/design.md)从成功和失败的 prepare、verify 单独取回脱敏报告。按运行、尝试、提交与输入核对阶段、退出码、未执行项、锁摘要和首个失败。过期前核验产物 ID、归属、有效期与摘要并逐次保存，不能把报告并入候选。取消、上传失败、错配或过期且无已验副本时，按运行终态登记缺口。复跑使用独立证据，不能补写原尝试。公开后可凭 P 只读复核，无需有效的 prepare 产物。

本地中断时先查 `report.json` 中的首个差异、各组状态及已执行命令退出码。若没有报告，保留退出状态与错误日志，注明缺证。超时无正常退出码。保留失败目录，另用新目录重验。已暂存同件仅续审，已公开同件仅复验，待审或上传结果不明先查证，禁止重发。修订内容另选新版本。消费者按上一份已验清单、锁与资源恢复，并复验类型、构建和运行。Angular 22 不回退到仅声明 21 的上游版。
