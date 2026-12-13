# Tasks

已勾选的 2.1、2.2、3.1、3.2 保留首轮输入的结论。本轮按[接续顺序](design.md#migration-plan)从 `161aa6d1` 向前整合，新证据分别归入 2.3 和 3.3。生产继续使用 `v10.5.4`。

## 1. 旧预发布撤回

- [x] 1.1 核对历史 Release、远端 tag 目标及校验附件摘要，撤下 GitHub Release、删除远端 tag，回读两者并核实稳定 Latest。见[撤回回执](../../../docs/maintenance/framework-preview-withdrawal.md)。
- [x] 1.2 在 nuget.org 逐包下架并弃用十一款框架包的 `11.0.0-preview.1`，记录各 ID 的列出及弃用状态；按原版本核对精确还原，验证独立映射包和稳定组合仍可取得。见[逐包撤回和冷还原回执](../../../docs/maintenance/framework-preview-withdrawal.md#nuget-逐包状态)。

## 2. .NET 10 候选与制包

- [x] 2.1 从框架 `42f4ecca` 和 `v10.5.4` 组合核定新批输入，核查稳定线的 NewtonsoftJson 下限和 Samples Host 的 Bcl.Cryptography 路径，登记回补决定、SDK、Provider 及来源提交。见[依赖基线回执](dependency-baseline.md)。
- [x] 2.2 在框架子仓按 `10.6.0-preview.1` 制作五核心和六模块的十一对新归档；核实仅有 net10.0 的目标、程序集/API/资源、内部精确依赖、符号和源码映射，交付制包说明、源码构建和相关回归结果。见[制包回执](package-build.md)。
- [x] 2.3 核清同号占用，完成经典仓 ARM64 与草稿 PR Windows x64 同树验收、干净重制和独立 Source Link 核验。确认经典、Zero 模板提交依次可取后，主仓本地接入 gitlink、模板锁与批次映射，核对六个指针并复验 Zero 独立发布、恢复、Aspire 和可观测性。见[接入复验](zero-integration.md)、[独立发布与恢复](zero-runtime.md)及[Aspire 与可观测性](zero-aspire.md)。

## 3. 新包消费与迁移

- [x] 3.1 独立空缓存还原最小后端和映射探针，复验实际 DLL、SQLite 跨作用域读写及四类映射；使用同一 net9.0 消费者核实新核心报 NU1202、固定旧组合成功。见[正式消费回执](consumer-receipt.md)。
- [x] 3.2 用新批实包从空库安装并从 `v10.5.4` 直接升级 SimpleTaskSystem，核对两入口包图、实载共享框架、迁移历史、匿名 401 和授权 200。用旧 Host 及独立 SQL 对账升级前后业务键，并另库读回升级前备份，记录新增写入的去向。见[样例验收回执](samples-receipt.md)。
- [x] 3.3 以重制实物重跑 3.1、3.2 和四入口当日公告核对，拒绝旧批混入。绑定接入提交冻结十一对文件、证据及来源，独立复算新旧清单，完成 10.6 断网托管正反例和主仓本地冻结提交。在候选采用指南记录实际命令、平台、失败或未验组合。见[集成消费](integrated-consumption.md)、[四图公告](integrated-audit.md)及[本地冻结与断网验收](integrated-freeze.md)。

## 4. 公开预发布与采用

- [x] 4.1 发行获准后按冻结清单逐件发布 10.6 预发布并回读签后主包与公开 PDB；从官方源冷还原并复验代表性消费和回切，再更新公开安装入口、精确版本与预发布状态。见[NuGet 与 GitHub 预发布回执](../../../docs/maintenance/framework-10.6-preview-release.md)。
- [ ] 4.2 核对[私有 AbpZeroTemplate 试用](../validate-zero-template-on-framework-10-6/tasks.md)提交的脱敏回执（双入口、隔离库、业务键与回切），登记下一预发布或 10.6 稳定版的验收决定及理由。失败或缺证保持开放，决定不授权发行。

## Workflow follow-up

- 新版本的实物、公开状态和采用结论按各自实际完成时间入档。归档时同步稳定规范并执行全量严格校验。
