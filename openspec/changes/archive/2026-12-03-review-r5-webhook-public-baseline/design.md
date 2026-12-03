# R5 Webhook 保护公开版审查设计

## Context

动机见[提案](proposal.md#why)。沿用 12 月 2 日应用视图保护版的完整审查及 Webhook 公开发行原件。发行证据用于确定可复查的历史输入，公告及维护决定以本轮实际读取和对照为准。[上轮归档](../2026-12-02-review-r5-app-view-public-baseline/design.md) · [公开发行与运行](../../../../docs/maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收)

## Goals / Non-Goals

实施时在[公开补丁审查](../../../../docs/maintenance/r5-public-patch-review.md)追加独立日期的 `v10.5.4` 记录，引用逐入口证据、实际查询范围及有条件的维护决定。旧审查和历史原件按自己的版本与采集条件引用。审查可读取公开源码、还原图、程序集和正常业务回执，并对有限正常对象作映射对照。现场采用、产品改动和发行有各自的验收与授权。

## Decisions

### 工作包 1 · 固定两版签后实物及四入口

| 输入 | 已登记身份，实施时复核 |
| --- | --- |
| `v10.5.3` 附注对象、发行提交、收尾 | `7a8ada8d12b2bcbdc7f8e3bd968d9deb8bd913f9`、`791a6d46ff82c5de304ff132a396f456f82fd998`、`71dd590ad888c453f87bdc53d234864e897ff4eb` |
| `v10.5.4` 附注对象、发行提交、协调收尾 | `d8334a3b5edc218e45e0f7918c02ba7b0e680709`、`777277030de32d2de02d9d71642cc1b8c957fc31`、`57781671ab46c5610ecf0049b5230310763e4ab1` |
| `aspnetboilerplate` 生产 gitlink，旧 → 新 | `7d9a9d88e491567bc36c7e8d14c5ed930574e69b` → `4ee958b9747dbff17030aa470a15750d5b513d2c` |
| `AutoMapper`、`AutoMapper.Collection` 生产 gitlink | 两版均为 `54f6277af80783e5d07e896f75df0dcc0c4b4502`、`d22aaf58469d760502864fbb6f575b6505dd8334` |
| 两版固定消费模板 | `2e9536872673a7ff1986a19e798c51684d16afe5`。两个发行树的模板 gitlink 为 `870828ac916c8a7e56e320777a904232f9d64aca`，协调收尾的模板文档 gitlink 为 `91dffff659ce485207874b7f74af7e726d79d412`。 |
| 两份公开附件的独立 SHA-256 | `v10.5.3` 为 `f9d7ec13ade1b74d8463b6d179b304c30040507da176258860b5d06948d566e4`。 `v10.5.4` 为 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`，77,898 字节。 |

用公开 Release、`git rev-parse '<tag>^{}'`、`git ls-tree <发行提交>` 及独立登记的附件摘要核对发行身份。逐件核对仓库签名、归档 SHA-256、nuspec 身份、编译来源及所选 DLL，保留源码 gitlink 与沿用实物原编译来源的对应。新版两份源码主包为 `Du.Abp`、`Du.Abp.AspNetCore`，六份依赖派生主包为 `Du.Abp.AspNetCore.SignalR`、`Du.Abp.AutoMapper`、`Du.Abp.Castle.Log4Net`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`，八份均为 `10.5.4`。五份沿用包为 `Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common` 各 `10.5.1`，另有 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`。派生包分别查签后归档差异和所选 DLL 是否沿用原字节。[旧版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) · [新版附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.4/R5-WEBHOOK-PACKAGE-CHECKSUMS.json) · [签后证据与复验入口](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

| 对照入口 | `v10.5.3` 原图 SHA-256 | `v10.5.4` 原图 SHA-256 |
| --- | --- | --- |
| `net9.0` Web.Host | `4f965a04a7572663b2c65ed3551a95ca01b85d0c27539de87d4c6f8b0b400696` | `963d0fa2963a35e0214b97ceff5b8219fa3477259c043957395513182e21860c` |
| `net9.0` Migrator | `e529bbd9f9b2b0af7985021280ea12c131d5334f235fba7a9998adde87220611` | `ba91c99ed42b28b181cf0586d0780731daf4f00a0518b04dfda9693f2b09fca0` |
| `net10.0` Web.Host | `4a0b59b8e8341734fe94e0511b38c6c2ac5b41c4d5af04218af27caed1d2419b` | `08aa7c23753134727f28b2fd79fd250d5cdbaf6c189546ae991ffaddb5300caa` |
| `net10.0` Migrator | `1c94353a3481846846211ed95313d8b9e532ce52b5bd7f0510ca10c5a7df618a` | `1394940fb6a0151112f6bd9b0d7469062c7e250e42e695f9d3fb85f35fe80526` |

旧版从验收机 Git 目录 `review-r5-app-view-public-baseline/package-3/` 的 `graph-sources.json`、`runtime-evidence.json` 及对应发布者回执定位，先复算 `SHA256SUMS`。新版从验收工作树 `.local-release/prepare-r5-webhook-outbound-release/public-7/` 的 `quad/matrix.json`、`quad/<TFM>-<入口>/raw-assets/<入口>.project.assets.json`、各入口还原与构建文件、`four-entry-summary.tsv` 和 `business/report.json` 定位。以原报告和实际文件补核摘要、PID、退出码、加载路径、程序集、.NET 和 ASP.NET Core 共享框架、OS／RID、EF Core 和 Provider。新版四入口历史验收为 macOS ARM64 与 SDK `10.0.404`，两代共享框架为 `9.0.10`、`10.0.15`。两版各 Host 历史解析 13 个维护包、实载 12 个，各 Migrator 历史解析 10 个、实载 7 个。按需未实载的映射包保留输出证据。独立 Linux 隔离订阅、核心单包和回退回执按各自组合引用。[旧版图和实载](../../../../docs/maintenance/r5-public-patch-review.md#两版四入口的原图和资产差异) · [新版历史运行](../../../../docs/maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收)

按入口声明和所选 `targets` 分析全部直接、传递包、引入路径、依赖约束、边与资产，并分别记录还原选择、Release 实际输出和进程实载。在缺件或校验失败时，仅按各版固定模板、包版本、SDK 和对应 TFM 从 nuget.org 独立空缓存定向补图，携带受影响入口的固定项目引用，并登记命令、时间、来源、TFM／RID、摘要、新图差异及支持结论。历史进程回执仍归属原运行。[旧版定向复跑设计](../2026-12-02-review-r5-app-view-public-baseline/design.md#工作包-3--原图运行回执和定向补图) · [新版固定公开安装](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装)

交付新版四入口的实际包 ID 与解析版本，以及维护包对应的上游原包 ID 与签后实物的源码基点版本。工作包 2 据此补查公告存量，工作包 3 据此逐入口匹配。

### 工作包 2 · 续查独立来源

六条分支以 12 月 2 日已完整核对的终点为起点，精确读回官方分支完整 SHA，核对比较分页与新提交细节。仓库公告按各自来源续查。发行和标签分别完成列表分页，与上轮 `package-4/raw/` 的完整列表快照对照。按发行 ID 核对发行新增、编辑和删除，按标签名及其指向核对标签新增、移动和删除。分支删除、重写或任一列表覆盖不完整时，保留该来源最后完整点并登记待核实范围。[上轮完整分支与处置](../../../../docs/maintenance/r5-public-patch-review.md#三仓六分支与本轮源码处置)

| 官方仓库与分支 | 已登记起点 |
| --- | --- |
| 经典 ABP `master` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| 经典 ABP `dev` | `b40404cc6e7a9fa836acb691684c7156c0f9e2c3` |
| AutoMapper `release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| AutoMapper `release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| AutoMapper `main` | `6fb123e235695267d63355a5871773c206db200b` |
| AutoMapper.Collection `master` | `5301edbc689a9696bdd7c396452669434e75989a` |

| 来源 | 已登记续查输入（UTC）及覆盖 |
| --- | --- |
| NuGet VulnerabilityInfo | 上轮索引 SHA-256 `5676af8676a9898eed38c1668e4e21a981a198da61ae8567b63f390c020769e3`，页水位 `2026-11-30T23:39:07.7194407Z`、`2026-12-02T05:39:15.8582954Z`。重新发现索引、读完其全部页，按官方规则合并有效区间，对照增删、并页和修订。 |
| GitHub NuGet 公告 | 从 `2026-12-02T09:11:55Z` 重叠续查更新与撤回，以新图的两组包身份查询相关存量，覆盖已审查、未审查和恶意包公告。按公告 ID 回读上轮相关记录，包含已从本轮命中列表消失的记录，核对区间修订和撤回并去重。 |
| Microsoft 服务及官方产品范围 | 从 `2026-12-02T09:11:51Z` 续查公告仓，核对 Runtime、ASP.NET Core、SDK、EF Core 仓库公告、正式服务元数据与适用产品矩阵。CVE-2026-56158 单独保留最后完整参考 `2026-11-30T23:05:28Z`，按官方组件、区间、RID 补证。 |
| 主仓 Issues | 从 `2026-12-02T09:11:59Z` 接续 Issues 实际分页，找包升级、回退、正常使用反馈。 |
| 主仓 Issue 评论 | 独立以 `2026-12-02T09:11:59Z` 接续评论分页，保留对应事项、修改和证据入口。 |

以该来源实际查询时间、环境、页数和末页、完整范围、响应与摘要、退出码核对覆盖，分别记录新增、修订、撤回和完整范围内的无变化。索引重定向、配额、分页中断、组件矩阵不可读等缺口附补查范围和最后完整水位。上轮的 `package-4/raw/`、`summary.json`、`entry-matches.json`、`source-package-behavior.json` 及 `SHA256SUMS` 可复核起点与方法。[分来源续查起点](../../../../docs/maintenance/r5-public-patch-review.md#责任与下轮续查) · [NuGet 区间来源](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) · [GitHub 公告](https://docs.github.com/en/rest/security-advisories/global-advisories) · [Microsoft 服务公告](https://github.com/dotnet/announcements/issues) · [消费者反馈](https://github.com/dusdong/du.aspnetboilerplate/issues)

### 工作包 3 · 以新消费证据重新判定

以新四图分别匹配全部真实直接、传递包的实际 ID 和解析版本，再按维护包的上游原包名及该实物的源码基点版本重算公告区间。记录入口、引入路径、目标资产、匹配依据及具体处置。上轮 403 条是历史对照，从新四图独立统计记录数。继续核对映射三则旧公告与同摘要 DLL、#7219 和其他已处置项。逐项复查 #4604、#4607／#4567、#4605、#4655 及原记录其他未决事项的触发条件，登记已满足与缺证范围。#4688 的实包功能对照在工作包 4 补齐。[旧公告与运行时](../../../../docs/maintenance/r5-public-patch-review.md#四入口包公告与服务适用性) · [旧事项逐条处置](../../../../docs/maintenance/r5-public-patch-review.md#三仓六分支与本轮源码处置)

对 #7221 读取官方修复、生产回补及签后核心和 ASP.NET Core DLL，核对两种发送器的入口和已验正常送达、签名、重试、停用及受控回退边界。对 #7223 单独核对当前 Host 的视图保护及已验默认配置和显式启用的正常视图，按两代 Migrator 的图、输出和实载登记 Web 组件边界。适用性来自公开修复、发行字节和既有正常业务回执；攻击性复现排除在执行范围外。实际启用、订阅权限、定制发送器、代理和出站策略、有效 Razor 编译及路由暴露由部署方按现场证据判断。[新版运行验收](../../../../docs/maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收) · [回退与出站责任](../../../../docs/maintenance/r5-webhook-stable-handoff.md#定制客户端代理与内网订阅)

共享运行时以实际加载版本、OS／RID 和官方产品范围单独匹配。区分 SDK／工具、共享框架、独立 NuGet、生成代码、EF Core 和 SQL Server Provider。记录 .NET 9 末版与迁移行动、.NET 10 当期服务版和支持范围；CVE-2026-56158 的组件、版本、RID 未能核实则登记待核实及对补丁决定的影响。[旧服务适用性及范围缺口](../../../../docs/maintenance/r5-public-patch-review.md#四入口包公告与服务适用性)

### 工作包 4 · 固定签后引擎的最小功能对照

使用仅直接引用签后 `Du.AutoMapper [14.0.1]` 的临时独立消费者，采用 SDK `10.0.404` 和已登记的 `net10.0` 运行组合，记录实际 TFM、RID 和共享运行时。包下载 SHA-256 应对上 `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4`，`lib/net8.0/AutoMapper.dll` 应对上 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。从空缓存还原，核对签名、解析图、Release 与进程实际加载的唯一路径和摘要。固定引擎树在执行计划遍历中无条件移除路径记录，同时已有 14 版引用和深度保护。已有 `MaxExecutionPlanDepth`、`BuildExecutionPlan`、`MaxDepthTests`、`PreserveReferencesSameDestination` 等测试提供单项预期边界；旧集合计划、冷暖顺序和旧公告回执各按实物与原用例引用。[#4688](https://github.com/LuckyPennySoftware/AutoMapper/pull/4688) · [引擎固定源码](../../../../AutoMapper/src/AutoMapper/Execution/TypeMapPlanBuilder.cs#L84) · [深度规划用例](../../../../AutoMapper/src/UnitTests/MaxExecutionPlanDepth.cs) · [引用用例](../../../../AutoMapper/src/UnitTests/Bug/PreserveReferencesSameDestination.cs) · [同 DLL 历史回执](../2026-11-26-prepare-r5-mapping-patch-release/consumption-validation.md#独立消费与引擎)

先固定有限正常业务对象的字段和身份断言，再用两个成员声明顺序及默认值 1、显式值 2 的 `MaxExecutionPlanDepth` 组成四格对照，每格使用独立配置。默认组保留默认设置。记录两组实际参与规划的成员处理顺序，并用可复查的执行计划证据确认样本覆盖所查的规划行为。

采用小型共享对象及已有回指，断言等价声明产生相同业务字段和共享目标对象身份。用有限链及显式低 `MaxDepth` 检查已有截断与正常对象更新，用回指检查已有引用保持。保存配置、每格预期与实测、程序集身份、退出码与首个差异，分别登记执行计划差异和业务偏差。四格一致时，结论限于经覆盖验证的样本与设置。覆盖无法确认时，登记实际观察、缺口和下次触发，#4688 保留待核实。出现可观察的业务差异时，先确定兼容边界及后续回补验收条件。对照范围限于该签后引擎上的有限正常业务数据。

### 工作包 5 · 汇总本轮维护决定

逐项登记需处理、已有修复、不适用、暂缓或待核实和相应证据。已有独立证据确认维护包需要修复时，给出 `需补丁`，列负责仓库、消费者影响、拟定范围、兼容和回退边界、定向回归及签后包验收条件，其余未决继续跟踪。证据支持在核查范围内继续使用现版时，给出 `无需补丁`，列适用范围和重查触发。若尚无已确认的维护包修复项，而缺口可能改变补丁决定，给出 `暂不能判定`，列受影响版本、入口和补查条件。CVE-2026-56158 的证据缺口仍在时，说明它影响哪些部署判断，以及是否影响维护包决定和对应依据。

任务满足各自验收条件后才勾选。查询或取证覆盖未完成时，保留对应待办、最后完整检查点、受影响的判断和补查条件。登记维护包、模板、运行环境、消费者行动与各来源下轮起点。模板与现场支持以对应历史或新验收覆盖为准，保留 AUTH-02 2/4、ERROR-01 4/5、条件平台与 Provider 实测和独立生产采用门槛。[维护审查规范](../../../specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定) · [条件工作](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Risks / Trade-offs

- 历史归档依赖验收机留存路径。以独立摘要绑定原件，普通克隆按公开固定输入定向补图，记录实际版本与原证据差异。
- 工作包 2 的完整服务查询与某条公告产品范围是独立证据。保留来源完整位置与单项缺口的各自水位。
- 发行回执只覆盖对应配置与组合。现场出站、代理、平台、数据库和生效配置按产品实际使用范围验收。
- #4688 的小规模功能对照覆盖已列对象和设置。样本之外的消费者行为、低栈运行和其他引擎仍按各自证据判断。
