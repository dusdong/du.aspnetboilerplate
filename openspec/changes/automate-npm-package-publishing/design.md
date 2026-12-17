# Design

## Context

2026-12-17 核对发行仓 `1cbf02b501082cb35f3259698873f13e4bc11f04`，其中 `abp-ng2-module` 指向 `d1008124dc43669428c6d4ccc5e68e858a702195`。本节标识设计输入。[首发清单](../../../docs/maintenance/npm-13.1.0.md)另有制包提交和两项外部摘要，首发状态只查该批记录。

- [组件开发根](../../../abp-ng2-module/package.json)为 private，版本为 13.0.0。上游对照为 `abp-ng2-module@13.0.0`。[生产清单](../../../abp-ng2-module/projects/abp-ng2-module/package.json)声明 `@du-abp/abp-ng2-module@13.1.0`、组件仓 repository 和 npmjs / public / latest。保留 MIT、公开导出、Angular common/core `^21.2.4 || ^22.0.0`、RxJS `^7.8.2`、tslib `^2.8.1`，全局资源继续使用上游 6.1.0。
- [组件测试](../../../abp-ng2-module/tests/package.test.mjs)、两个 file 夹具和[发行仓安装器](../../../eng/npm-consumer/install.py)含固定版本。[候选工具](../../../eng/npm_candidate.py)还固定了组件提交和原锁。[消费核验](../../../eng/npm-consumer/check.py)导入这些常量，按 registry 与版本拼出下载地址。只改工作流会继续验证旧批或误拒新批。
- [本地 peer 变更](../archive/2026-12-17-extend-angular-adapter-peer-22/design.md)和[独立发行](../archive/2026-12-17-establish-independent-npm-release/design.md)保留各自输入。此次仅补充后续批次的执行与授权方式。首发不走此入口。

**2026-12-17 复核进度**　上文为自动化改造前的输入。现已交付发行仓 `5a20adbec` 和组件 `ad333f6ed`，下文第 1 至 5 节对应既有设计，[任务记录](tasks.md)列明实测和仅模拟的部分。生产版本仍为 13.1.0。第 6、7 节为下一步设计，尚未实现。

## Goals / Non-Goals

让一份归档从公开提交经过试装、独立授权、人工批准，最终由公开消费者验证。任何一段都能凭固定输入判断可否接续。本设计限定现有 13 系兼容契约下高于 13.1.0 的稳定版，不选定下个版本。其他包、主版本、预发布渠道、私有宿主改造、依赖升级和新增费用均不在范围内。

## Decisions

### 1. 组件仓运行，发行仓登记

组件仓 `dusdong/abp-ng2-module` 与生产清单的 repository 匹配，独占工作流和 npm 身份。发行仓 `dusdong/du.aspnetboilerplate` 提供固定 gitlink、跨仓核验工具及逐批公开记录，无发布权限。两个仓均只使用公开材料。

1. 先交付组件提交 **A**。独立 CI 不依赖发行仓。再将其登记到发行仓主线提交 **R**，确认两端登记源可取。用 `git ls-tree R -- abp-ng2-module` 查唯一 160000 项，核对 A、实际检出、Git 中的生产清单和 `yarn.lock` 原字节。两端均使用完整提交，禁用替换对象。
2. 组件仓按 R 制备并交接一次候选。两代代表性应用分别试装同件并恢复各自原组合，只提供脱敏摘要。请求 stage，通过只读预检，取得 stageRunId 并等待环境审批。维护者核清待审及未决状态后才将该运行的具体授权记录合入发行仓主线，暂存作业固定读取时的主线提交 **P**。P 必须包含 R 且仍指向 A。A 不写入 R，R 不登记自身 SHA 或未来摘要，P 不参与制包。
3. 批准后从 P 定位 R、A 和原始验收数据。发行仓另行追加结果与限制。后续提交不替换原记录。

### 2. 最小入口与工具

