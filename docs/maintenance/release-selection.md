# 版本选择与冻结范围复核

## 第三版单主包

[新批 NuGet 规则](nuget-batch-policy.md)只适用于显式采用新契约、尚未冻结的新版本。发行仓 [release_version.py](../../eng/release_version.py) 接入选件和本地冻结。一次调用只处理一组明确来源。原批、修订和旧隔离演练仍用[原读者](#原主符隔离接口)。

1. 在可信环境先核发行仓、生产仓和工具字节，再导入工具。只读根 `source, baseline, feed` 及来源核对方法见下文。用 [release_topology.project_tables](../../eng/release_topology.py) 的 `main=True`、受控工程映射、完整目标版本表和适用的拓扑登记生成两表供复核。不使用计划自带的摘要作为批准。范围、锁、基线验收及其适用性、工具清单均须独立确认。
2. 由调用方按角色提供原始字节及独立 SHA-256，使用 `release_contract.encode` 的规范编码。七个旧角色的文档版本仍为 1。静态映射使用 `topology=2`，已发组合可显式采用[真实工程求值登记](#已发组合的工程求值登记)的第 3 版。显式调用 `plan_main`，策略 `symbols="in-package"`，`requiredChecks` 包含 `archives, consumption, in-package, signature, source`。策略单目标与请求一致，只接受 `isolated` 或 `https://api.nuget.org/v3/index.json`。此处只绑定目标，绝不联网。工具至少覆盖 `release_version.TOOLS`。
3. [拓扑算法](../../eng/release_topology.py)分别验证基线归档声明、工程引用和目标图。首发须登记且明确请求，增删直接边须登记变化并换版，沿精确边递归联动。只接受可解释的直接引用、固定锁和已登记消费场景。遗漏旧包、漏边、环、未批准的变更、未覆盖联动、同版输入漂移或探针不符均停止。第三版计划的 `upload` 只含新制主包，直接前置仍列复用键。依赖先行，同层按 ID 忽略大小写排序。场景闭包见 `consumption`，只验件和范围外件分别见 `reuse`、`excluded`。无变化时不制备。
4. 确认计划后按[第三版交接](release-contract.md#第三版冻结接口)独占制备。清单只含签前依据，冻结摘要、候选核准、执行授权及进度分存。复用已登记原件前重算全部绑定，不能从最近目录猜测或覆盖旧件。

### 后续版本的基线

基线描述和冻结清单是两份不同用途的材料。原双归档描述仍从已验原件读取，主符均按旧证据查验。若有第三版既存件，独立登记一份 `baseline/manifest.json`，顶层为 `schemaVersion=3, inputs, packages`。只引用原件，不更新历史依据。

- `inputs.files` 按仓列共享输入清单，`inputs.binaries` 按 ID 登记程序集身份和资源等检查依据，`inputs.external` 仍为已验离线锁。各版共享输入须与原冻结投影相符。
- `packages` 按 ID 登记 `delivery, baseCommit, repository, version, dependencies, nupkg`。归档引用为 `path, bytes, sha256`，依赖为 ID 到范围的映射。原双包用 `delivery="independent"` 再列 `snupkg`。新主包用 `delivery="in-package"` 再列 `frozenSha256`，按 `frozen/<摘要>.json` 复读原冻结清单，核同一目标、工程、生产来源、版本、声明和签前件，冷验再核主包内符号。每件指向实际制备它的批次。验收登记 `policy.acceptanceSha256` 另核适用性，隔离证据不得充当公开同物证明。
### 已发组合的工程求值登记

这个入口覆盖生产提交、工程依赖结构和外部锁不变的版本调整。沿用 `release_topology.project_tables(..., main=True)` 和 `release_version.plan_main`。只读计划不会启动 MSBuild、还原或写入。工程新增、改边和其他锁须另行核准，不得把旧求值结果用于变化后的输入。第二版静态映射仍按[原约定](#依赖结构变化的边界)处理首发和改边。

1. 从独立登记的 Git 对象导出生产工程及共享输入。在导出目录用原制备开关、固定 SDK 与目标文件执行 `dotnet msbuild`，读取 `-getProperty:MSBuildProjectName,AssemblyName,RootNamespace,PackageId,PackageVersion,TargetFramework,TargetFrameworks,RepositoryCommit,RepositoryUrl -getItem:ProjectReference,PackageReference`。保留原始输出和命令。含本机路径的求值原件只在本机留存。切勿把包内声明改写成求值结果。
2. 以 `topology.schemaVersion=3` 登记 `firstRelease=[]`、`changes=[]`、`checksumsSha256` 和逐仓 `productionReleases`。逐包 `projects` 条目含 `repository, project, assemblyName, rootNamespace, frameworks, releaseLine, evaluationSha256`。每包按自身目标版本线核查。当前每包限一个实际 TFM，组合允许不同 TFM。`probes` 按 ID 登记 `consumer`，说明须作消费验证。只读选件的工具至少覆盖 `release_version.EVALUATED_TOOLS`。制备前应在生成计划时就登记[完整工具集](#求值组合的制备与独立复读)。
3. 使用 `source.gitlinks` 和 `source.productionCommits` 记录各生产指针，逐一对照 `productionReleases` 中相应发行仓提交的 gitlink 和仓库地址。`source.releaseCommit` 对应生产清单，执行提交和当前检出另核。复用引擎须取其原生产来源。版本投影的 `inputSha256` 绑定生产提交、工程、求值与锁。
4. 在独立的 `baseline` 根按下表放置原件副本。工具读取有效清单和原件，核签前后除仓库签名以外的成员、DLL、nuspec、实际工程及还原图。已签复用件核整包相同。签名信任沿用独立核准的原验收范围，本步没有重新验签。对照求值、声明及锁时，只有还原记录明确列出裁剪范围且版本在范围内的外部包可以省略。原独立符号和例外不进入基线主包投影，`delivery="independent"` 仅指旧交付布局。

| 基线相对位置 | 原件用途 |
| --- | --- |
| `manifest.json`、有修订时的 `parent.json` | 有效冻结及其母本，核指定修订和其他包不变 |
| `acceptance.json`、`assets.json`、`checksums.txt` | 公开消费报告、对应的 `project.assets.json` 及正式校验附件，分别按策略、报告和拓扑独立核摘要 |
| `evaluated/<ID>.json` | 固定生产工程的 MSBuild 求值 |
| `original/feed/<ID>.<版本>.nupkg`、`feed/<ID>.<版本>.nupkg` | 原清单所指主包及签后归档，基线复用和回退使用后者 |

2027-01-01，CPython 3.12.14、SDK 10.0.405，按[选件矩阵](../../openspec/changes/archive/2027-01-01-extend-main-package-release/design.md#1-先复核生产输入再计算变化)复核 27 份签后主包、40 条精确边。经典仓 25 包指向 `9ef84628b`，集合指向 `90e6ec340`，已签引擎指向 `c83883c94`。观测取有效修订。原四探针只匹配 4 个程序集，首次检查在 `topology.probes` 阻断。工程求值复核 SDK 对核心 5 项引用的裁剪，签后消费中也有仅适用于较高目标的裁剪。以下使用隔离目标，选择联动包作为消费入口，空计划仅以核心为入口。

| 发起变化 | 新制 | 复用 | 排除 |
| --- | ---: | ---: | ---: |
| 无 | 0 | 1 | 26 |
| 日志、观测各自单独换版 | 各 1 | 各 1 | 各 25 |
| ZeroCore | 5 | 6 | 16 |
| EntityFramework.Common | 5 | 11 | 11 |
| AspNetCore | 6 | 12 | 9 |
| 核心 | 25 | 2 | 0 |

这些数字仅用于回归。缺版本会列出失效引用与下游，缺场景、错来源、漏边、错锁或混入原禁发件均阻断。空计划确认后不制备。原四探针制备及实测范围见[主包候选](release-candidate.md#第三版主包候选)与 [P7.1](../../openspec/changes/archive/2026-12-31-define-dual-release-paths/tasks.md#p71-开发验收)。

### 求值组合的制备与独立复读

首次接入须独立审查上述生产来源、基线验收、工具、求值及锁。普通换版可从已确认的空计划生成新输入。保留原始八角色和 `plan`，原 `request.versions` 为空，`scenarios.entries` 只有 `consumer`。在受信环境另核 [release_intent.py](../../eng/release_intent.py)，执行以下只读调用。例中版本仅供隔离，三组必须各自从原计划开始。

```python
from release_intent import project

# seed 与 pins 含已独立核准的九个角色，调用方另核新输入并计算各自摘要。
delta = project(seed, pins, roots=roots, requested=["Du.Abp"], versions=["10.6.31", "0.2.31"])
```

`delta` 只替换 `request, scenarios, versions`。去掉旧 `plan`，把新八角色及其独立摘要交给 `plan_main`。每条受影响的版本线各填一个版本。日志单独用 `Du.Abp.Castle.Log4Net` 和 `10.6.31`，观测单独用 `Du.Abp.OpenTelemetry` 和 `0.2.31`。复核[分组结果](release-symbols.md#三组独立换版)及计划后，另存新计划和确认值，不继承任何许可。

1. 在核准的工具环境用 `release_version.main_tools()` 取得必需路径。它合并 `EVALUATED_TOOLS`、`release_prepare.PACK_TOOLS`、`release_scenarios.SCENARIO_TOOLS` 和 `FREEZE_TOOLS`。独立固定每一项的原始字节摘要，包括[行为和断点登记](../../eng/release-probe/scenarios.json)、模板、探针片段和[驱动锁](../../eng/release-probe/driver-lock.json)。工具变化需另建计划，旧工具按原登记复读。
2. 使用原来的三个只读根。保持 `feed/external-lock.json` 和 `feed/external/` 不变。按 `release_scenarios.drivers(source, targets, external)` 的追加锁把测试驱动放在 `feed/drivers/<小写文件名>`，其中 `targets` 来自 `select(plan)`，`external` 是制包锁。只复制命中且摘要相同的驱动到独立消费源。日志无需追加，观测需内存作业驱动，整线还需 SQLite 及其核心包，SQL Server 从制包锁取件。驱动只供探针，不能加入受控发行件或更改产品依赖。
3. 以 `plan_main` 产生计划。确认后用 `prepare_main(inputs, pins, roots=roots, work=work, confirm_plan=pins["plan"])`。缺必需工具或已登记的行为与断点组合时，在建立制备目录前停止。当前登记支持日志、观测和整线。表中 ZeroCore、EntityFramework.Common、AspNetCore 的独立子组合仅验证选件。新增普通组件可按受信数据登记已有行为和实际断点，新增行为须另补探针及测试。
4. [制备器](../../eng/release_pack.py)从生产 Git 对象导出，按拓扑顺序每个新件只打包一次。[独立预检](../../eng/release_freeze.py)复读实际包、制备图、材料及工程身份。按原包核对文件型或 MIT 表达式许可、署名、图标和附属材料，以旧版签后 DLL 严格比较 API，按 TFM 复核 DLL、Portable PDB、嵌源和 Source Link。复用件限于已验原物，保留原调试限制。
5. `work/verify/evidence/preflight.json` 的 `checks.coverage` 按目标列出适用行为和新件断点位置。新件的 `checks.packages[ID].targets` 绑定检查器原件和归档字节。复用件的 `dllSha256`、`acceptanceSha256` 标识原 DLL 和验收依据。断点登记只证明存在匹配源文档，真实调试命中另验。检查器原件位于 `work/verify/inspection/logs/`。
6. `consumption.candidate`、`explicit`、`rollback` 分别以独立空缓存执行默认、显式复制调试文件和旧组合回退。每个 `graph` 节点核归档、来源、依赖和运行清单，来源分 `feed`、`external`、`drivers`。SDK 裁剪映射依赖须有还原规格、保留边和实物依据，运行清单缺少共享框架消解的资产须核对应冲突记录。三次均核对缓存、输出和进程实际加载的 DLL，并按适用场景调用。每个模式保留探针、完整 `runtime.json`、命令及日志。清单绑定原始回执摘要，避免把含小数的行为原件改写成冻结协议的数据。
7. 登记独立核准的 `candidate, evidence, manifest` 摘要后，向 `prepare_main` 传入这三个 `existing` 值可只读重入。`check_main` 使用原三根及 `candidate=work/candidate`、`evidence=work/verify`，对照全部角色和现场原件复读。托管作业的 `read_main` 只需受信工具、冻结清单原字节、独立摘要及新制主包的 `feed/`，不用上传复用件、消费缓存或源码目录。另核执行提交、各仓生产指针及权限。

2027-01-01，在 macOS ARM64 隔离目标上用 SDK 10.0.405 和 CPython 3.12.14 经上述入口制备观测叶包。新主包 58,444 字节，包内 PDB 未压缩 40,888 字节，8 份嵌源记录含跨工程共享的 `OtlpSettings.cs`。默认、显式和回退各冷还原 52 包，分别实载两个受控程序集，均捕获一个作业跨度。默认未复制 PDB，显式复制与包内摘要相同，回退恢复原修订版本。冻结重入与仅提供新件的离机复读通过。本项没有测断点命中、远端取件、签后验收或实际发送。

## 原主符隔离接口

[接口 v1](release-contract.md) 的 P2.2 只读实现位于 [release_selection.py](../../eng/release_selection.py)。此阶段仅接受离线隔离目标。计划中的 `upload` 表示拟发顺序，不授予写入许可。后续见[候选与验收](release-candidate.md)、[日常进度](release-daily.md)和[单件恢复](release-recovery.md)。原批保留[原流程](dual-release-paths.md)。

## 提供输入

维护者只选目标版本、比较基线及场景。下面的请求把末端组件从已验版本升到补丁版本。

```json
{
  "schemaVersion": 1,
  "product": "Du.Sample.Base",
  "releaseLine": "1.2",
  "baselineId": "sample",
  "target": "isolated",
  "versions": {"Du.Sample.Leaf": "1.2.1"},
  "scenarios": ["consumer"]
}
```

调用方按独立登记取得七份原件、各自原字节 SHA-256、三个绝对且互不包含的目录。禁止把输入随附的值或现场算出的摘要当成批准。先按已登记的工具文件核对实际导入来源。目录只通过 `roots` 传入。

- `source` 指向加载工具的发行仓。来源登记将生产发行仓提交 `releaseCommit` 与执行仓 `executionCommit` 分列。此阶段仅支持两提交中受控仓的 gitlink、`productionCommits` 与检出 HEAD 一致的组合。仓库短名对应组件目录，策略 URL 须与两提交的 `.gitmodules` 一致。生产文件按 Git 对象读取。
- `baseline` 指向含 `manifest.json` 的已验签前基线。先独立取得原始清单摘要、验收记录摘要和已验范围。当前[投影读者](../../eng/release_mapping.py)读取 `inputs.base/files/external` 和 `packages` 字典，核选中行的原始主符摘要、长度、来源和各自 nuspec。只支持工程可直接判定的单目标、既有包、独立符号和不变的外部依赖锁。原格式的历史例外不会传入新计划。
- `feed` 指向包含 `external-lock.json` 和 `external/` 的离线材料目录。`source.lockSha256` 对应锁的原字节，`feedSha256` 对应实际文件名到摘要映射按 `release_contract.encode` 编码的 SHA-256。逐件核对内容、锁内集合及基线登记。
- `toolchain.tools` 从独立工具登记取得，键相对发行仓，至少含 `eng/release_contract.py`、`eng/release_mapping.py`、`eng/release_selection.py`。本步实核工具字节与 Python 版本。.NET、OpenSpec 版本在计划中仅核登记格式，使用时另核实际版本。
- `policy` 由独立登记限定 `policyId, product, releaseLine, targets=["isolated"], repositories, packageIds, acceptanceSha256, symbols="independent", requiredScenarios, trust="offline-pinned", maxEvidenceAgeSeconds, requiredChecks`。仓库映射的值是 HTTPS Git 地址。`acceptanceSha256` 引用已审的基线验收记录，由登记方确认适用性。强制检查为 `source, archives, symbols, signature, consumption`。时效为正整数秒，涉及当前时刻的查证须另做，计划不会签发时效证明。
- `scenarios.entries` 使用已登记的 `consumer`，含入口包 ID 列表 `packages`、单个 `framework` 和 `restore, build, load, invoke` 四项断言 `assertions`。实际消费及宿主覆盖在验收阶段核实。

## 准备版本表与复核

`projects` 由生产映射提供，每个 ID 对应仓目录名和仓内工程相对路径。完整 `targets` 来自当批版本表，含保持原版的条目。下例在发行仓 `eng` 模块路径下使用。先提取两份待复核投影，独立登记后再按原字节交接。

```python
from release_mapping import project_tables
from release_selection import plan

baseline, versions = project_tables(
    roots=roots, source=source, policy=policy, baseline_id=baseline_id,
    manifest_sha256=manifest_sha256, projects=projects, targets=targets,
)
# inputs 和 pins 由调用方按独立登记提供。这里不从上述投影自动生成批准值。
report = plan(inputs, pins, roots=roots)
```

两表按 `packages` 列出 `packageId, version, repository, project, assemblyName, rootNamespace, frameworks, dependencies, inputSha256`。输入摘要绑定工程所在 Git 树、基线登记的共享文件树条目和锁摘要。清单对照另含 `baselineId, manifestSha256`，逐包另列 `sourceCommit, acceptanceSha256, main, symbols`。两种归档引用各含 `path, bytes, sha256`。依赖逐条记录 `tfm, id, range, include, exclude`，缺省筛选用空字符串。准备函数从基线实际声明按目标表替换受控精确范围。换锁、变更依赖结构或新增映射需先另验来源，本步不推测新边。

包版本支持规范三段数字及 `-preview.N`。依赖先行，同层按包 ID 忽略大小写排序。主包前置按精确依赖，符号仅以前一同版主包为前置，二者各保留声明。请求变更或精确前置换版才允许升版。精确联动缺版本、同版输入漂移、未覆盖变更、丢边、环或多余换版均停止。场景入口的正向闭包内未变的主符归入 `reuse`，闭包外列为 `excluded`。无变化时 `upload=[]`、`checks.emptyReason="unchanged"`。

## 依赖结构变化的边界

第一版仍要求新旧受控依赖集合相同，已验基线覆盖原集合。核心换版带动下游只证明精确版本传播。第二版须显式使用 [release_topology](../../eng/release_topology.py) 的同名入口。七个原角色沿用原格式，独立登记新增的 `topology` 原字节及摘要、工具自身及所需依赖。`topology` 和计划使用 `schemaVersion=2`，不得把新版计划交给旧版制备或把原版许可移入新版。

下例以三包隔离基线加上第四包。首发只相对于已核的隔离范围，不代表公开源不存在该包。此处没有变更旧包的直接引用。

```json
{
  "schemaVersion": 2,
  "firstRelease": ["Du.Abp.EntityFramework.Common"],
  "changes": [],
  "probes": {
    "Du.Abp": "uow",
    "Du.Abp.Castle.Log4Net": "log4net",
    "Du.Abp.AspNetCore.SignalR": "signalr",
    "Du.Abp.EntityFramework.Common": "dbcontext-matcher"
  }
}
```

- `project_tables` 另传 `topology=topology`。策略包集合扣除首发即为原清单的完整包集合。每个旧项目的受控引用必须与旧主符实物一致，首发不得伪造历史主符。新图从已核目标 Git 工程读取。仅解释静态直接引用及既有候选开关，拒绝缺映射、环、未核条件、外部声明变化和首发引入外部包。探针按已核程序集、根命名空间匹配，禁止输入指定执行代码。
- 已有包增删受控前置时，`changes` 逐包列 `packageId, added, removed`，按 ID 排序，空侧用空数组。只列真实变化，直接与新旧图的差集对照。首发和改边须明确请求，旧包必须升版。按新图为所有受影响的下游提供精确新版本，计划 `topology.propagated` 列出各包直接受哪些前置换版影响。
- `plan`、`confirmed_plan` 和 `check_frozen_scope` 仍逐次复核。选件通过只给出范围。冷还原、主符、实载及适用场景另按[跨版本验收](dual-release-paths.md#跨版本复用的验收条件)核实。

在发行仓执行 `python3 -B -m unittest discover -s eng/tests -p test_release_topology.py -v`。增删边和多层传播使用模拟 Git 与合成实物，在测试内登记样本探针，不扩展实际执行器的探针集合。

## 确认与冻结

`confirmed_plan(inputs, pins, roots=roots)` 另收独立确认的 `plan`，重算并逐字节核对。制备阶段可直接复用。冻结范围复核用 `check_frozen_scope`，另加 `candidate`、`manifest` 和独立候选根 `roots["candidate"]`。

- 候选列 `batchId, planSha256, packages, evidence`，其中 `evidence` 为制备证据摘要。行顺序为拟发后接复用。包键之外列 `sourceRole`（`build`、`reuse`）、`path, bytes, sha256`。新符号另含 `pdb`。
- 清单 v2 仅列拟发件。`source` 叠加计划及候选摘要，`sourcePolicy` 绑定目标及仓库，`policies` 引用策略 ID、摘要与符号决定。行内 `predecessor` 是上一件的包键，`prerequisites` 是发行前置，`mainPackage` 是符号的同版主包键。保留初值 `PLANNED` 与证据占位。复核拒绝冒用授权、调序、替换同版候选或混入复用件。PDB 和证据引用在本步只核结构与绑定，内容实测另验。

在发行仓执行 `python3 -B -m unittest discover -s eng/tests -p test_release_selection.py -v`。见[脱敏样本](../../eng/tests/test_release_selection.py)的 `sample`、`frozen` 与只读用例。样本使用合成归档、模拟 Git 对象和测试登记。计划及冻结范围调用真实读者。其余视图仅演示在缺能力时零写入阻断，实际入口按各阶段另验。
