# R5 AutoMapper #4604 补丁与验收计划

公开 `Du.AutoMapper 14.0.1` 使用返回 `int` 的扩展方法映射 `int?` 成员并启用 `MapAtRuntime()` 时，两轮独立实包复跑均在构造配置时失败。本地独立引擎候选 `14.0.2-local.1` 已通过同配置对照和完整旧闭包回退。引擎候选 7/7、公开复跑工具 9/9 均已本地归档。正式发行与签后复验待决定。固定模板与 SimpleTaskSystem 的六个历史入口继续沿用 `v10.5.4` 各自已验的业务路径。[签后回执](../../eng/r5-mapper-nullable-runtime/README.md) · [逐入口决定](r5-public-patch-review.md#2026-12-05-签后映射事件复审) · [发行范围评估](r5-mapper-4604-release-scope.md)

## 并行工作与交接

| 工作与承接方 | 已完成 | 移交的验收材料 |
| --- | --- | --- |
| 公开复跑工具，主仓 | 保留原四项实测，修正 README 的双轮判定、隔离上级构建配置，并在普通克隆复验。双轮回执来源与定向反例已复验，9/9 已本地归档。 | 两份有效的冻结旧版回执、双轮判定及失败反例，用于候选对照。[复跑归档](../../openspec/changes/archive/2026-12-05-verify-r5-mapper-nullable-runtime-mapping/tasks.md) |
| 源码修复与制包，AutoMapper 子仓 | 在固定维护树 `54f6277a` 上结合上游参考 `d9c1fbb2` 实现修复，完成定向回归、Release 和 ApiCompat，冻结本地主包及符号包。 | 实现和许可来源、修前修后结果、可重放源码与独立清单摘要。[引擎任务 1.1–1.3](../../openspec/changes/archive/2026-12-05-fix-r5-mapper-nullable-runtime-mapping/tasks.md) |
| 候选对照与回退，主仓 | 冷还原同一探针，候选两例均取得目的实例，成员值分别为 `1`、`null`。核对公开下游、完整旧闭包回退和冻结 R4。修复候选 7/7，已本地归档。 | 包源、完整还原图、所选资产、唯一实载引擎、业务回执和本机复跑命令。[候选任务 2.1–3.1](../../openspec/changes/archive/2026-12-05-fix-r5-mapper-nullable-runtime-mapping/tasks.md) |

## 下游采用范围

本次本地候选仅适用于直接引用引擎的实测组合。公开 Collection 和两版公开适配器仍精确指定旧引擎。实际版本、依赖图和实载记录见[采用边界](#实际解析与采用边界)。[精确闭包规范](../../openspec/specs/automapper-package-consumption/spec.md#requirement-补丁组合保留精确依赖与发行身份) · [公开映射业务基线](r5-public-mapping-behavior.md)

## 2026-12-05 本地候选验收

本次交接范围为直接引用 `Du.AutoMapper [14.0.2-local.1]` 的独立引擎。macOS ARM64 使用 SDK `10.0.404`、目标 `net10.0` 和运行时 `10.0.15`。引擎仍提供 `lib/net8.0/AutoMapper.dll`。同一探针在独立空缓存还原公开旧版和本地候选。公开 `14.0.1` 两例均在构造 `MapperConfiguration` 时抛出 `System.ArgumentException`，与 A 的两份原始回执吻合。候选用同一配置和 Mapper 映射 `"1"` 与 `null`，两次均取得目的实例，成员依次为整数 `1` 和 `null`。

### 实际解析与采用边界

| 单独直接引用 | 实际解析和实载 | 采用结论 |
| --- | --- | --- |
| `Du.AutoMapper [14.0.2-local.1]` | 引擎与三份 `Microsoft.Extensions.* 8.0.0`。候选只由登记的本地源提供。`Default` 上下文唯一实载候选 DLL。 | 本地独立引擎通过。 |
| `Du.AutoMapper.Collection [11.0.1]` | nuspec 精确要求 `Du.AutoMapper [14.0.1]`。实际加载公开引擎，普通按键集合更新通过。 | 沿用公开旧引擎。 |
| `Du.Abp.AutoMapper [10.5.4]`（当前公开 R5 `v10.5.4`） | nuspec 精确要求 `Du.Abp [10.5.4]`、`Du.AutoMapper [14.0.1]` 及 `Du.AutoMapper.Collection [11.0.1]`。Castle 服务、静态入口及按键更新调用后，实际加载公开引擎。 | 沿用公开旧闭包。 |
| `Du.Abp.AutoMapper [10.5.2]`（历史公开 R5 `v10.5.2`） | 引擎与 Collection 精确约束同上，内核为 `Du.Abp [10.5.1]`。Castle 服务、静态入口及按键更新调用后，实际加载公开引擎。 | 沿用该版公开旧闭包。 |

下游的原 nuspec 和实测包图均把依赖解析到旧引擎。Collection 完整闭包为 5 个包，两版适配器各为 30 个包。适配器 `10.5.4` 首次强制还原验签时，旧第三方包遇到 macOS 时间戳链信任错误。两版适配器正式复跑均从独立空缓存还原，并仅在还原进程显式设置 `DOTNET_NUGET_SIGNATURE_VERIFICATION=false`。每条路径的四份维护包均另行通过 `dotnet nuget verify --all` 和签后摘要核对。适配器结果用于确认旧依赖和实载，第三方包的严格还原验签仍有前述时间戳链失败记录。将来若打算采用联动版本，需要更新精确依赖，另做仅适配器入口的空缓存启动、已有对象更新、按键更新和关系型投影。固定模板和 SimpleTaskSystem 六个历史入口按各自已验的 `v10.5.4` 配置与包图继续引用原有结论。这六个入口采用候选或增加同类成员配置时须逐入口验收。[历史六入口和复查条件](r5-public-patch-review.md#承接方与补丁验收)

### 回退与冻结入口

公开基线、候选和从另一空缓存恢复的公开版本，各用新进程运行同一可启动的旧配置，读回基线写入的同一订单文件，均原地更新目的实例并得到 `4604 / 2 / dispatch-confirmed`。恢复前后的四包完整目标图、包归档及选中 DLL 摘要一致。回退进程按旧配置读回后，另起进程重新启用 #4604，首个偏差仍为两例在构造 `MapperConfiguration` 时抛出 `System.ArgumentException`。回退适用于应用可以恢复可启动旧配置的直接引擎组合。应用若依赖该成员配置才能履行业务，退回旧引擎仍会阻断启动配置。

R4 原冻结批次 `4d25f237938d04aeb985c2057a6287ba0f18425b94d73e9c494e313684470757` 的原件校验及 API、符号复核通过，13 个包、18 个目标通过。另按原入口复跑公开 R4/R5 的 SQLite 对照，以及历史冻结映射组的最小、候选业务和原版业务，均通过。公开 R4/R5 的用户更新、按键集合更新和投影结果相同。[R4 冻结复验入口](r4-release-candidate.md#消费前验收) · [公开对照入口](r5-public-mapping-behavior.md#公开复跑)

### 本机复跑与后续发行

本机交接文件为 `.git/r5-4604-local-candidate/C/handoff.md`，同目录包含独立消费者输入、复跑命令、完整包图、公开 nuspec 与运行回执。B 的清单由独立交接摘要 `23780212b9478d1fa2aca1400c7943e19476d4d1f2832159cc92e36b7b079eee` 核对。候选主包 SHA-256 为 `6036418ac0603f7c7620c732f973f8b6584ac05907238fe0f33b0cd703c9d63a`，符号包为 `d6e1b5033a93bbe0e76eef6071ac93136349edf69f7893e0ddadecf710c64dab`，包内、Release 和实载引擎 DLL 均为 `516efdfb87ca759d208fe7c1dee2ceec708dc4011e14f39cd53ea3ff0ae719dc`。

直接引擎稳定版号已定为 `14.0.2`，正式归档和三阶段回退实测已完成本地待发。Git 交付、签名主包及公开 PDB 对账、仅从公开源冷还原复验、部署均待各自授权和回执。[稳定包待发交接](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验)实际采用方仍为 1/5。[公开发行规范](../../openspec/specs/public-package-release/spec.md) · [实际采用方进度](r5-site-runtime-migration.md#实际采用方的准备记录)

## 交付条件

- **本地候选。** 已交接实包、运行环境、包图、可重放源码、摘要、可启动旧配置及业务回退回执。回到旧引擎并重新启用 #4604 会恢复配置构造失败。[候选交接任务 3.1](../../openspec/changes/archive/2026-12-05-fix-r5-mapper-nullable-runtime-mapping/tasks.md)
- **Git 与发行。** 可先整理主仓已有的 12 月 5 日归档、模板验收和事件决定的待交付差异。按授权提交、推送并核对对应 CI。候选涉及子仓时，先核对并交付子仓提交，再核对主仓 gitlink。获得发行授权后复用现有发包流程，核对签后包与符号，从公开源冷还原，用同一配置及所声明的下游组合复验，随后登记公开版本。[公开发行规范](../../openspec/specs/public-package-release/spec.md)
- **现场和下一窗口。** 实际采用方继续按自己的输入接续任务 1.2。公告或反馈有新事件，或到下一维护窗口时，从签后映射事件的各来源位置续查。其他独立事项的启动条件继续由总计划维护。[现场准备记录](r5-site-runtime-migration.md#实际采用方的准备记录) · [逐来源检查点](r5-public-patch-review.md#签后映射事件各来源的下轮检查点) · [独立事项](du-abp-maintenance-plan.md#四份文档交付与普通克隆六项复跑)
