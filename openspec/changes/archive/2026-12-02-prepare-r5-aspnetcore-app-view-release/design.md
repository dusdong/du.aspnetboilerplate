# Design

## Context

主仓 `299ed089047053da695f0ad38537c1a3938a7938` 固定框架回补提交 `24eabea21ad51a7393a02d15ad3fa2218a727545`，其树为 `818ee8d5d65f9f77db169f1278443de728f72cea`。历史实包 `Du.Abp.AspNetCore 10.5.1-appview.20261201.7933e71` 是在基点 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 上叠加回补制备。两份 nuspec 和 Source Link 指向该基点，PDB 嵌入三份回补源码。原件按当时生产方式保存，正式归档有自己的生产身份。[提案](proposal.md) · [历史候选源码交付](../../../../docs/maintenance/r5-app-view-protection.md#源码交付与-ci) · [历史候选封存及复跑](../../../../docs/maintenance/r5-app-view-protection.md#验收机原件与复跑)

## Goals / Non-Goals

以正式归档的实际字节为验收输入，保留原始回补证据及官方公共类型身份。本地待发批次以第三工作包的可复核交接为终点。第四工作包由外部发行决定触发，公告续查、部署方核实和两项活动验收沿各自的台账推进。[下一轮 R5 工作计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Decisions

### 工作包一确定版本、单包入口与权限

- 建议包号为 `Du.Abp.AspNetCore 10.5.2`，主仓附注 tag 建议为 `v10.5.3`。这是包自身的下一维护版本与主仓下一发行组合的命名建议。开始实施后，记录实际仓库和账号范围、NuGet 版本索引、主仓本地和远端精确 tag 及必要的 tag 解引用、同名 Release 的只读查询和 UTC 时间。结果按可用、可接续、冲突或未知登记。正式版号由维护者核定，同名占用时核对归属和内容，存在冲突则重新核定目标。查询结果不代替对版号、提交、推送、tag、上传和 Release 的对应授权。[上一批公开组合](../../../../docs/maintenance/r5-public-release.md)
- 在 `Abp.AspNetCore.csproj` 增加显式的单项目正式模式，拟用 `DuR5AppViewReleasePack` 与 `DuR5AppViewReleaseVersion`，校验明确传入的正式稳定版本并拒绝与其他打包模式混用。沿用 `r4-candidate.props` 的维护包身份、双包、Source Link 与项目引用换包逻辑。先让 props 以 `10.5.1` 确定内部依赖范围，再只覆盖当前项目的 `PackageVersion`。正式包 README 使用实际包号给出公开源安装方式、默认保护、正常旧视图的配置与维护入口，保留上游署名及 MIT 许可。保留 `DuR5AppViewPack` 的预发行校验、嵌入源码方式与候选 README；普通构建、项目引用和历史既有打包模式依其原有入口工作。[框架项目](../../../../aspnetboilerplate/src/Abp.AspNetCore/Abp.AspNetCore.csproj) · [打包 props](../../../../aspnetboilerplate/nupkg/r4-candidate.props) · [候选 README](../../../../aspnetboilerplate/nupkg/README.r5-app-view-candidate.md) · [R4 正式 README 模板](../../../../aspnetboilerplate/nupkg/README.r4-package.md)
- 单包路径的影响面限于框架项目及对应安装说明。将制包输入纳入经授权可定位的框架生产提交，确认干净工作树及回补配置、控制器和路径逻辑的来源。若新的提交或发布 Source Link 所指向的源码需要额外授权，列出具体缺项。需要公开源码读取时，从 `.gitmodules` 登记的框架仓库回读生产提交，核对生产树。源码交付权限与 NuGet、主仓 tag 和 GitHub Release 权限独立；在本地制备所需输入和授权具备后，可先完成待发工作。[仓库登记](../../../../.gitmodules)
- 只读检查实际发布者是否有目标 NuGet 包主包、符号权限和适用的 Trusted Publishing 范围，以及 GitHub 主仓、环境和拟用工作流权限。记录可读取的证据，权限不可见时保留待维护者确认。上轮 `r5-mapping-patch` 仅授权三映射包，`publish-r5-mapping.yml` 和 `r5_oidc.py` 针对映射批次，后者固定 `v10.5.2`。若后续采用 OIDC，发布者确认本包适用的策略、环境和归档入口后，再按既有发行要求取得同一 `main` 提交的仅登录运行证据。此工作包以只读权证核对和记录结束。[上轮 NuGet 受信任发布](../../../../docs/maintenance/r5-public-release.md#nuget-受信任发布) · [工作流](../../../../.github/workflows/publish-r5-mapping.yml) · [OIDC 输入校验](../../../../eng/r5_oidc.py)

### 工作包二从干净生产提交制备并冻结

1. 在已核实的现有框架工作树中，确认工作树干净且 HEAD 指向核定的生产提交。打包使用已核对的包源，NuGet 缓存和打包输出各用独立目录。主仓可保留维护计划、视图保护指南和 `samples.md` 的三份既有差异。仅对 `src/Abp.AspNetCore/Abp.AspNetCore.csproj` 执行 Release pack。按实际正式入口登记命令、SDK、框架提交和树、实际 `RepositoryCommit` 及维护包来源。两个 nuspec 的包号、仓库和提交都须一致，保留实读内容。比较待发主包与公开基线的每个目标依赖组，包括第三方边和框架引用。`Du.Abp.Web.Common 10.5.1` 与其对 `Du.Abp 10.5.1` 的裸版本均为最低版本约束，清单同时写明模板实际选中的 `10.5.1`，供包图与实物核对。[回补候选打包关系](../2026-12-01-backport-r5-aspnetcore-app-view-protection/design.md#单独制包并使用沿用依赖)
2. 对每个 `lib/net9.0`、`lib/net10.0` 的 DLL 与对应 PDB 核对真实目标、程序集身份和既有公开 API、CodeView GUID、stamp、age、DLL 调试校验和及独立成员摘要。用仓内 `eng/r4-inspection` 提取 Source Link、PDB 文档路径与校验和，按映射取得精确生产提交源码并核对编译文档校验和，登记生成文件或嵌入文档的实际来源。两个目标均以三份已回补源码的匹配为必验项。核对包内 README、维护链接与许可实际内容。[既有程序集和 PDB 检查入口](../../../../eng/r4-inspection/Program.cs) · [候选验收稳定规范](../../../specs/release-candidate-verification/spec.md)
3. 用一份清单登记唯一的一对新归档及长度、SHA-256、目标文件和生产身份，逐项登记十二个沿用包的公开签后下载证据与实际资产。沿用 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`，其余九个沿用包均为 `10.5.1`，即 `Du.Abp`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Castle.Log4Net`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`。记录新主包、符号包与预发行原件的实际成员差异，保留原件字节及基点证明。独立登记新清单 SHA-256，验收端从外部传入预期值。后续重新制备时保留旧批并登记新批次。
4. 沿用既有批次和公开回读的归档、版本、签名、成员核对逻辑。现有 `r5_release_batch.py` 的 `prepare` 与 `r5_candidate_batch.py` 的清单读取针对三映射包，`r5_public_release.py` 的命令依赖该读取链。按需复用通用检查或接入本批最小数据适配，从实际包 ID、版本、两份符号目标和沿用证据生成本地清单。沿用三包/R4 历史输入、读回路径和验收结果。[映射批次入口](../../../../eng/r5_release_batch.py) · [映射冻结读取](../../../../eng/r5_candidate_batch.py) · [映射发行核验入口](../../../../eng/r5_public_release.py) · [签后内容比对](../../../../eng/r4_public_release.py)

### 工作包三以实际待发件验证四入口和业务

- 从模板提交 `2e9536872673a7ff1986a19e798c51684d16afe5` 导出到四个隔离的模板构建目录。这些目录用于消费验收，主仓与子仓实施沿用已核实的现有 Git 工作树。由公开 R5 安装指南的 `framework_refs` 生成单项版本替换，只在 `*.Web.Core.csproj` 将 `Du.Abp.AspNetCore [10.5.1]` 改为核定正式版本的精确范围。`net9.0` 保留其目标及直接 Microsoft 引用，`net10.0` 采用指南的目标及引用变更。分别在上述四个目录还原两代 `*.Web.Host.csproj` 和 `*.Migrator.csproj`。各目录均从空缓存开始，清理继承源和回退目录，映射该包到冻结本地归档，其余维护包按登记来源和签后摘要还原。按入口保存 `project.assets.json`、有效包源与缓存摘要、与原公开 R5 的包图差异、所选 TFM/RID、编译引用和 Release 输出。两代 Host 各十三包，两代 Migrator 各十包并无 `Du.Abp.AspNetCore`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Web.Common` 三个 Web 专用包。对各入口实际解析的 `Du.Abp.Web.Common` 与 `Du.Abp` 逐项对账，缺席也按入口记录。[R5 模板换包](../../../../docs/maintenance/r5-public-install.md#取得模板并固定引用) · [既有四入口方法](../../../../docs/maintenance/r5-app-view-protection.md#安装候选与核对四入口)
- 用既有还原、资产和业务入口提供观测。现有 `r5_template_consumer.py` 的批次读取和版本换包面向映射补丁，公开安装指南示例同代两入口共用缓存。本轮从独立副本执行四次还原，复用 `r4_template_assets.py` 的单入口和进程对账，以及视图保护归档的修订版方法。记录每个进程的 PID、实际入口 DLL、共享运行时、Provider 和维护程序集位置及摘要。按需依赖区分进入输出和实际加载。两代 Host 的候选 DLL 均对应本轮包成员，Migrator 的图、输出与实际进程在其闭包内对账。[R5 消费入口](../../../../eng/r5_template_consumer.py) · [单入口和进程核验](../../../../eng/r4_template_assets.py) · [前次四独立入口原件](../../../../docs/maintenance/r5-app-view-protection.md#验收机原件与复跑)
- 固定并核对 Angular production 实物文件清单摘要、Chrome、SQL Server 镜像及隔离实例，保留原记录使用的 macOS ARM64、SDK `10.0.404`、.NET/ASP.NET Core `9.0.10` 与 `10.0.15`，以及 EF Core SQL Server Provider `9.0.5` 与 `10.0.15`。若环境变动，以实跑值登记差异及其适用范围。在环回隔离 Host 跑默认关闭、启用后允许目录内正常视图及拒绝另一正常视图，保留 HTTP、内容、选取和渲染计数。新装使用 `net10.0` 空库 Migrator 和 Host，记录 Swagger、迁移历史与正常登录；同库接续用 `net9.0` 再用 `net10.0`，登记真实连接、两代正常租户登录、`Pages.Users` 授权与唯一关键词查询，对账浏览器请求、响应、页面和数据库记录。保存并验证升级前后恢复点，记录临时资源清理。[环境与范围](../../../../docs/maintenance/r5-app-view-protection.md#本轮实测范围) · [正常视图验证](../../../../docs/maintenance/r5-app-view-protection.md#默认关闭与按目录启用) · [业务与恢复步骤](../../../../docs/maintenance/r5-app-view-protection.md#新装原库升级与同库回退)
- 从核验过的候选恢复点分别建立两条同库回退，用完整的公开 R4 `v10.5.1`、R5 `v10.5.2` 包组合和对应 Host 输出。两者恢复到 `Du.Abp.AspNetCore [10.5.1]`，R4 同时恢复其映射组合。按既有指南在接收请求前开启宿主保护，模板默认采用关闭 action 的边界，核对正常视图请求为 404 且零选取和渲染。两条路径分别以新浏览器会话登录并授权查询，读回候选阶段数据，在恢复点、迁移记录、实际连接、包和进程间对账。按恢复点另行处理后续写入。历史离线回执用于输入对照，本批本地通过须以实际待发件实跑。[公开包组回退](../../../../docs/maintenance/r5-consumer-package-rollback.md) · [恢复点及读回](../../../../docs/maintenance/r5-r4-net10-migration.md#创建恢复点并用目标版回读)

## Risks / Trade-offs

- 两个 Host 可能从其他源或旧缓存还原同名包。用四份独立空缓存、预期摘要、实际包源和进程实载绑定结果。缺少归档、归档摘要冲突或组件来源错误时，记录失败入口和差异。
- NuGet 仓库签名会改变下载字节。待发清单保存上传输入摘要。发布后分别保存签后下载摘要及验签证据，用解包成员对账确认签名外差异。
- 包级两代兼容和回退证据限于实际运行的固定模板、客户端与隔离数据库。派生宿主按其运行配置核实视图入口暴露和 Razor 运行时编译。

## Migration Plan

第三工作包交付冻结位置和独立摘要、制备及消费者命令、按入口的本地实测和有效回退保护、安装与说明草案，以及第四工作包的执行条件。支持范围以该次实际环境为准，`net10.0` 用于新安装，`net9.0` 用于存量迁移。本地完成状态为「本地待发」。

第四工作包在收到对应明确批准后接续。先确认生产提交可从登记子仓取得，以 `git ls-tree <最终主仓提交> -- aspnetboilerplate AutoMapper AutoMapper.Collection` 回读准确 gitlink 和生产树。主仓接入提交固定框架生产提交 `7d9a9d88e491567bc36c7e8d14c5ed930574e69b`，同时记录两个映射 gitlink `54f6277af80783e5d07e896f75df0dcc0c4b4502` 与 `d22aaf58469d760502864fbb6f575b6505dd8334`。拟用附注 tag `v10.5.3` 的目标待维护者核定。沿用包的真实生产及历史发行证据按各自清单保留。发布者核对主仓 tag 目标、归档摘要、可用版本、批准范围和实际发布权限后，执行对应已授权外部动作。

沿用公开规范的按件上传意向、直接依赖验签放行、可续作、仓库签名及内容对账。先核验十二个沿用包并从新主包实读依赖，在对应主包匿名回读通过后放行该符号包。两目标的 PDB 均从公开符号服务回读并与冻结内容、调试标识对账。随后只用 nuget.org 对四入口执行独立冷缓存还原、资产和实载复核，验证隔离新装与同库业务，并按面向普通消费者的公开固定指南实跑独立新装。公开源实测完成且有相应批准后方可交付 GitHub Release，回读最终 tag 及公开校验附件。[公开发行规范](../../../specs/public-package-release/spec.md) · [上轮公开验收实录](../../../../docs/maintenance/r5-public-release.md#公开消费与回退证据)
