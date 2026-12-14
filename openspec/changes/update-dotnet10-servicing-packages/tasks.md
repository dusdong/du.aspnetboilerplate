# Tasks

**2026-12-14 本地候选综合验收、分仓交付和独立检出均通过（23/23）。** [阶段记录](../../../docs/validation/dotnet10-nuget-servicing.md)列明已验范围和限制。勾选范围限于各项已验输入与入口。[独立检出验收](../archive/2026-12-14-ensure-zero-abp-source-coverage/adoption.md)仅满足原基线的源码前提。按[设计](design.md)保留输入提交、环境、命令、结果、首败与复验、未验项和资源终态。私有原件仅留开发仓，公开部分只写脱敏结论。

## 1. 冻结输入和对照

- [x] 1.1 接收开发仓 P0 保留清单并复核摘要。核对开发仓四个直属与发行仓六个公开 gitlink、模板清单、生产和导出提交，隔离既有修改。按原锁确认 `independent.2`、`z106.1` 的发布、配置、两入口依赖、复用及选装件，确认两套旧组合可运行并分别在隔离环境实还原。仅保留[两项永久历史缺证](specs/maintenance-release-review/spec.md)的未验证结论。输入变化时重核，其他必要证据缺失时停止。
- [x] 1.2 以 `independent.2` 重算各入口的声明、有效覆盖、导出、父依赖与最终图。按 ID、TFM、RID 和模式核对官方稳定 `10.0.x`、资产、公告、约束、时点、摘要、例外及复核条件，记录 SDK、共享运行时与 Aspire 实际版本。用范围冲突、缺证和冻结后漂移反例验证拒绝判定。确认 1.1、1.2 通过后才修改依赖。

## 2. 经典仓和公共入口

- [x] 2.1 同步经典源、测试及 Plastic 覆盖，按 build-and-test.yml 还原、构建和测试 Abp.sln，补跑未入解决方案的受影响扩展和 demo。对照 SQLite 查询过滤、Dapper、SQL Server、JSON 与 Razor 行为及测试工具资产边界。
- [x] 2.2 更新新批的制包输入、主仓 validation 与 eng 调用及 CI 对应断言。以旧 gitPath 取件、工作树归档读取、错误摘要和新批输入跑 Python 回归，确认历史回放不变。
- [x] 2.3 确认新身份后按 pack-next-major.py 制备未公开的本地十一包，冻结全量清单和各消费角色子集、来源及逐件版本与摘要，核 nuspec、依赖下限、net10.0 资产、PDB、来源、摘要及 API 对比。保留 AssemblyName、RootNamespace 和公共类型，旧目标引用新包须报 NU1202，原组合须成功。
- [x] 2.4 用同批实包分别冷还原最小后端、映射探针，核 SQLite 读写、配置、对象更新、集合映射及查询投影。复查独立映射库和公开模板受影响边，保留或复验理由入表。

## 3. Samples 维护模式

3.2 已从 Samples 提交 `9ef7bdb5f` 重核 SimpleTaskSystem 和 db05 四个入口的导出、拓扑与引用。3.3、3.4 仍引用 `19de4d9f` 加受控差异时的业务实测。6.2 已独立核验交付与全新检出。

- [x] 3.1 更新 SimpleTaskSystem 和 MultipleDbContextEfCoreDemo 的维护锁及验证器，分别构建默认、维护及已有旧目标分支，比较包图和旧迁移历史，受影响时复验 InterceptionDemo。
- [x] 3.2 为 eng/next-major-samples/build.py 和 replay.py 加入 SimpleTaskSystem 独立本地输入，核新提交、拓扑、两入口引用和 BCL 下限。回归旧公开映射与 lab.py 历史迁移断言，拒绝拓扑错配。
- [x] 3.3 在 SimpleTaskSystem 隔离库核双入口新装、旧库备份实还原、升级迁移及 JWT 匿名拒绝。候选读旧任务、授权创建新任务，切回原 Host 同库查两键，核结构与迁移历史不漂移。
- [x] 3.4 为 MultipleDbContextEfCoreDemo 的 verify-r5.py、verify_packages.py 新增隔离 db05 候选输入。核 Migrator 与 Probe 的图和实载，按独立 SQL 快照验证两库 Person、Course 无串写、提交可重读、异常写入回滚和重复迁移，保留原签后与冻结批检查。

## 4. 私有源码与候选

