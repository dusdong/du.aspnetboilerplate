# 隔离计划与冻结范围复核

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
