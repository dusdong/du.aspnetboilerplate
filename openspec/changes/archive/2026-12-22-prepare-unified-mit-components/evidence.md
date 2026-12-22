# Mit14 二十七件本机验收

2026-12-21，macOS ARM64，SDK 10.0.405，.NET 10.0.16，net10.0。十四件增量与冻结十三件的本地组合通过独立复核。新增件未签后发行，未改变默认组合或已发版本。下列结论限本批输入与实测入口。

## 原件与复验

| 清单 | SHA-256 |
| --- | --- |
| [基础十三件](../2026-12-22-prepare-unified-mit-foundation/evidence.md) | `81022c5cd4f17ca42d84f0c561698ff12a8a8160ac3642a7b598d7f2970dd218` |
| [八集成与两观测](../../../../aspnetboilerplate/nupkg/README.integrations.md) | `48671c6d598154c5c3976d461ee9aa2d39db2f77444b6a120720d4e6321bb661` |
| [四扩展](../../../../aspnetboilerplate/nupkg/README.unified-extensions.md) | `56852b747f2848acf53718f84c2ecdede6f45fef9239b4828ccead4f4e27f6d2` |
| 二十七件 index.json | `b6399ef91c98bf17c0c5c7a09f36f7e0c23934a4fc990a316c869813b2abd01f` |
| 离线外部归档清单，237 件 | `c4c04ab8689f70e7fe6a9603db2cac2c08fa4fa261f74f83c2e61b5d1b8a5e6b` |
| 组合实际外部归档清单，177 件 | `ca35730fd77160059c744173c4aecddead10fee1e5678327d1c84b10dae22ea2` |

两组新增件均为 `0.2.0-preview.unified.20261221.2`。首号集成预检遗漏观测 FrameworkReference，Serilog 图不符。扩展首号在首件发现 Source Link 缺少显式空映射。分别修正预检、使用本地空映射后换号重制，原件保留。独立核对实际源码和差异、构建配置、工具、外部归档及计划，复核 27 对主包与符号、40 条精确内部边、DLL 与 PDB 调试标识、1,238 份嵌入文档、路径及新增 XML 与许可，观测保留原条款。

经典仓提交 `1540bf19c4e748ddb0a1ca3607a1af71739db3f2` 仅为基点。复验适配器时从该提交取回 `nupkg/pack_integrations.py`，SHA-256 为 `8480cc82629c21a3b8d68c83b30b05fe916e131d6792b5bf3f8a750a06d63fe4`。独立目录按原计划逐件匹配 26 份源码、6 份工具及生产清单。首次用当前工具对照发现摘要不同。新增十件须另按新计划取工作树脚本 `cfa815189d9efb05a9fbcdbd46e576682b87b98e88819df068a49a4f44588aa9`。两版导入的 checked 函数语法树相同，仍须按代次取全文件，缺件即停止。

十三件未重制。签后 Du.AutoMapper 14.0.2、集合及适配器归档和 DLL 与原锁一致，复用基础批的许可、签名和 GHSA-rvv3-g6hj-g44x、GHSA-6vhm-j9h7-f9gh、GHSA-gpwp-5797-mjff 回补及行为证据，限[原补丁条件](../../../../docs/compatibility/automapper.md)。低栈沿用 IL、异常注入及恢复结果，未观察真实 CLR 低栈。新图复核引用、实载摘要、集合按键增删改和 #4604 的 MapAtRuntime 可空整数转换（1 与 null）。

## 版本与公告

按 2026-12-21 NuGet 版本与实际目标选兼容稳定版。公告采用截至 2026-12-20 21:24:08 UTC 的 NuGet 快照，以 SDK NuGet.Versioning 核对最低消费图、最终源码与工具图、十四单根及完整组合。相同平台与版本的共享框架沿用基础批 192 个区间核验，并在本批核对四项共享框架身份。最终所核图无匹配，仅代表上述时点和范围。

