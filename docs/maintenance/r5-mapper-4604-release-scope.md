# R5 AutoMapper #4604 发行范围评估

**2026-12-05 发行前评估。** 当时建议优先准备独立引擎发行。本地 `Du.AutoMapper [14.0.2-local.1]` 已在独立消费者验证修复及旧闭包回退，正式待发产物最少为一份主包和一份符号包。公开 Collection 和两版经典 ABP 适配器仍精确锁定 `14.0.1`，评估时没有已确认需要联动的实际采用方。固定模板和 SimpleTaskSystem 的六个历史入口继续按各自已验的业务配置判断。公开审查基线为 `v10.5.4`，当时的发行范围和稳定版号待维护者决定。[候选实包与回退](r5-mapper-4604-patch-plan.md#2026-12-05-本地候选验收) · [六入口决定与后续条件](r5-public-patch-review.md#承接方与补丁验收) · [评估归档](../../openspec/changes/archive/2026-12-05-assess-r5-mapper-patch-release-scope/tasks.md)

2026-12-05，维护者按本评估选择仅覆盖直接引用引擎的消费者，`Du.AutoMapper 14.0.2` 完成本地待发验收。12 月 6 日该版本已公开，归档随主仓 `f2b01620` 交付。[签后安装与回退](r5-mapper-4604-release-notes.md) · [实际稳定归档与适用范围](r5-mapper-4604-standalone-release-plan.md)

## 各入口能取得什么

四个入口均以唯一的直接包引用还原 `net10.0`，在 macOS ARM64、SDK `10.0.404`、实际运行时 `10.0.15` 上验收。下表中的每个引擎在对应 Release 进程的 `Default` 上下文仅加载一次，实载的 `AutoMapper.dll` 与所选 `lib/net8.0` 包成员及 Release 输出字节一致。

| 消费者精确引用 | nuspec 约束与实际包图 | 唯一实载 `AutoMapper.dll` 的 SHA-256 | 业务与回退覆盖 |
| --- | --- | --- | --- |
| `Du.AutoMapper [14.0.2-local.1]` | 4 包。候选引擎仅从登记的本地源取得。引擎 nuspec 声明 `Microsoft.Extensions.Options 8.0.0`，该依赖及其引入的 `Microsoft.Extensions.DependencyInjection.Abstractions`、`Microsoft.Extensions.Primitives` 均从 nuget.org 解析到 `8.0.0`。 | `516efdfb87ca759d208fe7c1dee2ceec708dc4011e14f39cd53ea3ff0ae719dc` | #4604 两例均产生目的实例，同一 Mapper 返回 `1` 和 `null`。可启动旧配置下，公开基线、候选及恢复完整公开旧闭包均原地更新并读回同一订单 `4604 / 2 / dispatch-confirmed`。退回 `14.0.1` 后重新启用 #4604，两例均在构造配置时抛出 `System.ArgumentException`。 |
| `Du.AutoMapper.Collection [11.0.1]` | 5 包，均来自 nuget.org。Collection 的 `net8.0` nuspec 精确依赖 `Du.AutoMapper [14.0.1]`，另外三包与直接引擎行相同。 | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` | 旧版按键更新通过。集合及匹配项引用保留，键 10 更新、20 移除、30 新增。候选 #4604 与候选回退未在此入口执行。 |
| `Du.Abp.AutoMapper [10.5.4]` | 30 包，均来自 nuget.org。适配器的 `net9.0` nuspec 精确依赖 `Du.Abp [10.5.4]`、`Du.AutoMapper.Collection [11.0.1]`、`Du.AutoMapper [14.0.1]`。内核选用 `net10.0` 资产。 | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` | 旧版 Castle 配置与对象映射服务、静态映射及按键更新通过。候选 #4604 与候选回退未在此入口执行。 |
| `Du.Abp.AutoMapper [10.5.2]` | 30 包，均来自 nuget.org。适配器的 `net9.0` nuspec 精确依赖 `Du.Abp [10.5.1]`、`Du.AutoMapper.Collection [11.0.1]`、`Du.AutoMapper [14.0.1]`。内核选用 `net10.0` 资产。 | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` | 同版旧闭包的 Castle 配置与对象映射服务、静态映射及按键更新通过。候选 #4604 与候选回退未在此入口执行。 |

两版适配器各解析 4 个维护包和同一组 26 个第三方包。例如，内核将 `Castle.Core` 解析为 `5.2.1`，`System.Diagnostics.EventLog` 解析为 `9.0.18`，`Microsoft.Extensions.Options` 解析为 `10.0.15`。两个适配器映射探针验证了相同的业务读数。各版 `Abp.AutoMapper.dll` 虽字节相同，但包版本、归档摘要和内核约束各自独立。

候选冻结清单 SHA-256 为 `23780212b9478d1fa2aca1400c7943e19476d4d1f2832159cc92e36b7b079eee`，主包 SHA-256 为 `6036418ac0603f7c7620c732f973f8b6584ac05907238fe0f33b0cd703c9d63a`。本机原件位于主仓 `.git/r5-4604-local-candidate/`。`B/candidate-manifest.json` 绑定候选，`C/final/{candidate,collection,adapter-current,adapter-historical}/` 逐入口保留 `project.assets.json`、nuspec、包归档、签后摘要和实载回执。旧闭包与回退分别见 `C/final/baseline/`、`C/final/rollback/`。固定模板及 SimpleTaskSystem 的六个历史入口沿用各自已验配置。[候选清单及回退](r5-mapper-4604-patch-plan.md#本机复跑与后续发行) · [六入口决定](r5-public-patch-review.md#2026-12-05-签后映射事件复审)

## 两版适配器的严格还原

两次均以适配器为唯一直接引用，使用 macOS 27.2.1 ARM64、SDK `10.0.404` 和目标 `net10.0`。每轮从独立空缓存，仅用 `https://api.nuget.org/v3/index.json`，启用 `DOTNET_NUGET_SIGNATURE_VERIFICATION=true`，并使用 `dotnet restore Consumer.csproj --configfile NuGet.Config --no-http-cache --force --disable-build-servers --verbosity normal`。两次均退出 1，各有 14 条 `NU3028` 警告和 14 条 `NU3037` 错误。

| 适配器 | 还原时间（2026-12-05 UTC） | 本机 `restore.out` 相对主仓 Git 目录的位置 | SHA-256 |
| --- | --- | --- | --- |
| `10.5.4` | 05:21:05.797–05:21:18.228 | `r5-4604-local-candidate/C/qualified/adapter-current/restore.out` | `81d3954095ae476eb414b62a9b72124632c846db42579dcf5a0664d7d3382e91` |
| `10.5.2` | 06:02:15.921–06:02:25.651 | `r5-4604-release-assessment/B/strict-10.5.2/restore.out` | `799769dbdb44c23a1fcf793a32739f5f17747773879531c1c199a68db0c48e30` |

下表每个版本均出现时间戳链 `ExplicitDistrust`（`NU3028`）及相应签名有效期届满（`NU3037`）。其中三个 Microsoft 或 System 包同时报告了作者主签名和仓库副署。诊断记录包含解析过程下载的版本，例如 `Castle.Core 4.4.0` 和 `5.1.0`、`System.Diagnostics.EventLog 6.0.0`。后续应用运行的完整图实际选择 `Castle.Core 5.2.1` 和 `System.Diagnostics.EventLog 9.0.18`。

| 第三方包 | `10.5.4` 诊断版本 | `10.5.2` 诊断版本 |
| --- | --- | --- |
| `Castle.Core` | `4.4.0`、`5.1.0` | `4.4.0`、`5.1.0` |
| `Castle.Core.AsyncInterceptor` | `2.1.0` | `2.1.0` |
| `Nito.AsyncEx.Context` | `5.1.2` | `5.1.2` |
| `Nito.AsyncEx.Coordination` | `5.1.2` | `5.1.2` |
| `Nito.AsyncEx.Tasks` | `5.1.2` | `5.1.2` |
| `Nito.Collections.Deque` | `1.1.1` | `1.1.1` |
| `Nito.Disposables` | `2.2.1` | `2.2.1` |
| `Microsoft.Extensions.DependencyModel` | `6.0.0` | `6.0.0` |
| `System.ComponentModel.Annotations` | `5.0.0` | `5.0.0` |
| `System.Diagnostics.EventLog` | `6.0.0` | `6.0.0` |

既有业务回执来自另外两轮空缓存还原，每轮仅在还原进程将 `DOTNET_NUGET_SIGNATURE_VERIFICATION` 设为 `false`。随后各自的 Release 新进程以 .NET `10.0.15` 运行，Castle 配置与对象映射服务、静态入口及按键集合更新均通过，集合读数均为键 10 更新、键 30 新增、键 20 移除。下列四包各自从 nuget.org 取得，逐件执行 `dotnet nuget verify --all` 均退出 0，验证的是 NuGet.org 仓库签名。归档 SHA-256 与登记的公开签后摘要一致，各维护 DLL 在相应进程的 `Default` 上下文唯一实载。

| 适配器入口 | 维护包及版本 | 来源与单包验签退出码 | 签后主包 SHA-256 | 实载 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| `10.5.4` | `Du.Abp.AutoMapper 10.5.4` | nuget.org / 0 | `d237423ed70cf28feeecba68a48b4130f7dbe16b61ee9fe00ac8c59d4746e661` | `82bb376e405ba42dbbe2bd7caab4590691a0374bb4e0772797cbf3e24cb95137` |
| `10.5.4` | `Du.Abp 10.5.4` | nuget.org / 0 | `e6792caa12a283b3e9d6bc595e852b4b6ebe65f2dd4e83b8bec696e3746bff19` | `0a022e3afeb761df0009356d29ed9c45cccb341eca5fe916f503ea999c47f02a` |
| `10.5.4` | `Du.AutoMapper.Collection 11.0.1` | nuget.org / 0 | `1a18668579da5051d6df46d7c7b00afd3186ab50a41df3bd5a91a64db2532004` | `0d942343005bb358f381fb9d09543a04d66affd7a90029cb4a8ef33ad457ca2e` |
| `10.5.4` | `Du.AutoMapper 14.0.1` | nuget.org / 0 | `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` |
| `10.5.2` | `Du.Abp.AutoMapper 10.5.2` | nuget.org / 0 | `0dff890160a7d7acfdea7a45fb642fdb8f753185810abd28f5c53599b33a660a` | `82bb376e405ba42dbbe2bd7caab4590691a0374bb4e0772797cbf3e24cb95137` |
| `10.5.2` | `Du.Abp 10.5.1` | nuget.org / 0 | `25f28a24f254242062dd2f3832137fc32c4196237a22e693afb987af578d3141` | `7219bacdd532dece0e64b5937bcac36a8e28d58f70620794364791b3612454c4` |
| `10.5.2` | `Du.AutoMapper.Collection 11.0.1` | nuget.org / 0 | `1a18668579da5051d6df46d7c7b00afd3186ab50a41df3bd5a91a64db2532004` | `0d942343005bb358f381fb9d09543a04d66affd7a90029cb4a8ef33ad457ca2e` |
| `10.5.2` | `Du.AutoMapper 14.0.1` | nuget.org / 0 | `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` |

严格还原失败适用于所列宿主和两组旧适配器输入。若采用联动包，仍须在目标宿主对新闭包验证严格还原。既有业务回执只用于对应的旧包组合。直接引擎候选和公开 Collection 分别在各自 4 包和 5 包闭包启用自动验签完成冷还原及运行。完整包图、实载、验证命令和签名日志可按主仓 Git 目录下 `r5-4604-release-assessment/B/handoff.md` 和 `evidence-index.json` 定位。[下游实测](r5-mapper-4604-patch-plan.md#实际解析与采用边界)

## 供维护者选择的发行路径

| 选择 | 可覆盖的消费者、启动条件与成本 |
| --- | --- |
| 只发引擎（建议优先准备） | 覆盖可以精确引用新 `Du.AutoMapper` 且包图允许选中它的直接消费者。维护者选定范围与版号后，制备一份主包和一份符号包，在目标宿主复验正式实物、签后冷还原和旧闭包回退。已有三个下游根包仍解析 `14.0.1`。 |
| 联动下游 | 有采用方明确要求从 Collection 或经典 ABP 适配器入口取得修复，并能提供消费提交、TFM／宿主、精确包图和业务基线时启动。需更新的最少包见下表。额外成本来自追溯精确反向依赖、每组包的冻结和签后核验，以及各目标入口的严格还原、业务和回退。 |
| 暂缓公开发行 | 适用于维护者决定等到明确采用需求，或目标宿主严格还原和可用回退仍缺证的路径。保留候选实物、源码来源、摘要及回退回执，暂无稳定制包和验收成本。直接消费者可在已验条件复跑本地候选，三个公开下游仍会使用 `14.0.1`。出现实际 #4604 配置需求、明确下游入口或足以解决目标宿主及回退缺口的新证据时重评。 |

### 各下游入口的最少变更

| 拟覆盖的入口 | 由已验 nuspec 确定的最少新包 | 需追溯的反向依赖 |
| --- | --- | --- |
| Collection `11.0.1` | 两个包 ID。新 `Du.AutoMapper` → 新 `Du.AutoMapper.Collection`，后者改为精确依赖新引擎。 | 顺着指向 `Du.AutoMapper [14.0.1]` 或 `Du.AutoMapper.Collection [11.0.1]` 的精确边，核对采用方的自有包及适配器。若接受范围仅为直接 Collection，适配器属于额外的发行范围。 |
| 当前适配器 `10.5.4` | 三个包 ID。新引擎 → 新 Collection → 新 `Du.Abp.AutoMapper`。新适配器同时精确指向新引擎和新 Collection。`Du.Abp [10.5.4]` 是当前可沿用的内核，须在新图核对。 | 当前 `v10.5.4` 的 13 个维护包中，指向旧引擎或旧 Collection 的精确边来自此表的映射包。固定模板与启用 `R5Sample` 的 SimpleTaskSystem 均由 Core 直接固定 `Du.Abp.AutoMapper [10.5.4]`。若纳入这些入口，需更新其直接引用，并继续核对采用方自有包是否锁定旧适配器、Collection 或引擎。 |
| 历史适配器 `10.5.2` | 三个包 ID。顺序同上，适配器以历史内核 `Du.Abp [10.5.1]` 为待验沿用输入。若同时支持两个精确内核约束，各自制备并验收适配器产物。 | 历史 `v10.5.2` 的模板由 Core 直接固定 `Du.Abp.AutoMapper [10.5.2]`。核对历史消费包和应用是否锁定同版适配器、旧 Collection、旧引擎或 `Du.Abp [10.5.1]`。改用当前内核是另一个消费组合，需核对整个应用闭包及业务。 |

沿所选根包的 nuspec 各目标组向外追溯每条精确反向依赖，直至应用直接引用。核对 `Directory.Packages.props`、项目文件、锁文件和实际 `project.assets.json`，登记需要重发的派生包、需更新引用的应用和可沿用的签后包。单独提高直接引擎版本会与旧下游的精确约束冲突。新闭包的包数和版本以实际还原为准。[精确闭包规范](../../openspec/specs/automapper-package-consumption/spec.md#requirement-补丁组合保留精确依赖与发行身份) · [当前 13 包签后依赖](r5-webhook-public-evidence/package-evidence.json) · [当前模板固定引用](r5-public-install.md#webhook-出站保护安装) · [历史适配器消费图](r5-public-mapping-behavior.md#实测输入与包身份)

### 实包验收与回退

- **目标宿主。** 每个声明支持的入口按其真实 TFM、运行时、包源和信任配置，在干净目录与独立空缓存启用签名验证。核对完整图、所选 TFM、部署输出以及唯一实载的映射 DLL。目标宿主严格还原须退出 0。若有第三方时间戳异常，保留版本、诊断和宿主证据，处理信任链或依赖后再验整图。逐件验签和采用其他还原设置的业务结果各自保留原条件。[两版适配器的严格还原](#两版适配器的严格还原)
- **修复和正常业务。** 独立引擎用同一配置、同一 Mapper 重跑两例，值为 `1` 和 `null`，并复验原地订单更新。Collection 在相同修复探针之外验证按键更新，保留集合及键 10 的原对象、更新键 10、移除键 20、只新增一个键 30。适配器先以适配器为唯一直接维护包引用启动，验证 Castle 的 `MapperConfiguration`、`IObjectMapper` 及静态入口，再跑 #4604、已有用户对象原地更新和按键集合。按采用方实际使用的关系型 Provider 实跑 `ProjectTo`，对账 SQL、参数、取列及物化值。历史 SQLite 对照中的用户 27、保留创建时间和角色引用、租户 6 过滤及投影 ID `12、13、11` 可作同探针对照；候选实测关系型结果待补。涉及真实应用根包时，再重跑声明覆盖的应用入口和业务读回。[公开映射业务基线](r5-public-mapping-behavior.md#逐项业务结果) · [业务探针](../../validation/automapper/README.md) · [源包复跑探针](../../eng/r5-mapper-nullable-runtime/README.md)
- **回退。** 用独立空缓存恢复该入口完整的公开旧闭包和可启动的旧配置，核对包图、归档及实载，在新进程读回同一份业务状态。独立引擎已实测读回订单 `4604 / 2 / dispatch-confirmed`。下游需保存切换前的包、配置及业务恢复点，并实跑自己选定的旧闭包、启动和同一业务键。旧引擎重新启用 #4604 仍会在构造映射配置时抛 `System.ArgumentException`。若应用必须依赖该配置，先有可验证的业务替代或可启动的恢复配置，再承诺回退。[直接引擎回退](r5-mapper-4604-patch-plan.md#回退与冻结入口) · [历史模板同库回退](r5-consumer-package-rollback.md)

### 正式制包与签后验证

1. **维护者决定范围。** 选定要支持的入口、各新包稳定版号及发行目标。AutoMapper 子仓负责核对可交付源码、运行 Release、ApiCompat 和定向映射回归，按选定版号制备主包和符号包。联动时 Collection、经典框架及派生包的维护者按依赖顺序制备各自归档。主仓维护方登记来源、生产 gitlink、各 TFM 的 nuspec、DLL／PDB、待发和沿用件及独立清单 SHA-256，并用正式待发产物完成上述消费和回退验收。[制包来源与候选验收](r5-mapper-4604-patch-plan.md#本机复跑与后续发行)
2. **发布方确认并执行新批次。** `.github/workflows/publish-r5-mapping.yml` 及 `eng/r5_oidc.py` 绑定 `v10.5.2` 的 tag 目标、工作流、固定归档和摘要。其同提交 OIDC 仅登录、草稿绑定和单件放行机制可作为入口参考。新批次先按实际范围准备或调整对应入口并核对 `main`、`nuget-r5`、发布权限、tag、草稿和清单。获相应授权后逐件上传，经公开核验的上游主包再放行下游，每份符号包在对应主包核验之后放行。[既有映射发行工作流](../../.github/workflows/publish-r5-mapping.yml) · [固定发行输入](../../eng/r5_oidc.py) · [公开发行规范](../../openspec/specs/public-package-release/spec.md)
3. **主仓维护方与采用方各自复验。** 匿名下载签后主包，核对 nuget.org 仓库签名、上传前后摘要和全部冻结成员，从公开符号服务读回 PDB 并对账调试标识和冻结 PDB。用普通克隆、仅 nuget.org 和独立空缓存，在声明支持的入口重跑严格还原、业务及回退，对账实际下载归档、编译资产、Release 输出及实载。发布方按实际通过的入口编制固定指南、发版说明和校验附件。采用方负责自己的提交、目标宿主、Provider、隔离库、配置和业务读回；现场切换由部署责任方接续。[签后消费规范](../../openspec/specs/public-package-release/spec.md#requirement-公开源消费结果决定发行完成状态) · [实际采用方准备记录](r5-site-runtime-migration.md#实际采用方的准备记录)

## 本地归档与 Git 交付

发行范围评估 4/4 已完成并本地归档，一项需求和三个场景已合入 `maintenance-release-review`。评估轮结束时累计待交付为主仓 44 项、AutoMapper 子仓 4 项。本轮逐仓快照及复跑入口见主仓 Git 目录下 `r5-4604-standalone/A/handoff.md`，Git 交付时按实际工作树重算。[评估归档](../../openspec/changes/archive/2026-12-05-assess-r5-mapper-patch-release-scope/tasks.md) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-映射补丁的发行建议可追溯到各消费路径) · [后续批次与前置条件](r5-mapper-4604-standalone-release-plan.md#批次与依赖)

引擎候选 7/7、含双轮回执来源核对的公开复跑工具 9/9 均已本地归档。两项需求已依次合入 `automapper-package-consumption`。[引擎任务](../../openspec/changes/archive/2026-12-05-fix-r5-mapper-nullable-runtime-mapping/tasks.md) · [公开复跑归档](../../openspec/changes/archive/2026-12-05-verify-r5-mapper-nullable-runtime-mapping/tasks.md)

E 批的主仓 36 项、AutoMapper 子仓 4 项是规划变更前的清单。交付时重新分辨前序改动、新规划和归档移动，逐批核对差异与链接。获相应 Git 授权后，子仓先交付到 `.gitmodules` 指定的仓库，验证该提交可取得，再接入主仓 gitlink，以 `git ls-tree <主仓提交> AutoMapper` 复核并回读对应 CI。正式发布另按选定版号、包清单和权限办理，原映射工作流的固定发行输入须随新批次核对。[主子仓协作约定](../../AGENTS.md#主仓与子仓) · [公开发行规范](../../openspec/specs/public-package-release/spec.md)
