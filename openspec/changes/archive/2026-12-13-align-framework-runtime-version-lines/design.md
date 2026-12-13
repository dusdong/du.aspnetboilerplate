# 10.6 单目标框架的交付设计

## Context

`v10.5.4` 稳定组合的 13 个包分别使用各自已发布的版本。生产安装和回切保留这套组合。[历史 11 批次](../../../../docs/maintenance/next-major-preview-inventory.md)的经典仓 `42f4ecca`、协调仓发行提交 `ba05ec3d` 仅供追溯。首轮 10.6 的 `1d0df7d3` 已有[制包](package-build.md)、[消费](consumer-receipt.md)、[样例](samples-receipt.md)和[部分冻结证据](freeze-receipt.md)，未完成主仓接入。保留原件和复算入口，复验结果按新提交、树和实物另记。

本轮从主仓 `a2d5d547` 的经典 gitlink `161aa6d1` 向前整合，保留其可观测性工程。只迁入与 `1d0df7d3` 一致的六处制包差异，隔离经典仓 `README.md` 和 `doc/WebSite/Introduction.md` 的独立修改并原样保留。私有 Zero 模板从 `1c24e41b` 同步来源锁，仍沿用自己的验证组合。

## Goals / Non-Goals

采用方可以在新版本公开后，从稳定组合直接试用 10.6，再用原发布物在隔离库验证回切。实施范围覆盖十一款框架包。两个独立映射包继续使用已验证的精确依赖。11.x 的宿主定位写入政策，短期不安排 .NET 11 迁移或发包。

## Decisions

1. 把去掉旧 TFM 集中在 10.6 的首个预发布。10.5.x 的补丁沿用各包现有目标。选择次版本边界，可以在 .NET 10 主线承接已经验证的源码，同时让旧应用精确固定最后可用组合。
2. 框架侧沿用 `nupkg/pack-next-major.py` 的制包与逐件检查。主仓为新批次登记版本、框架源码、依赖映射、签前／签后摘要、符号与 Source Link。10.6 入口显式选择版本和本变更的 `candidate-mapping.json`，历史入口按原提交复算。仅对旧归档改名会保留旧 nuspec 身份和内部依赖。
3. 撤回按实际服务分别验收。GitHub 核对 Release ID、远端 tag 和稳定 Latest。NuGet 只操作 `11.0.0-preview.1` 的十一款框架包，逐包下架并以版本路线调整为由弃用。公开替代说明指向可安装的稳定组合。历史材料以发行提交、同字节附件和独立摘要引用。[撤回记录](../../../../docs/maintenance/framework-preview-withdrawal.md)
4. 验收复用最小后端、映射探针和 Samples 两入口。SDK、共享框架、Provider、包源和公告核对日期随新批次登记。对照 `v10.5.4` 检查 NewtonsoftJson 下限及 Samples Host 的 Bcl.Cryptography 传递路径，按实际受影响的包或应用决定回补。

## Risks / Trade-offs

- 允许跨次版本更新的 .NET 9 项目可能在还原时遇到 `NU1202`。采用指南给出旧组合的精确固定方式，新旧样本用独立缓存验证。
- 原预发布的 NuGet 版本高于 10.6。已引用该预发布的应用需在生效的项目文件或中央包管理文件中显式切换整组引用，并检查新还原图。
- 同库回切取决于应用自身的迁移和写入。旧 Host 无法读回时，采用方用实测备份恢复，并对恢复点之后的写入逐笔对账。

## Migration Plan

### 生产输入与重制