- Hangfire.Core 1.8.24 升至 1.8.25，SqlSugarCore 5.1.4.216 升至 5.1.4.222，自身将 MySqlConnector 下限从 2.2.5 提至 2.6.2，两个可达单根均避开 GHSA-473q-m89c-ghf8。未给应用增加直引。3.0.0 正向 ApiCompat 通过，首次驱动因预期失败而误报，修正后通过。无直接 API 需求，未强升传递主版。
- 初始五个根的 Microsoft.Bcl.Cryptography 10.0.2 或 10.0.15 命中 GHSA-jhxf-6qff-p2jg。两观测及 ZeroCore.OpenIddict 直接约束 11.0.1，五个根均验证 net10.0 编译及运行资产。源码测试继承的 Microsoft.Build.Tasks.Git 8.0.0 命中 GHSA-23fw-v26w-5fgq，更新对应 SourceLink 工具到 11.0.101 后复核。
- EF Core 11.0.1 仅 net11.0，保留 10.0.16。MailKit 5.1.1 出现四处 CS1503，MimeKit 元包不再提供原 DLL，旧调用方换用 MimeKit.Core 后 FileNotFoundException，取 4 系 4.18.2。OpenTelemetry.Instrumentation.Hangfire 无稳定版，实际加载 1.22.0-beta.1。保留既有裁剪、平台和过时 API 警告。

## 分入口结果

