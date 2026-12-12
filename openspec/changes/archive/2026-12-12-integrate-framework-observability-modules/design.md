# Design

## Context

[动机与范围](proposal.md)。2026-12-12 只读核对主仓 dc74a391、经典仓 17724930、模板 a1f3c66b。AbpCore 源码 8b8cef1b 下两目录共 24 份文件，制包点 5ebc8296 在两工程各增加一次条件导入，原十二项制包入口已包含两者。Plastic 当前参考为聚合仓 04406571、后端实际检出 977c6af6，保留子仓偏差，区别于[历史验收输入](../../../../docs/maintenance/abpcore-zero-nuget-plan.md)。设计阶段未构建、未运行、未确认公开权。后续验证见[实测回执](receipt.md)。

## Goals / Non-Goals

**Goals:** 保持旧消费者可编译、已有二进制可运行、两工程各自可选，能从实际请求定位日志和 SQL，离线仍可排查。

**Non-Goals:** 不迁移其他扩展，不接审计归档、Storage 或 ServiceDefaults，不改旧 SignalR / Log4Net 验收、不升级框架线、不发布。

## Decisions

### 先查来源，再决定接收哪些文件

按[归属增量](specs/abpcore-module-ownership/spec.md)分别保留原文件摘要、首次引入与后续修改、对应上游文件和版本、作者及声明、差异和处置。以下同组文件逐份出结论，类名省略 .cs。

| 输入 | 风险和补证方法 |
| --- | --- |
| Serilog 工程、SerilogConfigurer | 查工程导入和配置片段作者、Castle 与各 sink 包依赖，剔除私有构建和环境假定 |
| AbpAspNetCoreSerilogOptions、AbpSerilogMiddleware、AbpSerilogModule | 查命名和会话增强实现是否来自其他框架或商业模板，逐行对照相应版本及声明 |
| Sql 下 SqlExceptionDestructurer、DbUpdateExceptionDestructurer、readme.md | 核对下述候选、原文件头和本地改动，优先试用包内实现并测试兼容包装和脱敏 |
| OpenTelemetry 工程、OpenTelemetrySetup、Constants/OpenTelemetryAttributeName | 查 SDK 示例、语义约定常量和私有配置来源，分别核对转录与改写部分 |
| Metric 下 MetricsAspect、MetricsAttribute、MetricCounters 和 SLO 下 CallingMethod、Objective、ObjectiveLatency、ObjectivePercentile、ObjectiveType | 对照下述项目历史和通知，查逐文件差异、织入与公开类型，不能以单个切面推断整组 |
| MetricProbeHostedService、Probe.md | 追溯探针代码及文档，检查内部地址、示例和默认开关 |
| Tracing 下 Instrumentation、TracingAspect、TracingAttribute | 查织入示例、接口来源及复制片段，核对 Activity 生命周期与异步异常语义 |

2026-12-12 GitHub 只读初核。两侧逐行 trim，排除以 `//` 起头或不足 12 字符的行，按本地剩余行在对方存在相同行计数。

