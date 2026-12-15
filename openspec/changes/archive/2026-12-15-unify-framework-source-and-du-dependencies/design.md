# Design

## Context

[选线指南](../../../../docs/maintenance/unified-framework-source.md)列出适用批次与外部依据。现有工具服务于不同输入，不能直接改旧锁来生成新组合。

| 当前入口 | 已固定的行为 | 新线改动点 |
| --- | --- | --- |
| 经典仓 `nupkg/pack-next-major.py`、`next_major_servicing.py` | 十一包包括公共适配器，历史输入引用 14/11 | 分出无映射依赖的基础集合，映射就绪再合并核验十一包 |
| `src/Abp.AutoMapper` 与 `src/Abp.Plastic.AutoMapper` | 后者链接前者源码，另用编译条件和官方包，输出同名 | 合并两边调用契约，普通构建和候选构建只保留前者为新线生产者 |
| 经典仓 `nupkg/pack-zero-trial.py`、`zero_servicing.py` | 组合 `pack-zero-extensions.py`、`pack-zero-integrations.py` 和 `pack-observability.py`，扩展有独立旧仓导出和产品映射边 | 新入口取消旧导出及覆盖，改用公共适配器。逐角色重算可达集合，不套用旧十五件计数 |
| 发行仓 `eng/verify_servicing_consumer.py` | 继承 `verify_next_major_consumer.py`，调用 `next_major_public_consumer.py` 的映射检查，本地版本已固定 | 单独传入新组合并比对原始归档，沿用 `r3_automapper_packages.py` 的身份核查思路，保留旧版断言 |

## Goals / Non-Goals

新线最低 .NET 10。受控 NuGet 边覆盖框架、引擎、集合、模板及组件的直接和传递引用。第三方依赖保留原标识与声明，前端资源和工具按实际来源登记。保留独立自研兼容组件、观测模块和产品代码各自归属。旧产品不强迁，旧仓不删除。不更改历史 SDK、生产版本、已发预览或 11.x 规划。

## Decisions

### 先锁定生产输入

从每个入口、目标、条件和 RID 反查有效工程、编译项、生成文件、导入与包。记录生产仓、完整提交与树、相对路径、构建工具与参数、上游基线和补丁。文件导出核对逐件摘要。公开资料仅含可公开的对应关系，私有证据由授权方保留。参考标签、同名目录和缓存命中不能替代生产来源。

在制包前逐 ID 分配未用版本。框架与适配器采用新 10.6 预发布身份，引擎和集合分别以 16.2.0 和 13.0.0 为基线单独定号。扩展与下游各登记版本、上游清单摘要、目标及允许边，不把参考版本或历史包号当作候选号。任何实物变化换号并重算受影响下游。分开记录本地、签后及匿名消费结果。

### 依赖顺序

1. 先从经典仓制备含 `Du.Abp` 的基础集合，检查无扩展反向依赖。逐目标以同目标原件做 ApiCompat，核对 AssemblyName、RootNamespace、类型全名、签名、程序集版本与公钥标记。旧调用方分别编译并运行，差异未解决时停止受影响迁移。
   八件集成与两件观测的受控框架依赖仅涉及基础子集，可先行制备。逐件核对集成间的依赖和外部包，保留单装与组合验证。
2. 本轮引擎仅按 RPL 1.5 在本地研发，禁止外发。分别确认引擎及集合的衍生、补丁、改包与公开条件。按实际生产树制备 `Du.AutoMapper`，再制备只精确引用该引擎的 `Du.AutoMapper.Collection`。经典仓 `src/Abp.AutoMapper` 产出 `Du.Abp.AutoMapper`，精确引用二者及 `Du.Abp`。保留 `Abp.AutoMapper.dll` 与根命名空间 `Abp`。旧 14/11 与产品组合分别作调用对照，不能合并进该图。
3. 直接使用维护方确认的 CommonHelper 源码，核对真实编译输入。核准公开交接并验证设置转换后，将 `Abp.Extension` 置于经典仓 `src`，依赖公共适配器和 Zero.Common。核对同层 `Abp.Web.Extension`、`Abp.SqlSugar` 到 Extension 的边，再核 `Abp.Infrastructure` 到 Extension、SqlSugar 和基础包的边。各自独立制取同名加 `Du.` 前缀的可选包，分别作为唯一直接引用还原。保留有效版权和第三方说明，仅清理已核过时的相关声明与指引。

### 用实包验证扩展

旧制包工具还从旧仓导出映射兼容和 Hangfire 两组测试，再改写工程引用。新线须在经典仓用可公开的独立用例覆盖两组契约，直接安装精确的 Du.Abp.AutoMapper 和 Du.Abp.Extension，分别执行并核对 TRX 匹配数。映射按下文验证。Hangfire 核对队列、Cron 默认不触发与显式触发、重复注册和启动、计划冲突、锁冲突及指标。检查测试导入与编译清单，禁止回取旧工程、测试或 props。

