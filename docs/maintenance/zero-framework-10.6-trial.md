# 私有 AbpZeroTemplate 的 10.6 试用与复验

2026-12-14 的[服务补丁本地候选](../validation/dotnet10-nuget-servicing.md#组合复核与下游试用)另用独立清单和双入口发布。下文保留原签后试用及历史命令。五扩展与脚本只按该批原提交复验。新组合使用[同一适配器工程](unified-framework-source.md#今天如何选取输入)。

**macOS ARM64 隔离试用通过。** [应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md) · [分仓取件和六指针](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/integration.md) · [旧版封存和恢复](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/baseline.md)。当时生产沿用 [v10.5.4](r5-public-install.md#webhook-出站保护安装)。[4.1 公开消费](framework-10.6-preview-release.md)已在 macOS ARM64 验过代表性入口和 Samples 回切。Windows x64 的源码验证、Linux 未做的完整消费均不能算作本应用覆盖。本次仅在授权的本机隔离环境以公开签后 `10.6.0-preview.1` 验证私有 Web.Host 和 Migrator。正式结论只采 Du 纯包双入口。Source 单列兼容对照。

[父变更 4.2](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定) 已选择进入下一预发布验收，未授权新版本制包或发行。[子变更提案](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/proposal.md) · [设计](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/design.md) · [执行清单](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/tasks.md)负责应用验收。以下按依赖顺序执行，前一阶段未通过先处理缺口。现有[工作区命令](zero-workspace.md)用于基线复验。原件复验从模板 `packaging/README.md` 的 10.6 签后底座试用段开始。下文保留首制设计，复验不得重制同号包。

## P0 封存和复验旧输入

1. 对照[源码接入](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/zero-integration.md)，在主仓用 `git ls-tree HEAD`、`git submodule status` 核对六指针。规划锚点为主仓 `44ef0ab8`、经典仓 `d557e857`、模板 `aec35f3b` 和 AbpCore `8b8cef1b`。核对完整提交、树、清单和工作树差异。使用干净固定输入，不能将开发差异带入归档。
2. [独立运行回执](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/zero-runtime.md)中的 28 件属于历史 rider-child。2026-12-13 本机另查 ObsP5b 的 29 行 delivery.sha256，21 个包逐件匹配，也与 P4b106 的 new-packages.json 相符。其余 8 件、旧发布目录和运行备份未在原路径见到。仅据此可核包，不能判定原件遗失或环境可直接回切。
3. 旧 21 包 Du 是升级起点。先查授权保管件并复核目录指纹、发布物和备份。若发布物、备份或指纹不全，用已核旧包、锁定模板和原版官方依赖，在全新隔离目录按模板 `packaging/README.md` 的 obs1 路径独立还原、发布并验证双入口。为本批保存还原图、配置、钩子、发布摘要、实载和目录指纹，标明重建来源。可信输入缺失或旧组合不能独立通过时停止。
4. 按[公开核验](framework-10.6-preview-public.md)逐一核验十一件签后包、仓库签名、公开 PDB、Source Link 和冻结对应关系。记录签后 SHA-256，拒绝用签前 ZIP、撤回批次或同版本首轮制品替代。核对 SDK、运行时补丁、容器镜像摘要、许可和隔离条件。

**P0 同版 Du 恢复验证。** 模板 `validation/runtime/verify.py` 的 `du` 只备份并执行 `RESTORE VERIFYONLY`，`recovery` 恢复 Source，`rollback-du` 仅回原 19 包。保留这些限制。模板 P0 工具按 validation/runtime/README.md 的 obs1 同版恢复段执行，先用 `du --obs1-pin` 封存，再用 `recovery-du --obs1-pin … --du-receipt …` 复核新装回执并异库恢复。

- 用本批旧 21 包双入口完成新合成库迁移及七步，记录迁移清单、种子和合成租户用户标记。将两入口发布摘要、装载记录、库身份及备份摘要绑定到同一回执。
- 另起全新隔离实例。核对旧发布身份，复用 `restore()` 对 Du 来源、源库名和备份摘要的检查，任何不符均停止。实际还原至新库，先对照 SQL，再用同批旧 Migrator 和 Host 复验实载与七步。迁移前后核对清单、种子和原业务标记，禁止重建夹具代替恢复。

原 [19 包恢复](zero-workspace.md#候选独立发布与回退)沿用主仓 `dc74a391`、模板 `a1f3c66b`、经典 `17724930`。当前 Source 按 `validation/runtime/build-source.py` 对照原厂及 AbpCore 工程。两者先核既有证据，输入、工具路径或行为受影响、证据不足时再定向复跑，分别核对旧配置恢复及 Source 双入口实载与七步。

## P1 重制独立私有批次

2026-12-13 已按下列设计完成首批制备与 P2 独立消费。见[模板制包和发布回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/template-packages.md)。本批统一版本 `0.2.0-preview.z106.1`，仅允许回执列明的两项 ASP.NET Core 传递补丁。模板工作区清单用 trialCandidate、trialSha256 固定独立试用清单，制包需显式指定同版 --integration-version。隔离 Du 启动需显式传 ZERO_DU_VERSION、原目录及原指纹，编排验收另设批次外的 ZERO_DU_RECEIPTS，按私有模板 packaging/README.md 复验。旧命令保留旧批次选择。

旧批 nuspec 中 19 包直接锁住旧框架，另两包通过同批依赖锁住。表中省略 `Du.Abp.`，根包写作 `Du.Abp`。旧框架 Web.Common、EntityFramework.Common、EntityFrameworkCore 为 `10.5.1`，其余按 [10.5.4 逐包表](framework-10.6-preview-public.md#选定版本)。新批全部框架直接边用 `[10.6.0-preview.1]`，传递边复核最终解析。

| 来源与旧版本 | 包 → 直接框架依赖或间接路径 |
| --- | --- |
| 经典仓五扩展 `0.2.0-preview.obs1` | 旧批映射适配器、SqlSugar → Du.Abp。Extension → Zero.Common。Web.Extension → AspNetCore。Infrastructure → AspNetCore、EntityFrameworkCore |
| 经典仓八集成 `0.1.0-preview.2` | HangFire.AspNetCore、MailKit、RedisCache → Du.Abp。HtmlSanitizer → Du.Abp、AspNetCore。AspNetCore.OpenIddict → AspNetCore、ZeroCore。Zero.Ldap → Zero.Common。ZeroCore.OpenIddict → ZeroCore。ZeroCore.OpenIddict.EntityFrameworkCore → Zero.Common、ZeroCore.EntityFrameworkCore |
| 经典仓两观测 `0.2.0-preview.obs1` | Serilog → AspNetCore。OpenTelemetry → Du.Abp。仅 Host 使用 |
| 模板六层 `ZeroTemplate.*`，旧版 `0.2.0-preview.obs1` | Core.Shared → Zero.Common。Application.Shared → Web.Common。Core → ZeroCore.EntityFrameworkCore。Web.Core → AspNetCore、AspNetCore.SignalR。Application 和 EntityFrameworkCore 经 Core 等私有层间接到达 |

首制为全部 21 个 ID 选同一未占用私有预发行版本 `0.2.0-preview.z106.1`，先检查工具语法、库存和排序。每条私有依赖锁定方括号精确版本。为每次重制分配新版本和新目录，禁止覆盖旧批。候选与 Source 的输入分开保存。

1. **固定试制输入。** 经典仓按 `global.json` 用 SDK 10.0.405，基于 `d557e857` 的 net10.0 工程另记工具和模板实际提交、树及导出摘要，不改公开 tag 或旧批。优先只在隔离导出中按白名单改 Du 依赖，保留 Source 原字节。
2. **经典仓八集成与五扩展。** 在 `nupkg/pack-zero-integrations.py` 为新批单列 SOURCE、VERSION、BASE、项目引用转换和 net10.0 资产检查，保留 `4ee958b9` 的 net9.0 路径。同步 `pack-zero-extensions.py` 的 BASE、工程引用和包校验。五扩展中的 Abp.Extension 由脚本从 AbpCore `5ebc8296` 提取，源码对照另用 `8b8cef1b`。只在私有导出的 `eng/FrameworkExtensionCandidate.props` 中命中该工程的 Du.Abp.Zero.Common `[10.5.4]` 一处后替换为试用精确版本。记录原对象、文件前后摘要和差异，多匹配、漏匹配或其他变化均拒绝。保留私仓和其他消费者原样，按依赖编译重制，复验 API、映射和 Hangfire。
3. **两观测包。** 同步 `build-observability.py` 的 VERSIONS 与 Web.Common 特例。`pack-observability.py` 旧 BASE 是 `17724930`，实际从脚本所在源码树复制工程、源码、targets 和工具。新分支按真实输入写 BASE、BATCH 和 inputs.json，分列复制前、改依赖后摘要，复验模块和包。其 `--source` 仅接单一本机镜像，预先核对镜像中框架包与公开签后摘要一致。镜像制包与签前实物均不能充当 P2 官方冷还原。
4. **模板六层和入口。** 独立发布沿用 SDK 10.0.103 基线。更新 `ZeroTemplate.Packages.props`、四个直接引用层及双入口 Du 的 Log4Net 锁。`AbpZeroTemplate.Web.Host/AbpZeroTemplate.Web.Host.csproj` 原先仅在 Du 包版本等于 `0.2.0-preview.obs1` 时启用 ZeroObservability，须显式支持试用批次，缺任一观测模块即失败。同步 `scripts/pack-zero.py` 的集成版本和 `scripts/zero_feed.py` 的 OBS_VERSION 分支。核对 `scripts/publish-zero.py` 传递的 ZeroTemplatePackageVersion，更新 `scripts/verify-zero.py` 中两处固定为 `0.1.0-preview.2` 的集成版本校验。保留 `packaging/ZeroTemplate.Du.Vendor.props` 对五个经典传递包的剪裁，原厂 AspNetZeroCore 及 Web 5.1.0 和许可不变，保持第三方直接引用，仅允许上文两项传递补丁。
5. **统一选批。** 在模板 `eng/zero-workspace.json` 另列试用输入，保留 candidate、observabilityCandidate 和旧 integrations。`AbpZeroTemplate.AppHost/du.py` 原先按 19/21 个文件选版本。改为按明确批次、冻结清单摘要及逐件 ID、版本、来源和摘要选取，数量仅校验完整性。独立发布与编排共享判据，补 `test_obs_batch.py`、`test-zero-consumer.py`、`validation/aspire/du_negative.py`。旧调用只允许命中原锁。

**接入时点。** 任何依赖新指针的验证前，须另获相应提交和推送授权。若观测工程等受锁文件有变，先核经典提交从登记来源可取，再更新模板 classic 与 17 项清单摘要，保留上游 10.5.1，确认模板提交可取。最后主仓按需接入 gitlink 和 `eng/zero_workspace.py` 的 REVISION。模板 `scripts/observability_source.py` 必须在主仓 HEAD 与经典检出一致时按 committed 复验，禁止绕过校验。无变化的锁沿用原值。

## P2 独立还原、发布与探针

用 `AbpZeroTemplate.Web.Host` 和 `AbpZeroTemplate.Migrator` 各自的真实 csproj 导出纯包入口。每个入口单独建空工作目录、全局包缓存、HTTP 缓存和配置，清除继承源及后备目录。21 个私有 ID 精确映射到本批本机源，公开包只用 nuget.org。禁用框架、模板层和 AbpCore 源码引用。分别还原后用 `dotnet publish --no-restore` 发布，核对发布目录和装载探针。P2 只记图、发布物和探针结果。P3 才按两个真实进程各自 PID 对账实载。

| 入口 | 私有直接入口及可达范围 | 十一件公开框架包中的预期集合 |
| --- | --- | --- |
| Web.Host | Web.Core、两观测，合计可达 21 | 除 Du.Abp.AutoMapper 外的 10 件 |
| Migrator | ZeroTemplate.EntityFrameworkCore，合计可达 10，含三层、三扩展、四集成 | 再去掉 Du.Abp.AspNetCore.SignalR，共 9 件 |

两者另直接引用 Du.Abp.Castle.Log4Net。以独立清单核对 nuspec、源日志、缓存签后或本机摘要、assets、deps 和发布 DLL 摘要。预留 P3 实载栏，运行后再填写实际路径并按场景解释延迟加载。保留程序集名、公共类型和命名空间。仅此批原锁指定的历史适配器提供 `Abp.AutoMapper.dll`，AutoMapper 16.2.0 和 Collection 13.0.0 各单一提供方。依[兼容指南](../compatibility/automapper.md)验证配置、原对象更新、集合增删改及查询投影，核对结果和可观察差异。

分别移除必需包、等量换旧件、调换源、改变同版本摘要、混入旧底座或第二适配器。每个反例须在发布放行或编排启动前失败，记录包名与原因。用原清单重验正例。发现第三方漂移、身份冲突或隐式降级先停下查明。

## P3 新装与权限边界

按模板 `validation/runtime/README.md` 运行 `trial.py`，对照[新装回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/install.md)。仅用专属本地 SQL Server 2022 Developer、Redis 和合成数据。限定回环、实例、端口、库、账号、缓存前缀及生命周期。未知目标或非空未登记库须在写入前拒绝，核实零写入。权限不足、迁移失败或 Redis 不可用时 Host 不得就绪，保留退出状态、迁移进度及可能的部分写入。模拟仅验证分支，另在获准隔离实例实测负例并区分记录。不得探测生产。用 P2 原发布物新装一次，再重复迁移。分别记录 Migrator 和 Host 的 PID、启动路径、实载 DLL 来源与摘要，和 P2 对账。核对迁移 ID 集合、租户、宿主与租户种子管理员和授权关系，重复执行不得新增迁移或重复种子。记录 SQL 与 Redis 实际健康及读写。

按模板 `validation/runtime/verify.py` 对本次 PID 核验七步。健康 200、Swagger 200、匿名会话 200 且用户空、匿名用户列表 401、租户登录 200 且令牌可用、授权会话 200、授权用户名查询 200 且唯一命中。逐项对照 SQL 租户、用户 ID 和业务键。重置口令或二次验证未完成、错进程或错租户即失败。备份并登记校验结果。

## P4 旧 Du → 候选 → 旧 Du

按同一说明运行 `crossover.py`，对照[回切回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/rollback.md)。另建升级库，封存旧双入口先迁移并运行。每站记录数据库身份、迁移序列、种子、租户、写入前后 SQL 和授权查询。使用同一合成租户的受权管理员，从对应 Host 的 Swagger 确认 `UserAppService.CreateOrUpdateUser` 新增路径。禁发激活邮件和外部通知，阻断外联。先验证无权限请求被拒且无落库，再以不同唯一用户名写 K1、K2。夹具只准备身份，不能直接插入业务键。回读核对租户、ID、唯一性和有效状态。

| 顺序 | 操作和验收 | K1 | K2 |
| --- | --- | --- | --- |
| 1 | 旧 Host 写 K1，停写，备份 B1，另库试恢复后才准升级 | 有 | 无 |
| 2 | 停旧 Host，候选 Migrator 在原库迁移并复跑，候选 Host 读回 | 有 | 无 |
| 3 | 候选写 K2，读回两键，停写并备份 B2 | 有 | 有 |
| 4 | 停候选，切回封存旧 Host 原发布与配置，原库直接登录查询，不做降库或恢复 | 有 | 有 |
| 5 | 在 B1 独立恢复实例上复验旧 Migrator 和 Host，步骤 1 的实例未变可直接复用 | 有 | 无 |
| 6 | B2 另一恢复实例，旧 Migrator 和 Host 复验，再核原库 | 有 | 有 |

每次切换仅允许目标进程，核对实际实载，隔离缓存防止假命中。恢复前后及旧迁移器执行前后分别比较历史与种子，只允许已审明变化。`validation/runtime/verify.py` 的 `rollback_input()` 明确拒绝旧端带观测模块，保留 `rollback-du` 回原 19 包的保护。另增隔离的 21→21 验证入口，绑定两份不同批次清单、双入口摘要、库身份和备份时间点。旧新调换、错库、错备份、缺键或恢复冒充同库切换必须失败。失败立即停止写入，保留原库、两代原件和备份，另存恢复点后的写入差异并逐笔对账，禁止以 B1 覆盖含 K2 的库。

## P5 Aspire 与日志回退

2026-12-13 已完成[六轮编排与独立回退](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/aspire.md)。Source 仍使用 Abp 10.5.1，隔离 Du 实载 P2 新批。专属 HOME 下可用模板 `validation/aspire/signals.py` 只读核对本轮 Dashboard，结合认证浏览器复核。Rider 断点仅沿用调试路径未变的历史范围。

按[开发入口](zero-workspace.md#aspire-开发)和[观测指南](framework-observability.md#从请求查三种信号)，沿用 SDK 11.0.100、Aspire 17.0.0、目标 net10.0。依次执行开发 Source、隔离 Source、隔离 Du。各自核对资源归属、建库与迁移、七步、实际 PID、重启及数据留存边界。开发 Source 在调试路径变化或既有证据不足时补验 Rider 登录和查询断点，隔离 Du 核实 P2 批次。错误批次和错误实例必须拒绝。

每轮仅向本机经认证 Dashboard 导出。登录和授权查询分别核唯一完成日志、TraceId、SpanId、服务端跨度到 SQL 子跨度。七步使业务请求和耗时样本各增 5，再轮询四次健康端点并跨导出周期，两值不增。独立复跑 `ZeroLogging=Log4Net`、`OpenTelemetry__IsEnabled=false`，无 Dashboard 依赖，迁移及七步通过且仅原日志生效。

## P6 交付与决定

按 P1 接入结果复核取件和历史锚点，用 `git ls-tree` 对照最终六指针。复验匿名递归检出无需私有权限，最终组合复跑受影响门禁。

子任务 7.2 已汇总[应用验收回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/application-receipt.md)。每项填“待验、失败、通过”之一，缺材料保持待验，失败保留首败和复验。复算批次摘要、双入口实载、业务键和回退证据，全部必验通过且条件项注明触发依据及结果后才能判定应用通过。父变更已在 4.2 登记回执摘要、适用范围、决定理由和后续门禁。

| 记录 | 必填内容 |
| --- | --- |
| 受限运行记录 | 日期、操作者、提交与树、批次清单、SDK 与运行时、镜像、每步工作目录与命令、退出码、首败与复跑、原件摘要、备份对应关系和资源终态 |
| 子变更脱敏回执 | P0–P5 逐项预期与实测、两入口图和实载差异、四类映射、七步、两键矩阵、三组合信号与回退、未验平台、失败影响、复算索引及结论 |
| 父 4.2 决定 | 日期、回执标识和摘要、适用范围、遗留风险、选择下一预发布或 10.6 稳定版验收的理由、后续门禁 |

仅登记脱敏代号和必要摘要，私有源码、包、配置、账号、连接串、原始日志及备份留在受限区。按归属停止本轮资源，保留恢复证据。子变更不等待版本决定。必验失败或证据缺失时父 4.2 保持开放，通过后另记决定。决定不授权发布或部署。