1. 同号重制前逐包查十一款 `10.6.0-preview.1` 的有权账号记录、公开索引、派发意向、上传与交付账目，并查 tag、Release 和草稿附件。仅在确认旧字节未提交、未外发且无占用后继续。已受理、已流出或结果不明时停止同号重制，保留账目待查或由维护者统一换号。
2. 在经典专用分支提交并推送，核实从 `.gitmodules` 来源可取。运行本机 ARM64 默认解及受影响调用方回归，开草稿 PR 实跑 `build-and-test.yml` Windows x64。记录 PR head、实际 checkout、作业结果与各自树，逐一比对拟接入树。缺作业或差异未复验时保留原 gitlink，不合并 PR。
3. 从干净的最终经典提交用同提交制包器和新目录重建十一对主包与符号包。核实 net10.0、内部精确边、程序集、API、资源、安装指引、DLL/PDB 配对和本机路径脱敏。独立按 Source Link 逐文档 HTTPS 取件比对提交与校验和，缺件、待取或不符均不通过。

### 消费与接入

1. 用同批实物和各自空缓存重跑 3.1、3.2，按四入口核对声明、还原图、来源、发布及实载 DLL、PID 和共享框架路径与补丁。旧目标反例须排除下载失败。Samples 原库回切和另库恢复分别以旧 Host 与 SQL 对账租户、业务键、迁移历史及新增写入去向。
2. 用验收当日同一份 NuGet 公告索引及全部分页面逐图匹配，记录水位、适用运行时公告和处置。核实成品 NewtonsoftJson 下限、Host 的 Bcl.Cryptography 引入路径及其余入口的版本或缺席，映射回补按 DLL 摘要核对。未解决的适用命中或实载缺证阻断冻结。
3. 经典提交可取后，私有模板 `eng/zero-workspace.json` 更新 `classic`，维持 `committed`，核对 17 项文件及摘要。提交并推送模板专用分支，确认可取后，主仓在同一接入提交更新经典 gitlink、`eng/zero_workspace.py` 的 `REVISION`、映射及核验入口。用 `git ls-tree` 核实六个指针，其余五个不动。私有模板继续置于忽略目录。
4. 模板 `scripts/observability_source.py` 校验主仓 HEAD，接入提交后再实跑联合验收。复验[独立 Source、Du 发布和源码恢复](../../../../docs/maintenance/zero-workspace.md)，以及 Aspire 开发 Source、隔离 Source 和隔离 Du 的资源归属、迁移、健康、Swagger、401、租户登录与授权查询。按[可观测性指南](../../../../docs/maintenance/framework-observability.md)核对本轮回环 Dashboard 日志、追踪、指标和健康请求排除，验证 Log4Net 回退。21 包仅供本机验证，不并入十一包。

### 本地冻结与后续发行

以主仓接入提交生成并独立验证交接 ZIP，绑定六个 gitlink、经典提交与树、映射、十一对摘要、Source Link 和消费回执。复算逐件清单并登记 `docs/maintenance/framework-10.6-preview/inventory.json`。显式选择 10.6 断网运行 `eng/tests/rehearse_next_major_hosted.py`，验证正常计划、模拟派发和回读，拒绝混入旧批、错摘要、错误依赖、提前上传符号及指针漂移。历史 11 批另按原件复算。通过后另作主仓本地冻结提交，区分包内接入提交和最终工作流提交。

上述步骤记录最初的本地冻结范围。当时仅登录和上传跳过回执、公开派发及签后回读留给 4.1，具名应用试用留给 4.2。

### 公开后的采用决定

4.1 已按[公开回执](../../../../docs/maintenance/framework-10.6-preview-release.md)完成。此前 Zero 验收使用旧 Du 包，Samples 的升级与回切只证明样例路径。私有 AbpZeroTemplate 按[试用指南](../../../../docs/maintenance/zero-framework-10.6-trial.md)独立验证了签后底座，见[应用回执](../2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)。

[4.2 验收决定](tasks.md#42-验收决定)已核对回执范围、首败复验及未验项。具名应用仅在 macOS ARM64 完成双入口实包消费和回切，下一步选择预发布验收。后续候选变化按影响复验。必验失败或缺证时保留开放状态。该决定不授权发行或生产切换。