组件仓 `.github/workflows/` 中有两个 npm 工作流。使用 GitHub 标准托管 Linux runner，固定 Action 完整提交，禁用自动依赖缓存和 checkout 持久凭据。默认只读 contents，查同仓作业和产物仅增加 `actions: read`。所有输入按类型传递，拒绝任意 URL、命令、文件路径或发布参数。

| 入口 | 输入与执行 |
| --- | --- |
| `npm-ci.yml` | `pull_request` 面向 master、push 到 master。记录事件 SHA 与实际检出，PR 区分合并测试提交与来源提交。只跑组件通用检查，不晋升其产物 |
| `npm-release.yml` | 唯一触发为 `workflow_dispatch`。必选 `mode` 和 `release_sha`，另有按模式限制的 `prepare_run_id`。默认只读，拒绝未知组合。核对仓库、工作流文件、`refs/heads/master`、实际 SHA 与受保护分支 |
| `prepare` | `release_sha=R`，不接收运行 ID。R 必须位于登记的 main 历史，A 等于本次组件事件提交。完成组件检查、冻结、六组隔离消费与交接 |
| `stage` | `release_sha=R`，必填上述成功的 prepare 运行 ID。无身份预检后等待保护环境，仅允许当前组件主线仍为 A 的首次运行提交 |
| `verify` | `release_sha=P`，不接收运行 ID。从已确认属于发行仓 main 历史的 P 的唯一授权入口 `docs/maintenance/npm/current.json` 读取许可。保留 P 的 Git 对象，从 R 及 A 取固定检查工具和夹具，记录本次工作流 SHA，允许主线已推进。无环境、无 OIDC，不能转入 stage |

组件脚本复用[组件步骤](../../../abp-ng2-module/README.MD)。按原基线 Node 24.22.3、npm 11.21.2、Yarn Classic 1.22.22、Angular 21.2.4、TypeScript 5.9.3、ng-packagr 21.2.0 验证托管机可用性，记录镜像、Python 与 Chrome 实际版本。冻结安装前后核对锁。运行 Karma、production partial 构建，仅在 `dist/abp-ng2-module` 输出上执行一次 `npm pack --ignore-scripts`，向测试传入唯一 `ADAPTER_TGZ`，检查实包六件、来源、声明、映射、许可、类型与实包拦截器。CI 与 prepare 各自产生独立测试批次。暂存不再构建。

后续版本只在组件生产清单选定，保持说明中的身份一致。组件测试比对源码与产物，临时副本按实际文件名生成 file 夹具。发行仓按 R 解析一份批次参数，贯穿 freeze、verify、serve、readback 和消费脚本，保留原命令的 13.1.0 固定校验。版本从 A 生产清单取得，原锁摘要从 A 的 Git blob 取得，固定目标和支持范围仍由独立规则校验。不得从待验 tgz 自选规则。现有以下发行仓接口，均不写外部系统，组件脚本从含 A 检出的 R 根调用。

- `python3 -B eng/npm_batch.py prepare R TGZ OUT` 在新目录冻结、复核，执行隔离矩阵，输出 `candidate.tgz`、`index.json`、`checks.json`。成功后作为一个不可覆盖的 Actions 产物保存，摘要和产物 ID 另列在运行摘要。
- `python3 -B eng/npm_batch.py verify P OUT` 用 P 的受信记录和匿名下载执行回读与公开矩阵。输入提交使用完整 SHA，OUT 为新目录。失败非零退出，保留各组状态、命令退出码和首个差异。该工具不提供任何写 registry 的入口。

### 3. 受信记录与一次授权

