# Design

## Context

[提案](proposal.md)将私有主源交接、独立运行和依赖归属分开验收。以下为 2026-12-12 的计划输入。每次实施从可取得的 Git 对象创建干净副本，回读实际 SHA。历史复验中的工作树覆盖不能自动带入新组合。

| 输入 | 固定提交 | 用法 |
| --- | --- | --- |
| 协调仓 / 经典仓 | `b85323578e548d3d7ee7311eecfcdcfdd7effdc0` / `adc9e9597e375ddfaa955cc31de334c441b522b4` | 以提交树中的 gitlink 为准，隔离当前 10.6 工作树 |
| 模板维护线 | `9483371c0cdaf163bacbe486b812ecf1936e26ee` | ABP 10.5.1、Microsoft .NET 10 维护依赖 10.0.15，保留迁移器预检 |
| 模板 Plastic 线 | `17af9f8f73620f5c0ee8dc07fd52f2c8785df69f` | 借用制包脚本、条件引用、原厂依赖选择与夹具，在原源保留 10.5.0 组合 |
| AbpCore 源码对照 / Du 制包参考 | `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` / `5ebc829677101c51bbac55f7b17aa5a957d00017` | 区分源码构建和候选生产，避免混用目录 |
| Utilities | `6c2646bca9487f85f95e4d578f12c07cc5186e26` | 独立私仓的首个提交，按组件验证 |