- [x] 4.1 先按归属更新 AbpCore 维护属性、散点与测试输入，再更新 Zero 共享与独立锁。以 validation/runtime/build-source.py 和 Source 验证入口复核实际引用与宿主，证明旧产品导出未漂移。
- [x] 4.2 为 pack-zero-trial.py 及观测制包增加独立本地模式，在可取提交上按 2.3 的指定子集导出经典十五件，逐项比较复制前后工程和依赖边，核 Dapper、Plastic 与观测扩展测试、API 和真实来源，核验错源拒绝和旧签后清单回放，冻结十五件与上游摘要。
- [x] 4.3 另登记本地清单，扩展 zero_feed.py、common.props 和入口绑定。核对自研 Core、Web 的新包版本、可制包条件、Web 对 Core 的精确引用并保留程序集版本，先验两件制备与消费，再以 pack-zero.py 生成模板六层并冻结最终清单，核 API、精确框架边、自研来源及无原厂回流，原厂来源限独立对照和恢复。通过 scripts/publish-zero.py、verify-zero.py 与 test-zero-consumer.py 按各自预期子集验证双入口独立空缓存还原与发布，拒绝缺件、错源、混批、同号异物、重复提供方和源码回退。
- [x] 4.4 更新 Utilities 维护直接边，按实际选装验证独立客户端及相关 Plastic 消费，运行 validation/Optional/verify.py，核对仅包安装与恢复，证明未选装路径不依赖可选包。

## 5. 实载、认证与恢复

- [x] 5.1 逐入口核工程生效声明、项目子图和最终还原图、发布目录、进程实载及来源摘要。复核差异与公告，注入降级和错误 DLL 验证拒绝。列出仅编译、裁剪、共享框架提供、平台限定和未加载项。
- [x] 5.2 为 `trial.py`、`verify.py` 与 `adoption.py` 的受影响路径增加显式候选输入。新 Source 和 Du 各在隔离 SQL Server、Redis 环境验证新装、复迁、历史和种子、健康、Swagger、匿名会话、匿名拒绝、租户登录、授权会话、用户查询及四类映射。核普通角色 403、跨租户隔离、套餐切换、人数限制、功能开关和拒绝无越权写入，另验 Source 备份恢复。
- [x] 5.3 按[身份与授权增量](specs/zero-template-runtime/spec.md)接入本批 Source、Du。复用 `oidc_issuer.py`、`oidc_run.py` 和 `oidc_host.py` 实测隔离 Keycloak。各核注册与重登 200、唯一关联与冲突租户标头，绑定前后错主体、错受众、未确认邮箱各 401，两组共八次。核审计脱敏、无会话及无业务副作用，另用契约与控制器夹具验证配置、网络、持久化等故障和取消语义。分列实际提供方和未测范围。
- [x] 5.4 扩展 `crossover.py` 与自研回退入口，保留 `obs1 → z106.1` 及 `z106.1 → independent.2` 的既有验证。按[回退步骤](design.md#两条独立回退路径)实测 `independent.2 → 候选 → independent.2`。验证按清单接受三组私包版本，拒绝错换单件、同批、角色互换和原厂回流，核原库 K1、K2 与独立恢复的 B1、B2，记录常规回退结论。
- [x] 5.5 用另一套隔离库、缓存、业务键和备份实测 `z106.1 → 同一候选 → z106.1`。核原厂旧版身份和授权、原库两键及两个独立恢复点，记录应急回退结论。对账两条路径的候选清单与发布摘要，验证跨路径借证、摘要不同、任一路径失败均不能通过。
- [x] 5.6 扩展 `DuBatch.cs` 和 `du.py` 的显式选择及指纹。验证未知批、缺件、错摘要和自动回落被拒。按原锁核旧 19 包与 `obs1` 可复验行为，回归 `independent.2` 和 `z106.1`。按 P5 核两种模式的 Aspire 与独立发布，确认 Du 使用 4.3 同批实物，逐进程对照日志、指标和追踪，验证停用观测及回退后业务可用，记录资源终态。

## 6. 综合验收与交付核对

- [x] 6.1 对本批 Source、Du、选装、实际复用和两套回退重新核对生产输入及可追溯性。按实际图复验两个客户端、独立入口和受影响资源。用旧清单、旧工具结果、缺项及同数替换反例证明不能冒充本次通过。保留 `independent.2` 旧工具、锁及缺证原文。
- [x] 6.2 按授权逐仓核实子提交和树从登记源可取，先更新发行仓受影响的公开 gitlink，核匿名递归检出 7 仓。复核私有组件、模板清单与观测源码摘要后，再更新开发仓相应直属指针。保留发行仓旧初始化 `REVISION` 原值。逐层 `git ls-tree` 核对，在全新 11 仓检出根执行 `python3 -B eng/zero_workspace.py --check` 并复验实际受影响入口与联合结果。未经交付的部分保持待办。
- [x] 6.3 按平台、Provider 和入口记录源码、实包、实载、认证、两条同库回切和四个恢复点的结果。更新兼容指南与脱敏证据入口，单列历史未验证项及本批缺证。各改动仓执行 `git diff --check`，开发仓与发行仓分别执行 `openspec-cn validate --all --strict --no-interactive`。形成一次本地候选综合结论，列明下游试用所需输入。不得推导签后、稳定发行或生产资格。
