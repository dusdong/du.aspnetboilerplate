# 10.6 依赖源码验证

2026-12-22，macOS ARM64，SDK 10.0.405、运行时 10.0.16，Release。以发行仓 82905077f、经典仓 88f14c4f8、Samples 9ef7bdb5f 的独立源码导出叠加本次修改，NuGet 源限 nuget.org。未制包或修改已发组合。下述数量按各还原图的 package 项计，项目引用另计。

## 源码与行为

按[经典仓复跑步骤](../../../../aspnetboilerplate/nupkg/README.source106.md)分别构建原 Mit14、Stable 和 HangfirePreview。原版未叠加观测补丁。新版仅在导出应用补丁，保留检出树的 Setup.cs。一次嵌套目录试验中 Git 跳过了补丁，三个观测入口均因摘要不符拒绝。复跑限定 Git 搜索上界，核实补丁应用成功。另用未导入目标、选项拼写错误、未启用统一路线、制包混用、未叠加及错误观测选线六项反例，均拒绝。未导入时的保护限于本次测试入口，实际使用须显式导入目标文件。

| 入口 | Abp.OpenTelemetry 图 | 联合调用图 | Hangfire 自动作业跨度 |
| --- | ---: | ---: | ---: |
| 原 Mit14 | 53 | 106 | 1 |
| Stable | 51 | 105 | 0 |
| HangfirePreview | 53 | 106 | 1 |

