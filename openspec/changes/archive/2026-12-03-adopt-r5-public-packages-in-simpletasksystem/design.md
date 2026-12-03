# Design

## Context

固定输入为主仓 `95cc272f31b8746d935cca8e0216f31c40eabe2b`、Samples `841814285e6a3663520d0b7fd1576ce2eb73c3c0` 及其 `SimpleTaskSystem` 树 `fdc5dd298253fd2381d1e4359f39938e2d8a4dcb`。发行标签 `v10.5.4` 解引用至 `777277030de32d2de02d9d71642cc1b8c957fc31`，对应框架生产提交 `4ee958b9747dbff17030aa470a15750d5b513d2c`。[公开签后证据](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

原版指上述已维护 Angular 19 与可选 Identity 功能的 Samples 树，其后端仍为 `net8.0`、ABP `9.1.0`。原版的正常入口是 `SimpleTaskSystem.Web.Host`、`SimpleTaskSystem.Migrator` 和样例 Angular。固定 Node `22.22.0`、Yarn Classic `1.22.22`、Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`。公开 `package.json` SHA-256 为 `d0838accc7d1d3baab6bb89cc11e9777c845b67825fe58a097cbd7dc136a4799`，`yarn.lock` 为 `12ecdbe838bfd7b3fe715cadae48cee3cf1231a87229f4615f3e6f00db70078b`。[Angular 工作区](../../../../aspnetboilerplate-samples/SimpleTaskSystem/angular/README.md)

## Goals / Non-Goals

维护同一套任务、账号与迁移入口，使原版和公开组合使用同一冻结 Angular 实际运行。默认保持原版入口，消费者可显式选择 `net10.0`。本轮支持声明限于实跑的 SQL Server 与环境。额外 Provider、平台、旧 MVC 工程、Webhook 传输策略、现场部署及生产回退另循各自验收。历史公开锁和封存 npm 双包原件继续用原配置复跑，本轮后端换包对照统一使用样例公开冻结 npm 锁。

## Decisions

### 1. 工作包 A 先固定可用原版及逐入口依赖

按 Samples 实际项目和两条 `ProjectReference` 链登记直接声明、求值后的直接与传递包、构建专用资产、TFM、已知加载行为和候选处置。生产项目以实际入口分别还原，各测试入口独立定向核对。这样可在生产支持决定中定位缺失依赖的真实影响。

| 项目 | 原版直接包和项目链 | 公开候选决策输入 |
| --- | --- | --- |
| Core | `Abp.AutoMapper`、`Abp.ZeroCore.EntityFrameworkCore` `9.1.0`，`Castle.Windsor.MsDependencyInjection 4.1.0` | 两项 Du 包各精确 `[10.5.4]`，核对 Windsor、Castle.Core 与映射引擎传递资产 |
| Application | 仅引用 Core | 确认映射、仓储、授权及 DTO 保持已有行为 |
| EntityFrameworkCore | Core，SQL Server、Design、Tools 均 `8.0.0` | 候选 SQL Server、Design、Tools `10.0.15`，按资产用途核对 EF Core、Relational、SqlClient 和迁移工具的一致性 |
| Web.Core | Application、EntityFrameworkCore，`Abp.AspNetCore`、`Abp.ZeroCore`、`Abp.AspNetCore.SignalR` `9.1.0`，JwtBearer `8.0.0`，Swashbuckle `6.5.0` | 三项 Du 包各精确 `[10.5.4]`，JwtBearer 候选 `10.0.15`，核实 Swagger 与实际 Host 的 ASP.NET Core 兼容性，记录必要的最小调整 |
| Web.Host | Web.Core，`Abp.Castle.Log4Net 9.1.0`，EF Core Design `8.0.0` | 日志包精确 `[10.5.4]`，Design 随 EF 系列，核对 log4net、JWT、Swagger 及其实际入口 |
| Migrator | Core、EntityFrameworkCore，`Abp.Castle.Log4Net 9.1.0` | 日志包精确 `[10.5.4]`，验证迁移、种子和非交互退出，按该项目链核对 Web 依赖边界 |
| Tests | Application、EntityFrameworkCore，`Abp.TestBase 9.1.0`、EF InMemory `8.0.0`、Castle.Core `5.1.1`、Test SDK、xUnit、Shouldly、NSubstitute | 先尝试定向运行原版。审查目标图是否能保留独立的原版测试入口，记录测试专用包和第三方版本的可用性 |
| Web.Tests | 解决方案外，引用当前树不存在的 `SimpleTaskSystem.Web.Mvc` 和 Tests，含 `Abp.AspNetCore.TestBase 9.1.0`、AngleSharp 及测试工具 | 记录失效引用与对应维护包状态，按影响决定是否纳入后续测试迁移。保留历史未执行状态 |

证据表未列 `Du.Abp.TestBase` 和 `Du.Abp.AspNetCore.TestBase`。只有核对 nuget.org 实际精确版本、nuspec、TFM 和真实依赖边后才可判断能否采用。若仅测试图需要，继续生产入口验收，保留原版测试运行方式，并明确 R5 测试的未执行或失败状态。若任一生产必需包落在已核验组合之外，先记录包、约束路径、入口、版本和官方来源。具备可核验实物且符合已定组合时更新依赖依据。确有缺口时保留实际失败及影响，待明确处置或取得范围决定后再推进受影响入口。不得以旧 `Abp.*`、临时源、静默跳过或压制版本冲突宣告兼容。

原版用固定源码、独立空库、可追溯的 .NET 8 SDK 和运行时及冻结 Angular production 执行。Migrator 以 `-q` 运行并保存真实退出和目标库。记录清单以 `__EFMigrationsHistory` 的原始 ID 和 `ProductVersion` 为准，逐项与样例迁移和 `AppTasks`、账号表及权限对应。样例生产页面经 `TokenAuth/Authenticate` 登录，使用 Tasks 创建指派记录、更新状态并查询 `State=0/1/2`。以 `Task/CreateTask`、`Task/UpdateTask`、`Task/GetTasks` 的实际回执、页面与只读 SQL 交叉验证任务 ID、可见行、指派和状态。覆盖样例实际使用的映射配置与 DTO 映射、集合读取、状态更新及运行中的查询路径，其他 AutoMapper 机制只按样例真实调用声明。[任务服务](../../../../aspnetboilerplate-samples/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.Application/Tasks/TaskAppService.cs)

通过 A 的条件为原版迁移、账号、任务和备份能独立复核，生产图的必需项及公开候选可用性已有明确决定。原版业务失败、恢复点缺证或生产依赖决定待定时，B 对应路径保持待验证。已发现的测试专用缺口可同时记录。

### 2. 工作包 B 采用可显式选择的公开组合

优先沿用已交付样例的 `R5Sample=true`，让六个生产项目一致求值为 `net10.0`，默认仍以 `net8.0` 及原包执行。从固定树独立导出原版，并验证候选默认入口仍选原版引用。以隔离源码、包缓存、`obj`、Release 输出和资源防止两模式互相污染。此方式可复用业务源码和迁移，避免复制一整套后端。[两个样例 10.5.4 采用归档](../2026-12-03-adopt-r5-webhook-packages-in-samples/tasks.md)

按 `package-evidence.json`（SHA-256 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`）及 `verified-downloads.json`（SHA-256 `ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911`）核对以下可用包。从各项目直接引用沿签后 nuspec 范围展开，再按实际还原图逐入口核对成员。

| 签后证据中的版本 | 已登记的 NuGet 包 |
| --- | --- |
| `10.5.4` | `Du.Abp`、`Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.AutoMapper`、`Du.Abp.Castle.Log4Net`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore` |
| `10.5.1` | `Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common` |
| `14.0.1`、`11.0.1` | 分别为 `Du.AutoMapper` 与 `Du.AutoMapper.Collection` |

`Du.Abp.AspNetCore`、`Du.Abp.AutoMapper`、`Du.Abp.Castle.Log4Net` 等以实际 nuspec 精确依赖汇入 `Du.Abp [10.5.4]`。`ZeroCore.EntityFrameworkCore` 连到 `Du.Abp.EntityFrameworkCore [10.5.1]` 与 `Du.Abp.ZeroCore [10.5.4]`。映射适配器精确接入两项沿用映射包。运行证据按实际选中的 `net10.0`、兼容 `net9.0` 或 `net8.0` DLL 对账。Host 以 Web.Core 引用展开 Web 与 SignalR，Migrator 从 Core 和 EF 链单独推导并核对未引用 Web 的边界。维护包数量、实载数量和迁移记录取自本样例实测。

候选使用 SDK `10.0.404` 与实际 .NET/ASP.NET Core 共享运行时。两入口独立配置仅允许 `https://api.nuget.org/v3/index.json`，各自空全局包、HTTP 和插件缓存，禁额外源和回退目录。从入口项目执行显式冷还原，用同属性 `Release --no-restore` 构建并直接运行对应产物。按入口保存 `project.assets.json`、`.deps.json`、`.runtimeconfig.json`、缓存来源、签后主包和被选成员、Release 文件摘要，以及进程身份和实际加载路径、程序集身份与 SHA-256。以真实业务触发 Host 的核心、Web、EF/SQL Server、映射和所涉认证、日志及 SignalR 初始化，Migrator 核对核心、EF/SQL Server 和日志。按需资产登记实际是否触发。避免以安装、复制、预加载或 Swagger 单独代替业务实载。第三方包另外核对实际图、来源、关键 DLL 和实际触发行为。核实 `NU1605`、`NU1608`、`NU1107` 等诊断，保留实物失配和缺证的阶段。[公开安装的冷还原与签后对账](../../../../docs/maintenance/r5-public-install.md#冷还原签后对账与新库检查)

### 3. 业务切换、续期及恢复按同次运行对账

- 用独立空库做公开新装。创建库前确认目标为专用实例，首次迁移前确认用户表为零。保存迁移、种子和数据库身份，使用公开 Host 做默认登录与完整任务读写。同库接续使用 A 的原库，停旧写入后取升级前快照及备份。校验介质、备份集 ID、数据库源身份与摘要，确认可读取介质后在该原库运行 R5 Migrator。核对实际使用的库、迁移 ID 和 ProductVersion、账号、种子及原任务。保留新增或差异的迁移及其证据。在新浏览器会话登录、读回原任务，另用唯一标记完成 R5 写入并对账。
- 默认关闭两端续期，核对登录、有效 Bearer、正常任务与无会话票据和续期请求。自然到期运行用独立浏览器上下文和同站点 HTTPS，显式开启 Host 与 Angular 现有开关，使用专用短令牌寿命，等待实际到期。以一次只读筛选关联 401、一次 `Session/Refresh` 200 及 `true`、新 Bearer 重试一次 200、同账号数据和原订阅 `complete`，按现有样例观察点区分错误、待决和清理。沿用样例既有安全与退出断言，以新一轮的后端包图及加载证据绑定回执。核对采集器当前固定的 .NET 8、包来源和输入假设，复用适用部分。目标组合新增参数或独立记录，历史默认及离线判据维持原语义。[已有样例采集与复核](../../../../docs/validation/samples.md#simpletasksystem-自然到期证据采集与离线复核)
- 用升级前备份以独立库名和物理文件实际还原，先读回介质、账号、迁移和任务快照。以已核对的原版 Host 使用恢复库，新的浏览器会话重新登录并只读核对原任务。用恢复库中的本轮成功登录记录、查询实际目标和独立 SQL 读回交叉核对账号及任务。区分恢复前状态与恢复后新增的登录或业务写入。用 R5 独立写入标记验证恢复点之后的数据没有自动进入恢复库，另保留升级库及其写入清单以说明损失窗口和必要的补录或对账责任。此路径的声明限于升级前恢复点，升级后介质回退和原地降级须具备独立验证。备份只留在受控环境。[公开指南中的恢复验证做法](../../../../docs/maintenance/r5-public-install.md#存量接续和受保护回退)

## Risks / Trade-offs

- 旧 Web.Tests 的项目引用缺失，现用 TestBase 包也可能依赖旧 ABP 标识。单独登记测试结果与范围，避免在生产图混装或将未执行的套件记为通过。
- 恢复介质验证、真实加载及页面订阅终态跨进程。每次生成运行编号，记录完整输入和候选差异、命令和退出状态、OS/架构、SDK/运行时、SQL Server/Provider、浏览器、本轮 production 与浏览器实际脚本、包和 SQL 观察的原件及独立 SHA-256。只落盘必要的脱敏结构化字段，排除密码、连接凭据、令牌、cookie 原值、原始请求体及账号和任务明细。原件可由独立复核者按关联标记重放，证据缺失、运行不合格与清理状态均须登记。记录 Host、Migrator、浏览器、静态站、SQL 和临时目录的实际终态。

## Migration Plan

实施时先在 Samples 完成工作包 A 的可复核记录，再评估并运行 B，使用公开安装说明核对精确依赖、还原和恢复方式。最终将实测、最小复跑入口与未验证场景登记到 Samples 说明及主仓现有验收索引。若另获 Git 交付授权，先核对并交付 Samples 候选，验证从 `.gitmodules` 登记远端可独立取得后，再接主仓 gitlink，以 `git ls-tree` 与实际验证输入对账。规范同步和归档按相应授权执行。常规公告复查继续沿维护审查规范登记各来源水位。 [维护审查稳定规范](../../../specs/maintenance-release-review/spec.md)