待验文件不能自证通过。prepare 完成后，维护者从指定运行按 [GitHub 产物 ID](https://docs.github.com/en/rest/actions/artifacts) 获取原件，核对同仓、工作流、事件、分支、提交、运行编号、尝试、成功状态和产物归属，独立复算两份 SHA-256、SRI、清单及检查结果，交给代表性应用试装。采用方回传与同一归档和清单绑定的脱敏结论。

stage 预检只读检查上述运行、产物与公开包，列出本次 `github.run_id` 后等待 `npm-stage` 环境。维护者核实待审列表、实际权限及本批授权，把以下记录经审查合入受保护的发行仓 main。指定该提交树的 `docs/maintenance/npm/current.json` 为单一有效许可，每批另存原记录。后批替换当前指向时，旧批仍按历史 P 查阅。

| 数据 | 最小字段和检查 |
| --- | --- |
| `current.json` | `schema=1`、`version`、`permitSha256`。按严格的三段十进制版本定位同目录下 `<version>/permit.json`，校验其原字节 |
| `permit.json` 来源和目标 | `releaseSha`、`adapterSha`、`lockSha256`、`name`、`version`、`registry`、`access`、`tag`。分别比对 R、A、原锁、生产库和固定目标 |
| 同一许可的产物与授权 | `prepareRunId`、`prepareAttempt`、`artifactId`、`tarSha256`、`integrity`、`indexSha256`、`checksSha256`、`acceptanceSha256`、`stageRunId`。仅授权这一运行第一次尝试，不能由 dispatch 参数、产物或待审件改写 |
| 同目录公开验收文件 | `index.json` 为冻结清单原件，含来源、目标、实包清单、大小与逐件摘要。`checks.json` 含两提交、两摘要、工具、组件用例及六个唯一的版本/模式组合、结果和锁摘要。`acceptance.json` 含两提交、两摘要、两代代表性应用试装及恢复验证的版本、范围、结论、限制和复核日期。只收脱敏汇总，不上传应用源码、原始日志或账号 |

Git SHA 用 40 位小写十六进制，SHA-256 用 64 位小写十六进制，SRI 使用 sha512，运行及产物 ID 用正整数十进制串。严格校验结构、重复键、版本、结果枚举和文件集合。必验项仅接受 `passed`，其余状态区分 `failed`、`blocked`、`not-run`。公开附件从同一 P 的固定 Git 路径取普通文件，按许可逐项验摘要和内容，缺失、跳过必验项、失败或互相矛盾均阻断。代表性验收真实性由登记审核负责，机器核对绑定与完整性。首次失败和范围外限制单列。

### 4. 只在授权运行暂存

- **上线依赖**。每批复核组件仓 [GitHub Environment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) `npm-stage` 的 master 分支限制、必需审核人和禁止绕过，以及两仓主线保护。npm 包按 [Trusted Publishing](https://docs.npmjs.com/trusted-publishers/) 精确绑定 `dusdong`、`abp-ng2-module`、`npm-release.yml`、`npm-stage`，仅允许暂存，关闭直接发布与 dist-tag 管理。启用前由维护者核实各项，缺项保持禁用。不得以 `whoami`、空环境、离线模拟或公开查询证明 OIDC 有效。
- **无占位**。按 [Staged Publishing](https://docs.npmjs.com/staged-publishing/) 使用 Node ≥22.14.0、npm ≥11.15.0。首次对不存在的包暂存可能公开 `0.0.0-stage`。预检和写入前均匿名确认既有 13.1.0 与首发冻结摘要相符、当前目标包可公开读取、待发版本高于已公开稳定版且未占用。空包、仅占位、404、异常响应、降级、预发布及目标已存在都不能写入。
- **人工核对**。据 [npm stage](https://docs.npmjs.com/cli/v11/commands/npm-stage/)，OIDC 暂存身份不能列出或下载待审件。环境审核人核实 P、对应运行、实际 npm 权限，使用维护者会话核对待审列表与历史未决尝试。存在待审或状态不明就不放行。暂存与其他人工操作须协调，审批前再次查版本，避免将 latest 指向旧版。
- **单次写入**。在 stage 模式下按包名设置固定[并发组](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)，不取消运行中的暂存。保护环境放行后重新解析发行仓 main 为 P，核实许可绑定本次 run ID 且 `run_attempt=1`。同一 P 不能被新 dispatch 复用。记录实际 P 和运行链接供 verify 取用。若环境等待中主线或产物变化，重新核对，不一致即停。对未知结果不得签发新许可。
- **最小作业**。只有暂存 job 增加 `id-token: write`。使用经审查的 A 内校验器和固定 CLI，P 与产物仅作数据。按 ID 重新核对并下载同一产物到空目录，拒绝额外成员、链接、越界、过期及内容差异。无共享缓存、npm token、项目 npmrc、业务依赖安装或产物脚本执行。清洁目录仅调用一次 `npm stage publish ./candidate.tgz --registry=https://registry.npmjs.org/ --access=public --tag=latest --ignore-scripts --fetch-retries=0 --json`。核对 CLI 结果、包身份、完整性与 stage ID，脱敏留存。缺回执或异常退出记结果未知，不自动重试。

### 5. 人工批准与独立验证

维护者按 stage ID 查发布者、目标和不可变标签，下载待审件，比对 SHA-256、SRI 和清单。取得具体公开授权后，由本人在 npm 使用 2FA 批准并记录结果。工作流不接收验证码，不执行 approve、reject 或标签管理。选择显式 `verify(P)`，不让托管机等待 npm 审批或依赖外部回调。

匿名读取包元数据和指定版本，核验名称、版本、公开可见、latest、依赖及 peer、预期 npmjs URL、`dist.integrity` 和下载件 SHA-256。以 P 保存的原始清单和 R、A 复核下载字节，不重制或重签。即使 CI 产物过期仍能只读复验。不能用常量 public 代替实际匿名访问证据。

两轮均复用[六组消费](../../../docs/maintenance/npm-consumer.md)，覆盖 21.2.4、22.0.0、22.3.3 × direct、alias。隔离模式复用回环服务，公开模式只允许 npmjs 提供适配器，不启动回环 registry，不从文件、旧缓存或镜像取件。逐组使用新目录和缓存，按精确版本或 `npm:@du-abp/abp-ng2-module@<version>` 生成锁并严格执行 npm ci、npm ls，保留最小消费库的 `^13.0.0` peer。核验锁、依赖闭包、归档六件、唯一类与实例、资源、类型、生产链接和 Chrome 实收。每组覆盖正常、普通及 Blob 错误和四种续期路径，超时算失败。仅 22.3.3 沿用已验 WASM 覆盖。

### 6. 分开判定当批和历史版本（待实现）

[批次工具](../../../eng/npm_batch.py)的 `execute` 对首发 `historical` 和后续 `verify` 都调用 `public`，再用[同一 readback](../../../eng/npm_candidate.py)核对两份元数据。仅模拟调高 `latest` 即报“latest 标签不符”，精确版本尚未进入消费。直接移除断言会漏掉当批错标。

保留 `verify P OUT`、独立 `readback` 和原 `historical` 默认行为。拟在本地批次工具内复用同一套原件检查，仅以下两个显式历史入口单独判定标签。工作流仍只接受原三种模式，正式验证不得切换或自动降级。

- 首发在原 `historical FIRST_R FROZEN T I OUT` 后显式加 `--allow-newer-latest`。从含新入口的固定工具提交运行并另记其 SHA。首发制包提交 `52cb4406` 没有批次工具。按[首发登记](../../../docs/maintenance/npm-13.1.0.md#固定输入和归档)固定 FIRST_R、gitlink、原锁和外部双摘要，逐字节核对原冻结归档与清单。首发没有 P。
- 后续拟用 `historical-permit P OUT`。同 `verify` 在原 R、A 检出中按 `source → records → validate_permit` 核验历史 P 的五件记录、提交关系、锁及全部绑定，再用原 R 工具及夹具复验。不可改用最新 main 的许可或 P 的脚本。旧 R 若无此命令，只能保留原严格结果并注明工具限制，禁止覆盖旧工具或重签原件。

历史模式记录目标、实读 `latest`、相等与否、回读和六组结果。只接受相等，或标签指向同包版本表内身份一致、公开且非占位的更高稳定版，按三段数字比较。缺失、格式异常、倒退或无法核实均非零退出。两种模式都按目标精确版本核对三次匿名 GET、访问范围、两份元数据中的包身份、依赖、peer、可选依赖和 peer 元数据、固定 URL、SRI、SHA-256 与完整来源清单。任何一项失败都不得进入消费。历史通过仅表示该版本仍可消费，不能补记当批通过或更改标签。

### 7. 按尝试保留脱敏结果（待实现）

[组件调度脚本](../../../abp-ng2-module/scripts/npm_release.py)把准备和验证的工作目录分别放在运行器临时目录的 `candidate.work` 与 `verified`。[工作流](../../../abp-ng2-module/.github/workflows/npm-release.yml)只上传成功的 `candidate`。批次工具通常在 `finally` 写 `report.json` 并打印，早退或强制终止时可能没有报告。原始命令、路径与异常文本不适合直接公开。

- 复用现有只读 check 作业，在 prepare 和 verify 结束时（含失败）从已核对字段生成一个脱敏 JSON，显式上传该文件，产物名拟为 `npm-evidence-<mode>-<run_id>-<run_attempt>`，禁覆盖。成功的 prepare 另交原三件，沿用原候选名与精确成员检查。证据不进入候选、许可目录或暂存输入。stage 仅沿用运行摘要和脱敏待审回执，写入作业不新增上传步骤或权限。
- 记录仓库、工作流 SHA、模式、运行与尝试、输入 R 或 P、实核 R/A/P、包版本、锁与归档和清单摘要、SRI、工具版本及阶段结果。verify 另记匿名状态、实读标签和下载比对。逐组列 Angular、导入方式、锁摘要、步骤名及退出码、结果、首个失败阶段和原因类别。超时无退出码，未取得字段标明缺失，不把未执行当通过。仅取固定枚举及格式校验后的值。拒绝原始命令、错误文本、凭据、环境、签名地址、原响应、下载件、缓存、应用材料、完整日志及整目录，托管输出同样脱敏。
- 取证与原步骤分别判定，原步骤失败仍须失败。报告缺失或上传失败时作业不得报成功，禁止用该次 prepare 进入暂存。取消时尽力保存，未产出、上传失败或作业中断均查运行终态，单列缺口。维护者在过期前按 ID 下载，核对运行、尝试、提交、产物归属、有效期、摘要与内容，将已验脱敏文件和运行链接、产物 ID、摘要、到期时间按尝试随批保存。缺证、错配或过期且无已验副本不得确认该次完整通过。按原输入另做只读复核，首轮结论保留。已发布件可据 P 重验，历史复核不能恢复旧运行证据。

## Risks / Trade-offs

并发组不能锁住 npm 站外操作，公开查询也看不到暂存。单次许可、环境复核和人工下载各有独立作用。超时、取消、回执不全或审批中断先查公开源和待审记录。已暂存同件只续审，已公开同件只复验，冲突或无法查证即停。确证未写入且无待审后方可重新授权新运行，禁止重跑写入作业。暂存前候选过期且确认未写入时废止该候选，新批独立制备和验收。仅验证证据过期不触发重制。

## Migration Plan

按[任务顺序](tasks.md)先完成本地回归，再按授权交付组件并由发行仓固定新工具与指针。仅暂存配置已核对，真实发行前复核保护规则、信任范围和[两天有效期风险](../../../docs/maintenance/npm-package-release.md#后续版本的受控流程)。过期时关闭开关，按授权重建并回读，不为保活发空版本。首次获准的后续真实版本才验证 OIDC 与 2FA 全链。回退时停用暂存入口，按授权撤销信任，保留回执及只读核验。若新复核或留证功能异常，暂停后续暂存，按原严格命令只读查证，保留失败和缺证状态。消费者按上次已验清单、锁和资源恢复，Angular 22 不使用仅声明 21 的上游版。已公开内容须用新版本修正。
