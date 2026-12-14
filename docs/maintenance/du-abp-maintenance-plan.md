# Du ASP.NET Boilerplate 主仓改进建议与实施路线

> 文档角色：固定仓库审查结果与后续实施建议。\
> 整理日期：2026-11-24（Asia/Shanghai）。\
> 项目：[`dusdong/du.aspnetboilerplate`](https://github.com/dusdong/du.aspnetboilerplate)。\
> 审查基线：主仓提交 `92a31c2974edcfccb1c00817abeb93a23b16c059`。\
> 证据范围：前两次对话中对固定源码、文档、OpenSpec、基线工具和工作流定义的只读审查。测试数字引用仓库已提交记录，本次文档整理未重新执行构建、测试、发包或修改远程仓库。\
> 配套文档：[Du ASP.NET Boilerplate 文档组织与治理规范](du-abp-documentation-governance.md)。

截至 **2026-12-14**，R0–R4 已完成，项目处于 R5 持续维护。完整框架公开基线为 `v10.5.4`，`v10.5.5` 单独发行映射引擎 `Du.AutoMapper 14.0.2`。新生产部署和常规维护以 .NET 10 LTS 为最低运行时。Samples 两代数据库连接和认证复验已归档。历史 .NET 10 批次 `11.0.0-preview.1` 完成发行验收 **11/11** 和依赖修订 **8/8** 后已撤回。[逐包撤回记录](framework-preview-withdrawal.md) · [`10.6.0-preview.1`](framework-10.6-preview-release.md) 只支持 .NET 10，NuGet 包及符号与 GitHub 预发布均已公开。11.x 预留给 .NET 11，短期无发行计划。[历史 11 批发行回执](next-major-preview-release.md) · [本轮验收回执](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md) · [批量派发](#下一主版本的批量派发) · [下一轮 R5 工作计划](#下一轮-r5-工作计划) · [归档任务](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/tasks.md) · [运行时支持政策](r5-runtime-support-policy.md) · [阶段回顾](r0-r5-retrospective-2026-12-07.md) · [12 月 7 日交付与复审记录](r5-maintenance-review-2026-12-07.md)

## 1. 建议结论

2026-11-24 的路线将主仓定位为**经典 ASP.NET Boilerplate 维护发行版的协调仓**，保留六个子模块、现有文档分组和 OpenSpec，以当时已完成的 R0 为对照，先推进 R1 核心维护和 R2 独立包交付。

2026-11-24 审查时确定的首个里程碑如下。

> 首批五个 `Du.Abp*` 候选包能够被干净消费者正确还原和运行；命名空间、程序集身份、内部依赖和关键行为由同一套检查验证；结论能够追溯到实际源码提交与最终包产物。

参考 Silo，优先迁移三项工程做法：明确各仓职责、将兼容要求转为可执行检查、将发行结论绑定到精确输入和产物。Silo 的目录名称、Go 工具链和容器化测试设施不作为本项目的实施要求。[S1] [S2]

本项目可继续使用 `abpframework` 作为工作区称呼；对外说明应明确维护对象是**经典 ASP.NET Boilerplate**，并保留 `Abp.*` 代码身份。

## 2. 已确定的约束

| 事项 | 本项目规则 |
| --- | --- |
| 既有代码命名空间 | `Abp` / `Abp.*` 永久保持不变 |
| NuGet 包前缀 | `Du.` 仅用于 NuGet PackageId，不进入代码命名空间 |
| 程序集与根命名空间 | 按各项目原值保留，不随 PackageId 批量改名 |
| 程序集版本 | 与包版本、文件版本分别制定政策；名称不变不等于版本号永久不变 |
| AutoMapper | 存量应用正常业务映射行为必须保留；安全修复的可观察差异需要记录和验证 |
| Angular | 纳入长期支持目标，具体版本组合以实际验收为准 |
| 平台 | Windows、Linux、macOS 原生运行；不引入 Docker、Kubernetes 或虚拟机作为应用运行前提 |
| 维护范围 | 当前围绕经典 ABP 及相关官方开源组件；本路线不将 Abp.Parquet 纳入首批工作 |
| 变更方式 | 必要维护、依赖与运行时升级优先；架构重构单独评估 |

这些约束已在现有路线和 OpenSpec 项目上下文中体现。后续工作应将其转为具体检查，不重复建立相互独立的政策副本。[R2] [R3]

## 3. 当前基线与完成状态

### 3.1 六个固定子模块

以下为审查时主仓 gitlink，不能用各子仓后来变化的默认分支代替。

| 组件 | 固定提交 |
| --- | --- |
| `aspnetboilerplate` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| `AutoMapper` | `79d10deec5881a617c38e7373f354694044bf83d` |
| `AutoMapper.Collection` | `5301edbc689a9696bdd7c396452669434e75989a` |
| `abp-ng2-module` | `24adbe2222c0965c3957cc6b45a59f8eb1dd6001` |
| `module-zero-core-template` | `2e9536872673a7ff1986a19e798c51684d16afe5` |
| `aspnetboilerplate-samples` | `e53d60895d354eb066c39d73c9e38c0c133fc69b` |

六个 gitlink 与基线记录一致。基线已经区分当前检出、兼容参考及各自用途。[R1] [R4]

### 3.2 R0 已完成的范围

| 范围 | 仓库已记录状态 |
| --- | --- |
| 原版框架来源 | 官方 `v10.5.1` 固定提交 |
| 首批包范围 | 五个框架项目的身份、依赖和 API 基线 |
| 运行环境 | macOS ARM64、.NET SDK 9.0.306、.NET 9 |
| 数据库验证 | EF Core SQLite |
| 三套回归 | 1,313 通过、0 失败、2 跳过 |
| 依赖复验 | 独立还原清单和比较结果 |
| API 复验 | 同 DLL 重复提取、独立重建比较和签名变异比较 |
| OpenSpec | R0 已验收、同步稳定规范并归档 |

测试明细为：`Abp.Tests` 1,105 通过、2 跳过；`Abp.AspNetCore.Tests` 150 通过；`Abp.EntityFrameworkCore.Tests` 58 通过。以上均为已有记录，不代表此次整理重新执行。[R4] [R5] [R8]

### 3.3 后续仍待完成的范围

| 范围 | 审查快照中的状态 |
| --- | --- |
| `Du.Abp*` 实际包身份 | `packageIdStatus: planned` |
| 候选包最小消费者 | R2，pending |
| 完整模板所选入口 | R3，pending |
| Windows、Linux | pending |
| SQLite 以外 Provider | pending |
| AutoMapper、Angular 消费组合 | pending |
| Samples 精选场景 | pending |

R0 已完成其明确范围。上述待办属于后续阶段，不能用原版测试通过推导维护版已发行、全部平台已支持或完整模板已兼容。[R4]

## 4. 仓库结构与职责

### 4.1 保留“协调主仓＋组件子仓”

| 位置 | 应承担的职责 |
| --- | --- |
| 主仓 | 组件提交选择、共同兼容要求、跨仓验证、发行组合与证据 |
| 框架子仓 | 框架与模块实现、组件测试、NuGet 打包 |
| 两个映射子仓 | 引擎与集合映射补丁、组件回归和独立包 |
| Angular 适配器子仓 | 适配层实现、本地构建和包发行 |
| 模板子仓 | 完整应用消费验收，随后按需要发行模板 |
| Samples 子仓 | 固定参考与选定的专项验证 |

修改顺序应为：所属子仓完成实现与必要验证，形成可获取的提交；主仓更新 gitlink，验证新组合并记录影响。主仓已有组件分工可以继续使用。[R6]

保持子仓原有目录布局，有利于比较上游和挑选补丁。未来补丁应记录上游来源、采用理由、受影响行为与回归证据；默认分支的最新提交不自动成为发行输入。

### 4.2 补两个根入口

2026-11-24 的 R0 快照尚缺根 `README.md`、`AGENTS.md` 和主仓工作流。到 `473deac0`，根 README 已给出项目定位和子模块初始化命令，根 AGENTS 已说明兼容约束、组件归属及验证入口，主仓工作流承担跨仓复验。[R0 文件树][R1] · [项目首页](../../README.md) · [项目协作约定](../../AGENTS.md) · [主仓工作流](../../.github/workflows/)

### 4.3 后续按需增加执行目录

| 路径 | 建议用途 |
| --- | --- |
| `eng/` | 新增的通用检查、候选包验证和报告程序 |
| `validation/minimal-backend/` | 真正消费候选 NuGet 包的跨仓验收项目 |
| `.github/workflows/` | 调用共同检查入口的 CI 编排 |
| `artifacts/` | 本地日志、TRX 和候选包等运行产物，加入忽略规则 |

**现有 R0 基线、证据、工具及归档路径先保持稳定。** 后续若确需迁移工具，应作为独立整理处理，同时更新链接并保持历史复验能力。文档组织规则详见配套文档。

## 5. 最高优先级：建立完整、共同的检查入口

### 5.1 已有工具值得保留

`inventory.py` 的 API 比较和还原比较会返回失败退出码；`reproduce.zsh` 已启用错误传播，并汇总测试结果。

依赖清单来自真实 `project.assets.json`，递归访问项目引用，并读取包来源与内容哈希。API 提取器覆盖程序集身份、对外可见类型与成员、参数、返回类型、泛型约束、继承关系和资源名称。[R9] [R10] [R11]

### 5.2 已核实的改进点

| 位置 | 当前行为 | 建议 |
| --- | --- | --- |
| `reproduce.zsh primary` | 还原、构建和三套回归 | 接入身份断言、API 提取与比较、总报告 |
| `reproduce.zsh repeat` | 还原完成后退出 | 明确区分重复还原与完整复跑 |
| API 检查 | 由复验 README 中的命令块组织 | 转为统一入口中的必要步骤 |
| 输入清单 | SHA、包名单和测试名单多处维护 | 从指定结构化记录读取并交叉核对 |
| SDK | 输出 `dotnet --info` | 检查实际 SDK 是否符合此次验证策略 |
| 根仓 CI | 尚无工作流 | 调用同一程序，统一传播失败 |

当前脚本模式尚不能一条命令重演 README 中全部完整复验过程；这不否定已有历史记录。[R5] [R9] [R10]

### 5.3 拟议入口

以下是建议接口，不是仓库已有命令：

```sh
python eng/verify.py --profile r0
```

统一入口应依次完成：

1. 读取基线，核对源码、SDK、工具版本和验证范围。
2. 物化干净源码，使用独立包缓存和明确包源还原。
3. 比较真实依赖图。
4. 构建并运行必要测试。
5. 断言项目身份，提取和比较 API。
6. 输出机器可读总报告、步骤退出码与证据路径。

Python 可复用仓库已有能力，并承担跨平台文件与命令编排。CI 直接调用同一入口，避免在 YAML 中重新实现判断。

R0 严格复验以其声明环境为准；R1 的 .NET 10 迁移应记录和审查合理差异，不能要求新旧依赖图逐字相等。各平台与 Provider 的结果分别记录。

### 5.4 检查、更新基线与证据绑定

日常验证读取已接受基线并输出差异；更新基线应产生独立、可审查的修改，不能在验证过程中自动覆盖预期结果。

总报告至少关联：

- 实际主仓输入与组件提交。
- SDK、操作系统、TFM、适用 RID 和数据库 Provider。
- 提取器版本、输入清单摘要、实际 DLL 摘要。
- 执行步骤、退出码、结果路径。
- 候选包阶段的最终 nupkg 摘要。

`superprojectInputCommit` 指向生成 R0 基线时的输入提交，并不需要等于后来提交证据文档的 HEAD。当前基线也明确记录独立重建 DLL 字节不同而 API 相同；文件摘要负责识别具体产物，API 比较负责判断结构差异，两者分开处理。[R4]

## 6. 将命名和兼容要求落实到实际产物

### 6.1 身份检查

| 对象 | 检查要求 |
| --- | --- |
| PackageId | 按明确映射转换为 `Du.Abp*` |
| AssemblyName | 保留各项目原值 |
| RootNamespace | 保留各项目原值 |
| 代码类型 | 不因包改名将 `Abp.*` 改为 `Du.Abp.*` |
| 公共 API | 对照基线检查类型与成员变化 |
| 资源及反射契约 | 检查资源名、程序集加载字符串等 |
| 内部依赖 | 维护版包正确指向维护版内部包 |
| 版本号 | 分别制定包版本、程序集版本与文件版本政策 |

例如，`Abp.EntityFramework.Common` 的原始 RootNamespace 是 `Abp.EntityFramework`，不能批量统一成 `Abp`。[R4]

ABP 集合映射代码实际使用 `Assembly.Load("AutoMapper.Collection")`。将来即使 NuGet 包改名，也应保留这一运行契约。[R12]

### 6.2 API 清单的证明范围

现有提取器是有价值的 API 结构基线，但未提取 CustomAttributes、类型转发等全部兼容信息；资源主要比较名称。目前变异演练修改的是 JSON 清单中的签名。[R5] [R11]

建议：

- 保留当前清单，明确其证明范围。
- 增加少量真实 DLL 变异夹具，验证“程序集变化—提取—比较”的完整链。
- 对模块初始化、DI、工作单元、EF 查询、序列化和映射行为继续执行消费者回归。
- 对有意改变的 API 或安全边界，记录理由、影响及验收证据。

API 相同不能单独证明完整业务行为相同。

## 7. R2：首批五包和真实消费者

### 7.1 明确首批闭包

| 包 | 主要作用 |
| --- | --- |
| `Du.Abp` | 核心框架 |
| `Du.Abp.Web.Common` | Web 公共依赖 |
| `Du.Abp.AspNetCore` | ASP.NET Core 集成入口 |
| `Du.Abp.EntityFramework.Common` | EF 公共依赖 |
| `Du.Abp.EntityFrameworkCore` | EF Core 集成入口 |

这些是已登记的计划映射，不代表现有源码已经改名或对应包已经发布。[R4]

### 7.2 独立最小消费者

实施 R2 时创建 `validation/minimal-backend/`，直接使用 `Du.Abp.AspNetCore` 和 `Du.Abp.EntityFrameworkCore`，由传递依赖覆盖另外三个包。

通过标准：

1. 使用实际候选 nupkg；五个维护版包来自指定候选源，第三方依赖来自登记包源。
2. 使用 PackageReference，避免框架 ProjectReference 绕过发行物。
3. 检查最终 nuspec 与消费者 project.assets.json。
4. 验证内部框架依赖闭合、程序集来源唯一。
5. 验证候选包内 DLL 与产物证据对应。
6. 启动应用并执行必要的模块、DI、工作单元和数据库行为验证。

现有真实还原图提取能力可以复用，后续需要面向独立消费者扩展。

### 7.3 R3 先选择模板 Web.Host 入口

建议优先使用 Angular 对应的 Web.Host 作为完整模板验收入口。

固定模板仍声明 ABP 10.2.0，并额外使用 AutoMapper、ZeroCore、SignalR、Log4Net 等包；MVC 和测试入口还有其他依赖。应按所选入口计算完整闭包，随后安排相应包维护，不能用五包替换直接宣布整个模板迁移完成。[R4] [R7]

## 8. 组件维护线的具体选择

### 8.1 AutoMapper 与 Collection

| 组件 | 当前 gitlink 源码 | 已选兼容参考 |
| --- | --- | --- |
| AutoMapper | `79d10dee…`；LICENSE.md 指向 RPL-1.5／商业许可 | `bf76a5819e1bad7af7db5382bf0f3a0178048a15`，v14.0.0，MIT |
| Collection | `5301edbc…`；依赖 AutoMapper `[15.0.1,17.0.0)` | `eafbf005becf73f989e1b1c0d52e8699439f837c`，v11.0.0，依赖 `[14.0.0,15.0.0)` |

差异已经由 R0 记录，源码与记录一致。[R4] [R13] [R14] [R15] [R16]

建议从选定参考建立明确维护分支，完成来源审查、补丁和回归后更新主仓 gitlink。候选构建核对实际提交、许可证文件和依赖范围，不能把当前检出产物当作 MIT 14 维护产物。

建立 fork 和选定 MIT 原版都不等于安全修复已完成。后续仍需逐项处理已识别问题，并保留正常映射、对象更新、集合映射与查询投影行为。

映射维护可与首批五包并行；首批五包不包含 Abp.AutoMapper。

### 8.2 Angular 组合

2026-11-28 更新。固定免费模板已用公开适配器和资源包完成 Angular `19.2.1` production 冷构建，公开 R4 和 R5 已用该冻结前端完成角色编辑验收。[公开冷构建](r5-public-angular-rebuild.md#实测结果) · [角色编辑实测](r5-angular-user-role-edit.md)

| 来源 | 声明 |
| --- | --- |
| 主仓适配器 gitlink `24adbe2` | 13.0.0，Angular peer `^21.0.0` |
| Angular 19 适配器实包 | 12.1.0，Angular peer `^19.1.7` |
| 固定免费模板 | 声明 Angular `^19.2.1`、适配器 12.1.0 和资源 `^6.1.0`，锁定 Angular 19.2.1 和资源 6.1.0 |

适配器本地候选已通过编译消费，五项任务已归档，稳定规范已同步。GitHub `main` 已回读交付提交 `fbf3a4740e2a432409e14298ae292f43e6aed88a`。正式升级组合另行评估。[适配器验收](r5-angular19-adapter-package-plan.md#实测结果) · [交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/fbf3a4740e2a432409e14298ae292f43e6aed88a)

同一固定模板已在 macOS ARM64 同时冻结安装适配器与资源候选，两份包均可追溯至同次 production 输出。对照完整浏览器目录及本轮静态观察通过。验收要求已同步到稳定规范，六项任务已归档。[双包实测与复跑](r5-angular19-package-pair.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可同时验收两份本地-npm-候选) · [归档任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-package-pair/tasks.md)

双包候选和全公开冻结前端已在同一 R5 Web.Host 与专用 SQL 新库实测匿名首次启动。两侧从根路径直接加载 production index，在同一文档内到达空登录表单，匿名初始化与可见文案一致。四项任务已归档。[实测与复跑](r5-angular19-anonymous-bootstrap.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名首次启动) · [归档任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-bootstrap/tasks.md)

组合证据记录 Node、包管理器、锁文件、Angular、适配器及资源包版本、源码提交和实际结果。

#### R5 验收收尾与后续维护（2026-11-29）

TENANT-01 已交付至 GitHub `main` 的 `b1dd9a2`，该提交的 R0 CI 已通过。两侧匿名租户往返使用本机的 Chrome 和 SQL Server 验收证据。[TENANT-01 归档与交付核对](r5-angular19-anonymous-bootstrap.md#tenant-01-归档与交付核对)

LANG-01 的实现、测试及归档随 `bc55f69` 交付，远端 R0 完整复验与证据上传成功，`92d1c9e` 补录该回执。11 月 29 日复核时，本地与 GitHub `main` 同为 `92d1c9e`。归档的一项要求、六个场景与稳定规范逐字一致，三项任务均已完成，活动变更为零。正式报告的 SHA-256 与验收指南一致，所列 13 份源码摘要均与实现提交相符。两份固定 production 前端在同一 R5 Host 上分别完成匿名宿主 `en → fr → en`，逐阶段回执、文化头和可见译文一致。两份封存 tarball 的放行及重包装输入的分侧处理均已复验。[LANG-01 实测与复跑](r5-angular19-anonymous-bootstrap.md#lang-01-匿名宿主语言切换) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名宿主语言切换) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-language-switch/tasks.md)

11 月 28 日的上游、依赖、运行时公告及消费者反馈续查已完成。按登记的水位继续查询，优先核实公告对实际加载组件的影响和存量应用的升级、回退阻塞。后续组合按具体消费者需求排期，R6 继续以可说明的消费者收益和迁移成本立项。[最新检查点及下轮水位](r5-public-patch-review.md#2026-12-01-公告与消费者反馈检查点)

**R5 匿名判定回归 CI 已交付。** 实施提交 `a799247` 和单实现文件推送各自触发的检查均实际执行 BOOT-01、TENANT-01、LANG-01 三组共 54 项并通过。`4157b6d` 将两次运行和实施提交的 R0 完整复验回执登记在现有指南。收尾提交 `ca5da8d` 的两项要求、五个场景与稳定规范逐字一致，八项任务全部归档。2026-11-29 复核该提交时，本地与 GitHub `main` 一致，活动 OpenSpec 为零。收尾涉及的 10 份 Markdown 共检查 298 条本地链接、139 个锚点。实现、工作流和传递依赖所在目录与 `a799247` 同树。GitHub 按收尾 SHA 查询到 0 次运行，本地重新执行 R5 分组 54/54、全套 Python 143/143。Chrome 和 SQL Server 验收继续引用相应场景的正式报告。 [R5 CI 回执及复跑](r5-angular19-anonymous-bootstrap.md#主仓-r5-匿名判定回归) · [维护基线规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-主仓-ci-按组验证-r5-匿名判定) · [归档任务](../../openspec/changes/archive/2026-11-29-add-r5-anonymous-regression-ci/tasks.md)

接入前，`bc55f69` 的远端 Python 步骤只发现 `test_verify_r0.py`。本机当时复跑匿名判定 54/54、主仓 Python 全套 139/139。用 Python 3.14.7 禁用第三方包，从该提交完整导出主仓后，匿名用例仍为 54/54。只导出 `eng/` 会缺少 `docs/maintenance/baseline-tools/inventory.py`。 [R0 当期回执](r5-angular19-anonymous-bootstrap.md#lang-01-匿名宿主语言切换) · [R5 CI 归档设计](../../openspec/changes/archive/2026-11-29-add-r5-anonymous-regression-ci/design.md)

#### CONF-01 随身份变化加载用户配置

2026-11-29，Chrome for Testing `158.0.8127.88` 在 macOS ARM64 通过运行 `0776d2107a1f968d` 的双侧本地验收。Angular `19.2.1` 双包和全公开冻结前端共用公开 `v10.5.2` R5 Host 及专用 SQL Server 新库。两侧各自的正常业务、全上下文存储和两条退出后实发初始化请求均通过，业务观察一致。原版 Chrome 历史报告保留实发请求证据，全上下文存储仍为缺项。稳定规范已同步，六项任务已归档。[实测与复跑](r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置) · [GitHub CI 回执](r5-angular19-anonymous-bootstrap.md#conf-01-github-ci-回执) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可从匿名宿主进入租户用户列表并退出) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-user-configuration/tasks.md)

| 顺序 | 验收内容 | 复跑判定 |
| --- | --- | --- |
| 1. 确定输入 | 核对固定前端、Host 实际库、应用级主题覆盖数、`Default/admin` 种子及角色授权。 | 双包侧两包封存标记均为布尔值 `true`。按列表有效过滤条件只读确认两个关键字分别零命中及唯一命中指定 `admin`，并确定匿名宿主的主题值。 |
| 2. 匿名启动和选租户 | 从根路径读权限与主题，用真实弹窗选 `Default`。 | 主题在响应、页面设置表和 API 均为 `"red"`。选租户前后均有 `Pages.Users` 定义、无授予；选定后租户身份与 SQL 一致。 |
| 3. 租户登录和查询 | 从模板表单登录，从 Users 菜单进入列表，依次搜索零命中词和 `admin`。 | 新 GetAll、Session 和页面对应已授权账号。两次筛选响应分别为空及唯一命中本租户预期行，同页真实数据行从零变为一且用户名正确。 |
| 4. 退出和结项 | 退出前确认两种认证 Cookie 均非空，再从用户列表顶部菜单退出。 | `Default` 保留，用户为空，页面权限为 `false`。同一上下文的两种 Cookie 均为空或缺失，新 GetAll 和 Session 各自均无 Bearer 或非空认证 Cookie。两侧须完整通过，并登记回归、浏览器实跑及资源收尾结果。 |

各阶段的请求、页面和反例判定见[验收设计](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-user-configuration/design.md)，覆盖范围见[Angular 验收矩阵](../compatibility/angular-ecosystem.md#72-首轮验收用例)。

#### 主仓维护工具 Python 回归已交付

`c90863e` 接入 `verify-maintenance-python`，每次 `main` 推送使用与普通克隆相同的入口。实施推送、仅登记实施回执的 `7444e5e` 和归档提交 `9bbd789` 均通过 CONF-01 49 项与全套 201 项，均退出 `0`。维护基线已同步一项要求和六个场景，四项任务已归档。已从归档提交的干净浅克隆复跑同一入口，两项计数和退出状态均与远端一致。[回执与复跑](r5-angular19-anonymous-bootstrap.md#主仓维护工具-python-回归) · [维护基线规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-主仓持续验证-conf-01-定向及维护工具-python-全套) · [归档任务](../../openspec/changes/archive/2026-11-29-add-maintenance-python-regression-ci/tasks.md)

#### PROXY-01 重新生成 Angular 服务代理

**PROXY-01 已完成双侧本地验收，五项任务已随 `996a680` 归档，归档 CI 通过 CONF-01 49 项和全套 226 项。** 在同一公开 R5 Host、专用 SQL 库及公开 npm 组合下，锁定 NSwag 的新代理与 Git 原件字节一致。两侧各自新建 production，Chrome 实收脚本、两次 Users 查询和可见分页器均通过。[实测与归档回执](r5-angular19-service-proxies.md#归档提交复核) · [提案](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-regenerated-service-proxies/proposal.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-消费者可从公开-r5-host-重新生成并使用服务代理) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-regenerated-service-proxies/tasks.md)

| 顺序 | 工作 | 完成条件 |
| --- | --- | --- |
| 1 | 从公开 R5 Host 获取 Swagger，在隔离副本用锁定的 NSwag `14.2.0` 生成 TypeScript。 | 可从实际 Host、文档摘要、生成配置和工具版本追溯到新文件，并说明与模板原代理的差异。 |
| 2 | 分别构建使用原代理和新代理的 Angular `19.2.1` production 前端。 | 原有页面可直接编译，两侧浏览器加载的脚本分别匹配自己的构建清单。 |
| 3 | 在各自的 Chrome 上下文选择 `Default`、登录、进入 Users 并执行两次搜索。 | 零命中及唯一租户用户的 SQL、响应、页面数据行及可见分页器总数分别对应。按两侧结果登记兼容范围与复跑记录。 |

#### UI-01 用户创建、确认框与删除通知

UI-01 全公开冻结和本地双包前端在 macOS ARM64 Chrome 完成双侧本地验收。两侧共用公开 R5 Host 与专用 SQL 新库，各自创建一个普通用户，取消后再次筛选，确认后核对该用户软删除。[实测与复跑](r5-angular19-user-dialog-lifecycle.md) 实现随 `2759e6e` 交付，适用 CI 均通过。一条要求与五个场景已同步，五项任务已归档。[实施 CI 回执](r5-angular19-user-dialog-lifecycle.md#github-实施回执) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-user-dialog-lifecycle/tasks.md)

| 顺序 | 用户操作 | 两侧实际结果 |
| --- | --- | --- |
| 1 | 在 Users 表单创建本侧一次性用户 | 空表单不能保存。有效提交等待期间，页脚保存和取消均禁用；单次创建成功后显示保存通知、弹窗关闭，列表和 SQL 均出现该用户。 |
| 2 | 从该用户行打开删除确认框，选择取消 | 警告点名正确用户；取消后无删除请求和删除成功提示。重查仍见同一用户，`IsDeleted=0`。 |
| 3 | 再次开框并确认 | 点击 Yes 前零次删除，点击后对本侧新 ID 恰发起一次且回执成功。成功通知可见，自动刷新后列表及分页器均为零，SQL 原行仍在且 `IsDeleted=1`。 |

#### ERROR-01 重名后的表单恢复

原冻结组合关闭重名提示后，原表单可见且有效，Save 和 Cancel 仍禁用。仅改用户名后恢复操作，重试各只新增成功回执对应的用户。模板修复提交 `c09eac5` 的全公开与封存双包重建均在更改输入前恢复页脚，完整页面与实包夹具验收通过。[原冻结实测](r5-angular19-user-dialog-lifecycle.md#error-01-重名后的表单恢复) · [修复候选实测](r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选) 修复随主仓 `f89c7fa` 交付并单独归档。原冻结验收继续保留失败结果。[交付回执](r5-angular19-user-dialog-lifecycle.md#github-交付回执) · [修复归档](../../openspec/changes/archive/2026-11-29-fix-r5-angular19-create-user-error-footer/tasks.md)

#### 模板 Karma 组件回归

**模板 Angular 组件测试已恢复。** 模板提交 `13687f3` 的全公开与封存双包各通过两例。全公开隔离副本撤回错误回调的一行刷新后，应用创建通过，页脚用例读到两按钮仍禁用并失败。原样恢复后两例均通过。[Karma 实测与复跑](r5-angular19-user-dialog-lifecycle.md#模板-karma-组件回归) · [任务清单](../../openspec/changes/archive/2026-11-29-restore-r5-angular19-template-karma-regression/tasks.md)

**模板 Karma CI 与改名重试已交付。** 同一模板 PR 撤回失败回调的刷新行后，应用创建和改名重试通过，只有页脚恢复的两条 DOM 断言失败。恢复后 PR 与合入后的 `master` 均通过三例。主仓 `12fc963` 固定经 `master` 作业检验的模板 `048cb540`，六项任务已同步规范并归档。[本地实测和三份模板 CI 回执](r5-angular19-user-dialog-lifecycle.md#模板-karma-ci-和改名重试) · [OpenSpec 设计](../../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/design.md) · [任务清单](../../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/tasks.md)

#### 编辑用户重名恢复

**编辑已有用户的重名恢复已验收。** 编辑更新失败后，原表单保留待保存的角色 B，Save 和 Cancel 立即恢复可用。在原弹窗只改用户名后，重试更新原 ID，自动刷新的邮箱筛选列表和重开弹窗均显示新名。公开 R5 `v10.5.2` 的专用 SQL 库确认失败后仍为原名和角色 A，成功后同一用户才改为新名和角色 B。公开锁 CI 在既有三例上新增编辑恢复用例。主仓 `8d52043` 固定模板 `b8deeca`，该模板的四项组件用例与 macOS ARM64 Chrome production 现场均通过。五项任务已同步规范并归档。[组件、现场与复跑](r5-angular19-user-dialog-lifecycle.md#编辑用户重名后的页面恢复) · [OpenSpec 任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-error-recovery/tasks.md)

#### 下一轮 R5 工作计划

从 2026-12-08 起，新部署与常规维护以 .NET 10 LTS 为最低运行时。新功能、依赖调整和补丁优先验证受影响的 .NET 10 消费入口。旧版迁移、回退及具名旧应用按触发条件复验，已发布包的兼容门禁继续执行。[运行时支持政策](r5-runtime-support-policy.md)

##### 本轮 NuGet 服务补丁

**2026-12-14，本地候选综合验收通过，补丁变更已归档。** [源码覆盖和自研接入](../../openspec/changes/archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md)已完成。下一阶段可按授权隔离试用。3.2 的 Samples 新提交核验和 6.2 的分仓交付均已通过。发行仓 `d15d79d8a` 已通过匿名七仓检出，授权环境另完成十一仓全新检出、Source 双入口重建和联合复算。生产继续沿用 `v10.5.4`。SDK、共享运行时和 Aspire 本身的升级另行评估。

| 顺序 | 决定依据 |
| --- | --- |
| 升级前 | 先保护实际复用、对照和回退材料并核实还原能力。以 `independent.2` 重新计算有效图，按[技术设计](../../openspec/changes/archive/2026-12-14-update-dotnet10-servicing-packages/design.md)逐包确定适用补丁 |
| 本地候选 | [归档任务](../../openspec/changes/archive/2026-12-14-update-dotnet10-servicing-packages/tasks.md)已完成 23/23。核公开消费者及 Samples、Zero 的真实消费与身份授权，分别回退到自研维护组合和授权原厂组合，按[本地结果与未验项](../validation/dotnet10-nuget-servicing.md)逐项判定 |
| 下游采用 | 本地验收通过后再选真实业务项目，在授权隔离环境以该应用原版本复验关键业务、升级和恢复。按部署需求补原生平台证据，优先将可复用的来源、包图和消费检查接入相应 CI |
| 发行决策 | 公开预发布、签后实物验证、稳定版晋级和生产采用分别评估。稳定版决策需参考真实下游结果。11.x 继续预留 |

##### 10.6 单目标交付

旧预发布已撤回。十一款包重制后已完成[公开源验证](framework-10.6-preview-release.md)，覆盖 `net9.0` 旧组合可还原、新组合报 `NU1202`，以及 `net10.0` Host／Migrator 实包升级和回切。4.2 首个具名应用为[私有 AbpZeroTemplate](zero-framework-10.6-trial.md)，macOS ARM64 隔离试用通过。[父变更 4.2](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定) 已复核[应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)，选择进入下一预发布验收，未授权制包或发行。R5 事件与维护窗口沿原检查点推进。[实施提案](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/proposal.md) · [待办及验收](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md) · [撤回记录](framework-preview-withdrawal.md)

##### 下一主版本的批量派发

**2026-12-11 完成源码交付和本地待发冻结。** [原候选 C3](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/receipt.md) 保留为历史验收。正式重制批次使用框架 `377d7acc`，版本同为 `11.0.0-preview.1`，按生产提交和逐件摘要区分。

| 已完成范围 | 结果与复跑入口 |
| --- | --- |
| [源码交付 7/7](../../openspec/changes/archive/2026-12-11-deliver-next-major-core-source/receipt.md) | [PR #2](https://github.com/dusdong/aspnetboilerplate/pull/2) 合入维护仓 `dev`。Windows x64 和已有两个 ARM64 环境各 1,736 通过、7 跳过。协调仓 `e927ee95` 只推进框架指针，六个子模块实际回读和 R0 复验通过。历史主仓 `1b470dd8` 保留旧框架 `4ee958b9`。 |
| [本地待发冻结 9/9](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md) | 11 对归档及 871 项 Source Link 实际取件均通过。[最小后端](../../validation/minimal-backend/README.md#下一主版本候选)、映射及 [Samples 升级与回切](next-major-samples.md) 均使用本批实物。原库回切保留 K1 和 K2。按[独立清单](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/manifest.json)核对领取的材料。 |

##### 首个单目标预发布版的发行安排

`v11.0.0-preview.1` 已于 2026-12-11 公开。附注 tag 与实际托管工作流都落在 `ba05ec3d`，框架生产提交为 `42f4ecca`。GitHub 已匿名核对 Release、校验附件及稳定 Latest。[发行回执](next-major-preview-release.md) · [逐件上传与匿名回读](next-major-preview-package-readback.json)

| 已完成阶段 | 结果与复跑 |
| --- | --- |
| 1.1–2.2 发行准备 | 冻结逐件清单、托管放行及断网演练已交付，专用策略覆盖十一包。同次正式发行提交的仅登录已通过，上传跳过。[托管发行手册](next-major-preview-hosted.md#23-修订批次-tag-与草稿) |
| 依赖修订 8/8 | 十一对修订实物、四入口冷还原、原库回切及托管错批已独立复验。[修订批次交接](next-major-preview-revision/receipt.md#集成交接与待发状态) · [修订任务](../../openspec/changes/archive/2026-12-11-remediate-next-major-preview-dependencies/tasks.md) |
| 2.3–3.2 托管发行 | 十一主包与十一符号各由一次托管运行受理。十一份签后主包和十一份公开 PDB 均通过验真。[逐件上传与回读](next-major-preview-package-readback.json) |
| 4.1–4.3 公开消费与交付 | 仅用公开源完成最小后端、`net9.0` 对照、映射、Samples 空库安装和隔离 SQL 升级回切。独立复核后从原草稿公开校验附件。[公开安装与核验](next-major-preview-public.md) · [任务与验收条件](../../openspec/changes/archive/2026-12-11-publish-next-major-preview/tasks.md) |

以上为旧编号的历史发行过程。现在按[撤回记录](framework-preview-withdrawal.md)核对状态，常规安装使用 `v10.5.4` 完整框架及后续单包说明。[稳定版安装](r5-public-install.md#webhook-出站保护安装)


**R5 单独接续。** 整窗到期或收到整窗指令时，按[来源检查点](#r5-维护窗口与来源接续)并行核查三组。外部采用方可先交单入口材料。Angular、macOS 适配器、跨实例恢复和 R6 按[各自的证据或需求](#按证据或需求接续的事项)启动。本次排期沿用原回执和检查点。

##### Samples 的 SqlClient 连接与 JwtBearer 认证复验

**2026-12-08，A、B、C 共 9/9 项验收通过并归档。** 两代各自使用专用隔离库。四项 SqlClient、两项 JwtBearer 实载与对应精确包成员一致。两代 Migrator 分别完成 29 条有序迁移历史；两代 Host 的无凭据请求均为 401，Bearer 请求均返回同租户唯一业务行，与独立 SQL 对账。[逐入口脱敏回执](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md) · [运行时与实载验收规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-samples-的数据库驱动与认证包差异可按实际入口和业务结果复核)

| 工作包 | 实际结果 | 下轮使用方式 |
| --- | --- | --- |
| B · .NET 10 常规验收 | 两入口分别实载 .NET 和 ASP.NET Core `10.0.15`，SqlClient `6.1.7`，Host 另实载 JwtBearer `10.0.15`。 | 按影响选 `--entry migrator` 或 `--entry host`，Host 单入口从已核验的合成备份恢复。同批两入口可用默认命令按迁移、认证的顺序复跑。[命令、取件与备份准备](../../eng/r5-samples-runtime/README.md#按受影响入口复跑) |
| A · .NET 9 迁移源端 | 一次性封存。入口实载 `9.0.10`，SqlClient `5.1.6`，Host 另实载 JwtBearer `9.0.10`。 | 改动涉及旧材料时先做离线复核。迁移、回退和具名旧应用的运行路径受影响时，再按封存条件取件并复验进程。[封存与复跑](../../eng/r5-samples-runtime/README.md#一次性封存-net-9-源端) |
| C · 离线交接 | 普通克隆断网复核两代 170 件。通用同名 DLL 与跨代 Host 记录各使整批退出 `1`，其余 17 项保持可核，恢复后 19 项逐字节一致。 | 取得两代脱敏原件和独立摘要后，按回执重算。[离线命令](../../eng/r5-samples-runtime/README.md#普通克隆离线核对) · [请求与迁移记录损坏的复验结果](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md#host-请求与迁移行号诊断) |

固定模板 `2e953687` 按新装指南将六个应用项目从 `net9.0` 切换到 `net10.0`，两入口均从 nuget.org 冷还原并构建成功。本次 SDK 为 `10.0.404`，可用共享框架补丁为 `10.0.15`。部署采用当时受支持的服务补丁。现行 `10.5.x` 的旧 TFM 兼容承诺继续按包执行，当时另行立项的单目标核心已用于历史 .NET 10 预发布。[新装与 TFM 实证](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md#新装和维护政策复核)

这批材料用于固定 Samples 的定向业务复验。外部应用可随到件先核单入口或同角色的两代图，两代 Host／Migrator、宿主、隔离库、可恢复备份及业务键到齐后启动该应用现场迁移。整窗到期或收到明确整窗指令时，可并行下达上游、公告与部署、采用反馈三包。其余具名事项沿本节的既有触发条件单独排期。[归档任务](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/tasks.md) · [采用方现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) · [维护窗口接续点](r5-manual-window-2026-12-07.md#来源与接续)

##### 同一迁移入口的还原包差异

**2026-12-08 已归档，8/8 项通过。** 采用方可用同一 Web.Host 或 Migrator 的两份最终还原图，查明迁至 .NET 10 时哪些直接或传递包新增、移除、换版或版本相同，并追溯各自的引入路径。普通克隆断网验收两组各自退出 `0`，逐项核对 207 行及 357 条引入路径。归档前修正了解析版本校验及报告写出失败的退出语义，断网复核同组读数一致。一项要求和六个场景已同步到稳定规范。[稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-采用方可按同一根项目离线比较两代实际解析的包) · [采用方命令](r5-site-runtime-migration.md#比较同一入口的两代还原图) · [断网对账回执](../../openspec/changes/archive/2026-12-08-compare-r5-consumer-restore-graphs/receipt.md) · [归档前返修](../../openspec/changes/archive/2026-12-08-compare-r5-consumer-restore-graphs/receipt.md#归档前返修)

| 工作包 | 结果 | 验收交付 |
| --- | --- | --- |
| A · 比较命令 | 通过 | 校验同一根项目的两侧独立摘要、目标和包图，输出逐包分类、版本及引入路径。 |
| B · 独立期望表 | 通过 | 四份原图均与归档独立摘要吻合，固定 Host 两侧的包 ID 并集为 122 项，Migrator 为 85 项。 |
| C · 断网集成 | 通过 | 逐行对账通过。整份错角色、代际颠倒、单字节变动及带正确摘要的无效图均按侧报告原因。补回后两组报告与首次逐字节一致。 |

采用方只取得一个角色的两代图即可核对该角色。若要判定数据库和业务迁移是否可行，按下方现场准备条件另行取件。维护窗口、适配器、Angular 及跨实例恢复沿各自的启动条件接续。[八项实施任务](../../openspec/changes/archive/2026-12-08-compare-r5-consumer-restore-graphs/tasks.md) · [现场准备记录](r5-site-runtime-migration.md#实际采用方的准备记录)

##### 两代 Web.Host 与 Migrator 的发布交接

**2026-12-08 已归档，8/8 项完成，四入口接收 4/4。** 从固定 Samples `19de4d9f` 实际发布 SimpleTaskSystem 两代 Web.Host 和 Migrator。四份清单共 54 项，其中 46 项维护 DLL 与签后原包的精确成员逐字节一致。接收方在固定 `aee291bc` 的普通克隆中断网核实四行。按预期入口核对交接的一项要求和三个场景已同步到稳定规范。[稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-两代发布的交接结果可按预期入口独立复核) · [四入口回执](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md) · [归档任务](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/tasks.md)

| 工作包 | 实测交付 |
| --- | --- |
| A · .NET 9 源端双入口 | SDK `10.0.404` 发布并采集 Host、Migrator，直接重读 13／10 个维护 DLL，留存两套原件及独立记录。 |
| B · .NET 10 目标端双入口 | 使用同一源码和 SDK、独立输出和缓存，直接重读 13／10 个维护 DLL，留存两套原件及独立记录。 |
| C · 四入口接收 | 角色或代际错放、缺件、清单损坏和构建记录重复字段均定位到对应行，其余三行继续通过。补回同轮原件后恢复 4/4。外部设置为 `ascii:strict` 或 `utf-16` 时，逐行报告和整批结果均可按 UTF-8 读取。[接收命令](r5-site-runtime-migration.md#两代四入口接收复核) · [返修复验](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#接收示例修订后复验) |

若外部采用方先到一个入口，可立即按单入口指南复核；其两代入口、隔离库、可恢复备份与业务键齐备后，再安排现场迁移。维护窗口到期或取得整窗指令后，上游、公告与部署、采用反馈三组可并行核查，各自沿原检查点接续。两版适配器、Angular 两条活动变更、跨实例恢复和 R6 按本节已登记的触发条件单独下达。[采用方准备记录](r5-site-runtime-migration.md#实际采用方的准备记录) · [窗口来源与接续](r5-manual-window-2026-12-07.md#来源与接续)

##### 采用方发布预检材料的采集与移交

**2026-12-08 已归档，8/8 项通过。** 两项要求和四个场景已同步到稳定规范。构建方用 `capture` 采集同次发布的三件材料，将三个 SHA-256 独立保存在 UTF-8 构建记录中。旧接收端 `aee291bc` 在断网普通克隆中用 `publish` 核实了两个维护 DLL。[构建侧采集](r5-site-runtime-migration.md#构建侧采集与交接) · [接收侧复核](r5-site-runtime-migration.md#接收侧留存复核) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-构建方可从一个通过预检的入口生成最小留存材料) · [归档验收回执](../../openspec/changes/archive/2026-12-08-capture-r5-consumer-preflight-evidence/tasks.md#独立交接验收回执)

| 工作包 | 实施与验收结果 |
| --- | --- |
| A · 采集 | 复用 `publish` 的目录核对结果，原样复制 assets 和 deps，新生成发布摘要清单。`d96d4645` 复验了中文名称的记录编码和关闭输出管道后的回滚。定向回归 55/55，维护 Python 全套 559/559。[归档前构建记录复验](../../openspec/changes/archive/2026-12-08-capture-r5-consumer-preflight-evidence/tasks.md#归档前构建记录复验) |
| B · SDK 对照 | 用 SDK `10.0.404` 和本地原始签后 nupkg 发布 `net10.0` 框架依赖 Web.Host。独立计算入口 deps、入口 DLL 及两个维护 DLL 的发布摘要。 |
| C · 接手验收 | 两份原始 JSON 逐字节一致，清单四条均与 B 对账。断网留存复核通过两个维护 DLL。副本缺 DLL 和清单仅改字节均退出 `1`，补回同轮原件后退出 `0`。 |

##### 采用方迁移前的公开包组合预检

**2026-12-08 已归档，8/8 项完成。** 两项要求和七个场景已同步到稳定规范。采用方可用自己的 .NET 9 或 .NET 10 框架依赖入口核对还原图和发布资产。两组各四张真实入口图及两个小闭包通过。四个历史入口核对了 46 项留存摘要，受控 Web.Host 目录重读了 13 个签后 DLL。三轮审查的七项返修均已断网复验，最终候选定向回归 52/52、维护 Python 全套 549/549。[采用方指南](r5-site-runtime-migration.md#预检一个入口的还原图) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-采用方可离线预检指定入口的公开-r5-包图) · [归档任务与返修记录](../../openspec/changes/archive/2026-12-08-verify-r5-consumer-package-preflight/tasks.md)

| 工作包 | 采用方核对范围 |
| --- | --- |
| A · 包图 | 按显式 target 核对根项目、实际维护包版本和引入路径。对照 `v10.5.4` 两份签后表，接受真实子集，诊断旧版混用、还原冲突和输入失配，并指出独立引擎 `14.0.2` 的适用边界。 |
| B · 发布资产 | 复用 A，核对同一入口的 `.deps.json` 和选中运行 DLL。独立锚定的留存清单和直接读发布目录均可单独核对，各自登记证据来源及待核项。[采用方命令](r5-site-runtime-migration.md#预检同一入口的发布资产) |

##### 现场 Samples 共享运行时公告复核

两包已用 2026-12-07 历史原件在普通克隆中断网独立验收，9/9 项通过。2026-12-08 归档，两项要求和四个场景已同步至稳定规范。范围是 macOS ARM64／`osx-arm64` 框架依赖部署的现场 .NET 9 源端与 .NET 10 目标端，各一组 Web.Host 和 Migrator。维护窗口、新事件和其他组合沿后面的条件事项接续。[OpenSpec 两包归档](../../openspec/changes/archive/2026-12-08-replay-r5-samples-shared-runtime-advisories/tasks.md) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-普通克隆可离线核对现场四入口的共享框架实载) · [实载复核](r5-window-source-replay.md#现场-samples-四入口的共享运行时身份) · [公告复算与对账](r5-window-source-replay.md#现场-samples-共享运行时公告复算与对账)

共享运行时复核随主仓 `91f1e826bc8abb9a13330fab1d27659b0d79657f` 交付。2026-12-08 留存回执记录同一 SHA 的 R0 基线、维护 Python 全套 504/504、R5 匿名回归 54/54 均通过。[R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47934751377/job/147032328901) · [维护工具 Python 回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47934751240/job/147032327232) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47934751441/job/147032327174)

| 工作包 | 交付和验收 |
| --- | --- |
| A · 四入口实载身份 | 四组探针和宿主跟踪与回执相符。两套共享框架在源端两进程均实载 9.0.10，在目标端两进程均实载 10.0.15。单独缺目标 Web.Host 探针时，其余三个入口仍可核实。 |
| B · 共享框架产品公告 | 从九组件仓原页按实载逐入口复算 170 条产品区间。源端两入口各命中 36 条，目标端各命中 0 条，680 条均与留存分析对账相符。缺公告原页时完整合计待核；留存分析单独缺失或改动时保留复算结果。 |

##### 已交付的窗口与离线复核

**B · 12 月 7 日人工维护窗口已通过独立复核，7 项任务随 `8951d0c` 归档，交付与同提交 CI 回执随 `11bd0ff` 登记。** 当轮 14 个入口中，12 个无需维护包补丁，2 个暂不能判定，0 个确认需补丁。已抽核六分支、两路主仓反馈和现场 .NET 9 Core 子图。四份 NuGet 输出已在断网条件下复算并与留存结果逐字节一致。[人工窗口回执](r5-manual-window-2026-12-07.md#独立复核与交接) · [归档交付与托管验证](../../openspec/changes/archive/2026-12-07-review-r5-next-maintenance-window/tasks.md#git-交付与托管验证)

| 批次 | 启动与交付 |
| --- | --- |
| A · Samples 回执诊断 | 4.2 已通过独立复核，Samples 变更完成 10/10。整段 `provider` 缺失时报告 `processes.target-host.provider`。同一候选的三条断网正例均退出 0，三个单点反例均按预期退出 1。维护 Python 全套 456/456 通过。[复跑结果](r5-site-runtime-replay.md#离线核验) · [4.2 与整包验收](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#4-复审后续) |
| A 的收尾 | 稳定规范与 10 项归档任务已随 `f8a5903` 交付，三项托管检查首次通过，交付回执已随 `7dac67f` 发布。[稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-现场迁移回执可离线对账实载组件与各库身份) · [Git 交付与托管验证回执](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#git-交付与托管验证) |
| 离线复核 1/2 | 普通克隆可从外置保管材料核对三仓六分支的 ref、提交对象与固定 Compare，以及主仓 Issues、仓库级评论的原请求、末页和接续点。材料齐备的分支和路由可独立移交。[第一包复跑](r5-window-source-replay.md#普通克隆断网运行) |
| 离线复核 2/2 | 普通克隆可复算窗口四份 NuGet 输出，对账现场 .NET 9 Web.Host Core 子图的 48 个包、实际名 1 条和上游名 3 条。原件不齐时按报告补件，保留可独立验证的结果。[第二包复跑](r5-window-source-replay.md#现场-core-子图与四份-nuget-输出) |

两包离线原件复核已验收 9/9，工具和归档随主仓 `21927b7` 交付，托管回执随 `a6d8d50` 登记。后续取件按复跑指南联系对应材料保管人。[原件交接](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#实施验收与原件交接) · [交付与托管结果](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#git-交付与托管验证)

**窗口复核诊断两包均已通过独立复审，9 项任务已归档，四个场景已同步到稳定规范。** 接手者可根据报告区分历史 A 批清单、窗口留存输出和本机工具，分别补件或恢复执行环境。[基线观察与修复验收](r0-r5-review-findings-2026-12-07.md#窗口原件复核的两项诊断问题) · [OpenSpec 归档](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/tasks.md)

| 工作包 | 可独立验收的交付 |
| --- | --- |
| 1 · 历史清单身份 | 历史组运行前核对 A 批公开摘要。仅尾部多一个 LF 时，指出历史输入与 A 批保管人。真正失配的留存输出继续指向窗口保管人。其他输出与 Core 可继续核对。[第一包](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/tasks.md#1-第一包--历史清单身份及留存输出归责) |
| 2 · 本机工具诊断 | 缺 `dotnet` 时三组匹配及 Core 区间待核实，快照差异可独立通过。缺 `cmp` 时保留四组复算及 Core 历史对账。报告给出受阻环节及复核执行者。[报告读法与恢复步骤](r5-window-source-replay.md#本机工具缺失) · [第二包](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/tasks.md#2-第二包--本机工具诊断及整体验收) |

窗口复核诊断已随主仓 `05d0f2b17784e8bd2a79145c5d844498656fc7d0` 交付。普通克隆完成九种真实材料与工具对照，定向回归 47/47。该提交在 `main` 推送后的 R0 基线复验、维护工具 Python 和 R5 匿名回归均通过，其中维护 Python 全套 483/483，R5 匿名回归 54/54。[验收任务](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/tasks.md#2-第二包--本机工具诊断及整体验收) · [R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47820868292/job/146634714342) · [维护工具 Python 回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47820868444/job/146634714901) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47820868076/job/146634714046)

首次离线原件复核交付时维护 Python 全套为 479/479。本轮共享运行时复核候选的四组定向回归为 53/53，维护 Python 全套为 504/504，归档前全仓 OpenSpec 严格校验为 18/18。[本轮验收](../../openspec/changes/archive/2026-12-08-replay-r5-samples-shared-runtime-advisories/tasks.md#本地独立验收) · [首次离线复核回执](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#实施验收与原件交接)

##### R5 维护窗口与来源接续

**后续维护窗口与具名事件按触发条件接续。** 既有窗口到期或收到明确整窗指令时，复核上游、包公告与部署、采用方反馈三组。具名事件按涉及来源和入口局部复核。只推进实际查完的来源。已有证据在来源、时点和适用范围一致时按原摘要复用。缺证来源保留原检查点。[接续规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-维护窗口按各来源的完整覆盖独立接续)

消费图清单的包数对账已随主仓 `e11013d` 交付。统计覆盖面时，使用已核验图的 `packages` 长度。[原问题与修复验收](r0-r5-review-findings-2026-12-07.md#消费图报告会接受错误的包数)

| 来源 | 各自下次起点 |
| --- | --- |
| 三仓上游 | 六分支沿 12 月 7 日各自完整 SHA，列表按各端点查询起点前一秒重叠，整组最早 `2026-12-07T06:05:00Z`。 |
| NuGet VulnerabilityInfo | 完整采集 `2026-12-07T06:06:32Z`，最新列举页 `2026-12-06T23:44:47.4625503Z`。 |
| GitHub NuGet | modified 重叠 `2026-12-07T06:06:38Z`，新增包名补查存量。 |
| Microsoft | 正式发行与合并源 `2026-12-07T06:09:03Z`。服务 Issues 和仓库级评论各自从 `06:09:35Z`、`06:09:36Z` 接续，九组件仓按各自的 `06:09:31–06:09:32Z` 记录。 |
| CVE-2026-56158 | 单项继续保留 `2026-11-30T23:05:28Z`，取得现代 .NET 组件、受影响及修复区间、OS／RID 与发行形态后，由部署负责人按原宿主和资产核定。 |
| 主仓全部状态 Issues | 从 `2026-12-07T06:12:21Z` 重叠继续，单独核验末页。 |
| 主仓仓库级 Issue 评论 | 从 `2026-12-07T06:12:21Z` 重叠继续，单独核验末页及有结果时的父项。 |

各端点精确回执见[来源与接续](r5-manual-window-2026-12-07.md#来源与接续)和[窗口证据索引](r5-manual-window-2026-12-07-evidence.json)。

**Samples 自维护隔离迁移已于 2026-12-07 完成 5/5，随主仓 `de397d3` 归档。** 已用公开 R5 两代两入口在同一候选库核对实载、29 条迁移、同租户原业务、目标新增业务及两份独立恢复点。其他采用方按自己的应用、两代入口、隔离库、备份和业务键复验。[Samples 现场回执](r5-site-runtime-migration.md) · [复跑入口](r5-site-runtime-replay.md)

**本轮 Samples 的现场回执和 NuGet 公告核验均已通过。** 断网核验对账六进程各三项必需实载、各阶段独立 SQL 读数与恢复介质，两条固定源码路径均核对同一 252 份文件。完整 NuGet 快照已匹配现场 .NET 9 两入口与六个子图，.NET 10 八图逐项对照历史。两个 .NET 9 最终入口无实际包名命中，三个子图引用的 `System.Text.Json 6.0.0` 在子项目新增独立消费或部署时复查。两代入口的 AutoMapper 上游命中沿用同摘要签后 DLL 的既有回补证据。[现场回执核对](r5-site-runtime-migration.md#普通克隆核对) · [公告核对与处置](r5-nuget-consumer-graph-review.md#12-月-7-日现场-samples-公告核对) · [本轮 OpenSpec 任务](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md)

复审后续补齐了五项 NuGet 离线复算的公开命令与输出摘要校验。[五项复算](r5-nuget-consumer-graph-review.md#本轮材料与离线复算) · [复审任务](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#4-复审后续)

##### 按证据或需求接续的事项

| 条件事项 | 何时接续 |
| --- | --- |
| AUTH-02 | 现为 2/4。公开锁或封存双包任一侧取得可定位的可信采集运行、脱敏原件与独立摘要，用 `replay --side` 先核验到件侧的 `false` 和 Observable 报错。四组实包回执齐备后更新整体范围。[现行任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) |
| 冻结 ERROR-01 | 4/5 保留两侧旧冻结组合在错误关闭后页脚仍禁用的实测偏差。需要复查时带上对应两侧实物和原回执。修复模板候选沿单独的双侧验收。[冻结任务](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md) · [模板修复验收](r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选) |
| macOS 当前适配器 `10.5.4` | 指定宿主、SDK、信任链、签名实物或依赖边有可核实变化时，按原严格签名策略和空缓存复验单根与常规 `SimpleTaskSystem.Web.Host`。严格还原通过后再核对 Release、实载和业务映射。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) |
| macOS 历史适配器 `10.5.2` | 同样按对应版本的宿主、SDK、信任链、签名件或依赖变化触发，按实际内核及采用方输入严格冷还原单根和真实 `InterceptionProbe`。按该版本的运行证据独立决定是否改包。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) |
| #4604 下游 | 取得真实下游的根包、精确依赖路径、映射配置和业务影响，或维护者明确选择扩大支持范围时，评估相应 Collection 或适配器入口的联动范围。[各下游入口](r5-mapper-4604-release-scope.md#各下游入口的最少变更) |
| 部署方 .NET 9 | 仍实载 .NET 9 的部署方按实际两入口安排向 .NET 10 LTS 迁移。先核对共享框架、隔离库与备份，再复验 Migrator 迁移、Host 同租户读回和恢复能力。Samples 自维护结果适用于已登记的样例组合。[现场证据与边界](r5-site-runtime-migration.md) |
| 其他采用方迁移 | 两代 Host／Migrator、应用源码或发布物、宿主、隔离库、可恢复备份和业务键齐备后，在采用方组合上建立源端基线。[现场准备记录](r5-site-runtime-migration.md#实际采用方的准备记录) |
| 跨实例 SQL Server 恢复 D | 有具体采用需求或准备发布跨实例指南时单独立项，以离开源卷的备份、独立恢复和原版 Host／SQL 读回验收。[恢复 D 的边界](#四份文档交付与普通克隆六项复跑) |
| R1 原件交接 | 实际交接时从接收者可取得的归档恢复选定 TRX、DLL 和日志，登记取得途径及摘要。[证据范围](r1-efcore-query-filter.md#证据范围) · [阶段审查问题清单](r0-r5-review-findings-2026-12-07.md) |
| R6 架构演进 | 有具名消费场景、可量化收益和迁移预算时，按兼容边界独立评估 Mapperly、日志或拦截器调整。[R6 路线](fork-roadmap.md#r6将架构演进作为可选择的能力) |

以下按批次保留当时的输入、启动条件、验收和交付经过。

##### 12 月 5 日公开维护窗口

**本地复审与归档完成，6/6 项通过。** 该轮审查记录和归档任务已收入主仓 `dbde3ccc`。签后 `v10.5.4` 在固定模板四入口和 SimpleTaskSystem 两入口均无需补丁。NuGet 唯一新增的 `ajaxpro.2` 在六入口的实际解析名和上游原名均未命中。[本地交付验收](r5-maintenance-window-2026-12-05.md#本地交付验收) · [六入口决定](r5-public-patch-review.md#2026-12-05-公开维护窗口决定)

- **主仓归档。** “同一公开版本的公告源更换基础页”场景已同步至稳定规范，本轮变更已归档。全仓及归档严格校验、维护文档与归档制品的双向链接核对均通过。[稳定规范](../../openspec/specs/maintenance-release-review/spec.md#scenario-同一公开版本的公告源更换基础页) · [归档任务](../../openspec/changes/archive/2026-12-05-review-r5-public-maintenance-window/tasks.md)
- **部署行动。** 两个历史 .NET 9 入口迁往 .NET 10 LTS 时，分别记录 Web.Host、Migrator 实载的 .NET 与 ASP.NET Core 版本。在隔离库核对 Migrator 的迁移记录，再由 Host 读回同租户业务数据。`CVE-2026-56158` 由部署负责人续查官方组件、版本及平台范围；范围关联实际应用包或维护源码时，由包维护者重审对应入口。[运行时迁移记录](r5-runtime-migration-review.md) · [单项产品范围](r5-maintenance-window-2026-12-05.md#cve-2026-56158-产品范围)
- **下轮维护。** 到维护窗口或出现新事件时，各来源从各自检查点续查。AUTH-02 按任一侧可信实包回执和独立摘要推进，跨实例 SQL 恢复 D 按采用需求或指南发布计划立项，冻结 ERROR-01 保留旧模板历史结果。[该窗口检查点](r5-public-patch-review.md#12-月-5-日各来源的下轮检查点)

<a id="可批量下达的-r5-工作"></a>

##### 已交付的 R5 工作批次

| 工作 | 启动条件与交付 |
| --- | --- |
| 12 月 5 日审查归档 | 本地已同步规范并归档，6/6 项完成。双向链接、Git 差异和子模块指针均已核对。主仓 `dbde3ccc` 已收录该批材料。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dbde3ccc2438bc69be512fc902fd2c501db20feb) · [本地验收](r5-maintenance-window-2026-12-05.md#本地交付验收) |
| .NET 9 现场迁移 | 12 月 5 日固定模板已通过隔离演练，12 月 7 日 Samples 自维护实例完成现场验收 5/5 并归档。两轮各按各自发布物、业务和恢复边界核对。[Samples 现场回执](r5-site-runtime-migration.md) · [归档迁移任务](../../openspec/changes/archive/2026-12-07-verify-r5-site-runtime-migration/tasks.md) |
| AutoMapper #4604 签后验证 | 原实测 4/4，两次独立冷还原复现同一配置异常，两例均无目标值。复审追加的退出码与回执判定、上级构建属性隔离、普通克隆复验均已完成。离线比较的轮次归属与回归已通过，9/9 已本地归档。[事件决定](r5-public-patch-review.md#2026-12-05-签后映射事件复审) · [实包结论与独立评估范围](r5-public-patch-review.md#automapper-4604-签后实包复核) · [公开复跑归档](../../openspec/changes/archive/2026-12-05-verify-r5-mapper-nullable-runtime-mapping/tasks.md) |
| AutoMapper #4604 修复候选 | 独立引擎 `14.0.2-local.1` 已通过冷还原及回退。公开 Collection 和两版适配器仍精确依赖 `14.0.1`。稳定双包和两仓 Git 已分别交付给发行任务，签后复验结果见独立引擎发行记录。[补丁与验收计划](r5-mapper-4604-patch-plan.md) · [候选归档任务](../../openspec/changes/archive/2026-12-05-fix-r5-mapper-nullable-runtime-mapping/tasks.md) |
| AutoMapper #4604 发行范围评估 | 4/4 已完成并本地归档，评估需求已同步稳定规范。四个消费入口和两版适配器的严格还原原件已核对，维护者已选首批仅发直接引擎 `14.0.2`。联动范围按实际采用入口和精确反向依赖决定，签后消费按所选范围验收。[发行范围与交付顺序](r5-mapper-4604-release-scope.md#供维护者选择的发行路径) · [评估归档](../../openspec/changes/archive/2026-12-05-assess-r5-mapper-patch-release-scope/tasks.md) |
| AutoMapper #4604 独立引擎公开发行 | 正式发行 **8/8**。主仓 `dbde3ccc` 记录引擎 `c83883c9`。nuget.org 签后主包、官方 PDB、公开三段消费及回退均已核对。已匿名读回附注标签、Release 正文及两件冻结归档和校验附件。稳定规范已同步，发行任务已本地归档，归档已随主仓 `f2b01620` 交付。[归档交付与 CI](r5-public-release.md#归档交付与同提交-ci) · [公开 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [公开发行回执](r5-mapper-4604-public-handoff.md#公开-release-回执) · [公开发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md) |
| 协调提交 CI 与历史补测 | 首轮两项通过，R0 的 `Abp.Tests` 唯一失败是缓存计数预期 2、实测 3。原作业复跑 1,313 项通过、0 失败、2 项历史未执行。同提交复跑通过，首轮原因未定。Webhook 正式冻结件的 66 个成员核验通过，历史八项在协调提交断网复跑 8/8。[R0 两轮证据](r0-coordinator-ci-2026-12-05.md) · [R0 复核任务](../../openspec/changes/archive/2026-12-05-review-r0-coordinator-ci-rerun/tasks.md) |
| 独立引擎发行材料与归档 | R0 已本地归档，独立 NuGet 策略已回读为 `Active`，仅允许本批工作流推送 `Du.AutoMapper` 新版本。公开说明和校验附件底稿的材料准备 **4/4** 已同步规范并本地归档。[分批安排与验收条件](r5-mapper-4604-publication-readiness.md) · [材料准备任务](../../openspec/changes/archive/2026-12-06-prepare-r5-mapper-release-evidence/tasks.md) |
| 观察器 Host 的历史 Samples 基线 | Samples `ca9eb2e9` 的 `R5Sample=true`、`ObserveTaskAudit=true` 已验收 **4/4**，稳定规范已同步并本地归档。同轮 219 条实载、两笔 HTTP 查询与 SQL 审计均可复核，等长错文及不同 PID 回执独立重放均退出 1。原六入口按历史输入引用。[正式验收与复跑](r5-sample-observed-host.md) |

##### 发行后的首轮维护窗口

12 月 6 日的四批维护成果已随主仓 `03b934b9` 交付，三项 CI 通过。离线重放自动回归验收归档 4/4 已随 `7ab557108c6cfebba1c1c1b1229ccb8c672fcb00` 推送，该提交实际唯一触发的维护工具 Python 回归通过。两版适配器随后在 Windows 11 ARM64 参考机完成公开源严格冷还原、四包验签、Release 构建和最小映射探针，参考验收 4/4 的十个路径已随主仓 `b44dd6a7` 推送，实际触发的维护工具 Python 回归通过。Barn Ubuntu ARM64 两版同样通过完整参考验收，已逐版对照同版 Windows，Linux 4/4 归档的 11 个路径已随主仓 `0f8cb80b` 推送，维护工具 CI 首轮 CONF-01 49/49、全套 422/422。[Linux 交付与 CI](r5-adapter-linux-reference.md#归档交付)

适配器目标宿主专项 **4/4** 已归档并随主仓 `2b118be6` 交付。指定 macOS ARM64 上，`10.5.4` 单根和常规 SimpleTaskSystem.Web.Host，及 `10.5.2` 单根和真实 InterceptionProbe，均在包签名阶段原生退出 1。Release、实载和同轮业务未到。时间戳诊断已复核至 G2／G3 共用中间证书和本机 Apple Valid 规则，专项 4/4 已同步稳定规范，与目标宿主专项同批交付，维护工具 CI 首轮通过。两版包侧仍暂不能判定。该专项收口时，现场迁移仅完成准备清单。12 月 7 日 Samples 结果见[Samples 现场回执](r5-site-runtime-migration.md)。[目标宿主正式回执](r5-adapter-strict-restore.md) · [链诊断与复验条件](r5-adapter-target-follow-through.md) · [Windows 参考机回执](r5-adapter-windows-reference.md#参考机分版结果) · [Linux 分版对照与复跑](r5-adapter-linux-reference.md#同版-windows-对照)

2026-12-06 的审查已完成 **6/6**，稳定规范已同步，任务已本地归档。已按公开说明复跑独立引擎的三段消费，并汇总上游、包公告、运行环境及两路采用反馈。直接引擎、Collection 及六个固定应用入口按已验配置无需补丁，两版适配器均完成目标宿主失败取证，包侧仍暂不能判定。公开反馈未新增 #4604 联动需求。部署方继续推进 .NET 9 迁移与 CVE-2026-56158 单项复查。当时现场迁移为 1/5，AUTH-02、跨实例恢复 D 与冻结 ERROR-01 沿各自条件接续。[十个入口及承接方](r5-public-patch-review.md#十个入口的维护包判定) · [分来源下轮检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [独立事项的启动条件](r5-post-release-review-2026-12-06.md#有触发条件的工作) · [本轮归档任务](../../openspec/changes/archive/2026-12-06-review-r5-standalone-mapper-public-baseline/tasks.md)

##### Linux 参考验收交付后的安排

| 工作 | 启动条件与承接方 | 验收或交接点 |
| --- | --- | --- |
| 样例审计观察版 Host | **4/4** 已完成，同一观察版 Host 的实载、任务与审计原件已对齐。 | 样例复核已覆盖正常重放、错文和错配进程。引用结论时带上当前 Samples 提交、两个构建选项和运行环境。[验收与对账](r5-sample-observed-host.md) · [归档任务](../../openspec/changes/archive/2026-12-06-verify-r5-sample-observed-host/tasks.md) |
| 适配器采用方宿主 | **4/4**。两版目标宿主的严格失败回执与分版决定已归档并交付。 | 两版包侧均暂不能判定。有可验证的宿主、SDK、签名或依赖变化时，按版本与入口复验。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) |
| 指定宿主回执的离线交接 | 第一批 17 个路径已随 `e76a0177` 交付。普通克隆从该提交断网复跑两种模式，两份报告均与候选逐字节一致。 | 同提交托管的新增八例各通过一次，CONF-01 49/49、全套 430/430，R5 匿名回归和 R0 基线复验通过。交付验收 **5/5**。[第一批交付与同提交验收](r5-adapter-target-replay-delivery.md) |
| 第二批归档交付 | `35df12bf` 唯一父提交为 `e76a0177`，冻结的 6 个新增及 2 个修改已快进交付，远端分支和实际树已回读。 | 同次推送的唯一托管作业实际检出 `35df12bf`，CONF-01 49/49、全套 430/430，八项回执回归各通过一次。[第二批提交](https://github.com/dusdong/du.aspnetboilerplate/commit/35df12bf4c7e491071644cad5af693d51c453420) · [第二批托管作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47655897498/job/146102091290) |
| 两轮 NuGet 公告差异复算 | **4/4 已归档并交付**。三轮原件已核对。12 月 3 日到 5 日仅新增一条 `ajaxpro.2` 公告，5 日到 6 日三类差异均为零。 | 主仓 `5c3dc13f` 交付 25 个路径，三个 CI 作业首轮通过，托管新增 13 例各执行一次，全套 443/443。[材料、命令及同提交验收](r5-nuget-snapshot-diff.md#仓内人工样本与回归) · [归档任务](../../openspec/changes/archive/2026-12-06-review-r5-nuget-snapshot-diff/tasks.md) |
| 按入口复算完整 NuGet 公告的命中 | **4/4 已归档并随主仓 `473deac0` 交付**。12 月 6 日快照的十个入口、12 份最终图和 18 个子图引用已按原件复算。 | 同提交三个托管作业首轮通过，维护工具全套 448/448。用交付代码复算的历史报告与归档逐字节一致。[复算材料与命令](r5-nuget-consumer-graph-review.md) · [交付提交与 CI](r5-maintenance-review-2026-12-07.md#交付提交与-ci) |

##### 本地总命令的漏跑与重复替代

从归档主仓 `b8eb9dc`、Samples `ca9eb2e9` 接续。该版本按原始调度执行八条业务命令，六项全部通过。在隔离进程只移除等值正例，或保留标签再执行一次 `handoff`，第六项和整轮仍报告成功。B 和 C 共用一份 OpenSpec，先修正本地判定，再验证维护 CI 能检出判定退化。[三轮复现](../validation/r5-local-offline-suite/dispatch-coverage-review.md) · [OpenSpec 提案](../../openspec/changes/archive/2026-12-04-fix-r5-offline-suite-dispatch-coverage/proposal.md)

| 工作包 | 进度 | 交付与验收 |
| --- | --- | --- |
| A · 两段历史文档 | 已交付 `d2c31d6`、`8a4d63d` | 两侧首次构建告警各有 CS1591 234 条、CS1570 4 条，原版另有 CS0618 1 条。逐项读回 13,392 个缓存保留副本，长度和摘要均与恢复清单及删除日志吻合，实际写回仍待需要时执行。[告警](../validation/samples.md#int-08-并发隔离) · [恢复来源](../validation/samples.md#simpletasksystem-公开指南独立复跑) |
| B · 八个入口的实际调用 | 2/2 | `c93f348` 的正常调度八个入口各一次。漏跑与重复替代分别启动七次、八次，均检出等值正例缺失，后者另检出 `handoff` 执行两次。两轮前五项通过，第六项失败，整轮退出 1。[复跑与诊断](../validation/r5-db-offline.md#核对八个实际调用) |
| C · 维护回归与同提交验收 | 2/2，已归档 | `c93f348 / ca9eb2e9` 的普通克隆、真实推送及手动作业均通过六项。维护 CI 实际执行新增三例，全套 418/418，CONF-01 为 49/49。隔离撤掉判定后全套两例失败、退出 1。[三处摘要与维护回执](../validation/r5-db-offline.md#调度修复的同提交回执) · [维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47317605044/job/144988526224) · [归档任务](../../openspec/changes/archive/2026-12-04-fix-r5-offline-suite-dispatch-coverage/tasks.md) |

R5 公告与反馈、AUTH-02、跨实例恢复 D 与冻结 ERROR-01 的当前安排见[下一轮 R5 工作计划](#下一轮-r5-工作计划)。

##### 四份文档交付与普通克隆六项复跑

2026-12-04 从归档提交 `9b7ef36`、Samples `ca9eb2e9` 接续。四份文档的历史段落先随 `12975bb` 交付。普通克隆的六项总命令随后在 `a23b2dd` 取得同提交的本地、推送与手动回执。[上批归档](../../openspec/changes/archive/2026-12-04-verify-r5-create-handoff-equivalent-numbers-in-ci/tasks.md) · [本次回执和复跑命令](../validation/r5-db-offline.md#同一提交的三份回执)

| 工作包 | 进度 | 交付与验收 |
| --- | --- | --- |
| A · 四份存量文档 | 已交付 `12975bb` | 独立克隆核对 18 组历史提交与 gitlink，按各版指南复跑离线命令并复核链接。DB-06 的两库各自提交本地事务。两处归档设计链接与旧审计列索引沿用 `97ff837` 的记录。 |
| B · 本地六项复跑 | 3/3，已归档 | 主仓 `a23b2dd` 固定 Samples `ca9eb2e9`。三份摘要均为 6/6，第六项的六个等值正例和十个反例各执行一次。四次隔离运行均退出 1，输入错误的两轮均未启动业务。维护回归 CONF-01 为 49/49，全套为 415/415。[隔离记录](../validation/r5-local-offline-suite/isolation.json) · [真实推送](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47309714231/job/144961640212) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47309714692/job/144961648774) · [归档任务](../../openspec/changes/archive/2026-12-04-add-r5-local-offline-suite/tasks.md) |

A 的历史恢复命令已在独立克隆按指南原文复跑。`772bbd4` 固定 `8740b09d`，两批各核对 17、18 份原件，三份清单均与各自归档一致，待办均为 2 → 1 → 0。DB-06 目前可说明两套本地事务的提交边界，DB-05 和 DB-07 各自的现场结论按原组合引用。[历史命令](../validation/samples.md#恢复文件与不同任务-id-的验收结果) · [DB-06 范围](../validation/samples.md#db-06-事务支持范围)

当批记录的独立事项如下，当前调度见[下一轮 R5 工作计划](#下一轮-r5-工作计划)。

| 当时的独立事项 | 启动条件 | 验收动作 |
| --- | --- | --- |
| R5 公告及消费者反馈 | 到维护窗口或出现新事件 | 上游三仓六分支、包与运行时公告、Issues 与评论分别从各自的完整检查点续查，合并维护决定并登记下轮起点。[逐来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) |
| AUTH-02，2/4 | 任一侧提供可定位的采集运行、完整脱敏原件和独立摘要 | 先用 `replay --side` 核验到件侧的 `false` 和 Observable 报错，逐组登记。四组均可判定后完成兼容范围登记。[现有任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) |
| D · 跨实例 SQL Server 2022 恢复 | 准备发布跨实例恢复指南，或有具体采用需求 | 独立立项，将备份导出源卷，停源后在独立目标卷校验和恢复。由原版 Host 新会话与独立 SQL 核对账号、任务和 ID，登记资源回收。[现场验收范围](#simpletasksystem-第三批恢复原件与托管验收) |

冻结 ERROR-01 的 4/5 继续反映原模板页脚的实测偏差。修复候选已单独验收。[冻结任务与修复记录](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

##### 第六项 CI 的六个等值数值正例

`abc156e` 已验收两份汇总各自接受 `2`、`2.0`、`2e0`。在归档版 `a72dfd0`、Samples `ca9eb2e9` 上模拟误拒等值小数时，原件重放与十个反例仍全部通过，六个等值输入中却有四个失败。本轮以这四例能否使现有第六项和最终作业失败作为验收依据。[隔离复核与字节基线](../validation/simpletasksystem-create-handoff-ci/equivalent-number-coverage.md) · [OpenSpec 提案](../../openspec/changes/archive/2026-12-04-verify-r5-create-handoff-equivalent-numbers-in-ci/proposal.md)

| 工作包 | 状态 | 交付与验收 |
| --- | --- | --- |
| 1 · 存量文档核对 | 已交付 | 主仓 `97ff837` 修正两处归档设计链接，并在文档索引登记 Default 库旧审计列的 1024／1025 字符边界。[旧库审计参数实测](../validation/samples.md#旧库审计参数实际落库) |
| 2 · 离线正例 | 3/3 | 六次正式重放均与冻结的 1,357 字节一致。漏跑、重复替代及等长错字节均被拒绝。[正例回执](../validation/simpletasksystem-create-handoff-ci/equivalent-numbers/normal-summary.txt) · [隔离回执](../validation/simpletasksystem-create-handoff-ci/equivalent-numbers/isolation.json) |
| 3 · 第六项 CI | 3/3 | 主仓 `9cf74c0` 固定 Samples `ca9eb2e9`，普通克隆、推送和手动均通过六项。模拟误拒时，两例整数通过、四例小数或指数写法失败，原件与十个反例通过，最终退出 1。[推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47302496648/job/144937258935) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47302501731/job/144937289500) · [归档任务](../../openspec/changes/archive/2026-12-04-verify-r5-create-handoff-equivalent-numbers-in-ci/tasks.md) |

本地及托管维护回归均通过 49/49、415/415。[受验身份与逐例结果](../validation/simpletasksystem-create-handoff-ci/equivalent-numbers/hosted.json) · [样例复跑指南](../validation/samples.md#创建后中断的六个等值数值正例)

跨实例 SQL 演练 D 在相应指南准备发布或有采用需求时启动。公告与反馈沿来源检查点续查，AUTH-02 按侧等待实包回执，冻结 ERROR-01 保留既有记录。[独立事项与触发条件](#第三批公开离线回执与重放结果核对)

##### 第三批恢复汇总的数值精度修复

从主仓 `828c08e`、Samples `ca9eb2e9` 接续。冻结原件的新任务 ID 为 `2`。分别只把现场汇总或公开回执中的该 ID 改为 `2.0000000000000001`，归档入口两次都退出 0。受验提交 `abc156e` 已用同一批冻结原件完成修复验收。[八次基线复跑](../validation/simpletasksystem-create-handoff-ci/number-precision-review.md) · [变更提案](../../openspec/changes/archive/2026-12-04-fix-r5-create-handoff-number-precision/proposal.md)

| 工作包 | 进度 | 交付与验收 |
| --- | --- | --- |
| 1 · 整理复跑文档 | 已接入 | 两份复现页与索引、样例指南、维护计划一并交付。页面命令分别在 `56ff102`、`828c08e` 的普通克隆复现了所载结果。[历史字段复现](../validation/simpletasksystem-create-handoff-ci/offline-report-review.md) · [数值精度复现](../validation/simpletasksystem-create-handoff-ci/number-precision-review.md) |
| 2 · 两份汇总精确比较 | 3/3 | 六次等值重放均与基线逐字节相同，两次精度差异均点名对应字段并保留完整小数，原有十组字段输入通过复验。[逐例回执](../validation/simpletasksystem-create-handoff-ci/number-precision/fields.json) |
| 3 · 第六项 CI 验收 | 3/3 | 普通克隆、推送和手动均通过六项及十个具名反例。两个汇总错值、反例漏跑和意外通过的四次隔离作业均失败。[步骤回执](../validation/simpletasksystem-create-handoff-ci/number-precision/local-workflow.json) · [托管验收](../validation/simpletasksystem-create-handoff-ci/number-precision/hosted.json) |

主仓 `abc156e` 固定 Samples `ca9eb2e9`。本地及托管维护回归均通过 49/49、415/415。[样例指南](../validation/samples.md#创建后中断两份汇总的数值精度) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47298701669/job/144924529737) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47298706539/job/144924552801) · [归档任务](../../openspec/changes/archive/2026-12-04-fix-r5-create-handoff-number-precision/tasks.md)

跨实例恢复 D 继续按采用需求或指南发布计划启动。R5 公告、反馈和 AUTH-02 沿各自的窗口或实包回执条件接续。[现有维护安排](#第三批公开离线回执与重放结果核对)

##### 第三批公开离线回执与重放结果核对

本轮从归档主仓 `56ff102`、Samples `ca9eb2e9` 接续。公开回执原件与重放结果一致。只改临时副本中的 `result.ordinaryClone.resumeAttempts` 时，重算值为 0、回执值为 1，归档版入口仍退出 0。[两份回执及差异复现](../validation/simpletasksystem-create-handoff-ci/offline-report-review.md)

| 工作包 | 进度 | 验收与依赖 |
| --- | --- | --- |
| 1 · 既有文档收口 | 七份已有修改完成本地入口审查 | 核对首页、文档索引、维护计划、路线、样例指南和两份归档设计的变更行。原有 56 处相对链接和其中 38 处 Markdown 标题锚点均可定位。两份归档设计的链接已随 `97ff837` 交付，分别指向[双库离线 CI](../validation/samples.md#双库离线-ci)和[回滚审计 SQL](../validation/audit-rollback/sql.json)。 |
| 2 · 公开回执离线比对 | 3/3 | 正式入口对照现场三项和公开回执完整 `result`。十组输入中，原件及等价排版通过，八组错误输入均退出 1 且标准输出为空。[逐项诊断](../validation/simpletasksystem-create-handoff-ci/offline-report/fields.json) |
| 3 · 第六项 CI 接入 | 3/3 | 同一提交在普通克隆、推送及手动作业均通过六项和八个具名反例。三轮隔离验证均保留其余五项通过，最终退出 1。[隔离回执](../validation/simpletasksystem-create-handoff-ci/offline-report/local-workflow.json) |

主仓 `491871b` 固定 Samples `ca9eb2e9`。两次托管事件 SHA 均与检出的主仓 HEAD 一致，gitlink 均与 Samples HEAD 一致。回执继续保留历史采集提交 `70226ad`。维护工具定向 49/49、全套 415/415 通过。跨实例 SQL 演练 D 独立排期。[样例指南](../validation/samples.md#创建后中断公开回执的完整比对) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47295361536/job/144913467797) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47295365818/job/144913485648) · [归档任务](../../openspec/changes/archive/2026-12-04-verify-r5-create-handoff-offline-report/tasks.md)

跨实例恢复 D 在准备发布相应指南或收到采用需求时独立立项。R5 公告与反馈按各来源的维护窗口或新事件续查。AUTH-02 取得任一侧完整实包回执及独立摘要后先核验该侧，冻结 ERROR-01 保留 4/5 的历史记录。[D 的演练范围](#simpletasksystem-第三批恢复原件与托管验收) · [公告检查点](r5-public-patch-review.md#本批各来源的下轮检查点) · [AUTH-02](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

##### SimpleTaskSystem 第三批恢复原件与托管验收

从主仓 `22bdf03`、Samples `ca9eb2e9` 接续。B、C 共 **6/6** 项已通过。主仓 `70226ad` 接入六项工作流，`5553479` 仅新增第三批目录的离线验收汇总，自动推送和手动作业均已核对。[归档任务](../../openspec/changes/archive/2026-12-04-extend-r5-offline-ci-with-create-handoff/tasks.md) · [六项结果及复跑命令](../validation/samples.md#第三批创建后中断原件的离线验收)

| 工作包 | 进度 | 验收依据 |
| --- | --- | --- |
| A · 历史与当前复跑路径 | 两个独立克隆已通过 | 按指南原文执行。历史组合 `772bbd4 / 8740b09d` 两批各读到 17、18 份原件，待办均为 2、1、0，各有十个预期拒绝。当前组合 `22bdf03 / ca9eb2e9` 的文件、业务、四个隔离反例入口均通过。[历史入口](../validation/samples.md#恢复文件与不同任务-id-的验收结果) · [当前入口](../validation/samples.md#恢复证据离线-ci-与创建后中断接续) |
| B · 第三批 21 份原件 | 3/3 | 冻结成员和摘要均吻合，分支对照及四阶段结果与归档一致。缺件、多写、汇总错值分别命中预期诊断。[离线验收汇总](../validation/simpletasksystem-after-create/offline-acceptance.json) |
| C · 六项离线 CI | 3/3 | 普通克隆、单独变更第三批目录的真实推送及同一提交的手动作业均通过六项，七个反例各退出 1。漏跑和意外通过均使最终检查失败。[托管回执](../validation/simpletasksystem-create-handoff-ci/hosted.json) |

**D · 跨实例恢复候选。** 项目准备发布跨实例恢复说明，或具体采用方提出该需求时，另立现场变更。用专用源 SQL Server 2022 实例制作备份，将 `.bak` 导出到源数据卷以外并记录备份集及 SHA-256。停止专用源实例，在使用独立数据卷的全新目标实例核对介质摘要，执行带校验和的备份验证与实际恢复；原版 Host 连接目标库，以新会话登录，和独立 SQL 对照备份时的账号、任务标记、ID 及业务字段。记录两实例及卷身份、源停止时点和回收结果。该候选待触发，单独验收。[现有同实例独立库演练](../validation/samples.md#恢复文件与不同任务-id-的验收结果)

##### SimpleTaskSystem 恢复证据离线 CI 与创建后中断接续

两份 OpenSpec 已完成 **10/10** 项。离线 CI 在主仓 `336f687`、Samples `8740b09d` 上验收。创建后中断的 SQL 演练独立使用 Samples `ca9eb2e9`，由主仓 `3f6da90` 接入。[样例验收结果及复跑命令](../validation/samples.md#恢复证据离线-ci-与创建后中断接续)

| 工作包 | 已完成 | 实测结果 |
| --- | --- | --- |
| [1 · 两批冻结文件](../../openspec/changes/archive/2026-12-04-add-r5-restore-evidence-offline-ci/tasks.md) | 2/2 | 历史 17 份和不同 ID 批次 18 份原件通过。每批三份清单逐字节一致，十个具名反例逐一通过。删除原件及其摘要行仍点名缺件。 |
| [2 · 不同 ID 的业务原件](../../openspec/changes/archive/2026-12-04-add-r5-restore-evidence-offline-ci/tasks.md) | 2/2 | 从原件重建旧 ID 1 → 1、新 ID 2 → 4、两次写入与末次新会话读回。错 ID 与缺查询均命中业务诊断。 |
| [3 · 工作流](../../openspec/changes/archive/2026-12-04-add-r5-restore-evidence-offline-ci/tasks.md) | 2/2 | 普通克隆、真实推送与同一提交的手动作业均通过五项。五轮单项失败隔离和公共输入错误均使最终检查退出 1。 |
| [4 · 创建后中断](../../openspec/changes/archive/2026-12-04-validate-r5-restore-after-create/tasks.md) | 4/4 | 独立 SQL 见证创建后结束第二段。第三段重算零待办，任务写尝试为零。整轮一次 PUT 200、一次 POST 200，21 份原件已复算。 |

AUTH-02 按侧接收可定位的实包回执及独立摘要。R5 公告与反馈在维护窗口或出现新事件时从各自检查点续查。冻结 ERROR-01 保留 4/5 的历史判定。[AUTH-02 接续条件](r5-angular19-auth-refresh-plan.md) · [维护检查点](r5-public-patch-review.md#本批各来源的下轮检查点) · [冻结 ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

##### SimpleTaskSystem 恢复文件核验与跨库任务 ID

2026-12-04，两项变更共 7/7 项已验收并归档。主仓接入提交 `70779f2` 和归档提交 `772bbd4` 均已推送，均固定 Samples `8740b09d`。两项验收共用同一备份和一次 SQL Server 2022 演练 `restorebfaba65d7d79`。归档后 OpenSpec 全仓严格校验通过 17/17，归档任务检查通过 92/92。[SQL 结果、复跑命令与 CI 回执](../validation/samples.md#恢复文件与不同任务-id-的验收结果)

| 工作包 | 完成情况 | 验收结果 |
| --- | --- | --- |
| [A · 恢复文件证据完整性](../../openspec/changes/archive/2026-12-04-fix-r5-simpletasksystem-restore-file-evidence/tasks.md) | 3/3 | 历史 17 份摘要与三份清单吻合，十个文件反例分别退出 1。共同现场的三个阶段均对上备份逻辑文件，升级库与恢复库物理路径分离。[文件回执](../validation/simpletasksystem-restored-task-ids/file-evidence.json) |
| [B · 不同任务 ID 下的补录](../../openspec/changes/archive/2026-12-04-validate-r5-simpletasksystem-restored-task-ids/tasks.md) | 4/4 | 旧 ID 两端均为 1，新 ID 升级侧为 2、恢复侧为 4。更换 Host 后仅创建剩余任务，待办 2 → 1 → 0。普通克隆复算与现场一致。[接续与资源回收记录](../validation/simpletasksystem-restored-task-ids/business.json) |

两批原件已作为恢复证据离线 CI 的固定输入。涉及恢复脚本、对账规则或任务写入行为的变化时，按需复跑隔离 SQL 演练。[本轮排期](#simpletasksystem-恢复证据离线-ci-与创建后中断接续)

##### SimpleTaskSystem 查询七例离线 CI

从主仓 `af8f6f6`、Samples `22fdffe9` 接续。接入提交 `e3d7150` 固定受验 Samples `0c20b1f7`，六项任务均已完成。[归档任务](../../openspec/changes/archive/2026-12-04-add-r5-simpletasksystem-audit-query-offline-ci/tasks.md) · [三项结果与复跑命令](../validation/samples.md#simpletasksystem-查询七例托管验收)

| 工作包 | 完成情况 | 验收结果 |
| --- | --- | --- |
| A · Samples 七例完整性 | 2/2 | 14 份摘要吻合，七例各完成一次。漏项、重复替代均非零退出，逐名给出差异。 |
| B · 主仓工作流 | 2/2 | 独立执行十九例、双租户重放和查询七例。逐一制造业务失败时另外两项通过，最终检查均失败。 |
| C · 共同候选验收 | 2/2 | 普通克隆和同一提交的推送、手动作业均通过。单字节损坏时七例在业务重放前失败。 |

恢复补录 SQL 在恢复脚本、对账规则或任务写入行为变化时按需复跑。[恢复演练与三份清单](../validation/samples.md#查询回执核验与补录中断接续)

##### SimpleTaskSystem 查询回执与补录中断接续

主仓 `11dba80` 固定受验 Samples `22fdffe9`。两项独立验收完成。[实测及复跑命令](../validation/samples.md#查询回执核验与补录中断接续)

| 工作包 | 进度 | 结果 |
| --- | --- | --- |
| [A · 升级审计查询回执](../../openspec/changes/archive/2026-12-04-fix-r5-simpletasksystem-audit-query-receipt/tasks.md) | 4/4 | 14 份摘要吻合，归档两笔报告一致。四个错误查询字段、查询提前及 SQL 等长错文各退出 1，均命中指定诊断。 |
| [B · 恢复库补录中断接续](../../openspec/changes/archive/2026-12-04-validate-r5-simpletasksystem-interrupted-restore/tasks.md) | 5/5 | 更新落库后停止第一段 Host。第二段重新读库并仅创建剩余任务。三份清单的待办数为 2、1、0，恢复库整轮各一次 PUT 200 和 POST 200。 |

**另立轻量离线 CI 变更。** 既有十九例验证双库样例及其审计，独立重放验证双租户审计的十三份原件和归属。A 增加 SimpleTaskSystem 的查询来源、顺序和返回状态约束，五个旧版误通过输入在本轮均已复现。七例只需标准库和固定的 14 份回执，实测合计 0.293 秒。后续接入时需同步固定 Samples 版本、原件清单和触发路径。本批保留命令入口，B 的数据库演练按需运行。[逐例实测](../validation/simpletasksystem-audit-query/replay.json)

##### SimpleTaskSystem 恢复补录与升级审计

2026-12-04，主仓 `b96f511` 固定受验 Samples `99a2f5d0`，两项均在独立 SQL Server 2022 完成。[复跑命令、原件和两仓身份](../validation/samples.md#simpletasksystem-恢复补录与升级审计)

| 工作包 | 进度 | 实测结果 |
| --- | --- | --- |
| [A · 恢复点后任务对账与补录](../../openspec/changes/archive/2026-12-04-validate-r5-simpletasksystem-restore-reconciliation/tasks.md) | 5/5 | 首次对账一笔待更新、一笔待创建。恢复库原版补录后两笔任务与升级库对应，新会话和独立 SQL 复核后零项待补录。 |
| [B · 升级后审计参数落库](../../openspec/changes/archive/2026-12-04-validate-r5-simpletasksystem-upgraded-audit-parameters/tasks.md) | 5/5 | 原审计保留。4096 单元全文、4097 单元截断，两笔均为 8192 字节。正式原件重放一致，等长错文退出 1。 |

本批保留手动 SQL 演练和离线重放入口，托管工作流沿用既有检查。

##### 审计事件顺序与双租户原件重放

从主仓 `03807f2`、Samples `6ff76c3a` 接续。A、B 共用主仓接入提交 `4a8f16faddbe6db1ec3e341b4e6dfc617f77c8d5`，受验 Samples 为 `8c6cef4dde0174f580fb19c02327c23bafcfffa5`，七项任务均已验收。此前十五例的托管结果按原提交保留。[本批复跑及回执](../validation/samples.md#审计事件顺序十七例与原件重放)

| 工作包 | 进度 | 验收结果 |
| --- | --- | --- |
| A · [审计事件顺序](../../openspec/changes/archive/2026-12-04-fix-r5-audit-transaction-event-order/tasks.md) | 3/3 | 普通 Samples 克隆通过六例。单租户两笔和双租户四笔报告均与归档一致。成功、回滚两份倒序副本各退出 1，均指出标记和倒序事件。 |
| B · [双租户原件重放 CI](../../openspec/changes/archive/2026-12-04-verify-r5-tenant-audit-receipts-in-ci/tasks.md) | 4/4 | 普通克隆与真实推送同过十七例。独立步骤核对 13 份摘要，正常四笔重放退出 0，错归属副本按完整诊断退出 1。单字节损坏时，在本地隔离副本执行工作流的 Bash 步骤，十七例、原件重放和最终检查依次退出 0、1、1。 |
| C · [中文审计参数落库及离线回归](../../openspec/changes/archive/2026-12-04-validate-r5-chinese-audit-parameters/tasks.md) | 6/6 | 两次业务返回完整，独立 SQL 各读回一条归属正确的 2048 字节记录。1024 单元全文一致，1025 单元保留前 1021 单元和三个句点。禁网回归重放同轮原件，并拒绝等长错文。[SQL 与离线结果](../validation/samples.md#中文审计参数落库与离线重放) |
| [本地重放核对 Samples 版本](../../openspec/changes/archive/2026-12-04-fix-r5-tenant-audit-replay-gitlink/tasks.md) | 3/3 | 摘要校验后分别报告历史取证 SHA、当前 gitlink 和实际 Samples HEAD。错版本在两次业务核验前退出 1。[匹配与错版本回执](../validation/samples.md#十九例离线回归与固定版本重放) |

真实推送的事件 SHA 与检出的主仓 HEAD 一致，提交树的 Samples gitlink 与检出的核验器 HEAD 一致。两项验收在同一作业中分别报告。[真实推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47266596821/job/144818616190) · [托管逐例与重放回执](../validation/audit-order-ci/hosted.txt)

2026-12-04 回读 GitHub，主仓 `main` 指向归档提交 `042a6c9`，其 gitlink 与接入提交 `4a8f16f` 均指向 Samples `master` 的 `8c6cef4d`。接入提交的本地与托管维护回归均通过，归档提交的推送作业也实际检出 `042a6c9`，CONF-01 49/49、全套 414/414，失败、错误和跳过均为零。两份归档共 7/7 项，4 条要求、16 个场景与稳定规范逐项一致。全仓严格校验通过 17/17，历史归档通过 83/83。[接入提交的维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47266596969/job/144818617121) · [归档提交的维护作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47266955967/job/144819840558)

2026-12-04，版本核对修正 `936bff9` 先在既有十七例及独立重放中验收。中文 SQL 取证提交 `99a5bd72`、离线候选 `b7f64e3f` 分别留有回执。主仓 `3af82f7bafdb05c490c05d410b50c75b430eb716` 的真实推送核对两仓身份，通过 4＋3＋6＋6 共十九例，独立步骤通过 13 份摘要、四笔正常结果和错归属诊断。[版本修正推送](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47269607533/job/144828691677) · [十九例接入推送](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47270061316/job/144830197811) · [本轮回执](../validation/audit-zh/hosted.txt)

##### 审计回执、离线 CI 与双租户归属

2026-12-04 以主仓 `2b23de5` 和 Samples `98e9e5c9` 为起点。A、B 同批接入，C 随后独立完成，三份变更合计 12/12 项。[双租户审计实测](../validation/samples.md#两租户的审计归属)

| 工作包 | 完成情况 | 验收结果 |
| --- | --- | --- |
| A · [回滚调用的唯一终态](../../openspec/changes/archive/2026-12-04-fix-r5-audit-rollback-caller-outcome/tasks.md) | 已归档，4/4 | 正式原件重放与归档结果一致。禁网普通克隆通过完整回执、缺少失败审计、成功混入异常、回滚混入返回四例。 |
| B · [双库 CI 接入审计回归](../../openspec/changes/archive/2026-12-04-extend-r5-db-offline-ci-with-audit/tasks.md) | 已归档，4/4 | 主仓 `3de6308` 同时接入 Samples `c858d315` 和四组工作流，普通克隆与真实推送作业均通过十五例。六轮反例中，DB-05 覆盖断言失败、跳过及漏跑，旧审计参数组覆盖断言失败，回滚审计组覆盖跳过及漏跑。每轮总入口退出 1，其余三组完整通过。 |
| C · [两个租户的审计归属](../../openspec/changes/archive/2026-12-04-validate-r5-tenant-audit-attribution/tasks.md) | 独立归档，4/4 | 两位管理员的成功调用各得一条业务行与一条成功审计，回滚调用各得零条业务行与一条失败审计。四笔事务内均有一行。只将 B 的失败审计改记到 A 名下时退出 1，标记和两组身份均与原件相符。 |

A、B 已在同一次推送完成托管接入。[四组实测](#回滚终态与四组离线-ci)

2026-12-04 回读 GitHub，主仓 `main` 指向归档提交 `03807f2`，Samples `master` 指向 `6ff76c3a`。接入提交 `957f3e8` 和归档提交均固定该 Samples。接入推送的双库离线作业通过 15/15；归档提交的维护 CI 实际检出 `03807f2`，CONF-01 49/49、全套 413/413，失败、错误、跳过均为零。三份归档的 4 条要求、14 个场景与稳定规范逐项一致，复核时全仓严格校验通过 17/17，历史归档通过 81/81。[双库离线作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47260687954/job/144799096734) · [归档维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47260925417/job/144799871081) · [独立 SQL 原件重放](../validation/samples.md#重放两租户审计原件)

##### 回滚终态与四组离线 CI

2026-12-04 从 `2b23de5` / `98e9e5c9` 接续。A、B 共 8 项验收完成。Samples `c858d315` 在核对标记和载荷前要求每次调用只有一个终态。五份正式 SQL 与探针原件重放结果与归档一致；缺少失败审计和两个方向的终态冲突均退出 1。主仓 `3de6308` 在同一提交固定该 Samples 并接入四组离线测试。普通克隆和真实推送作业各通过十五例，四组及总入口均退出 0。六轮失败、跳过和漏跑反例的总入口都退出 1，其余组每轮完整通过。[重放与复跑命令](../validation/samples.md#双库与审计的四组离线回归) · [托管作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47258986631/job/144793443240) · [A 归档](../../openspec/changes/archive/2026-12-04-fix-r5-audit-rollback-caller-outcome/tasks.md) · [B 归档](../../openspec/changes/archive/2026-12-04-extend-r5-db-offline-ci-with-audit/tasks.md)

##### 回滚后的审计与公开材料复跑

2026-12-04，主仓 `3a3d6da` 接入 Samples `98e9e5c9`。归档提交 `2b23de5` 继续固定该 gitlink，复核时与 GitHub 两仓默认分支对应。三份归档完成 10/10 项，3 条要求、9 个场景与稳定规范逐字一致。全仓严格校验通过 17/17，历史归档通过 78/78。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/2b23de59d741774bb94e6a4542c4009e29dd0762)

| 工作包 | 已取得的结果 | 证据 |
| --- | --- | --- |
| A · 回滚后的失败审计 | Default 成功调用保留 1 条 Person 和 1 条成功审计。失败调用抛错前事务内读到 1 条，调用方收到同类型、同标记异常，独立 SQL 读到 0 条 Person 和 1 条失败审计。 | [SQL 与调用结果](../validation/samples.md#回滚后的失败审计) · [归档](../../openspec/changes/archive/2026-12-04-validate-r5-audit-after-rollback/tasks.md) |
| B · 签后材料 | 两入口读到相同固定材料与冻结批次。两种单字节损坏均在 R5 还原前拒绝。双库正常还原与 A 共用同一候选和正式 SQL 运行。 | [输入、映射及反例](../validation/samples.md#两个样例的公开签后材料) · [归档](../../openspec/changes/archive/2026-12-04-align-r5-sample-evidence-downloads/tasks.md) |
| C · 旧审计列离线回归 | 完整回执、缺行、等长错文和错误归属四例均按预期判定，禁网普通克隆 4/4，退出 0。 | [离线命令与实测](../validation/samples.md#旧审计列核验器的四例离线回归) · [归档](../../openspec/changes/archive/2026-12-04-add-r5-audit-parameter-offline-regression/tasks.md) |

接入提交的双库 CI 实际检出 `3a3d6da` 与 Samples `98e9e5c9`，执行 DB-05 四例、DB-07 三例，全部通过。上表 C 的四例在禁网普通克隆中独立复跑。归档提交的维护 CI 实际检出 `2b23de5`，CONF-01 49/49、全套 410/410，失败、错误和跳过均为零。[双库 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47254069322/job/144776803227) · [归档维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47254207325/job/144777272235)

##### 拦截器双版本手动 CI

2026-12-04，主仓 `c04efa3` 固定 Samples `948320f5`。在 B 双侧十七例及主仓 gitlink 就绪后，默认分支的手动作业核对了事件与主仓 HEAD、gitlink 与 Samples HEAD。普通克隆和托管作业执行相同命令，原版 ABP 9.0.0 与公开 R5 v10.5.4 分别通过 17/17，总退出码为 0。漏跑对照中原版指出缺少 `INT-07-uow-fault`，R5 通过十七例，总命令退出 1。从共同起点 `85c74c5` / `d4e6c6c0` 接续的 A、B、C 共 15 项均已验收。[成功作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47248996984/job/144759535433) · [复跑命令与两次手动回执](../validation/samples.md#拦截器双版本手动-ci) · [C 归档任务](../../openspec/changes/archive/2026-12-04-add-r5-interception-manual-ci/tasks.md)

归档提交 `221f375` 仍固定 Samples `948320f5`。2026-12-04 复核时，两仓远端默认分支分别指向这两个提交。三份归档共完成 15/15 项，3 条要求、9 个场景与稳定规范逐字一致。全仓严格校验 17/17，历史归档校验 75/75。归档提交的推送作业实际检出 `221f375`，CONF-01 49/49、维护工具全套 410/410，失败、错误和跳过均为零。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/221f375289486a6ebf8f6cf6b83fe98c478d1381) · [归档提交的维护 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47249539794/job/144761420242)

##### 旧库审计参数接入

主仓 `62068dd` 固定 Samples `ef502444`，包含 B 的 `aae33d2c`。在 SQL Server 2022 和公开 R5 v10.5.4 组合上，独立 SQL 读回 Default 历史列中的两条审计记录，1024 字符原样保存，1025 字符保留前 1021 字符并追加三个句点，两条均占 2048 字节。缺失标记反例已通过。[A 的 SQL、包与存储身份](../validation/samples.md#旧库审计参数实际落库) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-audit-parameter-storage/tasks.md)

##### 工作单元生命周期接入

主仓 `7d5cf11cc96f664779be92ebaf4c07bd65037675` 固定双侧各 17/17 的 Samples `aae33d2ca59408b2d7e028b0bfa96a543b481c69`。两侧观测到实际的 `NullUnitOfWork`，成功完成或异常失败后各释放一次。禁用反例保留业务返回值且探针退出 1。此主子仓组合为双版本手动 CI 的验收基线。[工作单元实测与逐例回执](../validation/samples.md#默认计时与工作单元生命周期) · [B 归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-uow-lifecycle/tasks.md)

##### 双库 CI 触发与拦截器验收

主仓 `16a6a2d` 单独更新工作流。前后 gitlink 同为 `c4765361`，自动作业七例全过，维护 CI 的三个新反例和全套 410 例通过。[托管回执与离线复跑](../validation/samples.md#双库工作流自身变更触发) · [A 归档任务](../../openspec/changes/archive/2026-12-04-extend-r5-db-offline-ci-triggers/tasks.md)

主仓 `6a0852f` 固定双侧 13/13 的 Samples `dca3805e`。INT-06 两种方法均保持目标取消令牌，后置动作各完成一次，成功计时为零。该主子仓组合是 INT-07 的接入起点。[INT-06 实测与反例](../validation/samples.md#int-06-目标任务取消传播) · [B 归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-task-cancellation/tasks.md)

主仓 `063ffac` 接入 Samples `d4e6c6c0`。INT-07 的成功与异常调用各有一条实际审计写入，原版与公开 R5 均通过十五例，关闭审计的隔离对照退出 1。[双侧回执及审计范围](../validation/samples.md#int-07-审计与默认计时组合) · [C 归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-audit-composition/tasks.md)

2026-12-04 复核，A、B、C 分别完成 4/4、5/5、5/5。主仓归档提交 `85c74c5` 的 gitlink 与 GitHub Samples `master` 均指向 `d4e6c6c0`，其父提交是 B 已验收的 `dca3805e`。三份归档的需求和场景与稳定规范逐项一致。OpenSpec 全仓严格校验通过 17/17，历史归档通过 72/72。归档后的维护工具 CI 实际检出 `85c74c5`，CONF-01 49/49、全套 410/410，失败、错误与跳过均为零。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/85c74c5df18b6cbe3f369bf1dfdd642ed2b38c75) · [归档提交的推送 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47243370230/job/144739533827)

日常 R5 增量审查继续按维护窗口或新事件接续。[日常维护检查点](r5-public-patch-review.md#本批各来源的下轮检查点)

##### 双库离线 CI 与拦截器并发验收

2026-12-04，双库离线工作流先随主仓 `8b12fa5` 上线并手动运行，再由 `07ad801` 接入 INT-08 的真实 gitlink 推送自动运行。两次均通过 DB-05 四例和 DB-07 三例。[两次托管回执及输入](../validation/samples.md#双库离线-ci) · [CI 归档任务](../../openspec/changes/archive/2026-12-04-add-r5-db05-db07-offline-ci/tasks.md)

Samples `c4765361` 在原版 ABP 9.0.0 与公开 R5 v10.5.4 上各通过十一例。B 先返回 82 时 A 的两个任务均待完成，A 随后返回 41。漏跑、重复和返回值串用三个反例均退出 1。[INT-08 实测与复跑](../validation/samples.md#int-08-并发隔离) · [INT-08 归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-interception-concurrent-calls/tasks.md)

主仓 `2521e31` 归档 CI 4/4、INT-08 5/5，gitlink 指向 `c4765361`。两份增量规范的 2 条要求、6 个场景已同步至稳定规范。复核时 OpenSpec 全仓严格校验通过 17/17、历史归档通过 69/69。该归档提交的维护工具 CI 实际检出 `2521e31`，CONF-01 49/49、全套 407/407，失败、错误与跳过均为零。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/2521e31d9950325fe179681dadcab8d65c25d6a1) · [归档提交的推送 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47239038562/job/144725460999)

维护审查 C 按既有窗口或新事件接续。AUTH-02（2/4）、冻结 ERROR-01（4/5）及 DB-06 继续按各自入口的条件处理。[维护审查安排](#双入口离线回归与维护审查安排) · [DB-06 支持范围](../validation/samples.md#db-06-事务支持范围)

##### DB-07 共享 Default 库角色租户隔离

2026-12-04，`MultipleDbContextEfCoreDemo` 以公开 `v10.5.4` 在专用 SQL Server 通过 DB-07 的四个场景。宿主与两个租户分别创建、查询本方标记角色。A、B 各自更新并从新作用域读回，双向交叉更新均由角色管理器报告目标不可见，独立 SQL 确认三行归属和最终值。同一候选的默认 DB-05 公开回归通过。[DB-07 实测、失败原件与复跑](../validation/samples.md#db-07-共享-default-库角色租户隔离实测)

Samples `dbd83c68` 已推送并从登记远端独立取回。两次通过的实测各有 12 份输入与远端提交树一致，主仓更新后的 gitlink 已对账。五项任务已归档，一条要求与四个场景已同步。远端主仓 `1c6055c` 的 gitlink 指向 `dbd83c68`。推送作业实际检出 `1c6055c`，CONF-01 定向 49/49、维护工具 Python 全套 407/407。Samples `dbd83c68` 无对应 Actions 运行。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1c6055c65016e034effce4c7a2d3d79a41696ee3) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47222622256/job/144668562279) · [稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可验证共享-default-库角色的租户隔离) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-tenant-roles/tasks.md)

收尾审查确认 DB-07 现场原件完整，并在 Samples 基线 `581ccb54` 复现两处汇总判定缺口。两份缺损副本分别缺少租户 B 的列表观测和最后阶段 SQL 的 B 角色行。[收尾审查与回执对照](../validation/samples.md#收尾审查与回执完整性)

**回执核验器实施与交付（2026-12-04）。** Samples `581ccb54` 为实施基线。修正版建立本轮角色与会话、列表、本方更新及四阶段 SQL 的对应关系，并随仓提供一正两反回归。Samples 已交付 `ae599373088dd3d37b13f6d1d07e98012f087601`，登记远端的独立克隆与本地验收候选树一致，DB-07 三例和 DB-05 四例均通过。完整原件的九个角色报告字段与历史断言一致，两个缺损副本均按具体原因拒绝。主仓接入的 Samples gitlink 指向该公开提交。五项任务已归档，`maintenance-baseline` 同步一条要求和三个场景。[归档提案](../../openspec/changes/archive/2026-12-04-fix-r5-db07-receipt-completeness/proposal.md) · [归档任务](../../openspec/changes/archive/2026-12-04-fix-r5-db07-receipt-completeness/tasks.md#验收记录) · [离线用例与重放结果](../validation/samples.md#db-07-核验器离线回归)

##### DB-05 单库工作单元提交与异常回滚

2026-12-04，`MultipleDbContextEfCoreDemo` 的 DB-05 四个场景已通过公开 R5 `v10.5.4` 实测。Default／Person 和 Second／Course 各用两个独立的工作单元，分别完成成功提交和异常回滚。两条异常行在抛错前的事务内各为一条，释放工作单元后从独立连接查得零条，两条成功行各保留一条。同一对库重跑 Migrator 后，两份 SQL 快照分别与重跑前逐字节一致。[实际 SQL 读数与复跑](../validation/samples.md#db-05-单库事务实测)

现场输入为主仓 `b6a8b7e` 所固定的 Samples `d501429f` 加本轮候选。从登记的 Samples 远端独立获取 `d291e7af` 后，核对其与 11 份实测输入逐字节一致。主仓已推送提交 `68584f5`。从远端取回该提交后，用 `git ls-tree` 确认其 Samples gitlink 指向 `d291e7a`。DB-05 的五项任务已归档，一条要求与四个场景已同步到稳定规范。[候选与交付对应关系](../validation/samples.md#固定输入与交付对应关系) · [稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-r5-双库样例可逐库验证单个工作单元的提交与异常回滚) · [归档任务](../../openspec/changes/archive/2026-12-04-validate-r5-multiple-dbcontext-single-db-rollback/tasks.md)

##### DB-05 核验器离线回归

Samples 已交付 `581ccb54`，从登记远端独立取回后确认包含 DB-07，README 命令在干净克隆中四例通过，退出 `0`。从远端 `main` 取回主仓 `1075786`，核对其 Samples gitlink 指向 `581ccb54`。推送作业实际检出 `1075786`，CONF-01 定向 49/49、维护工具 Python 全套 407/407，失败、错误和跳过均为零。四项任务已归档，`maintenance-baseline` 同步一条要求与四个场景。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/1075786f8b81b280a352b46c7518530fa46c10df) · [主仓推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47224802440/job/144676164764) · [离线复跑与交付证据](../validation/samples.md#db-05-核验器离线回归) · [现场 SQL 读数](../validation/samples.md#db-05-单库事务实测) · [归档任务](../../openspec/changes/archive/2026-12-04-add-r5-db05-offline-verifier-regression/tasks.md)

维护审查 C 沿 12 月 3 日各来源的独立检查点，在下个维护窗口或收到新事件时启动。AUTH-02 按单侧完整脱敏原件及独立摘要接续，冻结 ERROR-01 保留原验收状态。这三项独立于 DB-05。[逐来源检查点](r5-public-patch-review.md#本批各来源的下轮检查点) · [AUTH-02](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

##### 双库样例后续工作安排

2026-12-04，主仓 `afc0004` 固定 Samples `d291e7af`。本批已核对 DB-06 的事务支持范围，后续 Samples 分别交付了 DB-07 与 DB-05 核验器离线回归。

| 工作 | 当前状态 | 下一次验收 |
| --- | --- | --- |
| DB-06 · 跨上下文事务 | 源码和配置审查已完成。当前双库使用分别提交的本地事务。 | 当前组合没有全局原子提交保证。后续如有具体协调机制及支持承诺，再验证提交中断后的两库终态。[支持范围与源码](../validation/samples.md#db-06-事务支持范围) |
| DB-05 · 核验器离线回归 | Samples `581ccb54` 已交付，公开克隆四例通过。 | 按 README 复跑构造回执。[离线入口](../validation/samples.md#db-05-核验器离线回归) · [现场 SQL 证据](../validation/samples.md#db-05-单库事务实测) |

DB-07 的现场结果沿用已交付回执。后续公开克隆已在包含 DB-07 的 Samples 组合上复跑 DB-05 离线四例。

##### 双入口离线回归与维护审查安排

2026-12-03，本批以主仓 `80db5dd` 为起点。上批已交付双入口构建命令和首次手动 CI。本批 A、B 已分别交付，C 等待下一个维护窗口或新事件。

| 工作包 | 本批结果 | 交付与验收 |
| --- | --- | --- |
| A · 整理文档 | 首页补充构建入口，本计划登记 `870ffcf` 归档与 `80db5dd` 推送回执。 | 提交 `63c35ec` 已交付，推送作业实际检出该提交，CONF-01 定向 49/49、维护工具 Python 全套 405/405，失败、错误和跳过均为零。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/63c35ec62deb94774329cca0455f953f446aa57e) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47134946302/job/144354384694) |
| B · 把构建失败纳入离线回归 | 普通克隆运行实际构建脚本，覆盖 Samples 未初始化、仅 Web.Host 构建失败两例。两个被测进程均退出 `1`，第二例的 Migrator 完成受控还原、构建和产物检查。 | 提交 `f37ad16` 已交付。干净普通克隆定向 2/2，CONF-01 49/49、全套 407/407。推送作业实际检出该提交，CONF-01 49/49、全套 407/407，两例均为 `ok`。四项任务已归档。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f37ad16353719dd57f7ebce213412ae0acd6af39) · [复跑与推送回执](../validation/samples.md#双入口构建失败的离线回归) · [归档任务](../../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-offline-build-failure-regression/tasks.md) |
| C · 接续 R5 增量审查 | 12 月 3 日同一窗口核对三仓六分支，完整 SHA 均与既有检查点一致。主仓 Issues 和评论分别从 `2026-12-03T11:30:47Z` 到末页，均为 0。 | 尚未收到下一个维护窗口、包或公告触发信号。各来源继续使用既有检查点，CVE-2026-56158 仍待核实官方组件、版本与适用平台，取得范围后按入口实载判断。[逐来源检查点](r5-public-patch-review.md#本批各来源的下轮检查点) |

离线回归验证失败时的退出码和剩余步骤，实包消费结论仍取自手动构建。AUTH-02、冻结 ERROR-01、TestBase、平台扩展与 SQL 恢复继续按本节下方各自的证据和启动条件处理。[离线回归规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-普通克隆可离线复验-simpletasksystem-双入口构建的失败结果) · [既有构建回执](../validation/samples.md#simpletasksystem-r5-双入口构建)

##### SimpleTaskSystem 双入口构建与文档交付

2026-12-03，本批沿用主仓 `9fd75f6` 固定的 Samples `d501429f0552440ffd12f50c6fb3a4db77097119`，核对普通克隆与托管作业的双入口构建。此前维护工具回归的 49/49、405/405 和 SQL Server 上的任务接续与恢复继续引用各自的回执。[维护工具 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47106062715) · [样例业务与恢复实测](../validation/samples.md#simpletasksystem-公开指南独立复跑)

| 工作包 | 主仓交付 | 实测与收口 |
| --- | --- | --- |
| A · 交付已有文档审查结果 | [`039adc7`](https://github.com/dusdong/du.aspnetboilerplate/commit/039adc7ecee63682845007c3bd3f3ea6e48576a6) | 独立交付主仓首页、文档索引、维护计划、路线、补丁审查、公开发行记录和样例验收七份文档，保留对应提交、归档和验收入口。 |
| B · 提供普通克隆的构建命令 | [`45a9c73`](https://github.com/dusdong/du.aspnetboilerplate/commit/45a9c7315ba2e49e79f2fb3d4df78be00bbc0ef3) | 普通克隆以 `10.0.404` 求得默认 `net8.0` 和显式 R5 `net10.0`，Web.Host 与 Migrator 各自从 nuget.org 冷还原、Release 构建并核对 DLL，总退出 `0`。未初始化 Samples 和单入口构建故障两例均定位到失败阶段，总退出 `1`。[本地复跑](../validation/samples.md#simpletasksystem-r5-双入口构建) |
| C · 接入手动构建 CI | [`4927bf4`](https://github.com/dusdong/du.aspnetboilerplate/commit/4927bf407cf78616824376dac1fc75b424745ea1) | 默认分支首次 `workflow_dispatch` 实际检出交付提交，Samples 实取与 gitlink 一致。在 `macos-26` 使用 SDK `10.0.404` 完成同一双入口构建，两次还原、两次 Release 构建及总退出均为 `0`。[首次托管回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47118366895) |

B、C 的 OpenSpec 任务 6/6 已归档，`maintenance-baseline` 同步两条要求和四个场景。宿主启动方式、端点或配置变化，或启动失败重复出现时，另做连接隔离 SQL Server 的定向启动与查询验证。涉及模型迁移、数据接续或恢复路径的变动，再重跑相应的数据演练。[归档提案](../../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-manual-build-ci/proposal.md) · [归档任务](../../openspec/changes/archive/2026-12-03-add-r5-simpletasksystem-manual-build-ci/tasks.md) · [稳定规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-普通克隆可独立构建-simpletasksystem-的两个-r5-入口)

主仓 `870ffcf` 登记了上表的首次手动构建回执并归档变更。归档后的全仓严格校验通过 17/17，历史归档检查通过 62/62。随后 `80db5dd` 仅更正本计划中样例 CI 的交付状态。该次 `push` 作业实际检出 `80db5dd`，维护工具 Python 的 CONF-01 定向 49/49、全套 405/405 均通过，失败、错误和跳过均为零。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/870ffcf482c14bc0beca26cd4b1ff123dac7b561) · [文档更正](https://github.com/dusdong/du.aspnetboilerplate/commit/80db5dd834da0564be06cf65f919982f637c1249) · [推送回归作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47123579072/job/144313785475)

##### SimpleTaskSystem 公开指南复跑与维护审查

2026-12-03，本批以主仓 `dc6e32c` 当时固定的 Samples `2e7a9f6c`、公开签后 `v10.5.4` 与固定模板 `2e953687` 为输入。修订指南独立复验通过原版写入、R5 同库接续及原版独立恢复，现已随 Samples `d501429f0552440ffd12f50c6fb3a4db77097119` 交付。Web.Host 与 Migrator 的精确包图和实载逐入口对照完成，当前已核对样例与模板组合沿用公开包。部署方继续核实 CVE-2026-56158。主仓 `9fd75f6` 的 gitlink 固定上述指南提交。11/11 项任务已归档，两份稳定规范各新增 1 条要求、2 个场景。该轮归档后的全仓严格校验通过 17/17、历史归档严格校验通过 61/61。[主仓提交](https://github.com/dusdong/du.aspnetboilerplate/commit/9fd75f650af3fa77285f665062d66263c87304bc) · [已交付修订指南](https://github.com/dusdong/aspnetboilerplate-samples/blob/d501429f0552440ffd12f50c6fb3a4db77097119/SimpleTaskSystem/README.md#r5-公开包入口) · [独立复跑结果](../validation/samples.md#simpletasksystem-公开指南独立复跑) · [逐入口审查](r5-public-patch-review.md#2026-12-03-simpletasksystem-消费与维护复核) · [归档提案](../../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/proposal.md) · [归档设计](../../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/design.md) · [归档任务](../../openspec/changes/archive/2026-12-03-verify-r5-simpletasksystem-consumer-and-maintenance-review/tasks.md)

| 责任方 | 复查触发条件与行动 |
| --- | --- |
| Samples 维护者 | 已交付的修订指南补足了原固定版的 SDK 选择和隔离 HTTPS 端口设置。工具、端点或消费路径变化时，从可重建前置状态执行对应四入口命令和业务复验。SDK、仓库网络、Docker、证书和前端下载处置按本轮现场回执复查。[固定版首跑与修订版复验](../validation/samples.md#simpletasksystem-公开指南独立复跑) |
| 维护审查负责人 | 到下一维护窗口，或上游提交、标签、发行、公告范围、签后字节、包图或实际业务变化时，沿六个完整 SHA 和各来源独立检查点进行定向重查。确认影响维护包的组件缺陷后，由负责子仓另立修复，保留可重复用例、兼容与回退条件、定向回归和签后消费者复验。[下轮检查点](r5-public-patch-review.md#本批各来源的下轮检查点) |
| 模板、样例及消费者维护者 | 新装采用支持的 .NET 10 服务版。更换依赖、数据库 Provider、映射或认证配置，或启用 Webhook、旧视图时，重算该入口包图并按实际功能、代理与权限复验。已有恢复演练使用隔离库，现场验证自己的恢复点及后续写入处置。[逐入口对照](r5-public-patch-review.md#样例与固定模板逐入口对照) |
| 运行环境及部署负责人 | 继续处理 .NET 9 迁移和现场版本、镜像、RID、工具、网络暴露核验。CVE-2026-56158 按独立最后完整参考续查，取得官方有效范围后分别按实载共享框架、工具、平台和应用包重判；若指向维护源码或独立包，联动维护负责人。[部署待核实项](r5-public-patch-review.md#运行环境与部署待核实项) |

**交付 CI 与活动变更。** 主仓 GitHub Actions 实际检出本轮交付提交 `9fd75f6`，运行 CONF-01 49/49 和维护工具 Python 405/405，含五项样例 AUTH-02 离线核验器回归，失败、错误、跳过均为零，作业退出 `0`。该工作流在 `main` 推送后的固定检出上运行 `eng/tests/run_verify_maintenance_python_tests.py`。四入口、Angular 静态业务和 SQL 恢复的本批结果来自本地验收。AUTH-02 维持 2/4、四组实包共享失败回执 0/4；任一侧完整脱敏回执及独立摘要到齐后先做任务 2.2 单侧核验，四组均可判定后进入 3.1。冻结 ERROR-01 维持 4/5，旧模板页脚失败按冻结输入复核，修复版沿其独立交付。[固定工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/9fd75f650af3fa77285f665062d66263c87304bc/.github/workflows/verify-maintenance-python.yml) · [本轮交付 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47106062715/job/144252089569) · [AUTH-02](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

样例 CI 原定在有重复验证需求时先评估公开源还原与 Release 构建，现已交付并通过首次手动验收，见[双入口构建说明与回执](../validation/samples.md#simpletasksystem-r5-双入口构建)。真实测试项目需要迁移时，再核对两个公开 TestBase 包的需求和版本；旧 Web.Tests 引用缺失的 Web.Mvc 项目，单独追踪。Windows、Linux 原生应用、其他 Provider 或 Angular 组合在有具体消费需求或列入支持时分环境验证。发行、自有 npm 和 R6 架构事项沿既有决策入口推进。

##### 本批采用的既有交付与检查点

**2026-12-02，`Du.Abp.AspNetCore 10.5.2` 随 `v10.5.3` 公开发行。** 主包与两个目标的公开 PDB 已核对。固定模板仅从 nuget.org 完成四入口冷还原与构建，并实测两代正常视图、`net10.0` 空库新装和 `net9.0 → net10.0` 同库接续。独立消费者用固定指南完成新装。公开发行 13/13 项已同步规范并归档。[公开发行验收](r5-public-release.md#应用视图保护单包公开发行结果) · [新装指南](r5-public-install.md#应用视图保护单包安装) · [发行归档](../../openspec/changes/archive/2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md)

先前正式制备 11/11 项已单独归档。主仓接入实际制包的框架 `7d9a9d88e491567bc36c7e8d14c5ed930574e69b`。现场验收原件仍按主仓 `main@299ed089` 及当时的框架 gitlink `24eabea21` 复查，保留宿主保护生效后的两条同库回退。[本地制备归档](../../openspec/changes/archive/2026-12-02-prepare-r5-aspnetcore-app-view-release/tasks.md) · [候选验收与回退](r5-app-view-protection.md#正式候选的本地消费验收)

**制备历史。** 2026-12-03，#7221 的稳定候选 `10.5.4` 完成本地待发验收。主仓协调基线 `67833e1f` 固定框架生产提交 `4ee958b9`。冻结批次含两个源码主包、六个依赖派生主包、两个同版源码符号包和五个签后沿用包，六个派生包继续使用原 DLL 的公开符号。制备 17/17 项已完成并归档，四份稳定规范已同步。归档的历史预发 `10.5.3-webhook.20261202.1` 保留原实物和 12 项回补记录。对照版 `v10.5.3` 缺少 #7221，部署侧继续核对订阅权限并限制出站目的地。[冻结清单与交接](r5-webhook-stable-handoff.md#固定输入和接收材料) · [制备归档](../../openspec/changes/archive/2026-12-03-prepare-r5-webhook-outbound-release/tasks.md) · [历史预发实测](r5-webhook-outbound-protection.md#2026-12-02-批次实测) · [部署侧责任](r5-public-patch-review.md#责任与下轮续查)

在同时提供旧公开包与冻结包的受控源中，两代最小消费者以精确引用验证核心单包、ASP.NET Core 单包及成对引用的新装与升级。核心单包只覆盖默认核心发送路径。ASP.NET Core 两个 TFM 都直接要求 `Du.Abp [10.5.4]`，存量项目须核对旧显式核心、旧 AutoMapper 和 Castle.Log4Net 的精确约束。固定模板另行验收，两代 Host 各为 8 个新包加 5 个沿用包，Migrator 各为 6 加 4，并在依赖图、输出及实载中排除三个 Web 包。[支持矩阵与约束](r5-webhook-stable-handoff.md#支持的安装与升级)

冻结实物通过固定 Angular 登录与授权查询、两代 #7223 正常视图、SQL Server 空库新装及同库接续。候选和受保护的公开回退均实测允许端收件 1 且签名正确、拒绝端收件 0。回退到 `v10.5.3` 须在接流量前分别验证宿主视图保护和独立出站控制。固定 InterceptionDemo 的原版和候选各运行十个既有场景，每个场景各通过一次。Windows、其他数据库 Provider、闭包外组合以及定制代理和发送器的生产配置待验。[业务与回退](r5-webhook-stable-handoff.md#固定模板业务与回退) · [验收原件索引](r5-webhook-stable-handoff.md#本地演练待发队列与证据)

普通克隆在协调基线上应用了随交接提供的工具快照，并用冻结归档、验收归档和独立摘要复核，完成四入口冷还原与 Release 构建，以及代表性的精确包命令和验收输入核验。维护 Python 全套在 macOS ARM64 原生与 Linux ARM64 容器各通过 405/405，零跳过。发布演练由本地隔离替身执行，逐件核对八个主包和两个符号包，并回证主件与符号中断后依据收据续作。[接收材料](r5-webhook-stable-handoff.md#固定输入和接收材料) · [演练队列和回执](r5-webhook-stable-handoff.md#本地演练待发队列与证据)

1. 制备已同步候选验收、模板消费、核心消费与维护基线四份稳定规范并归档。主仓交付涵盖制备、消费、样例验证、本地演练、维护回归与配套文档。交付按发行计划第一包核对远端提交、生产 gitlink 与持续验证。冻结和验收原件按独立摘要交接。[本轮制备归档](../../openspec/changes/archive/2026-12-03-prepare-r5-webhook-outbound-release/tasks.md) · [交接材料](r5-webhook-stable-handoff.md#固定输入和接收材料)
2. `v10.5.4` 已在 nuget.org 和 GitHub 公开，22 项任务已同步规范并归档。公开消费、受保护回退、独立新装及隔离订阅的正常送达、重试和停用均有记录。[公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [固定新库安装指南](https://github.com/dusdong/du.aspnetboilerplate/blob/cfb78d3f6dda8b209ad1f86193cfabb06c227a0f/docs/maintenance/r5-public-install.md#webhook-出站保护安装) · [运行及回退实测](r5-public-release.md#webhook-1054-公开发行与运行验收) · [发行归档](../../openspec/changes/archive/2026-12-03-publish-r5-webhook-outbound-release/tasks.md)
3. Samples `84181428` 已交付 InterceptionDemo 与 MultipleDbContextEfCoreDemo 的 `10.5.4` 入口。独立克隆后仅用 nuget.org 冷还原复验，主仓已接入该 gitlink。10 项任务已同步规范并归档。[样例实测与复跑](../validation/samples.md#r5-webhook-1054-样例采用) · [样例归档](../../openspec/changes/archive/2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md)

**2026-12-03 公开 `v10.5.4` 增量审查。** 签后两版八份原图、四入口实载、新图公告和 #4688 正常业务对照均已核对，固定四入口的维护包决定为无需补丁。CVE-2026-56158 的组件、版本与 RID 仍待核实，服务记录和现场适用性沿独立检查点续查。存量 .NET 9 迁往 .NET 10 LTS，模板、运行环境与消费者各按实际包图、实载和现场业务复查。本轮六个分支终点和各来源水位已作为后续样例审查的起点。[审查决定](r5-public-patch-review.md#2026-12-03-公开-webhook-保护版审查) · [当轮检查点](r5-public-patch-review.md#上游公告和反馈的覆盖与下轮检查点) · [固定四入口历史运行](r5-public-release.md#webhook-1054-公开发行与运行验收)

AUTH-02 任一侧出现可信自然采集线索即登记。取得该侧完整脱敏原件和独立 SHA-256 后，按任务 2.2 单侧核验并登记可判定的组。四组均可判定后进入任务 3.1。冻结 ERROR-01 维持 4/5，保留旧组合的页脚失败，复核按冻结输入，模板修复沿独立交付记录。[单侧核验入口](r5-angular19-auth-refresh.md#先核验一份单侧原件) · [AUTH-02 活动任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

**SimpleTaskSystem 的 R5 公开包入口已随 Samples `2e7a9f6cf84373cf25002a84e83f9528448f08c7` 交付。** 从 `.gitmodules` 登记的 GitHub 仓库独立获取并核对样例树 `5d7343d3a46a1442d24101bb77ab971a914dfefd`。主仓 `dc6e32c` 的 gitlink 已固定该提交，11/11 项任务已归档。在 macOS ARM64 与隔离 SQL Server 验证了原版 .NET 8／ABP `9.1.0`，以及公开 `v10.5.4` 的 `net10.0` 双入口和同一冻结 Angular 19。独立空库完成 29 条迁移，同库保留原 28 条并追加 1 条，恢复库用原版 Host 读回原任务且无升级后标记。默认登录及独立 HTTPS 自然到期续期通过。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dc6e32c6464a482dc12db155a5487b60ef14c647) · [Samples 交付提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/2e7a9f6cf84373cf25002a84e83f9528448f08c7) · [验收与本机回执](../validation/samples.md#simpletasksystem-r5-公开包采用) · [固定版复跑](https://github.com/dusdong/aspnetboilerplate-samples/blob/2e7a9f6cf84373cf25002a84e83f9528448f08c7/SimpleTaskSystem/README.md#r5-公开包入口) · [归档任务](../../openspec/changes/archive/2026-12-03-adopt-r5-public-packages-in-simpletasksystem/tasks.md)

Windows、Linux 原生应用与其他 Provider 在相应组合纳入支持或有明确消费需求时安排实跑。生产部署、订阅迁移与受保护回退在部署责任方获授权并核对现场配置后实施。[生产运行交接](r5-webhook-stable-handoff.md#定制客户端代理与内网订阅)

**2026-12-01 计划记录（历史）。**

**应用视图保护已随主仓 `299ed089` 交付源码并归档。** 主仓固定与本地实测树一致的框架提交 `24eabea21`，维护工具 Python 回归和 R0 基线复验均通过。冻结本地预发行包通过框架回归、两代四入口、正常视图、业务和带宿主保护的 R4/R5 回退。2026-12-01 公开索引仍只列 `Du.Abp.AspNetCore 10.5.1`，公开 R4、R5 继续依赖宿主保护。[18:16 增量复核](r5-public-patch-review.md#1816-增量复核) · [源码、CI 与候选证据](r5-app-view-protection.md#源码交付与-ci) · [验收任务](../../openspec/changes/archive/2026-12-01-backport-r5-aspnetcore-app-view-protection/tasks.md)

**下一轮建议仅准备 `Du.Abp.AspNetCore` 的正式发行。** 正式版本号和发布另行决定。从干净交付源码生成主包和符号包，核对实际生产提交及 Source Link、PDB 与 DLL 的对应关系。以实际待发件和冻结组合复验两代四入口、代表性业务及保留宿主保护的两条回退。[正式发包准备](r5-app-view-protection.md#正式发包准备)

下轮公告审查从 18:16 记录的分支与逐来源水位接续。部署入口暴露和 Razor 运行时编译生效状态仍待部署方核实。CVE-2026-56158 的现代 .NET 组件、版本和 RID 缺口沿服务公告记录独立续查。[18:16 水位与接续](r5-public-patch-review.md#1816-增量复核) · [CVE 范围记录](r5-public-patch-review.md#共享运行时与-cve-2026-56158)

##### 07:05 检查安排（历史）

**下一轮首包接续公开 R5 `v10.5.2` 的增量维护。** 从北京时间 2026 年 12 月 1 日 07:05 的检查点开始，按原记录的三仓六分支提交核对上游提交、发行、标签和公告。GitHub 包公告、Microsoft 服务公告、消费者 Issues 和评论从各自的 UTC 起点重叠查询。优先处理有证据且可行动的消费者升级与回退阻塞。维护审查沿用现有 OpenSpec。[07:05 检查点与续查起点](r5-public-patch-review.md#0705-增量复核) · [维护审查规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-后续审查可从上一轮查询截止点接续)

1. **核对四入口证据。** 固定模板 `2e953687`，核对 `net9.0` 和 `net10.0` 各自 Web.Host、Migrator 的四份 `project.assets.json` 摘要。逐图按实际包 ID 和解析版本匹配直接、传递依赖，维护包另按上游原包 ID 和源码基点对应版本匹配。上一轮 403 条逐入口匹配记录用于逐项对照。命中项结合本版源码、所选资产和进程实际加载判断，图或包身份变动时按实际图重算。[四入口原始还原图](r5-public-patch-review.md#四入口的原始还原图) · [实际加载](r5-public-patch-review.md#历史进程实际加载)
2. **核对来源覆盖。** 重取 NuGet 公告索引，读取新索引所列全部页，对照既有 `base` 和 `update` 的时间戳与内容 SHA-256，登记页变化并用合并后的有效范围匹配。查询读到分页终点后逐来源登记 UTC 起止和下轮重叠起点。来源不可读或分页不完整时，记录缺项、受影响的判断和补查条件，保留该来源上次完整查询的 UTC 起点，上游保留对应的最后完整分支位置。[包公告复核](r5-public-patch-review.md#四入口包公告复核)
3. **形成整轮决定。** 已证实现有维护包需要修复时登记「需补丁」，明确负责仓库、修复范围和定向实包验收。证据支持继续采用现有维护包时登记「无需补丁」。缺证导致整轮无法判断时登记「暂不能判定」。个别待核项说明影响的版本、入口或环境，以及是否影响整轮决定。分别交代维护包、模板、运行环境和消费者的行动及重新检查条件。[维护决定与行动](r5-public-patch-review.md#本轮维护决定)
4. **交接实查结果。** 下一轮执行后，将实际覆盖、匹配差异、处置和下次查询起点追加到既有补丁审查文档。在验收机另建该轮采集目录，保存查询命令、UTC 起止、退出码、原始响应、汇总和匹配结果，并登记目录与摘要。07:05 目录中的旧脚本仍使用 06:30 起点，且会向脚本所在目录写入；复用时在新目录调整查询窗口、对照输入和输出位置。[补丁审查记录与原始回执](r5-public-patch-review.md#0705-增量复核)

##### 已完成工作与活动验收

2026-11-30，主仓 `f32e961` 归档了模板 Karma CI（6/6）和编辑重名恢复（5/5），固定模板 `b8deeca`。收尾时原冻结 ERROR-01 为唯一活动变更，4/5 保留了旧模板的失败记录。[收尾回执](r5-angular19-user-dialog-lifecycle.md#两项归档的收尾回执) · [原冻结任务](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

**编辑用户重名后取消已验收。** 模板 `870828a` 的公开锁 Karma PR 与 `master` 检查均通过五例。同一模板树的公开 production 在 R5 Host 和专用 SQL 库确认一次重名 PUT 被拒后即可取消，重开同一用户显示原用户名和仅角色 A，三次 SQL 结果吻合。本轮五项任务已归档，稳定规范登记了五例同跑以及取消、重开和 SQL 反例的验收条件。[实施与归档回执](r5-angular19-user-dialog-lifecycle.md#主仓实施与归档) · [取消归档](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-cancel-after-error/tasks.md)

**REALTIME-01 已随主仓 `b91c7ff` 交付并归档。** 公开模板 `870828ac` 的 production 在 macOS ARM64 Chrome 中为同一 Default 用户自动恢复 WebSocket。首发至关页前两条定向通知的实际发送、页面事件和可见提示分别各一次。同一公开 R5 Host 先读回旧登记移除，再在关闭唯一页面后读回新登记移除。五项任务已归档，一条需求与三个场景已同步至稳定规范。[现场结果](r5-angular19-realtime-reconnect.md#现场结果) · [交付与 CI 回执](r5-angular19-realtime-reconnect.md#交付与-ci-回执) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-公开依赖模板能在实时连接恢复后继续接收租户用户通知) · [归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-realtime-reconnect/tasks.md)

**AUTH-01 已随主仓 `bc8c098` 交付，四项任务已归档。** 公开锁和封存双包各通过六格及一例去拦截器对照。调用方显式 Bearer 在两侧均保留。单值 `TestAuth fixture-custom` 在存储为空时保留，存储有令牌时被存储 Bearer 替换。公开模板 `870828ac` 的本轮 Users 筛选实发非空 Bearer，成功响应、页面唯一行、同次 Session 和专用库读数吻合。[实测与复跑](r5-angular19-request-authorization.md) · [归档 CI 回执](r5-angular19-request-authorization.md#交付与-ci-回执) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-消费者可核对正常请求的认证头来源) · [归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-request-authorization/tasks.md)

**SimpleTaskSystem Angular 19 与可选 Identity 会话续期已交付。** 主仓 `1b680327` 固定 Samples `128c1ffa`。公开锁与封存双包分别在交付前候选上经真实浏览器验收，访问令牌自然到期后，单次任务查询经续期恢复。两侧也通过普通会话重载与 Host 单侧关闭后的本地退出。用交付版入口和各自的运行日志独立重放两侧原件，均退出 `0`。主仓两条推送回归均通过。[样例实测、交付与 CI](../validation/samples.md#样例交付与复核)

**AUTH-02 单侧核验与五项样例随仓回归已随 `e27bb77` 交付。** 单侧原件可独立重放，双侧原件和索引沿用同一准入判据。本地 AUTH-02 定向为 63/63，交付提交的维护工具 Python 回归为 396/396，零跳过。[AUTH-02 验收记录](r5-angular19-auth-refresh.md#尚缺的完整回执) · [样例随仓回归](../validation/samples.md#样例离线核验器随仓回归) · [主仓交付 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46577435893)

**2026-12-01，InterceptionDemo 定向入口最初随主仓 `cc13eb83` 和 Samples `5598ef6` 交付。** 原 `net8.0`、ABP `9.0.0` 与 `net10.0`、R5 `v10.5.2` 走同一 Castle 路径。默认计时拦截器在两侧现场验收及交付版干净复跑中各通过 INT-01 至 INT-05 的十个场景。5 项任务已归档，三条要求和八个场景已同步至稳定规范。探针计数与退出状态修复已随 Samples `3cf1c6be` 交付并通过双侧干净复跑，五种实测结果见 8.4。[拦截器首次交付与 CI](../validation/samples.md#拦截器交付与复核) · [计数与退出状态实测](#84-samples) · [原拦截器验收计划](../validation/samples.md#下一轮拦截器验收计划) · [稳定规范](../../openspec/specs/core-package-consumption/spec.md#requirement-拦截样例的原版与-r5-公开包对照可追溯) · [归档任务](../../openspec/changes/archive/2026-12-01-validate-r5-sample-interception/tasks.md)

AUTH-02 活动任务为 2/4，两侧共享失败跨轮实包回执为 0/4，历史正式报告重放退出 `2`。冻结 ERROR-01 保留旧模板页脚失败实测及 4/5 的活动状态。固定组合继续使用公开维护包，主仓与模板工作流尚无共享失败跨轮采集来源。[AUTH-02 回执状态](r5-angular19-auth-refresh.md#尚缺的完整回执) · [冻结 ERROR-01 任务](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

**AUTH-02 实包验收随可信自然证据推进。** 任务 2.2 需要两种包来源的四组共享失败跨轮回执，使用双侧原件或两份单侧原件的索引复核。收到可信采集运行的脱敏原件和独立摘要后，逐组核对首轮两项终态、第三个请求在原实例的独立续期结果，以及第二轮截止时首轮各自的累计重试次数。四组均可判定后，任务 3.1 再逐侧登记兼容结论、实测偏差与维护决定，按活动任务复验。[回执交付入口](r5-angular19-auth-refresh.md#交付可信双侧报告) · [Angular 兼容清单](../compatibility/angular-ecosystem.md#72-首轮验收用例) · [活动任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md)

**12 月 1 日 07:05 检查点已完成。** 06:30 核对 AutoMapper 上游的文档与测试变更。07:05 再查六条分支均无前移，四图的 403 条匹配结果相同，主仓 Issues 及评论增量均为零。[07:05 增量复核](r5-public-patch-review.md#0705-增量复核)

### 8.3 Web Resources

2026-11-28，从框架生产 gitlink `7933e71` 的 40 个资源原字节制成 `abp-web-resources 6.1.0` 本地候选，包装源自 `aspnetboilerplate/bower-abp-resources` 固定提交。在 Angular `19.2.1` 免费模板和公开适配器 `12.1.0` 环境中，仅替换资源包即通过冻结安装、声明解析和 production 新构建。浏览器验证了实收全局脚本、`formatString` 返回值与两个 SignalR 静态 URL 的原字节。验收要求已同步到稳定规范，六项任务已归档。候选供本地复验。[Web Resources 实测](r5-angular19-web-resources-plan.md#实测结果) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可验收从经典框架-git-制成的资源包) · [归档任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-web-resources/tasks.md)

分发 fork 的固定快照、候选包装身份及第七子模块的接入条件见 Angular 指南。`Du.` 前缀只约束 NuGet，npm 包名另行确定。[Web Resources 分发维护登记](../compatibility/angular-ecosystem.md#web-resources-分发维护登记)

### 8.4 Samples

以 Samples fork 的选定样例维护真实消费者。SimpleTaskSystem 已用同一冻结 Angular 19 验证原版任务迁入公开 R5、可选 Identity 续期和原版备份恢复。[验收与复跑](../validation/samples.md#simpletasksystem-r5-公开包采用)

多 DbContext 样例已通过 macOS ARM64 的公开 R5 双库验收，8 项任务随主仓 `d754f73` 归档。InterceptionDemo 的公开包对照已在 macOS ARM64 完成首轮定向实测。[样例维护状态](../validation/samples.md#样例维护范围) · [双库交付复核](../validation/samples.md#双库交付与复核) · [拦截器实测与复跑](../validation/samples.md#interceptiondemo-原版与-r5-公开包实测)

Samples `d291e7af` 增加 DB-05 的两库各自提交和异常回滚对照，公开 `v10.5.4` 包组合的四个场景均已通过。[DB-05 实测与复跑](../validation/samples.md#db-05-单库事务实测)

**主仓 `153d1a26` 已接入 Samples `3cf1c6be` 的 InterceptionProbe 计数与退出状态修复。** 冻结提交 `5598ef6f` 用 `10 - failed` 推算通过数。修复版按每次调用记录 `case`、标识及 `PASS` 或 `FAIL`，分别统计执行、通过、失败数。探针逐项对照冻结的十个标识，并在覆盖异常时列出具体标识。只有十个场景各执行一次、断言全部通过且宿主正常结束时，进程才退出 `0`。[十例版探针](https://github.com/dusdong/aspnetboilerplate-samples/blob/3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f/InterceptionDemo/aspnet-core/validation/InterceptionProbe/Program.cs) · [交付与 CI](../validation/samples.md#探针计数与退出状态复核)

首行是计数修复候选和交付版在原版、公开 R5 分别取得的实包结果，交付版两次 Bash 均退出 `0`。后四行是在原版组合隔离副本上执行的候选受控反例。

| 运行情况 | 实际执行数 | 通过数 | 失败数 | 进程退出码 |
| --- | ---: | ---: | ---: | --- |
| 十个约定场景各执行一次，全部通过 | 10 | 10 | 0 | `0` |
| 漏跑 `INT-05-generic-fault` | 9 | 9 | 0 | `1` |
| 重复执行 `INT-05-task-fault` 顶替 `INT-05-generic-fault` | 10 | 10 | 0 | `1` |
| 零执行，报告全部十个缺失标识 | 0 | 0 | 0 | `1` |
| 十个场景各一次，`INT-02-sync-return` 的实际断言失败 | 10 | 9 | 1 | `1` |

候选六个进程的原始 `case`、汇总和退出码均已逐个核对。重复替代产生十条 `PASS`，同时报告漏项与重复项。真实断言失败留下了调用返回值 `1729`、反例期望值 `1730` 及对应栈。首次交付结论以冻结版原始 `case` 记录为准。[候选与修复版复跑回执](../validation/samples.md#探针计数与退出状态复核) · [拦截器首次交付与复核](../validation/samples.md#拦截器交付与复核)

上表记录 macOS ARM64 上 ABP `9.0.0` 与公开 R5 `v10.5.2` 的首轮十例。后续在公开 R5 `v10.5.4` 对照组合中，INT-08 验证重叠调用隔离，INT-06 验证目标任务取消，INT-07 分别验证审计写入和工作单元生命周期与默认计时共同生效。两侧十七例均已通过默认分支手动作业。[INT-06 至 INT-08 回执](../validation/samples.md#双库-ci-触发与拦截器验收) · [工作单元实测](../validation/samples.md#默认计时与工作单元生命周期) · [双版本手动作业](../validation/samples.md#拦截器双版本手动-ci)

## 9. CI 与发行证据

### 9.1 分层职责

| 层次 | 负责内容 |
| --- | --- |
| 子仓 CI | 组件构建、测试、打包 |
| 主仓 CI | 选定提交、身份规则、候选包闭包、跨仓消费组合 |
| 发行流程 | 最终输入、产物摘要、验证结果与发布记录 |

2026-11-24 的 R0 快照中，CI 定义位于组件子仓。2026-12-07 的协调提交 `473deac0` 已有 10 个主仓工作流，该次推送触发的三项作业均在首次尝试通过。[R0 文件树][R1] · [主仓工作流](../../.github/workflows/) · [三项作业的验收范围](r5-maintenance-review-2026-12-07.md#交付提交与-ci)

### 9.2 已核实的工作流调整点

- 2026-11-24 的 ABP Windows 工作流使用 .NET 9 RC，PR 路径过滤遗漏了 `common.props`、`global.json` 等输入。完整框架发行固定的 `4ee958b9` 已列入 `**/*.props`、`**/*.targets` 和 `global.json`，并安装 SDK `10.0.404`、`9.0.321`。[历史工作流][R17] · [框架工作流](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/.github/workflows/build-and-test.yml)
- 同次 R0 审查看到 AutoMapper 工作流包含 .NET 10/11、上游 Azure 签名与 Feedz 配置，Collection 包含 MyGet 配置。当时仅核对了文件定义。维护线此后选择的发布源、包身份与签后实物见发行记录。[引擎历史配置][R20] · [Collection 历史配置][R21] · [公开发行记录](r5-public-release.md)
- 复用组件 CI 结果必须绑定主仓实际选择的 SHA，默认分支绿色标记不能代替。
- 三平台支持以对应原生执行结果为准。

### 9.3 每次发行记录什么

生成并长期保留版本专属发行清单：

- 主仓与实际组件提交。
- SDK、系统、TFM、适用 RID 和 Provider。
- 包 ID、版本、最终文件摘要。
- 验证任务、结果与证据。
- 已通过、未执行和已知限制的消费组合。
- 升级和回退说明。

最终结论应对应最终产物。临时 CI 日志可以过期，但支撑正式发行的关键清单与证据需要明确保留策略。

## 10. 文档治理的实施原则

详细规则见[配套治理文档](du-abp-documentation-governance.md)。本路线采用以下一致决定：

1. 根 README 作为用户入口，AGENTS 作为工作入口。
2. 保留现有 maintenance、compatibility、validation 分组。
3. 稳定要求进入 OpenSpec specs；具体任务进入 active change；历史决策保留归档。
4. R0 JSON 和证据继续表达历史事实，后续状态使用新变更和新证据。
5. 五篇指南保留研究日期，更新当前状态说明。
6. 正式 API 基线、规范和设计记录进入 Git；每次运行日志、缓存和包产物分开保存。
7. 根仓自写脚本、文档应明确许可证范围；子仓保留自身许可证与来源。
8. 新增通用工具可放 eng，现有 R0 路径先保持稳定。

## 11. 建议的实施顺序

| 顺序 | 工作包 | 完成标准 |
| --- | --- | --- |
| 1 | 根入口、文档索引与共同检查入口 | 本地与 CI 调用同一程序，能够发现未批准的身份和基线差异 |
| 2 | R1 核心维护 | 按现有路线推进 .NET 10、必要补丁和依赖调整；核心、Web、EF 行为与 R0 有可审查对照 |
| 3 | R2 五包交付 | 实际候选包在干净消费者中还原、启动并通过验证 |
| 4 | 映射与 Angular 组合 | 维护线、集合映射、资源产物和模板 Web.Host 通过实际消费验收 |
| 5 | R4 发行整理 | 最终制品、源码、支持矩阵、升级回退与证据能够逐项关联 |

映射维护和 Angular 准备可与核心主线并行。每个工作包分别形成 OpenSpec change；R0 继续作为已接受的历史对照。

### 首轮最小任务清单

- [ ] 补根 README、AGENTS，完善 docs/README 的导航和权威来源表。
- [ ] 统一五篇指南的角色、日期和当前状态说明。
- [ ] 将现有比较能力接入共同入口，明确重复还原与完整复跑。
- [ ] 将 PackageId、AssemblyName、RootNamespace 和实际类型检查转为断言。
- [ ] 接入根仓 CI，绑定实际组件 SHA。
- [ ] 通过后续 R1/R2 变更交付真实五包消费者。

以上复选框保留 2026-11-24 的拟议顺序。R0–R5 实际交付范围见[阶段回顾](r0-r5-retrospective-2026-12-07.md)，正在等待输入的工作见[下一轮 R5 工作计划](#下一轮-r5-工作计划)。

## 12. 参考来源

以下仓库链接固定到审查提交；分支和发布状态可能在此后变化。Silo 来源用于工程实践比较，不构成本项目已实现相同能力的证明。

### 主仓与既有文档

- [R1：主仓固定目录][R1]
- [R2：OpenSpec 项目上下文][R2]
- [R3：维护型 fork 路线][R3]
- [R4：R0 维护基线][R4]
- [R5：R0 复验说明][R5]
- [R6：现有文档索引与子模块分工][R6]
- [R7：R0 设计][R7]
- [R8：R0 已完成任务][R8]
- [R18：Angular 生态指南][R18]
- [R19：Samples 规划][R19]

### 工具与组件源码

- [R9：复验脚本][R9]
- [R10：依赖与 API 比较器][R10]
- [R11：API 提取器][R11]
- [R12：Collection 反射加载代码][R12]
- [R13：当前 AutoMapper 许可证][R13]
- [R14：AutoMapper 14 参考项目][R14]
- [R15：当前 Collection 依赖][R15]
- [R16：Collection 11 参考项目][R16]
- [R17：ABP 构建工作流][R17]
- [R20：当前 AutoMapper 工作流][R20]
- [R21：Collection 工作流][R21]

### Silo 工程实践

- [S1：Silo 项目规则][S1]
- [S2：Silo 统一检查入口][S2]

[R1]: https://github.com/dusdong/du.aspnetboilerplate/tree/92a31c2974edcfccb1c00817abeb93a23b16c059
[R2]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/openspec/config.yaml
[R3]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/fork-roadmap.md
[R4]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/release-baseline.json
[R5]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/baseline-evidence/README.md
[R6]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/README.md
[R7]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/openspec/changes/archive/2026-11-24-establish-maintenance-baseline/design.md
[R8]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/openspec/changes/archive/2026-11-24-establish-maintenance-baseline/tasks.md
[R9]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/baseline-tools/reproduce.zsh
[R10]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/baseline-tools/inventory.py
[R11]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/maintenance/baseline-tools/Program.cs
[R12]: https://github.com/dusdong/aspnetboilerplate/blob/6c4580c5e7ea41154696c071a53fd200059a768b/src/Abp.AutoMapper/AutoMapper/AutoMapperConfigurationExtensions.cs
[R13]: https://github.com/dusdong/AutoMapper/blob/79d10deec5881a617c38e7373f354694044bf83d/LICENSE.md
[R14]: https://github.com/dusdong/AutoMapper/blob/bf76a5819e1bad7af7db5382bf0f3a0178048a15/src/AutoMapper/AutoMapper.csproj
[R15]: https://github.com/dusdong/AutoMapper.Collection/blob/5301edbc689a9696bdd7c396452669434e75989a/src/AutoMapper.Collection/AutoMapper.Collection.csproj
[R16]: https://github.com/dusdong/AutoMapper.Collection/blob/eafbf005becf73f989e1b1c0d52e8699439f837c/src/AutoMapper.Collection/AutoMapper.Collection.csproj
[R17]: https://github.com/dusdong/aspnetboilerplate/blob/6c4580c5e7ea41154696c071a53fd200059a768b/.github/workflows/build-and-test.yml
[R18]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/compatibility/angular-ecosystem.md
[R19]: https://github.com/dusdong/du.aspnetboilerplate/blob/92a31c2974edcfccb1c00817abeb93a23b16c059/docs/validation/samples.md
[R20]: https://github.com/dusdong/AutoMapper/blob/79d10deec5881a617c38e7373f354694044bf83d/.github/workflows/ci.yml
[R21]: https://github.com/dusdong/AutoMapper.Collection/blob/5301edbc689a9696bdd7c396452669434e75989a/.github/workflows/ci.yml
[S1]: https://github.com/pgsty/silo/blob/d66020003cb20f07c765f71c0a060c9ef986f545/AGENTS.md
[S2]: https://github.com/pgsty/silo/blob/d66020003cb20f07c765f71c0a060c9ef986f545/Makefile