主仓[标准获取方式](../../../../README.md#获取源码)会递归拉取子模块，[预发布清单](../../../../eng/inventory_next_major_preview.py)核对六个顶层 gitlink。[已有分仓记录](../../../../docs/maintenance/abpcore-zero-nuget-plan.md)中 34 个项目覆盖了多个产品。两条模板线按静态项目引用展开，Web.Host 共 14 个项目，其中 5 个来自 AbpCore，Migrator 共 8 个，其中 3 个来自 AbpCore。最终依赖以还原图和发布结果复核。

## Goals / Non-Goals

- 第一项可运行成果是从当前主仓目录独立启动原版模板后端，无需 Plastic、ERP 或 Utilities。第二项是同一模板维护线的 Du 组合可从源码重建候选，并在脱离框架源码的目录启动。
- Git 主源交接和本地技术验证可并行。使用原仓的本地预演须注明来源，不能计作新主源交付。
- 不接管旧产品的工作树、远端、锁定版本或数据库。旧 MVC、Web.Public、移动端、前端及产品全套回归另按采用方安排。原 AbpCore 仍服务历史线和其余模块，本轮不归档原仓。

## Decisions

### 1. 先交接两个主源，保留独立回退

| 原 Forgejo 项目 | GitHub 私仓 | 建议保留的默认分支 |
| --- | --- | --- |
| `framework-abp/abpzerotemplatecore` | `dusdong/abpzero.template` | `master` |
| `framework-abp/Abp.Utilities` | `dusdong/abpzero.utilities` | `main` |

规划时两个目标均为私仓且未列出分支。实施前复查所有分支、标签、实际取件权限及历史中的第三方源码、受限配置和大文件。Utilities 保留分支和标签对象。模板原历史检测到签名私钥及非空凭据，2026-12-12 维护者选定脱敏新基线。只将经过复核的根提交和其后续变更交付 GitHub，原始对象及分支保留在 Forgejo。目标若已有内容，先比较引用，不执行覆盖式镜像推送。发现不宜迁移的历史时暂停该仓交接，单列处置方案，不自行改写历史。

使用独立迁移副本。模板维护线未包含 Plastic 的 `17af9f8`。仅在 Forgejo 侧验证该提交及存量消费者的 `992a3fb15330de3aceec01fc477de6a37f3bba9d`、`51ed0ee4a8cae50403fbf253304d5b43e6523c60`。新端干净取件通过后，维护检出的 `origin` 读写均指向 GitHub，Forgejo 保留为回退来源。切换前后复查独立 push URL 和新增提交。另行登记尚未改址的产品，不改其 `.gitmodules`。

### 2. 主仓提供显式入口，私仓管理实现

公开主仓保留[六个子模块](../../../../docs/README.md#子模块分工)。计划在 `eng/` 提供按需初始化与验证入口，根目录忽略 `/.private/`。主仓记录可公开的组合信息与脱敏结果，私有模板仓保存配套依赖清单和原始回执。主仓按固定模板提交定位该清单，清单只锁定其他仓的完整提交、用途和包输入，避免自引用。脚本不依赖开发机绝对路径或浮动分支。

| 主仓下的工作目录 | 用途 |
| --- | --- |
| `.private/abpzero.template/` | 独立 Git 检出，提供真实 Web.Host 与 Migrator |
| `.private/AbpCore/` | 源码对照，名称和同级位置匹配现有相对引用。保留构建属性、`eng/` 和实际依赖 |
| `.private/abpzero.utilities/` | 第二个独立 Git 检出，仅选装验证时需要 |
| `.private/runs/<批次>/` | 分离生产导出、包源、消费缓存、发布目录及私有回执 |

当前两个私仓作为工作区内的独立仓管理。主仓公开期间不跟踪私有 gitlink，不改公开 CI 的凭据或过滤规则。初始化只复用匹配的干净目录，旧版本或有改动的目录保持原样。将来若决定私有化，再评估真正的子模块接入、历史 Release 与公开指南承接、发布校验及 CI 取件权限。

### 3. 五项扩展的接入顺序

| 模块 | 生产安排 | 交接依据 |
| --- | --- | --- |
| `Abp.AutoMapper` | 复用产品分叉的来源记录、许可证和测试，在经典仓增加独立构建选项或项目，保持 `Du.Abp.Plastic.AutoMapper` | 16.2.0 / 13.0.0 与公共 14.x / 11.x 分开还原，均保留 `Abp.AutoMapper.dll` |
| `Abp.Extension` | 先用固定私有来源制包。核对 `CommonHelper` 来源，优先用可公开的兼容实现完成移交 | 核对全部公开签名，验证 `To<T>`、类型转换器、枚举、区域无关列表、无效输入与 JSON 回退 |
| `Abp.Web.Extension`、`Abp.SqlSugar` | 复用经典仓现有项目，两者均依赖 `Du.Abp.Extension` | 验证日期、异常响应、事务、回滚与超时 |
| `Abp.Infrastructure` | 最后构建，依赖 Extension 和 SqlSugar | 验证设置持久化往返、转换兼容及本地化资源 |

对照使用原始五项目。Du 线按上表顺序制包，复用 `eng/FrameworkExtensionCandidate.props`、经典仓 `nupkg/plastic-framework-extension.props` 和 `test/FrameworkExtensions.PackageConsumer`。原制包器遍历十二项，需支持只生产模板所需五项。其余七项及 Utilities 的 ETL 依赖不进入本轮模板构建。

首轮不新建 GitHub AbpCore 或扩展仓。若公开交接受限，保留原私仓的唯一有效生产来源并固定版本，在独立工作区内完成构建。若多个产品长期依赖同一批受限扩展且原仓将退出维护，再提出私仓 `dusdong/abpzero.extensions` 的建仓需求，列明所接模块、调用方及回退成本。当前没有建仓前置条件。

### 4. 让真实宿主支持两种消费方式

- 以 `9483371` 为起点，移入 `17af9f8` 的 `scripts/pack-zero.py`、共享属性和按层引用，保留维护线的版本表、EF 实现和 Migrator 隔离校验。模板六层为 Core.Shared、Application.Shared、Core、EntityFrameworkCore、Application、Web.Core，包名前缀为 `Du.Abp.ZeroTemplate.`。
- 现有 Web.Host 无条件引用 Web.Core 工程和原版日志包。沿用 Migrator 的 `ZeroTemplateUsePackages`、`ZeroTemplateStack` 和精确版本参数，默认继续源码模式。Du 模式下 Host 引用 Web.Core 包，Migrator 引用 EntityFrameworkCore 包，两者使用匹配的 `Du.Abp.Castle.Log4Net` 和 `ZeroTemplate.Du.Vendor.props`。
- 复用经典仓 `nupkg/pack-zero-integrations.py` 从其固定的 `4ee958b9747dbff17030aa470a15750d5b513d2c` 构建八个集成包。区分历史集成包 `0.1.0-preview.2` 和 Plastic 扩展 `0.2.0-preview.2`。为新制五包、模板及选装工具指定同一个未使用的本机候选版本，贯穿构建属性、实际依赖和归档校验，不覆盖旧件。Du 基础包按 10.5.4 发行清单逐项锁定。
- 原厂两个组件按允许来源使用官方 `Abp.AspNetZeroCore` 与 `Abp.AspNetZeroCore.Web` 5.1.0 二进制。验证省略依赖选择文件的冲突反例和启用后的唯一提供方。真实入口各用新缓存、精确包源映射及独立发布目录，按[包消费规范](specs/zero-binary-consumption/spec.md)核对。
- Utilities 复用 `eng/pack.py --project` 分别选择 WebClient、WebService。使用显式批次和对应框架版本，独立验证不依赖模板和依赖 Application 的两条路径。

### 5. 真实后端验收

按[运行规范](specs/zero-template-runtime/spec.md)分别执行源码和 Du 两轮。记录各目录实际 SDK 与运行时，防止离开产品目录后失去 SDK 选择。模板新基线从运行环境读取 `ZERO_TOKEN_PASSPHRASE`，需要重编内联旧口令的消费方。历史密钥的轮换由实际环境维护者单独落实。两轮均用专用 SQL Server、Redis、回环地址、测试授权与合成身份。明确指定运行目录和覆盖配置，检查生效值，避免开发机用户配置或原有外部服务介入。

1. 空库首次安装仅用已核对的独立测试实例及受限账号执行常规 Migrator。已有宿主结构后，按维护线说明以 `--verify-isolated` 复验宿主及租户范围。该入口先读租户，不能直接用于无表空库。读回迁移历史、种子与测试标记，保存源码对照备份。
2. 从 Host 发布目录启动对应进程，设计时按需指定 `ABP_CONTENT_ROOT`。检查 Redis 写读及 Swagger 文档 `/swagger/v1/swagger.json`。用匿名会话和受限查询验证拒绝路径，再用租户账号调用 `/api/TokenAuth/Authenticate`。复查 `Session/GetCurrentLoginInformations` 和 `User/GetUsers`，用唯一 `Filter` 和数据库中的租户、用户标识核对结果。
3. 从源码对照备份另库恢复并复跑登录。分开记录两轮及恢复轮的进程、库标识、HTTP 结果与业务键。保留 `validation/binary-web` 做装配快测，禁止用它或 Plastic 宿主代替本项。

## Risks / Trade-offs

- [分支分叉或本地改动混入] → 从独立 Git 对象开始，先对账后切换。任何新增历史必须重新比对。
- [已迁入源码仍需要私有包] → 只报告已实测的依赖来源。公开安装结论须经无私有凭据的独立还原。
- [同名程序集或错误测试实例造成假通过] → 将包、发布文件、进程和业务结果关联到同一批次。缺失条件按失败或未执行记录。

## Migration Plan

按[开发任务](tasks.md)推进。1.1 核定输入后，主源迁移和本地开发可分开进行。

| 里程碑 | 前置任务 | 可交付结果 |
| --- | --- | --- |
| 首次运行 | 2.1、2.2 和第 3 组 | 在主仓内从源码启动模板，用真实租户查到指定用户 |
| 脱离旧源码消费 | 第 3、4 组完成后执行第 5 组 | 用 Du 包运行同一后端，具备源码对照恢复记录 |
| 选装工具 | 5.1 六包就绪后即可开展第 6 组 | 分别验证独立客户端和依赖模板的服务端，工具问题不阻断模板验收 |
| 新主源交付 | 两仓分别完成第 1 组，2.3 及各组件验收通过 | 第 7 组从新端干净复跑，给出公开和私有两条路径的独立结果 |

Git 切换失败时沿用原仓，切换后若已产生新提交则先保全并核对差异再恢复旧地址。组件回退选用上一套完整清单和对应私有包源，数据库回退只使用本轮独立恢复副本。新旧入口并存至验证完成，用户工作树和历史制品保持原样。

余下模块按[既有归属表](../../../../docs/maintenance/abpcore-zero-nuget-plan.md#34-个-abpcore-工程的归属)滚动交接。后续先由 Plastic 验证存储、日志、遥测等七项，再按实际消费项目决定消息、控制台和旧框架兼容项。主仓私有化与正式私有 gitlink 单独规划，不作为以上里程碑的依赖。
