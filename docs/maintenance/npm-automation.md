# Angular 适配器批次复核

[批次工具](../../eng/npm_batch.py)只准备本地文件、核对来源并执行消费，不提供暂存、发布、审批或修改标签的命令。自动化发行仅适用于高于 13.1.0 的 13 系稳定版。首发沿用[原清单](npm-13.1.0.md)和[原命令](npm-candidate.md)，各批的实测结果分开登记。

[单人核对发行准备](release-plan.md) · [基础工具、补充开发与真实验收的任务对照](#自动化变更对照)

## 逐批顺序

2026-12-17，[配置回读](npm-package-release.md#后续版本的受控流程)仅确认当时已启用仅暂存信任。2026-12-23，[验证工具已分仓交付](../../openspec/changes/archive/2026-12-23-improve-npm-publishing-verification/evidence.md#分仓交付)，组件日常 CI 通过。托管发行工作流尚无实跑。下列步骤须取得逐批授权。先复核两仓保护规则、审核环境、权限、开关及两天内首次成功发布的要求。若信任过期，关闭开关并按授权重建、回读后再启用。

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

保留 `$OUT.work` 的冻结输入、消费目录、锁和 `report.json`。交接仅含 `$OUT` 内的 `candidate.tgz`、`index.json`、`checks.json`。按[自动化设计](../../openspec/changes/archive/2026-12-17-automate-npm-package-publishing/design.md)核实同仓同工作流、事件、分支、A、成功的 prepare 运行与尝试、产物 ID、名称、归属、有效期和独立摘要。过期、缺件或来源不同即停，禁止重打或补签。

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

### 首发原件的默认复核入口

使用包含批次工具的发行仓提交（例如 `5a20adbec`），另记工具完整 SHA。首发制包提交本身没有此脚本。FIRST_R、T、I 分别取自[首发清单](npm-13.1.0.md)的制包提交、归档及清单 SHA-256，FROZEN 为原冻结目录。两仓须包含首发 Git 对象。此命令沿用历史来源验证，不生成许可。

```sh
python3 -B eng/npm_batch.py historical "$FIRST_R" "$FROZEN" "$T" "$I" "$OUT"
```

默认首发、独立 `readback` 及当批 `verify` 均严格要求标签相等。若 `latest` 前移，保留原失败记录。发行仓主线推进与 registry 标签前移分别判定。

### 仅限本地的历史复核

只在需要确认已公开旧件能否继续消费时选择其一，输出到新的独占目录。

```sh
python3 -B eng/npm_batch.py historical "$FIRST_R" "$FROZEN" "$T" "$I" "$OUT" --allow-newer-latest
python3 -B eng/npm_batch.py historical-permit "$P" "$OUT"
```

- 首发需使用含新入口的工具，另核对 `toolCommit`、`toolSha256` 和 `toolsMatchHead`。工作副本与 HEAD 不同须单列，不得沿用提交的验收结果。固定校验首发提交、组件、原锁、双摘要和原件，输出目录不得落在冻结目录内。
- 后续在原 R 和 A 检出中读取历史 P 的五件记录。若原 R 未实现新命令，保留命令不可用的限制和原严格结果，禁止换工具或重签原件。
- 只允许标签相等，或包版本表中身份一致、公开且非占位的更高三段稳定版。只按原精确版本回读、下载和消费。报告记录 `readback.target`、`latest`、`latestMatches`、`http` 和 `downloadMatches`，无法安全转录的标签留空。任一响应、来源、依赖或完整性不符都在消费前停止。六组通过只说明历史版本可消费，不能补记当批通过。详见[判定和反例](../../openspec/specs/npm-publishing-verification/spec.md)。

### 六组消费

| Angular | direct | alias | 限制 |
| --- | --- | --- | --- |
| 21.2.4 | 全名精确版本 | 旧名 npm 别名 | Angular 21 下限 |
| 22.0.0 | 全名精确版本 | 旧名 npm 别名 | 无 WASM 覆盖 |
| 22.3.3 | 全名精确版本 | 旧名 npm 别名 | 沿用夹具 WASM 覆盖 |

上述为必验组合，实际结论以当批回执为准。两轮复用[消费检查](npm-consumer.md)。prepare 仅为适配器启动回环 registry。公开复验使用全名 `@du-abp/abp-ng2-module` 或旧名 `abp-ng2-module` 对应的 `npm:@du-abp/abp-ng2-module@<version>`。各组独立生成锁和执行 npm ci，两步各用空缓存，保留最小消费库的 `^13.0.0` peer。检查 npm ls、唯一副本、实装六件、资源 6.1.0、类型、生产链接、Chrome 中的服务身份和七种拦截器路径。

## 留证与恢复

按[组件操作手册](../../abp-ng2-module/PUBLISH.MD#逐次取证)在过期前按产物 ID 取回 `npm-evidence-<mode>-<run_id>-<run_attempt>`。仅含脱敏 `evidence.json`。与同次运行终态、输入、提交及独立摘要交叉核对。prepare 仍单独交接三件候选，预检及环境放行后都须核实报告与候选。验证结果只归属本次尝试，不能用另一次成功补写首败。

上传失败、取消、缺件、过期且无已验副本或归属不符时保留缺口。已验副本仅供追溯，实际暂存仍需同次有效产物。公开后可按 P 只读重验。工具与工作流的本地回归不证明托管上传、权限、审批或实际公开消费。

本地中断时先查 `report.json` 中的首个差异、各组状态及已执行命令退出码。若没有报告，保留退出状态与错误日志，注明缺证。超时无正常退出码。保留失败目录，另用新目录重验。已暂存同件仅续审，已公开同件仅复验，待审或上传结果不明先查证，禁止重发。修订内容另选新版本。消费者按上一份已验清单、锁与资源恢复，并复验类型、构建和运行。Angular 22 不回退到仅声明 21 的上游版。

## 自动化变更对照

以[发行仓拆分前提交 a9254e782377dd694645273b061325496b6498b3](https://github.com/dusdong/du.aspnetboilerplate/tree/a9254e782377dd694645273b061325496b6498b3/openspec/changes/automate-npm-package-publishing)中的 `automate-npm-package-publishing` 为准。[原任务](https://github.com/dusdong/du.aspnetboilerplate/blob/a9254e782377dd694645273b061325496b6498b3/openspec/changes/automate-npm-package-publishing/tasks.md)保留编号、勾选状态和验收条件。[原规范](https://github.com/dusdong/du.aspnetboilerplate/blob/a9254e782377dd694645273b061325496b6498b3/openspec/changes/automate-npm-package-publishing/specs/npm-publishing-automation/spec.md)的六项要求和十六个场景按原顺序分列。编号只用于追溯，完成情况以对应变更的实际记录为准。

| 去向 | 任务与设计 | 规范和范围 |
| --- | --- | --- |
| 基础 | [automate-npm-package-publishing](../../openspec/changes/archive/2026-12-17-automate-npm-package-publishing/tasks.md) · [设计 1–5](../../openspec/changes/archive/2026-12-17-automate-npm-package-publishing/design.md) | [工具契约](../../openspec/specs/npm-publishing-automation/spec.md)，11/11。保留原 CI、工具、配置回读与限制 |
| 改进 | [improve-npm-publishing-verification](../../openspec/changes/archive/2026-12-23-improve-npm-publishing-verification/tasks.md) · [设计 6–7](../../openspec/changes/archive/2026-12-23-improve-npm-publishing-verification/design.md) | [历史复核与托管留证](../../openspec/specs/npm-publishing-verification/spec.md)，原编号 4/4，拆分后 6/6。真实发行另验 |
| 实发 | [validate-trusted-npm-release](../../openspec/changes/validate-trusted-npm-release/tasks.md) · [验收设计](../../openspec/changes/validate-trusted-npm-release/design.md) | [真实批次审计](../../openspec/changes/validate-trusted-npm-release/specs/trusted-npm-release/spec.md)，0/3。新增实证要求，尚未执行 |

| 原任务 | 去向 | 已有证据或待验内容 |
| --- | --- | --- |
| 1.1 | 基础 | [组件脚本](../../abp-ng2-module/scripts/npm_check.py)按生产清单和原锁制包，按实际包名生成临时夹具 |
| 1.2 | 基础 | [CI](../../abp-ng2-module/.github/workflows/npm-ci.yml)实跑 master 推送，PR 仅核对配置。原件检查、反例和本地首轮超时见基础记录 |
| 2.1 | 基础 | [手动入口](../../abp-ng2-module/.github/workflows/npm-release.yml)及[调度器](../../abp-ng2-module/scripts/npm_release.py)限制触发、来源、权限及首次尝试 |
| 2.2 | 基础 | [合成测试](../../abp-ng2-module/tests/test_npm_release.py)覆盖拒绝、单次调用及未知结果不重发。并发仅查配置，未实跑并发暂存 |
| 2.3 | 基础 | [组件说明](../../abp-ng2-module/README.MD)、[操作手册](../../abp-ng2-module/PUBLISH.MD)、组件提交和主线 CI 回执 |
| 3.1 | 基础 | [批次工具](../../eng/npm_batch.py)、[原件工具](../../eng/npm_candidate.py)和[来源测试](../../eng/tests/test_npm_batch.py)按 Git 对象区分输入 |
| 3.2 | 基础 | [许可校验](../../abp-ng2-module/scripts/npm_contract.py)和[原件回归](../../eng/tests/test_npm_candidate.py)。两仓绑定、应用验收和运行身份用合成输入核验 |
| 3.3 | 基础 | 13.1.0 匿名复验与合成 13.1.1 隔离消费各六组通过，后者未公开，公开响应为模拟 |
| 3.4 | 基础 | [兼容矩阵](npm-package-release.md#兼容矩阵)、[消费](npm-consumer.md)、交接与恢复说明，原严格校验 24/24 |
| 3.5 | 基础 | 发行仓 `5a20adbec` 固定组件 `ad333f6ed`。原托管只读回归有一项跳过，正式 R 另定 |
| 4.1 | 基础 | [配置回读](npm-package-release.md#后续版本的受控流程)仅对应当时状态，不能证明当前有效或实际暂存成功 |
| 3.6 | 改进 | 两类历史入口、标签与原件反例、严格默认及零写入 |
| 3.7 | 改进 | 按尝试留证、失败与缺证、脱敏、候选和权限隔离 |
| 3.8 | 改进 | 两仓回归、首发实包与合成后续批次的本地验收 |
| 3.9 | 改进 | 文档与严格校验通过，发行仓 `33295722d` 固定组件 `858d266a6`。正式 R 另定 |
| 4.2 | 实发 | 当批信任、托管准备、两代试装恢复、许可和真实 OIDC 暂存 |
| 4.3 | 实发 | 待审件、本人批准、当批匿名回读与公开消费 |
| 4.4 | 实发 | 逐次托管报告、原 P 历史复核、公开记录、限制与恢复 |

| 原要求 | 原场景（按顺序） | 去向 |
| --- | --- | --- |
| 组件验证与发行权限分离 | 日常验证<br>触发或配置越界 | 基础 |
| 候选来源和验收可独立核对 | 从登记源码准备单份归档<br>替换、缺件或伪造验收 | 基础 |
| 仅对已有包的获准后续版暂存一次 | 首发或版本占用不明<br>许可绑定环境放行前的运行<br>已验归档获准暂存<br>并行、重跑及写入结果丢失 | 基础 |
| 获批后匿名复验与恢复 | 两代消费者取得同一公开包<br>回读延迟或部分消费失败 | 基础 |
| 精确历史版本与当批标签分开判定 | 同一响应在两种模式下的结论<br>不同历史批次可独立定位<br>标签或旧件异常 | 改进 |
| 托管准备与验证可按尝试独立复核 | 成功运行可追溯<br>失败与复跑并存<br>中断或证据不可用 | 改进 |

原前四项规定入口如何工作和何时允许继续。实发验收另核对真实批次中各段回执能否互相印证，不能用基础工具测试、历史首发或配置回读代替。