1. 十件完成普通、默认统一 16/13 与显式 Mit14 共 30 次工程求值，前两者仅核隔离。四扩展另核默认统一还原仍选旧 Hangfire 与 SqlSugar。普通 Extension 核原引擎，另三件只核有效求值。旧研究线未整批重制。集成制包工具 9/9、消费工具 37/37，首次指定错误缓存被拒，改用实际缓存后十三件复读通过，少一根拒绝。
2. 十四件的源码和制包输出分别对照同目标旧件，含参数名严格 ApiCompat、程序集身份、公开成员与资源通过，独立复核实包 14/14。签后 10.6、10.5 基础批无对应十四件同目标基线。Extension 直接使用转换器、映射表达式和注册，无 16 专属构造，同源码重编成功。旧直接引擎调用方原图成功，换图找不到 AutoMapper 16.0.0.0，回切成功。另三份旧调用 DLL 保持摘要，集成、SQLite 设置与扩展组合原图、换图、回退及新二十七件换图均通过。
3. 工程与实包分别验证令牌往返、EF 表名、认证分支、邮件 MIME、LDAP 设置、作业捕获、Redis 序列化、HTML 清理及两观测模块。OpenTelemetry、Serilog、Both 单装隔离、合装无重复，慢接收器刷新超时后清理通过。另启用并释放 TracerProvider。四扩展两种入口验证配置转换与更新、MVC 异常、SQLite 回滚、控制器注册。按 Extension、Web.Extension、SqlSugar、Infrastructure 顺序，实包单根可达 6、9、7、12 件，实载 4、4、3、8 件。映射 6/6、Hangfire 7/7。
4. 制包镜像缺纯消费依赖，首轮 NU1101、NU1102，补齐 11 件再补 System.IO.Hashing 10.0.16 消除 NU1603。源码聚合改用具备资源目标的 csproj，按资产类型及真实路径纠正将观测工程误认成包的判据。独立复读十四份空缓存单根结果，校正早期镜像和日志路径并核归档一致。另从空缓存以 13 个直接根还原 204 件，无工程。按[角色命令](../../../../docs/maintenance/unified-framework-source.md#mit14-组件组合校验)核源、assets、缓存、nuspec、deps、输出及加载路径和摘要。组合实调十件及映射场景，显式补载前已装入 15 件，补载后 27 件均仅在 Default 出现一次。补载不计调用。
5. 组合十项反例覆盖错源、工程、范围、错版、缺件、额外边、第三方夹带、冻结归档、符号摘要与混版。另拒绝独立篡改的适配器依赖、错配 PDB 和第二上下文加载 Abp.dll，恢复原图后新进程通过。

上述二十七件组合未验远端信号接收、外部数据库服务、真实后台作业、邮件发送、LDAP 或 Redis 服务及其他平台。未据本次组件验收判定完整应用迁移、回切或发行。

## Web SDK 裁剪复验

2026-12-21，保持原二十七件和直接根不变，仅将通用消费工程改为 `Microsoft.NET.Sdk.Web`。冷还原 188 件，构建和运行通过，实载 27 件。旧校验器误拒签后引擎的 Options 传递边缺失。原校验器副本首次缺少导入模块，补齐原依赖搜索路径后复现误拒。未重新制包或更改冻结清单。

| 发行仓文件 | 原验收 SHA-256 | 裁剪复验 SHA-256 |
| --- | --- | --- |
| [校验器](../../../../eng/verify_unified_consumer.py) | `7e370feea229db6a2f1cb001465707ca5996c708595414fa68e857f3c1e9e7d3` | `22b45fe65cc8786da9c774803ba8a6aff2cb6d7855e394f1553a170dc0253c87` |
| [测试](../../../../eng/tests/test_unified_consumer.py) | `4d12424be1525c9008026a80e5a270600ad86950cda7c2b30f46e8fa2539458c` | `0aa2f6ac3392e6e9b4810c8e48388cc98015ceb22e85347b77f5f95350a25b45` |

使用原工具复核历史记录，另以新工具复验。只有 `role --foundation` 检查本批 Du.AutoMapper 的 Microsoft.Extensions.Options 8.0.0 边在还原图中缺失时适用以下条件，全部成立才接受。原 nuspec、受控精确边和其他外部边仍逐项校验。

1. net10.0 工程引用 Microsoft.AspNetCore.App，`privateAssets` 为 `none`，`packagesToPrune` 中 Options 范围精确为 `(,10.0.32767]`。按 assets 中的 projectPath 在同目录对应工程的 `.nuget.dgspec.json` 中取同路径项目段，须与 assets 的 project 完全相等。
2. 冻结 Du.Abp 清单和实际还原图均直接保留 Options 11.0.1。编译和运行均仅取该包的 `lib/net10.0/Microsoft.Extensions.Options.dll`，无 runtimeTargets，无其他包在三类资产中重复提供。
3. 缓存来源须属于该工程还原源，assets 与缓存登记的 NuGet 内容哈希均匹配工具固定值，归档 SHA-256 为 `6dccdd4a64797cb4a5c15b88c0005f5fdd982199b7c59aec054c47355b6e5ba4`，包内、解压和输出 DLL 摘要一致。另须独立核准输入、来源及生产记录，不能用自制还原文件相互印证。

工具测试 38/38。复读原十三件、十四个单根与常规 204 件图通过，少根拒绝。独立复核 188 件 Web 图与常规图的受控角色一致。十二项反例均拒绝，覆盖缺框架、伪造范围、缺规格、缺保留边、外部边错值、其他外部边缺失、内部缺边、缺编译资产、重复提供及归档、解压、输出漂移。另独立验证破坏输出、移除还原规格或裁剪声明均失败，恢复后通过。

Web 图公告核查无匹配。复查 NuGet 索引时，增量页时间更新至 2026-12-21T03:24:11Z，地址变化使索引比较不等，基础和增量两页正文与前述快照逐字一致。

## 独立 Redis 验证

另以本机临时 Redis 7.4-alpine 验证 StackExchange.Redis 3.6.0、Hangfire.Core 1.8.25 和 Hangfire.Redis.StackExchange 1.14.0。键读写、入队、读取 Enqueued 状态、分布式锁和删除通过，临时实例已移除。此项只覆盖三件第三方包的独立调用，不证明二十七件组合或应用启用了 Redis，也未验证后台执行。

## 三库扩展新批

2026-12-21，同平台独立复核通过。上文为四扩展尾号 .2 的首批。新索引 SHA-256 为 `840a4a363ed25f43710bad98b58506791ef91e6306d9fae20e61732a7590e032`，仅四扩展重制为 `0.2.0-preview.unified.20261221.3`，其余二十三对沿用原字节。核对 27 对归档、40 条内部边及 1,238 份符号文档。观测来源和共享设置已核，原评估条款继续适用。CommonHelper 保留现有 19 项公开方法，移交记录和相似代码不足以判定更早来源。用途复核限相应自研部分，不构成整批生产或发行许可。

### 依赖与兼容

- 制备日 NuGet 稳定版仍为 5.1.4.222。按[扩展说明](../../../../aspnetboilerplate/nupkg/README.unified-extensions.md)将显式 Mit14 的 SqlSugarCore 换为同号 SqlSugarCoreNoDrive，直接约束 Microsoft.Data.SqlClient 8.0.0、Npgsql 11.0.0、Microsoft.Data.Sqlite 11.0.1 和 SQLitePCLRaw.bundle_e_sqlite3 3.0.5。因 GHSA-jhxf-6qff-p2jg 将 Microsoft.Bcl.Cryptography 下限提升到 11.0.1。按 2026-12-20 21:24:08 UTC 快照核 16 个实际图、14 组最低直接外部边和共享框架，31 组未命中。正式制备须刷新。
- SystemCommon 8.5.0 自带 SqlSugar.dll 5.1.4.169。assets 的编译、运行候选各有两份。SDK 10.0.405 的 ResolveReferences、消费者复制、deps、发布及装载均只选 NoDrive 的 5.1.4.222，SHA-256 为 `8f6140bb488c01336e3265c63f38d8c87ba98c647c7f68360b1951a49ffa181a`。换 SDK 须重验。未隐藏资产，未见 Oscar 包、文件、驱动或运行需求。上游保留未触发的 Oscar 等静态引用。Abp.SqlSugar 的 83 个类型可枚举，第三方 SqlSugar 整库 GetTypes() 因缺 MySqlConnector 失败。未验证 MySQL、Oracle、达梦、Kdbndp 补装，DuckDB 需另接扩展和类型推断，暂缓。
- 普通与默认统一研究依赖分别保留 SqlSugarCore 5.1.4.214、5.1.4.216。普通四件仅 Extension 实建，其余核求值。研究线两入口还原构建通过。共享仓储先判断 Npgsql，再匹配 SqlConnection，修复对所有重编该源码的路线可见。换回旧 Abp.SqlSugar.dll 可复现 PostgreSQL 误判，新件通过。非默认配置仍优先。

### 复验入口与结果

1. 四扩展工程、制包输出和旧件严格 API、身份与资源对照通过。以 [统一校验器](../../../../eng/verify_unified_consumer.py) 的 role 复核十四个单根、普通和 Web SDK 两组合。首轮镜像缺 log4net 3.6.0，按旧摘要补齐后冷还原通过。两组合各 13 根，外部包分别 173、157，补载前各载入 16 件，补载后 27 件。集成、两观测调用、映射与集合更新通过。18 项错配均拒绝，跨上下文重复加载另行拒绝并恢复。原组合调用程序原图、换图、回切和重编均通过，另三份旧调用程序换图通过。直接依赖 16 的调用方仍须重编。
2. 以 Du.Abp.SqlSugar 为唯一直接根，旧调用 DLL 不重编换图与同源重编各验 SQL Server 2022 CU23、PostgreSQL 18.6 默认与显式配置、SQLite 3.53.4。八次真实仓储操作及两次关闭连接推断均通过。核提供程序、外部连接与事务复用、参数化写读、原生读回、提交与异常回滚、阻塞超时恢复、租户隔离和软删除。租户切换使用新仓储，未验同一仓储跨租户刷新、EF 事务桥接或其他平台。组合探针中的关闭连接生成 SQL 只验证选型。SQL Server 两轮验收完成后，临时服务停止时退出 137，资源已回收，未证实优雅停机。
3. 在发行仓执行 `python3 -B -m unittest discover -s eng/tests -p test_unified_consumer.py`，44 项通过。按[集成说明](../../../../aspnetboilerplate/nupkg/README.integrations.md)核两件观测主包与符号包和首批逐字节一致。复核源码、工程、依赖与运行副本摘要后，沿用原 Release 产物，未重新还原或编译这六组候选。工程和实包各重跑 Observability.Tests 的 OpenTelemetry、Serilog、Both，6 组均通过。单装未引入另一模块，合装两模块各载入一次，慢释放触发预期刷新超时后完成清理。
4. 另编独立探针，沿用各组 deps 和 runtimeconfig，本机 OTLP HTTP/Protobuf 共测 12 次。单装分别只收到追踪与指标或日志。合装时本地日志、接收端日志及跨度的 TraceId、SpanId 一致，关闭导出后零请求且本地日志保留。两入口的 Serilog 各测 401 和慢响应，均有脱敏诊断并保留本地事件，故障轮不计导出成功。未验远程接收。

## 内部用途二十七件本机复核

2026-12-21，显式 `Mit14`、`internal-production`，osx-arm64，SDK 10.0.405，.NET 10.0.16。发行仓起点 `b11826137`、经典仓起点 `1540bf19c`，实际输入含未提交改动。十三件索引 SHA-256 为 `85c7629d0aaaf7226827b60329e2a43e50e9afa34ab8d549788ebb14e57f45b4`，组合索引为 `1539b7ef8eaa74d178bde857230b1ffa3096c9fb15934baf41e38d0fac17e80c`。只验证本机实物，未内发、公开发行或晋级。

1. **4.1 用途与隔离。** 按实际声明逐件核主包、符号包、通知和调试来源。首轮校验假定四扩展均有 nuspec license 节点，在第 24 件停止。按实际 README、LICENSE、附属声明和双归档用途重核通过。两观测核双份条款。未来 MIT 决定仅限 Du.Abp.OpenTelemetry、Du.Abp.Serilog 的自研内容及共享 OtlpSettings.cs、CommonHelper.cs，不扩展到其他文件或依赖。内部用途不改变已有开源权利。主包按名称限定来源、禁回落，符号独立保管。身份授权与外送拒绝仅作离线模拟。
2. **4.2 基础。** 仅复用签后 Du.AutoMapper 14.0.2。集合用 `11.0.2-preview.local.20261221.4`，十基础与唯一适配器用 `10.6.0-preview.1.unified.20261221.4`。适配器初次被旧制包条件拦截，未出件。修正内部条件、按锁补齐冷还原缺失工具后核十三对、15 条精确边和 973 份嵌源。核本批基础十单根、SQLite 最小后端跨请求提交读回、映射原位更新、集合、关系型投影、#4604 和递归隔离回归。低栈按 IL、异常注入及恢复验证，未触发真实 CLR 低栈。
3. **4.3 合图。** 八集成、两观测及四扩展用 `0.2.0-preview.unified.20261221.4`。核 27 对、361 个归档成员、40 条精确边、201 个外部包。按同摘要复核分组签名、严格 API、资源与符号证据。242 项内存或离线反例、18 项真实图副本及索引破坏均拒绝，跨上下文重复装入按预期退出 134，独立恢复通过。
4. **4.4 消费。** 首轮遗漏 SDK 锁误选 11.0.101，结果隔离。固定 SDK 后十四个单根与普通、Web 组合全部从空缓存重跑。两组合各自然加载 16 件，补载核齐 27 件。原调用 DLL 换图、回切与重编通过，直接依赖 16 的调用仍须迁移。工程及实包三种观测配置共六组，回环十二轮核开关、拒绝及慢应答。按 2026-12-21 03:24:11 UTC 冻结的 NuGet 公告核 16 实图、14 下限组和共享框架包号组，无匹配。未覆盖全部厂商公告。

三库实测用 SqlSugarCoreNoDrive 5.1.4.222，未选 SystemCommon 附带旧 DLL。新编及旧 DLL 换图各验关闭连接识别、SQL Server、PostgreSQL 默认和显式配置、SQLite，共十次通过，覆盖事务回滚、超时恢复、租户过滤与软删除。PostgreSQL 首轮四次超时判据失败，测试转发改为任一方向结束即收尾，原门槛重验通过。SQL Server 测后停止退出 137，未证明优雅停机。未扩大平台、驱动或远程服务支持范围。

## 组件内部正式选用

2026-12-21，按[选取入口](../../../../docs/maintenance/unified-framework-source.md#今天如何选取输入)正式选用上节 .NET 10 显式 `Mit14`、`internal-production` 二十七件原包，限已验用途、角色和环境。组合索引 SHA-256 为 `1539b7ef8eaa74d178bde857230b1ffa3096c9fb15934baf41e38d0fac17e80c`，签后引擎及其余二十六对 .4 未变。

- **5.1–5.2** macOS ARM64、SDK 10.0.405、运行时 10.0.16，普通 SDK 消费者从隔离空缓存按 ID 限源取件，禁回落，未引入受控工程或符号。13 个直接根解析 200 个包版本，受控 27 件、40 条精确边。另 25 个仅缓存版本均核来源和镜像摘要。冷还原、Release 编译与实调首轮均通过。13 项调用检查覆盖模型、映射与集合、序列化及 SQLite 事务等，16 件自然装入，11 件补载，Default 上下文提供方唯一。
- **5.3** 工作负载核验提示和旧 ToMimeMessage 的 CS0612 保留。缓存检查起初将归档摘要与 contentHash 直接比较，改为分别核 .sha512 和 assets 后通过。未重新联网审计，签名、公告、三库实测和观测按同一批次原证据复用。此次 SQL Server、PostgreSQL 仅离线选型与生成查询。进程退出，未启动外部服务。

内部选用不改变开源权利、预览号、默认或生产安排。未内发、交付源码、从登记源新检出、公开发行、稳定晋级、部署或切换。输入或使用范围变化须按影响另验。