- 经典仓 `test/Zero.Settings.PackageConsumer` 用 SQLite 核对枚举、列表、fr-FR 写入与 en-US 读回、缺失和无效值、JSON 回退。另用已核准的合成旧格式数据做旧写新读、新写旧读，旧端在独立对照环境运行，新线只接收数据与预期。
- `test/FrameworkExtensions.PackageConsumer` 核 SqlSugar 复用工作单元连接和事务、超时、写入读回及回滚，核本地化资源、Web 异常的 HTTP 500 与 JSON 内容、时间戳及空值绑定。

### 从开发工程到真实消费

本地预验按冻结树与输入清单解析工程，交付后默认 Source 通过发行仓固定的经典 gitlink 解析工程。基础与扩展间沿同一来源的 ProjectReference，独立组件可使用同批精确包。模板 Core、Web.Core 及传递层同步换源，保留两件自研兼容工程。独立导出重放同一布局和摘要。包模式在不含框架工程的目录用 PackageReference 和 nuspec 的 `[版本]` 边，禁用本地 DLL、跨批补包和源码回退。分别核对两份依赖图与生产清单，允许构建方式带来的文件差异，每条路径内输出与实载须同摘要。

| 入口 | 待验范围 |
| --- | --- |
| 公开输入 | 本地副本只含发行仓和六子仓的公开输入，无私有凭据。空缓存复建，单根适配器与扩展探针、公开模板、SimpleTaskSystem 和 MultipleDbContextEfCoreDemo 的 db05 按各自实际引用还原并执行业务 |
| 授权模板 | Source、精确包各验 Web.Host 与 Migrator 的独立发布和隔离编排。Host 经 Web.Core 取得六层，迁移器仅需其可达层。核迁移、租户登录、授权拒绝和跨租户隔离 |
| 客户端及选装 | 单查 Application.Client、Maui 的直接引用和传递包，保留 Shared、Client 工程边和资源。无 Utilities 验主链，另从空缓存验独立 WebClient 和依赖 Application 的 WebService |

逐入口核原始 nupkg、snupkg、nuspec、符号与源码位置、project.assets.json、发布 deps.json、输出与进程实载。按目标比对包源、版本、SHA-256、预期可达集合及加载上下文。只对实际应加载的程序集要求实载，编译期资产另列。新线从空目录、无 AbpCore 和无共享缓存复跑，检查构建日志中的导入、链接与取件。错源、漏边、版本范围、重复提供、旧导出或隐式路径命中均返回非零并定位入口和边。

## Risks / Trade-offs

- 仅统一包名仍可能加载旧 DLL。以新线映射三包验证 Castle、静态入口、同实例更新、集合身份、关系型投影及已知修复后的正常行为。保留失败原文与复验结果。
- 只有公共候选成功时，仍保留原开发入口。授权环境按实际版本独立验证，公开侧只记适用范围与结论。零匹配、跳过和缺环境单列未通过。
- 工作区过早收缩会丢失复建入口。新线验证完成后才调整开发仓指针，旧检出、未提交工作及绝对路径证据原地保留。

## Migration Plan

生产者先交付可复建的本地树或提交、有效输入、候选及独立摘要。发行仓按上表预验通过后，授权方在无 AbpCore 的隔离副本验证同批消费与恢复，仅返回脱敏结论。本地阶段不依赖远端候选。

另获 Git 授权后，先交付公开子仓并确认可取，再交付发行仓。按登记来源匿名递归检出七仓，用 `git ls-tree` 及清单对照受测输入。授权侧先冻结模板实物供 Utilities 消费，再按实际依赖交付组件并回填模板选装锁，避免互等最终提交。开发仓最后接入，登记源复验未选装九仓、全选十仓和旧十一仓恢复。交付差异按影响重验。未授权的交付、检出与发行分别保留待办。

切换失败时停写，按对应原锁整体恢复工具、入口、配置和包，分别验证旧 Source、既有 Du 与授权原厂对照。核对实际装载、旧入口同库读回与各恢复点异库恢复。禁止交换单 DLL、降库或覆盖原库。历史实物和指纹保持原样。

沿用[冻结规范](../../../specs/release-candidate-verification/spec.md)和[公开发行规范](../../../specs/public-package-release/spec.md)。公开复建仅证明可取得源码和候选。签后安装、托管放行与发布另行决策。

## Open Questions

[基础、映射、扩展、集成与观测](../../../../docs/maintenance/unified-framework-source.md)已分别在本地冻结。本次仅授权源码 Git 交付和登记源复建，映射两仓限十份自写工具文件。映射权利或已知修复证据缺失时停在相应操作前。维护方已确认 98 份源码的移交范围，保留实际来源说明。任何受阻项均不得用旧版或不同基线自动替代。
