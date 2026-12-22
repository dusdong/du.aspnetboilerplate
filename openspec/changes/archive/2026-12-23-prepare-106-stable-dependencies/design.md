## 上游与入口

发行仓 82905077f，经典仓 88f14c4f8，Samples 9ef7bdb5f。沿用 [Mit14 源码约定](../../../../docs/maintenance/unified-framework-source.md)及 [公开预览清单](../2026-12-22-prepare-mit14-public-preview/inventory.md)。保持原包身份、程序集名、命名空间及公开调用。

1. 在 DuUnified=true、DuUnifiedMapperLine=Mit14 的 Source 入口增加 Du106Dependencies=Stable 或 HangfirePreview。复用 BaseBuild.props 和工程声明之后的 integrations.mit14.targets，两个观测工程用同树框架引用，禁止以旧 Abp 包代替。拒绝未知值、缺少前提和制包混用。空值走原路径，回退时移除新选项并用独立输出重新还原和构建。
2. Stable 从引用与注册处一并排除 OpenTelemetry.Instrumentation.Hangfire 和仅为其引入的 Hangfire.Core。保留独立作业集成 Abp.HangFire.AspNetCore。HangfirePreview 显式恢复 1.22.0-beta.1、Hangfire.Core 1.8.25 与原注册。编译选择避免运行时关闭后包仍在图中。经典仓原 Setup.cs 保持不变，两个新选项只在无 .git 的独立导出中用 git apply 应用两行条件编译补丁，校验叠加后输入摘要。拒绝在检出树或没有补丁的副本使用新选项。将来正式落入源码时需按新提交重新验证受源码清单保护的使用方。说明已有作业追踪用户如何保持原行为，公开预览的依赖仍按原清单解释。
3. 两个新选项共用查询和清洗版本。用 NuGet 元数据、包内声明与实际还原图确认 System.Linq.Dynamic.Core 1.8.1 → 1.8.2、HtmlSanitizer 11.0.90 → 11.0.103 和 AngleSharp 相关传递下限。验证最低可还原组合及实际解析，只有传递约束不足时才补直接引用。按相同输入对照旧版，记录差异和是否采用。无法通过时保留已验组合并说明阻塞。
4. 对照 [原清单](../2026-12-22-prepare-mit14-public-preview/inventory.md)、94pm 原页、可核的历史来源及本仓提交，逐项核 BackgroundWorker 五处与 AbpExtensionModule 注册点，区分同步代码、异步实现和实际调用。保留引文、许可与第三方通知。原页不可取时记录日期、结果及剩余疑点，不推断复制或授权，不以本轮技术验收解除发行疑点。
5. Samples 在 R5Sample=true 且 net10.0 的 Web.Core 直接声明 Microsoft.Bcl.Cryptography 10.0.16 下限。以样例自身固定的 v10.5.4 包为输入，保持默认 net8.0 和历史 net9.0 的直接依赖。按三张图分别核对，不把 Web.Host 的解析结果套用到其他入口。
6. 首轮独立还原后，2026-12-22 的 NuGet 公告复核还在 Du.Abp.AspNetCore 10.5.4 → Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15 以及 Du.Abp.Castle.Log4Net 10.5.4 → log4net 3.3.2 发现命中。保持 Du 包不变，同条件在 Web.Core 直接要求前者 10.0.16，在 Web.Host 和 Migrator 分别直接要求后者 3.6.0，沿用已验 10.6 依赖版本。检查实际运行资产、JSON 往返和日志写入，比较历史入口，不改变共享框架或既发包。回退至原声明会恢复公告命中。

## 复验边界

查询回归包括真实 EF Core SQL Server Provider 翻译，不连接数据库。使用 SDK 10.0.405、独立源码导出、缓存与输出，记录命令、输入差异、来源、版本、assets、deps 和实测。稳定性结论仅覆盖受测源码闭包。观测用本机回环接收端检查信号和关闭行为，后台作业用隔离输入验证。没有运行的服务或数据库场景单列。独立新批、实包与发行仍需按各自规范另验。
