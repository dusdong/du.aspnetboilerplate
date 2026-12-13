# Tasks

已勾选的 2.1、2.2、3.1、3.2 保留首轮输入的结论。本轮按[接续顺序](design.md#migration-plan)从 `161aa6d1` 向前整合，新证据分别归入 2.3 和 3.3。生产继续使用 `v10.5.4`。

## 1. 旧预发布撤回

- [x] 1.1 核对历史 Release、远端 tag 目标及校验附件摘要，撤下 GitHub Release、删除远端 tag，回读两者并核实稳定 Latest。见[撤回回执](../../../../docs/maintenance/framework-preview-withdrawal.md)。
- [x] 1.2 在 nuget.org 逐包下架并弃用十一款框架包的 `11.0.0-preview.1`，记录各 ID 的列出及弃用状态；按原版本核对精确还原，验证独立映射包和稳定组合仍可取得。见[逐包撤回和冷还原回执](../../../../docs/maintenance/framework-preview-withdrawal.md#nuget-逐包状态)。

## 2. .NET 10 候选与制包

- [x] 2.1 从框架 `42f4ecca` 和 `v10.5.4` 组合核定新批输入，核查稳定线的 NewtonsoftJson 下限和 Samples Host 的 Bcl.Cryptography 路径，登记回补决定、SDK、Provider 及来源提交。见[依赖基线回执](dependency-baseline.md)。
- [x] 2.2 在框架子仓按 `10.6.0-preview.1` 制作五核心和六模块的十一对新归档；核实仅有 net10.0 的目标、程序集/API/资源、内部精确依赖、符号和源码映射，交付制包说明、源码构建和相关回归结果。见[制包回执](package-build.md)。
- [x] 2.3 核清同号占用，完成经典仓 ARM64 与草稿 PR Windows x64 同树验收、干净重制和独立 Source Link 核验。确认经典、Zero 模板提交依次可取后，主仓本地接入 gitlink、模板锁与批次映射，核对六个指针并复验 Zero 独立发布、恢复、Aspire 和可观测性。见[接入复验](zero-integration.md)、[独立发布与恢复](zero-runtime.md)及[Aspire 与可观测性](zero-aspire.md)。

## 3. 新包消费与迁移

- [x] 3.1 独立空缓存还原最小后端和映射探针，复验实际 DLL、SQLite 跨作用域读写及四类映射；使用同一 net9.0 消费者核实新核心报 NU1202、固定旧组合成功。见[正式消费回执](consumer-receipt.md)。
- [x] 3.2 用新批实包从空库安装并从 `v10.5.4` 直接升级 SimpleTaskSystem，核对两入口包图、实载共享框架、迁移历史、匿名 401 和授权 200。用旧 Host 及独立 SQL 对账升级前后业务键，并另库读回升级前备份，记录新增写入的去向。见[样例验收回执](samples-receipt.md)。
- [x] 3.3 以重制实物重跑 3.1、3.2 和四入口当日公告核对，拒绝旧批混入。绑定接入提交冻结十一对文件、证据及来源，独立复算新旧清单，完成 10.6 断网托管正反例和主仓本地冻结提交。在候选采用指南记录实际命令、平台、失败或未验组合。见[集成消费](integrated-consumption.md)、[四图公告](integrated-audit.md)及[本地冻结与断网验收](integrated-freeze.md)。

## 4. 公开预发布与采用

- [x] 4.1 发行获准后按冻结清单逐件发布 10.6 预发布并回读签后主包与公开 PDB；从官方源冷还原并复验代表性消费和回切，再更新公开安装入口、精确版本与预发布状态。见[NuGet 与 GitHub 预发布回执](../../../../docs/maintenance/framework-10.6-preview-release.md)。
- [x] 4.2 核对[私有 AbpZeroTemplate 试用](../2026-12-13-validate-zero-template-on-framework-10-6/tasks.md)提交的脱敏回执（双入口、隔离库、业务键与回切），登记下一预发布或 10.6 稳定版的验收决定及理由。失败或缺证保持开放，决定不授权发行。

### 4.2 验收决定

**2026-12-13，进入下一预发布验收。** 复核对象为私有 AbpZeroTemplate [7.2 应用验收回执](../2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)，文件 SHA-256 为 `9f3d7ef0f75d461d431d84f3d02ae6d8c6f7577f01a4e0aa21707be02af93bac`。输入提交和六指针见[7.1 取件回执](../2026-12-13-validate-zero-template-on-framework-10-6/integration.md)。

归档前的回执摘要对应主仓 `b14ab06cc92384d5a4ffa28e57ee5d56e7a4a00f` 的 `openspec/changes/validate-zero-template-on-framework-10-6/application-receipt.md`。归档副本仅调整相对链接，SHA-256 为 `ec64a2a00e2ad0f6007470f426e6e8ad2c3b608016a810e7dc9daf3ab3ca67b8`。

- **复核结果。** macOS ARM64 本机隔离环境以公开签后 `10.6.0-preview.1` 和私有 `0.2.0-preview.z106.1` 验证 Web.Host、Migrator。已核对两入口的包图和实载、SQL Server 新装与重复迁移、Redis、授权业务写入及首次失败后的复验。旧 Host 和 SQL 在未还原的原库均读到同租户 K1、K2。升级前备份异库恢复仅有 K1，候选写入后备份异库恢复两键均在。
- **理由与风险。** 具名应用的实包证据仅覆盖上述组合。Windows x64 的[源码验收](source-integration.md)无法证明该应用的实包行为。Windows 和 Linux 均缺本轮原生双入口消费与回切证据。隔离 Du 仅验证了 MVC NewtonsoftJson、JsonPatch 两项传递补丁从 10.0.15 到 10.0.16 的差异。新候选或依赖变化可能改变解析图和实载，现有证据不足以直接进入 10.6 稳定版验收。
- **后续门禁。** 若另获授权制备新候选，按实际提交、包摘要和目标环境重核依赖、公告及兼容性，按影响复验空缓存双入口、实载、迁移、授权写入、原库回切与异库恢复。平台范围以实测为准。沿用既有冻结、发行审查和公开消费门禁，稳定版验收另行决定。
- **授权边界。** 生产继续使用 `v10.5.4`，.NET 9 历史宿主沿用 `10.5.x` 逐包承诺。本决定只选择验收方向，未指定或授权新版本号，也未授权制包、发布、稳定版验收、全系依赖升级或生产切换。

## Workflow follow-up

- 新版本的实物、公开状态和采用结论按各自实际完成时间入档。归档时同步稳定规范并执行全量严格校验。