- 67e80910 引入 SQL 两类。说明、引用和缓存 8.4.0 nuspec 指向 Serilog.Exceptions，[SQL](https://github.com/RehanSaeed/Serilog.Exceptions/blob/98b7a4b8790544615bd7afd38c81639bff394081/Source/Serilog.Exceptions.MsSqlServer/Destructurers/SqlExceptionDestructurer.cs) 19/21，[EF](https://github.com/RehanSaeed/Serilog.Exceptions/blob/98b7a4b8790544615bd7afd38c81639bff394081/Source/Serilog.Exceptions.EntityFrameworkCore/Destructurers/DbUpdateExceptionDestructurer.cs) 20/22，[候选声明 MIT](https://github.com/RehanSaeed/Serilog.Exceptions/blob/98b7a4b8790544615bd7afd38c81639bff394081/LICENSE.md)。
- f74503fd 引入 Metric。MetricsAspect 与 [AutometricsAspect](https://github.com/autometrics-dev/autometrics-cs/blob/e9a6d2e6c5290704ecd1793dc48e19774a05da0f/src/Autometrics.Instrumentation/Aspects/AutometricsAspect.cs) 26/30，[候选声明 Apache-2.0](https://github.com/autometrics-dev/autometrics-cs/blob/e9a6d2e6c5290704ecd1793dc48e19774a05da0f/LICENSE.txt)。

相似性不能证明精确来源或公开权。查清后随源码和包保留适用版权、许可、修改说明及 NOTICE。无法确认则仅按允许范围保留私有固定线，依据公开 API 和黑盒行为独立实现并重跑兼容测试，仍不满足则阻断该项。禁止先复制到公共仓再补证。

### 同一工程，区分源码与包依赖

接收后由经典仓 src 下两个独立项目维护，单列测试和显式制包入口，原库冻结旧版本。保留 AssemblyName、RootNamespace、公共签名、特性和 DLL，只有 PackageId 加 Du.。不向核心包添加依赖，两个模块互不要求安装。基准为 net10.0。

| 工程 | 原依赖与新批次选择 |
| --- | --- |
| Abp.Serilog | Abp.AspNetCore → Du.Abp.AspNetCore [10.5.4]，核对 Castle.Core-Serilog 5.2.1、Serilog 4.4.0、Exceptions 8.4.0、OTLP sink 4.2.0、配置与文件等 sink、EF Core、SqlClient |
| Abp.OpenTelemetry | Abp → Du.Abp [10.5.4]，核对 AspectInjector 2.9.0、SqlClient、OpenTelemetry 1.17.0 系列及 Hangfire 1.17.0-beta.1，检查织入资产与预发布依赖是否可放行 |

- 新版 Source 计划要求在干净主仓初始化经典子模块，模板清单新增与主仓 gitlink 一致的经典仓提交。独立检出模板时按同一清单显式准备该源码位置。构建前核对实际提交、工程路径、输入摘要与还原图版本，缺件、错版或回落到其他工作树即停止。旧版清单和模板继续按原路径使用同级 AbpCore，不追加新前提。新版 Web.Host 条件 ProjectReference 只引用这两个工程，显式选择上游 Abp 系列 10.5.1 包。隔离输出与中间目录，禁止额外拉入经典 Abp 工程或 Du 底座。原 AbpCore 五项目按旧清单取件。
- Du 仅入口精确 PackageReference，候选用未占用的新预发布版本，登记版本、提交、摘要后锁定。保留 Web.Common、EntityFramework.Common、EntityFrameworkCore 等实际 10.5.1 例外。扩展模板 scripts/zero_feed.py 的源映射和 verify-zero.py 的分入口期望，连同制包、双发布及实际加载清单按批选择。原六层、五扩展、八集成共 19 包保持可复跑，拟定新批在五扩展外增加这两个包，七扩展、六层、八集成共 21 个本机包。该数字是供给清单，Web.Host 与 Migrator 分别按实际闭包核验。仅按文件白名单接收已审源码，候选仅纳入明确列出的包和发布资源，禁止整目录复制开发树。不得覆盖原包或复用未交付 10.6 工作树。
- Plastic 原栈 10.5.0 与 Du 10.5.4 分图验证，原 preview.1 / preview.2 留作对照。原栈试验按原包身份和依赖另建私有候选，避免同图加载两个 Abp。详见[消费增量](specs/zero-binary-consumption/spec.md)。

### 注册与故障边界

1. 保留 SerilogConfigurer.Configure、AbpSerilogModule、AbpSerilogMiddleware、选项属性和 AddOpenTelemetrySetup 原签名。模板在 Startup 的 AddAbp 回调内二选一注册 LoggingFacility。新开发入口用 Serilog，旧独立配置缺省 Log4Net，显式回退复用 LocalWeb 的独立文件。未知选择启动失败。Castle 与宿主日志汇入同一管线，每个目的地仅一次，OTLP 日志只走 Serilog。检查配置 WriteTo 与代码重复，冲突时拒绝。宿主持有 logger，正常停止和启动失败均限时刷新并释放。
2. 多租户通过模块依赖按约定注册中间件一次，放在租户解析、认证、JWT 及可选 OpenIddict 验证之后、授权和业务之前。匿名不得推断登录结果。Plastic 当前中间件早于认证，分开验证原调用与调整后身份，不要求旧产品立即改顺序。
3. 独立入口沿用 OpenTelemetry 的 IsEnabled、Service、Otlp、Tracing:Source、Metrics:Source、Probe:Enabled 及 Serilog 配置。关闭时无远端 sink 或探针外发。显式启用时校验基址、服务名、协议及头格式，HTTP/Protobuf 统一追加一次各自的 /v1/logs、/v1/traces、/v1/metrics。框架只消费通用设置，不引用 Aspire。
4. 编排由 AppHost 与 LocalWeb 核对本轮身份，传入动态回环端点、协议、认证头与统一服务名、版本、实例。前轮 Source AddProject 观察到 gRPC 和认证头，不能拼接 HTTP 路径。DuBatch.AddExecutable 需显式注入等价设置并核对实际子进程。拒绝外部地址、缺认证、混合独立配置和信号级覆盖。认证拒绝或断连时保留本地日志，限频报告脱敏错误，遥测验收失败。若现有 sink 不支持目标协议或认证，阻断组合，另评估单一日志导出方式。
5. 现有 Referer、IP、异常展开和 SQL 信息不能直接沿用。输出前按允许字段构造事件，禁用查询原文、请求体、认证头、原始异常消息、SQL 文本及参数，检查 SDK 默认属性、作用域、异常内层和控制台。保留路由模板、状态类别、异常类型、数据库操作类别、TraceId 和 SpanId。身份限本机合成验证或允许的匿名标识。健康及静态请求排除业务日志、追踪和业务计数，保留健康端点。显式注册真实请求计数和耗时分布，仅用路由模板、方法和状态类别，不依赖原切面或探针自动产生数据。
6. 原 OpenTelemetrySetup 已接入 ASP.NET Core、HttpClient、SqlClient 和 Hangfire 追踪，部分内置 Meter 注册仍是注释。保留既有 Source、异步切面及作业过滤语义，补接 net10.0 的 HTTP 服务、HttpClient、Kestrel 和运行时 Meter，核对请求、出站耗时、连接、GC、内存和线程池数据。过滤原始主机、完整路径、作业参数和动态标签。关闭合成探针后分别取真实请求前后样本，SQL 与 Hangfire 在实际采用方验证，未覆盖项不得推定通过。

## Risks / Trade-offs

字段收紧会降低旧日志细节，记录差异并验证旧查询依赖。启动时配置错误直接报错，运行中断连不拖垮 API。仅查看控制台不能验证关联，须按[运行增量](specs/zero-template-runtime/spec.md)查 Dashboard。若来源、包闭包、字段安全或宿主回归失败，停止切换，按[维护指南](../../../../docs/maintenance/framework-observability.md)恢复旧线。
