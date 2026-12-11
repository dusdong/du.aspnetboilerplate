## Context

框架 `377d7acc`、Samples `19de4d9f` 和主仓 `e9b017ca` 是比较起点。四份冻结图中，最小后端与 Host 解析到 NewtonsoftJson `10.0.15`，仅 Host 经 `Microsoft.IdentityModel.Tokens` 解析到 Bcl.Cryptography `10.0.2`。映射探针与 Migrator 的图均无这两项命中。四图都没有 System.Text.Json 包节点，共享框架另按实载判断。[冻结图与公告](../../../../docs/maintenance/next-major-preview-inventory.md#相关依赖审计)

## Goals / Non-Goals

让采用方按修订包声明和固定 Samples 输入即可冷还原，在已修复的 .NET 10 上重现数据库、认证及回切结果。交付范围到新批次待发并通过仅登录。R5 已发布包、旧批归档及回切输入继续按原身份取件，公共签后件与 Release 由发行变更接收。

## Decisions

### 先核清同版本的可用性

并行读取十一包公开索引、账号侧待处理或已受理记录、托管派发与本地意向账、同版 tag、草稿附件和既有分发记录。只有确认旧批从未对外分发且同版无已受理或未决提交，才沿用 `11.0.0-preview.1`。发现冲突时保存证据，区分可按原件接续和须统一改版的情形。维护者若核准新版本，一起更新十一包、内部精确依赖、发行工具、指南和拟用 tag。

### 分别修复包下限、消费选择和共享运行时

| 责任入口 | 实施与验收 |
| --- | --- |
| 框架仓 | 在 `src/Abp.AspNetCore/Abp.AspNetCore.csproj` 提高 `Microsoft.AspNetCore.Mvc.NewtonsoftJson` 下限，检查产出的 nuspec 和没有应用级覆盖的默认消费图。只在示例强制高版本会让其他采用方继续解出旧下限。 |
| Samples 消费 | 以固定源码和实测链路确定 `Microsoft.Bcl.Cryptography` 的修复位置。优先采用能解析修复版本且兼容的上游引用，否则在确有该依赖的消费入口声明有依据的下限。修改必须随源码或随普通克隆可执行的消费步骤交付。 |
| SDK、运行及探针 | 本次首选同一 SDK 功能带的 `10.0.405`，.NET 与 ASP.NET Core `10.0.16`。用隔离安装与明确的工具路径验证。检查框架 `global.json`、Windows 工作流、制包工具、消费构建和实际运行探针。公开映射入口显式设置 `RuntimeFrameworkVersion=10.0.15` 并断言 `.NET 10.0.15`，修订入口应依据新批次核实实载。SQLite、EF 迁移历史的 ProductVersion、JwtBearer 和共享框架各按自身证据记录。 |

NewtonsoftJson 和 Bcl.Cryptography 在 10.0 服务线的首个修复版是 `10.0.16`。实施时记录当日官方发布信息与 NuGet 公告水位。采用更高受支持补丁时登记实际 SDK、共享框架与公告区间。受影响的新命中逐项处置。Windows 构建侧告警与四个采用方入口分别列证。[.NET 10 官方发布清单](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json) · [NewtonsoftJson 公告](https://github.com/advisories/GHSA-ffhp-5cmr-mj35) · [密码学与 JSON 公告](https://github.com/advisories/GHSA-jhxf-6qff-p2jg) · [运行时公告](https://github.com/advisories/GHSA-mr7c-36pq-2g89)

### 用最终提交重制并保留两个可区分的批次

框架变更先按 PR/CI 验证并交付到指定来源，再从可远端取件的最终提交制包。复用既有制包与交接流程，在独立位置保留新 ZIP、manifest、逐件 SHA-256、生成环境及来源。核对包身份、核心 API/资源及依赖、PDB 路径映射、Source Link 的生产提交与源码，以及沿用的两个签后映射包。`10.5.x` 原版应用和数据备份作为隔离演练的回切输入。[既有冻结回执](../2026-12-11-prepare-next-major-preview-packages/receipt.md)

协调仓按新批次更新清单生成、交接核对、托管放行、公开消费和附件底稿中固定的提交、摘要及运行时，旧归档仍可从固定提交复算。先让普通克隆以新批次通过、旧批次误投失败，再将核实可取的子仓提交接入主仓。最终 `main` 的获准工作流 SHA 在合入后登记，记录六个 gitlink、新摘要及 `login-only` run/attempt。若追加回执提交推动 `main`，采用发行手册的提交变化处理规则。[发行手册](../../../../docs/maintenance/next-major-preview-hosted.md)

## Risks / Trade-offs

- 用索引 404 推断版本可复用，可能把尚在受理中的同版误判为空闲。读取原运行、操作者意向与账号回执，结果未决时停在版本选择。
- SDK 或包图更新后，宿主仍可能加载旧补丁。按入口将进程、已加载文件和业务结果关联，在副本中用旧运行时观察或旧归档验证拒绝。
- 旧策略和已有五项准备工作可复用。实际放行仍绑定新远端提交、归档与权限。公开源的仓库签名及符号可见性留到真实上传后验收。

## Migration Plan

版本核清、依赖溯源和工具固定值盘点可并行。版本确认后，框架与消费环境可并行修复，在最终来源提交和十一对实物确定后汇合。以同一批次并行验收四图与实载、最小后端与映射、隔离 SQL 升级回切及托管错件拒绝。独立接收通过后交付新仅登录回执和第二段授权所需的固定参数。[实施清单](tasks.md) · [公开阶段](../2026-12-11-publish-next-major-preview/tasks.md)
