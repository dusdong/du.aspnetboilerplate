# Design

## Context

规划起点为主仓 `main@67833e1f5b49626b419401a46068aca3d4ed4d37` 与 Samples `master@3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f`。两个样例输入树分别为 `10f2306e6bb2095642a73a18b994969b4254ec8e`（InterceptionDemo 的 `aspnet-core`）和 `f3a09e7cefd98239abb15272b29b2f6923e4ba93`（MultipleDbContextEfCoreDemo）。框架生产提交为 `4ee958b9747dbff17030aa470a15750d5b513d2c`。制备交付记录中的模板 gitlink `870828ac` 与固定测试模板 `2e953687` 各有身份，后者用在模板发行复验。样例从实际 Samples 输入恢复。 [冻结输入](../../../../docs/maintenance/r5-webhook-stable-handoff.md#固定输入和接收材料)

## Goals / Non-Goals

复用 Samples 自身现行开关和定向入口，让维护者按当前维护提交直接运行。结果覆盖 InterceptionProbe、双库 Probe 和 Migrator，以及各自既有原版入口。样例 Web/UI、其他平台和 Provider 的业务结论按后续对应场景的实跑确定。

## Decisions

### 1. 在实际生效的直接引用采用本批精确版本

| Samples 文件 | `R5Sample=true` 实际直接引用 |
| --- | --- |
| `InterceptionDemo/aspnet-core/src/InterceptionDemo.Core/InterceptionDemo.Core.csproj` | `Du.Abp.AutoMapper`、`Du.Abp.ZeroCore.EntityFrameworkCore` 改为 `[10.5.4]` |
| `MultipleDbContextEfCoreDemo/aspnet-core/src/MultipleDbContextEfCoreDemo.Core/MultipleDbContextEfCoreDemo.Core.csproj` | 同上 |
| `MultipleDbContextEfCoreDemo/aspnet-core/src/MultipleDbContextEfCoreDemo.Migrator/MultipleDbContextEfCoreDemo.Migrator.csproj` | `Du.Abp.Castle.Log4Net` 由 `[10.5.1]` 改为 `[10.5.4]` |

依赖契约由这些项目表达，验证器读回实际还原的直接范围。原版的框架、包引用、业务分支、双库 SQL Server Provider 和迁移维持现有契约。核心包由传递图解析。先从冻结清单的实际 nuspec 边求闭包，再用还原结果验证。按现行 `net10.0` 图预期两入口共享五个 `10.5.4` 包，即 `Du.Abp`、`Du.Abp.AutoMapper`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`，及四个沿用包，即 `Du.Abp.EntityFramework.Common 10.5.1`、`Du.Abp.EntityFrameworkCore 10.5.1`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。双库两入口的图还含 `Du.Abp.Castle.Log4Net 10.5.4`。确认实际包闭包分别为 5+4 与 6+4，且排除 Web、ASP.NET Core 和 SignalR 的维护包，分别登记所选 `net10.0` 或回退兼容资产。 [本地待发指南](../../../../docs/maintenance/r5-webhook-stable-handoff.md#支持的安装与升级)

在 Samples 更新 InterceptionDemo 的 `validation/README.md`，以及双库的根 README、`validation/verify-r5.py` 和 `validation/verify_packages.py`。双库入口目前固定旧公开附件 URL、摘要和十包版本表。与发行方约定签后证据的固定位置、独立 SHA-256、字段和冻结摘要关联，按实际已核验材料更新入口，以现有归档和运行检查读取本批成员。保留 `--manifest` 的独立 SHA-256 校验和双库 SQL 断言。InterceptionDemo 沿用 README 的两种独立运行与探针输出，在清理临时目录前存取本轮对账所需的实物证据。检查双库 README 自动和手工入口最终所用配置，公开验收均显式限制到 nuget.org。样例目录内的旧 `NuGet.Config` 仍列 ABP Nightly，须用显式受控配置和还原参数覆盖。 [双库入口](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/README.md#r5-双库验收) · [拦截入口](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/validation/README.md)

### 2. 候选和公开结果使用同一批次，各自记录证据

用独立摘要 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6` 校验冻结清单和归档成员。候选阶段用同批本地候选和沿用归档限定维护包来源，分别使用空缓存验证新样例入口。保留原版独立工作目录及输入。主仓 `eng/r5_webhook_sample.py` 仍通过冻结清单的 `publicBaseline.samplesCommit` 固定导出 `3cf1c6be` 的 InterceptionDemo，要求旧精确引用字符串各出现一次，随后只在隔离副本替换。即使 Samples HEAD 前移，只要固定对象可取，原制备命令仍可回放。若把其输入误换为新 HEAD，旧字符串校验会失败。本轮使用新提交已声明的真实引用做候选和签后验收，范围与历史回放区分。保留固定对象可取得性，在新检出下读回旧对象并验证旧命令路径或独立回放；维持制备工具现有固定语义。 [制备协调入口](../../../../eng/r5_webhook_sample.py)

公开复验在同批签后清单以及其独立摘要可核验后执行。它须关联冻结 SHA-256，绑定签后下载归档与冻存归档成员，保留沿用包的公开原摘要。使用各样例独立源码副本、隔离的空全局包及 HTTP 缓存，禁用 HTTP 缓存和额外源、回退缓存。用显式配置将还原源约束到 `https://api.nuget.org/v3/index.json`，验收留存实际源与缓存元数据。三个运行入口分别比对 `project.assets.json`、相关 `.deps.json`、实际下载的包、所选资产、Release 输出及实际加载身份、路径、TFM 和 SHA-256。源码包和派生包均按实际选中的 DLL 从冻存成员追溯至公开签后包。按入口标识只解析或只输出的包，要求核心实载且来源唯一。双库继续用启动钩子分别采集 Probe 和 Migrator 的实际 DLL，验证各自预期的框架、映射或日志资产，以及 EF Core/SQL Server Provider 和实际 SqlClient。InterceptionProbe 用自身 `assembly` 记录对账。发现错批、源和摘要不符、缺失实载或 NuGet 版本冲突诊断时，保留实际结果并停在未通过阶段。 [同批公开签后与消费设计](../2026-12-03-publish-r5-webhook-outbound-release/design.md#3-签后与冻结内容对账)

### 3. 复用既有拦截和双库业务入口

- InterceptionDemo 使用同一探针，原版与 R5 分开还原、Release 构建和启动。按 `Program.cs` 固定清单分别核对 `INT-01-target`、`INT-01-plain`、`INT-02-sync-return`、`INT-03-task-target-first`、`INT-03-task-action-first`、`INT-04-generic-target-first`、`INT-04-generic-action-first`、`INT-05-sync-fault`、`INT-05-task-fault`、`INT-05-generic-fault`。保留每个 case、事件、用例断言结果、覆盖与汇总和实际退出码。默认和目标各十项且每项只运行一次。 [既有十个标识](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/validation/InterceptionProbe/Program.cs)
- 双库按 DB-01 至 DB-04 复用真实 Migrator、Probe 和 `snapshot.sql`。在两个可区分的隔离空库核对 `DB_NAME()`，首次迁移 Default 29 条、Second 1 条，按历史 ID 逐条比对。Default 核对 Standard、共享 Default 租户与宿主/租户种子的身份、权限和归属，Second 只有自身迁移和空 Courses。通过 DI 仓储分别提交本轮带唯一标记的 Person 和 Course，在新作用域、工作单元与上下文读回，再分库独立 SQL 反向核对表不存在及行归属。保留字符串连接与调用方已有连接的实际所有权和生命周期检查。同一对库于写入后重跑 Migrator，核对实际退出及前后快照逐项一致，随后记录专用资源终态。按默认 `net8.0` 与 `Abp.* 9.3.0` 入口另做原版对照，登记固定原版已知的 Course 仓储误入 Default 和 SQL 208，原版仍使用已有原版输入和诊断口径。 [历史双库场景与原件](../../../../docs/validation/samples.md#45-r5-公开包双库实测)

## Risks / Trade-offs

- 签名改变主包归档摘要，旧 `v10.5.2` 双库校验附件和旧制备冻结回执各自对应原输入。新回执记录签后归档摘要及所选 DLL 与冻存成员的内容关系。仅公开签后复验使用新固定公开材料。
- `10.5.4` 索引或签后证据未就绪时，可先在本地证明新入口使用冻结实物。签后证据就绪才推进公开验收和正式接入。保持验证入口清晰，沿用现有脚本、探针和回执结构。

## Migration Plan

本地候选工作可在真实发行授权之前完成。待公开签后证据可核验时，对同一份 Samples 候选内容完成公开冷还原和实跑，登记源码提交、目录树与验收输入摘要。经 Git 授权先交付 Samples 维护分支，核对验收输入与交付树一致，并从 `.gitmodules` 登记的远端以独立检出证明提交可取。主仓再按授权交付 gitlink、验收索引及相关规范，与主仓提交的 `git ls-tree` 及远端读回对账。历史原件和复跑命令随原 Samples 对象、包清单和证据目录保存；需回到旧样例组合时使用其固定提交与独立测试库。生产回退由发行和现场变更控制。

同步时在 `core-package-consumption` 保留[已归档制备变更](../2026-12-03-prepare-r5-webhook-outbound-release/tasks.md)新增的完整历史冻结要求，并保留本变更修改的两个现有要求的原版和 `v10.5.2` 场景。制备增量只新增独立名称，本增量只更新已有两个要求，发行增量只更新 `public-package-release`。同步前以当时稳定文本对齐，确认保留三组场景和新增采用契约，运行严格校验。采用计划按此节的边界交接，归档移动时复核相关文档链接。
