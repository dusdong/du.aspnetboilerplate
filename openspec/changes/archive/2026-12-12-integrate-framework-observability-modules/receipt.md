# 框架可观测性本机验收

下文按当时输入记录各阶段结论。当前采用 P5b 子进程返修批次、P6 第二次返修后复验及 P7 两组恢复结果。[使用指南](../../../../docs/maintenance/framework-observability.md) · [交付状态](#p8b-固定组合与交付)

## P0 固定对照

2026-12-12，macOS arm64，.NET SDK 10.0.103。主仓 dc74a391、经典 gitlink 17724930、模板 a1f3c66b、AbpCore 8b8cef1b。保留经典仓未交付的 10.6 修改和 Plastic 04406571 / 977c6af6 的子仓偏差。私有证据以主仓下 `.private/runs/zero-aspire/ObsP0/` 为根，步骤、退出码、首错和复验见 `handoff.md`、`codes`。

- 1.1 的 24 份输入摘要全部相符。5ebc8296 仅在两个工程各增加一次条件导入。源码和两条旧包线的程序集标识及导出的公开签名一致。程序集字节、引用、依赖图和配置键分别留存于 `api/`。本项不确认许可和新包二进制兼容性。
- 1.2 用独立离线缓存和专用回环服务重新验证。模板源码 Abp 10.5.1 与原 19 包 Du.Abp 10.5.4 的七步均为 200、200、200、401、200、200、200。两线均加载 Log4Net，宿主和迁移器生成四份独立日志。包线宿主 199、迁移器 115 个归档均与原批一致。详见 `template.report`、`inputs2.log`、`du/verified-runtime.json`。
- Plastic 按历史后端 704cfbfe 和 P3 固定覆盖复跑 Original 10.5.0 / preview.1 与 Du 10.5.4 / preview.2。两线分别复核 27、35 个本地包，重新还原和构建，复用已验迁移器。真实宿主的七步、客户查询和两个模块加载摘要见 `plastic.report`、`plastic/<line>/host/receipt.json`。首次缺种子源文件的失败保留，补齐原输入后另起容器重验。本次范围不含完整产品回归、新模块切换、发布或部署。

## P1 来源与替代试验

2026-12-12，沿用 P0 主仓与六仓现场，macOS arm64、SDK 10.0.103。私有证据以同级 ObsP1 为根。[逐件记录和可接收清单](source-review.md)列明两模块均排除旧实现，仅准独立原型进入 P2。原版 10.5.0 依赖图用于本次本机调用，未验新包、Du 图或真实宿主。

- 2.1 重新核对 24 份 Git 对象摘要和两个工程条件导入，26 条均已登记。原始路径历史、作者对应、上游比对和包声明仅留本机。未把提交身份或匹配比例当作授权。
- 2.2 用 P0 源码构建的旧 DLL 编译调用程序，禁止网络运行。原程序仅替换两个 DLL 后重跑，另以新 DLL 重新编译运行。三线均通过。哈希见 hash4，断言见 check.py、check.log。Cecil 输出忽略引用行和顺序后公开及受保护成员相等，反射核对 53 项成员的顶层空值信息和 18 项织入、使用范围与扩展方法特性。编译器空值标记位置可不同，未宣称所有元数据一致。
- Serilog 验证默认属性名、关闭导出的配置调用、匿名中间件及退出清理。真实 SqlException 类型由测试本地构造，EF 使用 DbUpdateException 包裹它。原异常消息与内层标记共命中四次。新属性袋只保留类型与错误号或操作类别。未连数据库，未验证全部 sink 或异常管线。
- OpenTelemetry 验证关闭配置、探针启停、手动 Activity、三类 SLO 标签及织入的同步和 Task 返回值、异常与父上下文恢复。旧同步异常把消息写入跨度，旧异步失败在任务完成前计为成功。新实现删除消息、调用栈维度，任务完成后计数和结束跨度，四次调用两成功两失败。两模块合计合成标记从五次降到零。未覆盖 ValueTask、取消、Hangfire、开启导出和真实并发宿主。

## P2 独立工程与 Source 取件

2026-12-12，macOS arm64。仓库和 gitlink 沿用 P0，经典仓只从 17724930 的普通导出叠加本包新增输入，未带入原有八处 10.6 修改。经典 SDK 10.0.405，旧模板、旧十二项和换载程序使用 10.0.103。私有证据见同级 ObsP2 的 handoff.md、codes、graphs.json 和 archive.json。

- 3.1 逐件复核 P1 允许的八份实现，另建两个独立 net10.0 工程。经典仓入口为 `nupkg/build-observability.py`，见同目录 `observability.md`。三线分别用独立的公开包本机镜像还原构建，无私有源。分别比对原 DLL、程序集身份 1.0.0.0 和 Cecil 输出的公开及受保护签名，排除引用和排序差异后相同。Original 图再用旧 DLL 编译、替换重跑及重新编译通过，53 项顶层空值和 18 项特性相符。日志模块发现和调用通过，切面实测各产生一次跨度和计数。默认解决方案未引用新工程。
- 3.2 上游 10.5.1、原栈 10.5.0、Du 10.5.4（Web.Common 10.5.1）各跑单装两种及合装，九种组合通过。未知线和实际混入 Du.Abp 的 Source 还原图均被拒绝。模板 `scripts/observability_source.py` 核对子仓实际路径、提交、主仓 gitlink、项目及版本，从清单列出的十二份文件导出后还原、核图和构建。十一项测试通过。当前需显式 --candidate，以固定基线和逐件 SHA-256 验证未提交的本地输入。正式交付另需可取的提交、gitlink 和 committed 清单，详见模板 `docs/observability-source.md`。
- 旧模板 a1f3c66b 从同级 AbpCore 固定对象构建发布宿主和迁移器，项目数分别为 14 和 8，无新增经典仓前提。旧十二项 Original 及五扩展均按独立原入口制包成功，仅在隔离副本换用本机镜像。经典 Abp.sln Release 构建 116 个警告、零错误。首次离线镜像缺少两个已要求的 10.0.16 包，按原版本补齐后通过。
- 此轮无宿主接线和运行验收，未重跑原 19 包宿主、旧十二项 Du 或 Plastic 产品。新项目关闭制包，真实日志设施、导出与探针仍待实施。未移交生产，未核准发行。

## P3 本地日志

2026-12-12，macOS arm64。六仓基线与 P2 交接快照相同。经典仓 17724930 普通导出仅叠加两个可选项目和测试入口，SDK 10.0.405，换载程序 10.0.103。证据在 ObsP3 的 handoff.md、codes、graphs.json 和各阶段日志。未改模板运行逻辑。

- 4.1 原 Configure 返回值可忽略。单一 Castle 设施及宿主桥接各写标记一次，文件与控制台逐件比对。覆盖字典、共享日滚动文件、级别覆盖、关闭外发、重复设施和重复目标拒绝、第二文件配置错误后的独占重开、正常退出和两秒刷新超时。慢接收器故意触发一次超时后释放。Abp.Castle.Log4Net.Tests 两次各通过 1 项。真实 ABP 模块启动、约定解析中间件与认证前匿名路径在独立程序通过。
- 4.2 默认不记录身份。隔离的合成开关下用两租户、模拟者和匿名交错请求验证数字身份、路由模板、状态类别、异常退出、TraceId 与 SpanId。请求各处、作用域、原始模板、EF 包裹的 SqlException 及参数带合成标记，两个文件、控制台和内存模拟导出各 14 条，无标记，未传原异常。并发输出按内容和重数比对，不要求不同目标顺序一致。Source 禁网连跑五次通过。未访问数据库或真实接收端。
- 输出改为紧凑 JSON，未列入 EventNames 的业务模板归类，保留请求完成事件及数据库诊断字段，不透传旧 outputTemplate、SQL、异常消息和堆栈。详见经典仓 nupkg/observability.md。关闭时跳过旧 Seq，未验生产 Seq。真实 OTLP 协议、失败行为和接收端复查留待 P4，模板真实回退与请求留待后续。
- 三线各单装两种和合装共九组通过，原 DLL、仅换载和新编译三次调用通过，公开及受保护签名比对沿用 P2 口径。模板候选清单现为 14 份，取件复建及 11 项测试通过。未提交、制包或更改 gitlink。

## P4 追踪、指标和统一导出

2026-12-12，macOS arm64。六仓基线沿用 P0，修改前逐字比对 ObsP3/after.json。经典仓 17724930 普通导出叠加两工程与测试。SDK 10.0.405，旧调用换载用 10.0.103。本机证据在同级 ObsP4 的 handoff.md、codes、f.log、f、verify.log、graphs.json。OTLP 传输、过滤、业务指标和测试为本轮独立实现。两工程编译同一份内部配置源码，各自安装，模板 Source 清单增加对应输入。三线九组、程序集公开签名、预编译旧调用换载、模板取件和负例已复验。

- 5.1 两协议合计 19 个模式。回环 Kestrel 核实 HTTP/Protobuf 子目录加三个信号路径、gRPC 三个服务方法、双认证头、三项服务身份与实际内容。关闭时接收计数为零。两协议均有缺项与冲突校验、401、503、断连和慢响应验证，另验 gRPC 状态拒绝。每次故障每信号报告一次，API 和文件可用，慢响应退出约三秒。遥测失败不算送达。启用 OTLP 时拒绝同时配置 Seq，不启动真实生产组合。
- 5.2 独立测试宿主真实执行 SQL Server 2022 临时实例参数化 SELECT 和 Hangfire 内存存储作业，收到一条日志和七个跨度。逐项核对外层 HttpClient、服务端、手动跨度、SQL 及再次出站和内层请求父链，作业跨度单独核对。异常、查询串、SQL 注释与参数、请求头、作业参数和自定义标签合成标记未进入接收数据或文件。含事件或链接的跨度整体丢弃。切面实测延迟 Task 失败、ValueTask 取消和 ValueTask<T> 成功。
- 5.3 探针关闭时总请求 0 → 2 → 6，业务计数和耗时样本均为 0 → 2 → 2。后四次为三次健康轮询和一次静态请求。两协议均测到客户端耗时、连接、Kestrel 活动连接、GC、工作集和线程池。显式开启探针另验。字段、接线与重跑见经典仓 nupkg/observability.md。
- 范围限于独立测试宿主，未启动 Plastic 或模板，未核验真实生产队列、外部 TLS、真实登录、三种 Dashboard 及新包。基础客户端指标含 OTLP 传输，不用它推算业务量。后续仍须验证产品接线、编排认证来源和对应请求。

## P5a 本机实包（6.1）

2026-12-12，macOS arm64。主仓 dc74a391，经典基线 17724930b205d27ae6ef86a69da29a01635f2ceb 普通导出叠加审查后的候选，非已提交模块。模板 a1f3c66b 候选清单与制包项目输入逐件匹配，12 项测试与取件复建通过，未改模板。制包和空缓存消费用 SDK 10.0.405，旧程序换载用 10.0.103。入口见经典仓 nupkg/observability.md。私有 ObsP5a/a/{Du,Original}/feed 保存实物，同层 manifest.json、nupkg/inputs.json 登记所有包、符号、DLL、PDB 与输入摘要。下列均为 SHA256。

| 批号 | 包 | nupkg | 实载 DLL |
| --- | --- | --- | --- |
| 0.2.0-preview.obs1 | Du.Abp.OpenTelemetry | 427145800237c6901464aeea993c552e84467405fcba78ae7399347c8ff773af | 7fe02c40b6c281187f2b23cd42694a84ca937f63367f7fda5750457344d74e1e |
| 0.2.0-preview.obs1 | Du.Abp.Serilog | 7c17865ad34222100cb9dfd52814d76848ddcc6384bc5ec3393adc1afa06a6fb | 2d7e33f57e6453392f373b7b59f44bc9515ad8f08cf0042c0f26e6f0285fd029 |
| 0.2.0-preview.obs1orig | Du.Abp.OpenTelemetry | 5568dea5e69c4b86a35c99485ded20a69b5df0141f90d21da7af68747fa4a707 | 9326670144e86737f6255ff49bf32d9e7495c6936807d1da31e77d69a295862c |
| 0.2.0-preview.obs1orig | Du.Abp.Serilog | 1cc965a96a922e9dc8a3c60e1eddf5067fd5b7191a19102144a31c8b07d21811 | 3dafc77df95c4cda461a5439c4120c52e882bdc05b7ee2b4e162f4302a7d1c94 |

- 本机缓存与既有私有目录未发现占用。Du 预留同批五扩展、六层，八集成沿用 0.1.0-preview.2。Original 单独固定 Abp 系列 [10.5.0]，较旧下限收紧，两个单装图除新增包外与 P0 的 81、63 项内容哈希相同。Du 固定 10.5.4，Web.Common 10.5.1。四个制包图同 P4。两线各单装、合装独立消费包数 82、64、100。首轮归档 SHA512 比对误用 NuGet 内容哈希，改分核 .sha512 和 .nupkg.metadata 后通过，见 seal.log、seal2.log。旧 nuspec 下限首比失败，复验只允许上述精确依赖差异，见 confirm.log、confirm2.log。
- 两线各自验证缺件和跨线混包还原失败，旧调用预编译换载、重编译、公开与受保护签名比对、真实异步织入通过。程序集均 1.0.0.0。旧 19 包、Plastic 双线四份旧包及各 268 项图核对见 historical.json 和 seal2.log。未启动产品或模板宿主。
- 阻断公开发行。仅内部验证条款，依赖许可及通知索引见 b 下各 inventory.json。预发布 OpenTelemetry.Instrumentation.Hangfire 1.17.0-beta.1 声明 Apache-2.0，独立图引入 Hangfire.Core 1.7.0，含多种许可选择及 NOTICES，须按实际分发复核。P0 Plastic 使用 1.8.24，须另验。离线未审计漏洞。符号 GUID 和文档校验和通过，织入后 OpenTelemetry DLL 的 CodeView 含本机 PDB 路径，未建立可公开 Source Link，未核准发行、提交、推送或切换生产。

## P5b 模板接线与纯包验证（6.2–6.4）

2026-12-12，macOS arm64、SDK 10.0.103，经典工程另按自身 global.json 使用 10.0.405。模板以 a1f3c66b 加 8971 件导出清单验证，未形成新提交。经典取件采用 17724930 加已审摘要，原 AbpCore 五项源码用 8b8cef1b，制包用 5ebc8296。原 19 件逐件比对通过，重验原发布图 199/115 项。新批 0.2.0-preview.obs1 复用 P5a 两件、同版本五扩展和六层、固定八集成。新旧供给清单 SHA256 分别为 eac7d6fd12c94a1500d4b7be71d6fe269c57a08e0ae42d7206da9aeadf945559、a2ad9b7ae8b8747d14d72a08afed3486aaeb45346004f59529cf99d939e6a61f。

- 在普通导出目录执行模板 scripts/observability_source.py --candidate，按 Source 独立还原，Debug 构建 AppHost 校验两工程来源、文件与上游 10.5.1。宿主 16 工程、迁移器 8 工程。Web.Host 使用一个 Castle 设施，认证后加入请求作用域。AppHost 对项目和可执行文件绑定本轮 Dashboard 动态回环 gRPC 与认证，LocalWeb 核验后交同一快照。独立副本显式 Log4Net 且关闭导出，迁移、七步及原日志文件通过。
- 分别以空缓存执行 pack-zero、publish-zero、verify-zero 和 test-zero-consumer。公开依赖取本机镜像，按精确映射使用私有源。无库源码双入口的 assets、deps、来源与字节通过，宿主 221 包含本机 21，迁移器 115 包含本机 10。隔离 Source 与 Du 各跑真实迁移、七步及 PID 核对，Du 宿主与迁移进程实装核对 33/21，新增两件只在宿主。合成用户、租户及请求 TraceId 见本地结构化日志。未以日志文件或资源健康替代 Dashboard 验收。
- 首次编译 CS0433 改用扩展调用后通过。反例夹具首次因镜像缺项而未命中预期版本，补齐已验 NuGet 签名的原依赖后通过。错源、缺包、摘要替换、混用、重复 DLL、残留项目、错误实例和目标、缺认证及独立配置冲突均拒绝。私有证据 ObsP5b 下的 handoff.md、codes、inputs.json、audit.log 和双入口回执记录命令、实际路径及复验范围。未升级依赖、发布、部署或交付新提交，三组 Dashboard、Rider 和完整恢复另验。

### P5b 主工作树与日志释放复核

2026-12-12 补验。下述复核版替代前段模板候选发布，原 21 份归档及旧 19 包对照未变。模板 a1f3c66b 加 8974 件本地输入，清单摘要 b1842b71172e29b3b13c2fc7b58c64f71b3137297cecceec988a955dac635a20。主工作树内从模板根目录直接运行 `dotnet build AbpZeroTemplate.AppHost -c Debug`，SDK 11.0.100，目标 net10.0。源码模式强制定位协调仓经典子模块，核对 gitlink、HEAD、白名单和上游 10.5.1。未引用 10.6 变更。主树 Source 16/8 工程、独立导出构建、14 个取件检查及错误覆盖拒绝通过。主树 AppHost 对 Source 及重新独立发布的 Du 均完成隔离迁移、七步、SQL 和 Redis、两模块装载与合成身份日志核验。Du SDK 10.0.103，两入口 221/115 包摘要与上一轮一致，实装核对 33/21。

真实宿主在正常退出及 Kestrel 端口冲突后均能在进程内独占重开日志。原候选缺少 wwwroot 时，Castle 已注册而 AddAbp 尚未返回，ArgumentNullException 后独占重开报 IOException。补齐此阶段的释放，沿用模块限时刷新，保留启动原异常。复验正常停止、端口冲突、缺少 wwwroot、显式 Log4Net 关闭导出均通过。证据位于私有 ObsP5b/review，含 main-graph.json、source.log、du.log、old.log、new.log、check2.log、rollback.log、audit2.log。主仓与子仓仍未提交，未操作 Rider 或验收 Dashboard。

## P6 首轮隔离与调试阻塞

2026-12-12，macOS ARM64、SDK 11.0.100、net10.0，沿用 P5b 复核版。隔离 Source 与隔离 Du 各自新建 SQL Server 和 Redis，准备与迁移均退出 0，53 项迁移清单一致。七步 HTTP 均为 200、200、200、401、200、200、200，SQL 核实租户 1 的合成用户 3，Redis 4 读回 123。错宿主 PID、Du 错摘要及错路径均被拒绝。两入口进程、监听、容器、卷和实例目录均已回收。

两种隔离模式在本轮 Dashboard 中，成功登录和授权查询各有唯一完成日志，TraceId 和 SpanId 对应服务端跨度，分别有 14 和 13 个 SQL 直接子跨度。未发现合成用户名、口令、令牌前缀或 SQL 查询正文。新实例初始没有业务序列，七步后请求累计值与耗时样本数均为 5，单独四次健康轮询后仍为 5。脱敏追踪和计数见私有 ObsP6 的 src2.log、du.log，清理见 clean2。

Rider 2026.3.1 以 AppHost 的 http 配置 Debug 时，在创建开发实例前因遥测配置检查退出。复测确认动态监听配置符合要求，IDE 另行注入回环 OTLP 端点和 gRPC 协议。开发源码断点、数据保留及三组完整 Dashboard 验收仍待复验。

### P5b Rider 启动冲突返修

2026-12-12，按上段两次调试观测，在创建 AppHost builder 之前仅为附加调试器的 Development/Source 识别并移除已确认的 IDE 附加设置。不会使用 IDE 的额外导出地址。仍要求本轮动态监听、Dashboard 端点引用和认证。未改动 Web.Host 或 Du 发布输入。

SDK 11.0.100 下主工作树 Debug 构建、13 组合成清理检查、6 组无调试器冲突拒绝、实际 Du 子进程配置拒绝和非 IDE 的隔离 Source 迁移及七步通过。私有证据见 ObsP5b/rider 的 direct.log、tests.log、source.log、audit.log，原复核版 Du 的 28 件摘要及批次指纹复核通过。仅验证启动边界与非 IDE 运行，真实调试和 Dashboard 验收仍由 P6 执行。

### P5b Rider 子进程端点返修

2026-12-12，P6 首次返修复测已进入开发编排。Web.Host 收到与 IDE 注入给 AppHost 相同的回环地址，未通过预期目标摘要。现仅在已识别的开发源码调试上下文将 IDE 端点与运行标识的组合摘要纳入受校验计划，另传本轮 Dashboard 根地址。子进程须为已附加调试器的开发源码 Debug 实例，且仅在覆盖完全匹配时恢复，仍按本轮认证、地址、协议、实例、服务与摘要检查。其他覆盖拒绝。

主树 SDK 11.0.100 完成 Debug 构建和隔离 Source 七步；SDK 10.0.103 在新目录重新发布 Du 双入口并完成隔离七步。原 21 件包与还原的 221/115 项归档摘要未变，实装核对 33/21。当前候选采用私有 ObsP5b/rider-child/runs/batch，模板输入 8976 件，清单摘要 24d5fd1bc96f535ea28c9551f1165df22c874b5da36ea4105f9be92c1c74d5bc。见 tests.log、extra.log、source.log、du.log、audit.log。模拟注入及拒绝用例通过，未操作 IDE 或开发实例。真实 Rider、重启及 Dashboard 留待 P6 复验。

## P6 第二次返修后复验

2026-12-12，macOS ARM64、SDK 11.0.100、net10.0、Rider 2026.3.1。复用第一次返修复测的专属开发实例，确认 IDE 覆盖与计划指纹匹配，独立核对本轮 Dashboard 目标和认证摘要。Rider Debug 自动启动 Migrator 和 Web.Host，在 Web.Host 64327 先命中 Authenticate 160:9，再命中 GetUsers 115:9。实装路径、源码校验值、PE 与 Portable PDB 标识、序列点、绑定和两次暂停与继续已核对。七步均符合预期。

停止调试后仍以 Development/Source 和同一开发实例启动，进程改为 40987。原合成账号重新登录并查到原用户，数据库 GUID、租户 1、用户 10002 与记录计数一致。开发 Dashboard 信号在此次重启后采集。已还原临时启动配置和 IDE 断点，关停本轮资源，按归属核验并移除专用卷和实例目录。私有 ObsP6/final 中见 confirm.log、symbols、events、auth、users、dev.log 和 reset。

隔离 Source 和隔离 Du 已按返修后的 Web.Host 重新验收。Du 采用 ObsP5b/rider-child 的 21 包新发布物，核对 28 件摘要与批次指纹。Web.Host 87629 和 Migrator 86625 实装分别为 33、21 项，核对 221 和 115 个还原包。两组均完成新建数据库、53 项迁移、SQL 租户与用户核对、Redis 4 读回 123，七步响应为 200、200、200、401、200、200、200。错宿主 PID、Du 错批路径与摘要均被拒绝。

三组 Dashboard 中，成功登录和授权查询各有唯一完成事件，TraceId 与 SpanId 均和对应服务端跨度一致。每组登录有 14 个 SQL 直接子跨度，查询有 13 个。检查未见合成用户名、口令、Bearer 或 JWT 特征、连接串或查询正文。System.Runtime 出现时业务序列尚未产生，七步后 abp.http.requests 和 abp.http.duration 样本数均为 5，单独四次健康轮询后仍为 5。三组进程、端口、容器、卷、目录均已核对回收。可在私有 ObsP6/final 下按 audit 的六个 TraceId 复核 dev.log、src.log、du.log 中的父标识及三次计数，另见本批实装记录与回执、clean 和 ide-clean。

## P7a Plastic 双线兼容与切回

2026-12-12，macOS arm64、SDK 10.0.103。私有证据见 `ObsP7a/handoff.md`。消费输入沿用 P0 的历史后端 704cfbfe 及 P3/pinned-sdk 逐线覆盖。当前聚合仓 04406571、后端 977c6af6 只核对入口和配置，保留子仓偏差。当前和历史 Startup 与配置文件摘要相同。聚合仓 `pwsh -NoProfile -File scripts/run-plastic-crm-apphost.ps1 -ValidateOnly` 仅确认入口，未启动 AppHost。

| 本机候选 | 仅替换 Du.Abp.Serilog、Du.Abp.OpenTelemetry | 切回 | 新版 HTTP 日志 / 追踪 / 指标记录 | 旧版同三类 |
| --- | --- | --- | --- | --- |
| Original 10.5.0 | 0.2.0-preview.obs1orig | 0.2.0-preview.1 | 438 / 44 / 93 | 238 / 30 / 12 |
| Du 10.5.4 | 0.2.0-preview.obs1 | 0.2.0-preview.2 | 438 / 44 / 124 | 238 / 30 / 12 |

- 使用 P5a 实包，Original、Du 各自从 27、35 件独立本地源及只读镜像还原。对比四份资产图，Host 268 包仅两件变化，三个测试图无包变化。Du.Abp 包版本 10.5.4，实际 Abp.dll 程序集版本 10.5.1.0。两模块新旧程序集版本均为 1.0.0.0，按 SHA256 区分。每线 258 快测通过。专用 SQL Server 2022、Redis 环境下 IntegrationTests 各 109 项，106 通过、3 跳过，另启专用 MinIO 补跑其中 1 项通过。其余 SQL Server 2012 克隆和目标 Hangfire Redis 未验。本机产品脚本生成 win-x64 ZIP，检查部署占位、deps 及 47 件 DLL 的归档、构建和发布字节。未在 Windows 部署或运行。
- Host 沿用 AbpSerilogModule、SerilogConfigurer.Configure、AddOpenTelemetrySetup 和原中间件顺序，无 ServiceDefaults。仅用开发合成配置和文件目标，按原 IsEnabled、Service、Otlp 键和 Metrics:Source 接入带临时认证的回环 HTTP/Protobuf，未开探针或使用生产 Seq。接收端校验三种路径、头及服务名，新版同时校验版本和实例。表内为一次采样，计数随时序变化。旧日志资源仅显式设置服务名，新日志采用受限字段。单独开启合成身份的副本核对六条完成事件，原位置均无用户。仅将中间件移到认证、JWT 与可选验证之后、授权之前，前三个匿名或登录请求仍无用户，后三个已认证请求才有用户。产品原件、发布输入均保持原位置。
- 在另一独立缓存按原清单和版本重建旧 Host。逐线由候选迁移和写入合成客户联系人后停止，旧 Host 直连同一专用实例，不再建表或插入。两次 API 均读到原记录，核对业务键、53 条迁移及版本摘要、2 个种子用户和两 DLL 的实际装载。见各线 `new`、`old` 下的 `chain.json` 和运行回执。首次 Original 旧线取证输出目录与脚本同名，改名后重验通过。Du 首次集成执行器与 Host 同秒创建结果目录冲突，另起独立目录重跑。此处仅覆盖 Plastic，模板第三库恢复另验。

## P7b 模板独立发布和回退

2026-12-12，macOS ARM64，SDK 10.0.103，.NET 和 ASP.NET Core 10.0.16，SQL Server 2022 Developer 16.0.4236.2，Redis 7.4 Alpine。私有证据 `zero-aspire/ObsP7b` 下的 tree、input.sha、new、old、backups 和 audit.log。以下均为本机合成库。

- 从模板 a1f3c66b 加受审差异导出本地树 `007922b1ff7aeeb631b190b333770957fdab5152`，该树只代表当次构建输入。AbpCore 8b8cef1b 五工程及经典 17724930 工作树白名单两个工程，Source 的 Host 16 工程 198 包，Migrator 8 工程 108 包。复核 P5b rider-child 的 28 项、绝对路径指纹及 21 包，核对原批还原图与独立运行副本的字节，Du 两入口 221 和 115 包。原件未改。
- 独立 source、du、recovery 宿主 PID 31510、34291、36926。两次首装与重复迁移均成功，缺参数、错实例、错库及未授权租户均拒绝。两库压缩备份均通过校验，源码备份恢复到第三实例。三次宿主各自然加载 34 项，含两新模块，迁移器 21 项。默认 Log4Net 文件有写入，未在这些进程启用导出。
- 另从原模板提交及原清单、配置和空缓存重建。源码为 14 工程 178 包及 8 工程 108 包，旧 19 包组合为 199 和 115 包，逐项比对 P0 归档。用新增回退入口分别将新版源码和 Du 两份备份恢复到第四、第五实例，旧迁移器复验均通过，旧宿主 PID 39835、41855 各加载 32 项，未加载新增模块，Log4Net 文件均有写入。旧验证器未记录 deps 摘要，首次汇总失败，改用新版核验同一批旧发布物和装载记录，原字段逐项一致。
- 五轮均通过三项健康、Redis 库 4 读回 123、Swagger 275 路径和七步 200/200/200/401/200/200/200。按备份逐一比对 53 条迁移、租户 1、两个管理员、合成用户 3 和原用户名，登录及唯一授权查询与 SQL 一致。10 个临时容器均已回收。14 项取件、3 项导出与项目图、4 项回退测试和 6 个真实 Du 拒绝场景通过。Plastic 回退见 P7a。未验证生产数据、其他平台、远端交付或公开放行。

## P8a 交付前复核

2026-12-12，macOS ARM64。仅复核本机候选，未重新构建或启动宿主。私有证据见同级 ObsP8a 的 handoff.md、逐仓 SHA256 和六仓快照。

- **源码与制包**。两模块均排除未经授权的原件。新版唯一维护和生产来源分列于[归属表](../../../../docs/maintenance/framework-observability.md#由谁维护)。比对 P5a 两线工程、制包输入、四个 nupkg 和四个符号包，以及模板锁定的两个 Du 包。复核 P0 原 19 包、P5b rider-child 的 28 项及绝对目录指纹。P7b 新包报告与该批逐字一致。P6、P7 后增补的说明、验证脚本和测试不构成已交付版本。
- **复验**。模板取件 14 项、源码导出 3 项、回退 4 项通过。首次直接用主树验证离线镜像批次，因期望 nuget.org 提前拒绝。改用该批已记录镜像来源的验证副本，六项拒绝测试通过。未更改正式源或已验包。主树及干净主仓 HEAD 仅叠加本变更文档与 OpenSpec 后分别严格通过 22 和 21 项。
- **9.1 待办**。主仓 dc74a391 仍记录经典仓 17724930，私有模板固定 a1f3c66b，源码清单仍为 candidate。旧基线相符，尚无包含本轮变更的可取提交。获授权后须分别验证经典子仓及私有模板的新提交可取，按新提交重核取件、摘要、批次和消费，切换 committed，更新协调仓固定组合并用 git ls-tree 核实实际 gitlink。保留旧版取件和恢复路径。未获 Git 交付、私有原件公开接收或发包授权。P5a 的预发布依赖、许可和符号限制及 P7 的平台与环境例外仍适用。

## P8b 固定组合与交付

2026-12-12，macOS ARM64。主仓 `47f7fd6d20ee4ba4eb2055bfc9c0cfd35d660026` 固定以下组合。上文 P8a 的待办已在该组合复核。

- 经典仓 dev `161aa6d1e7571c53e266f5e023b75fd26cf33ceb` 接收独立实现。Abp.Serilog 和 Abp.OpenTelemetry 分别只在经典仓同名工程维护，旧版取件及恢复见[逐项归属](../../../../docs/maintenance/framework-observability.md#由谁维护)。不接收原私有实现。
- 私有模板 master `1c24e41b56b5c8c5dec4cad20a29ba6c478b93e4` 清单的 classic 与主仓 gitlink 相同，模式 committed。依次按 GitHub 指定来源独立浅取两仓及主仓，核对远端引用、导出文件与 `git ls-tree HEAD aspnetboilerplate`。其余五个 gitlink 未变。回退取主仓 dc74a391、模板 a1f3c66b 和经典仓 17724930，按 P7b 恢复。
- 在主仓运行 `python3 -B eng/zero_workspace.py` 复核现有检出，初始化测试 8 项通过。模板按[源码指南](../../../../docs/maintenance/zero-workspace.md#候选独立发布与回退)用本机镜像复验。独立取件两个工程 Release 构建通过，取件、导出和回退测试分别通过 15、3 和 4 项，含提交内容不符拒绝。SDK 10.0.103 下以真实模板提交和经典提交在新目录运行 build-source.py，Web.Host 为 16 工程、198 包，Migrator 为 8 工程、108 包。只有前者发布两个新 DLL。
- 两线 P5a 制包输入逐件与经典仓远端导出相同，沿用原始归档和版本。SDK 10.0.405 用新提交的 verify-observability.py 在空缓存分别合装。首次镜像缺 Du.Abp.AspNetCore 和 Du.Abp，NU1101。补齐已验消费缓存中的固定底座与 Web.Common 后，两线均通过。模板保留 P5b 子进程返修批次的 21 包、28 件摘要和原目录指纹，复核通过，原镜像验证副本的六项拒绝通过。模板宿主输入相同，差异限于清单、文档和验收脚本。未重新制包、签发或把历史产物记为新构建。
- 私有证据 ObsP8b 下的 ship、pre、consume、retry、preM、post、build、check 和对应日志记录命令、输入、首错与复验。临时核查脚本首次构造路径类型错误，修正后通过。有效复验均退出 0。该组合的主工作树与远端普通导出运行 `openspec-cn validate --all --strict --no-interactive` 分别通过 22 和 21 项。沿用 P6、P7 的运行证据，本步未重跑 Rider、服务、数据库恢复或 Plastic，未扩展平台范围。源码已交付，本机候选仍受 P5a 许可、预发布依赖及符号路径限制，未授权公开发包，未部署。