- 两条新选项采用 System.Linq.Dynamic.Core 1.8.2、HtmlSanitizer 11.0.103，AngleSharp 1.11.3、AngleSharp.Css 1.6.1 按清洗包声明下限直接解析。原图分别为 1.8.1、11.0.90、1.11.1、1.6.0。核 assets、deps 与加载程序集。CRUD 多列及默认排序、分页、错误字段拒绝、HTML 过滤、子节点保留开关和禁用属性均通过。初版误以为 Name.ToUpper() 会被拒绝，实测两版本都允许，保留兼容断言。EF Core SQL Server Provider 的 ToQueryString 生成 Name、Id DESC、OFFSET 和 FETCH NEXT，未执行数据库查询。
- 三种组合均执行内存作业和回环 OTLP/HTTP。开启时核同一服务名、版本和实例，应用跨度、日志正文各一次，指标按采集批次检查，未见作业参数标记。关闭时未收到请求，本地仍写一次。首次按字符串次数统计日志时混计正文和 EventName 属性，修正为仅计正文。Stable 观测图没有 beta 或 Hangfire.Core，联验工程经独立作业模块使用 Hangfire.Core 1.8.25。原版及显式预览用 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1。
- Stable 下 Observability.Tests 分别运行 OpenTelemetry、Serilog、Both，图为 63、81、96 包。单装不夹带另一模块。原测试覆盖无效配置、同步异步切面、并发身份与本地输出。日志用例主动阻塞接收器触发 Serilog 刷新超时，验证四秒内返回并在解除阻塞后完成清理。普通观测及旧研究入口仅核工程求值，分别保留 1.17.0-beta.1 插桩和 1.7.3 动态查询。没有重制或运行历史批。
- [扩展来源说明](../../../../aspnetboilerplate/nupkg/README.unified-extensions.md#后台工作者引文范围)记录 94pm 六处引文、注册与调用边界，原页 404，原文与授权仍无法独立确认。

## 公告复核

默认 NuGet 公告索引在本机返回 2023 年旧元数据，未以还原成功判定无命中。另从 [NuGet CDN 索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json)取两次相同的[基页](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.22.03.27.47/vulnerability.base.json)及[增量页](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.22.03.27.47/2026.12.22.09.27.49/vulnerability.update.json)，快照截至 2026-12-22 09:27:50 UTC。用 SDK 的 NuGet.Versioning 按每张 net10.0 图的实际包版本匹配公告区间。Microsoft.Bcl.Cryptography、Microsoft.AspNetCore.Mvc.NewtonsoftJson 的 10.0.15 对照均命中。经典仓新测试工程首轮继承的 Microsoft.Build.Tasks.Git 8.0.0 命中[构建工具公告](https://github.com/advisories/GHSA-23fw-v26w-5fgq)，将该工程已有 SourceLink 引用调整至与观测测试一致的 11.0.101。复核经典仓六个入口共 38 张工程图及 .NET、ASP.NET Core 两个共享框架版本，均未命中。结果仅限该快照与受测图。

## SimpleTaskSystem 维护入口

按 [Samples 说明](../../../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#r5-公开包入口)对 net10.0 的三个工程分别从空缓存还原并编译。首轮仅约束 Microsoft.Bcl.Cryptography 时，Web.Core 和 Web.Host 仍通过 Du.Abp.AspNetCore 10.5.4 解析到 Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15，命中 [MVC 公告](https://github.com/advisories/GHSA-ffhp-5cmr-mj35)。Web.Host 和 Migrator 通过 Du.Abp.Castle.Log4Net 10.5.4 解析到 log4net 3.3.2，命中八项公告，包括[修订至 3.6.0 的公告](https://github.com/advisories/GHSA-834f-w75c-wxm6)。补齐下限后重新冷验，所有 Du 包及版本保持原图。

| 工程 | 包数 | Bcl.Cryptography | MVC NewtonsoftJson / JsonPatch | log4net |
| --- | ---: | --- | --- | --- |
| Web.Core | 87 | 10.0.16 | 10.0.16 / 10.0.16 | 无 |
| Web.Host | 94 | 10.0.16 | 10.0.16 / 10.0.16 | 3.6.0 |
| Migrator | 66 | 无 | 无 | 3.6.0 |

- 三路 Release 编译通过。逐包核 nuget.org 缓存来源与内容哈希，核声明、运行清单及目标程序集，两个可执行入口的目标 DLL 与 NuGet 运行资产 SHA-256 一致。JsonPatch 随 MVC 同步提升。按上述快照复核三个入口及其引用工程共 12 张还原图，无命中。对照原提交，三个工程 net8.0 及历史 net9.0 的 MSBuild 目标和直接包求值一致，这两种模式未重建。样例迁移离线测试 5/5。
- 用首轮输出编译一次独立调用程序，以两个入口各自的 deps 与 runtimeconfig 分别运行原图和修订图。宿主通过 AddControllers().AddNewtonsoftJson() 和 MvcNewtonsoftJsonOptions 的设置完成含中文字段的 JSON 往返。宿主和迁移器各用原配置、Castle LoggingFacility 和 UseAbpLog4Net() 记录并回读唯一标记各一次。未运行 SQL Server、实际宿主或迁移流程。
- 仍有既有 XML 注释、不可达代码、过时 API 及 NU1510 提示。独立调用程序编译时另有 MSB3277（System.Runtime.Serialization.Formatters 版本冲突），实调结果仅限上述路径。未放宽依赖审查，未变更发行或生产组合。

## 发行仓独立复审

主审核对本轮 18 项文件、三种源码组合的构建产物和 50 张还原图，复跑原 Mit14、Stable 和 HangfirePreview 的导出开关、EF Core 查询翻译、HTML 清洗及后台作业。样例复跑 Web.Host 的 JSON 往返及 Web.Host、Migrator 的日志写入与回读。上述检查均通过。

主审另按两个 CDN 返回的 2026-12-22 09:27:50 UTC 公告快照独立匹配，50 张还原图及共享框架无命中，两个 10.0.15 对照均命中。发行仓 OpenSpec 全量严格校验通过 28/28。Python 3.12.14 下 CONF-01 定向回归通过 49/49，全套通过 789/789，均无跳过，两个口径不累加。

本轮仅验收源码候选与样例依赖，未制包、发行或切换默认组合。94pm 原文与授权疑点仍保留，独立调用程序的 MSB3277 警告未消除。
