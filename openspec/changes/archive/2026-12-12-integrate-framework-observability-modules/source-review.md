# P1 文件来源与接收记录

2026-12-12。两个模块均只允许独立实现进入 P2。旧代码、配置、文档、工程、导入及候选上游文件全部排除。未发现覆盖两目录的授权声明。AbpCore 的 AutoMapper 许可与此无关。旧生产仓仍为 AbpCore，源码取 8b8cef1b，私有制包取 5ebc8296，恢复见 [P0](receipt.md)。未移交生产、未核准新私包或公开发行。

## 输入

用非浅仓逐路径 git log --follow 追溯改名和修改。26 行的引入和后续作者均为同一 Git 身份 L1。身份只说明提交记录。未确认原始创作者、商业模板边界和本地修改外发权限。每行列首末提交、记录总数与 SHA256 前 12 位。导入行摘要覆盖制包点整个工程，各只多一行条件导入，引用同次新增的 FrameworkExtensionCandidate.props。完整提交、逐次作者、时间、路径、摘要与逐文件比对在私有 ObsP1/history.json、authors.json、rows.json。未在输入内检出版权、许可或 NOTICE 标记。

| 文件 | 引入 → 最后修改（条数） | SHA256 前缀 | 比对与处理 |
| --- | --- | --- | --- |
| Abp.OpenTelemetry/Abp.OpenTelemetry.csproj | 770a3724 → 7785a13f（38） | 13ad09d96e5d | 还原图为 Abp 10.5.0、AspectInjector 2.9.0 和 OTel 系列等。独立建工程 |
| Abp.OpenTelemetry/Abp.OpenTelemetry.csproj 导入 | 5ebc8296（1） | 76b4a6e33772 | 仅制包点，选择 Du.Abp 10.5.4 的私有条件，不带入 |
| Abp.OpenTelemetry/Constants/OpenTelemetryAttributeName.cs | 9b01f170（1） | d43b2d917c50 | 引用语义约定 O，部分链接浮动。仅从公开常量重建 Names |
| Abp.OpenTelemetry/Metric/MetricCounters.cs | f74503fd → e2bdf19b（2） | 370298d67fee | A 同名计量器 33/39。改用标准 Meter，见 Metrics |
| Abp.OpenTelemetry/Metric/MetricProbeHostedService.cs | bea91498 → 26711bc2（2） | 6565399b9649 | 探针生命周期与配置无可确认上游。重建 Setup 的关闭路径 |
| Abp.OpenTelemetry/Metric/MetricsAspect.cs | f74503fd → e2bdf19b（2） | 0eb665cd3070 | A Aspects/AutometricsAspect 26/30。重建 Metrics 与 Completion |
| Abp.OpenTelemetry/Metric/MetricsAttribute.cs | f74503fd（1） | 3172fdf3304c | A Attributes/AutometricsAttribute 14/21。重建 Metrics |
| Abp.OpenTelemetry/Metric/SLO/CallingMethod.cs | f74503fd（1） | 1d5b8555579b | A Attributes/CallingMethod 29/30。删除调用栈标签，不迁入该类型 |
| Abp.OpenTelemetry/Metric/SLO/Objective.cs | f74503fd（1） | 75ed5ec4c342 | A 同名 SLO 26/30，另有浮动规范链接。黑盒验证后重建 Objective |
| Abp.OpenTelemetry/Metric/SLO/ObjectiveLatency.cs | f74503fd（1） | 144a2b26f54d | A 同名 SLO 10/11。按枚举值生成 Names |
| Abp.OpenTelemetry/Metric/SLO/ObjectivePercentile.cs | f74503fd（1） | 4ce061aee828 | A 同名 SLO 1/2，短行被排除。按枚举值生成 Names |
| Abp.OpenTelemetry/Metric/SLO/ObjectiveType.cs | f74503fd（1） | 9c4d3bc0b7c7 | A 同名 SLO 4/5。按枚举值生成 Names |
| Abp.OpenTelemetry/OpenTelemetrySetup.cs | 770a3724 → ffbcf3c4（15） | 45bd7c98fd1f | 引用 W 示例，10/97。仅重建 Setup 入口，导出与过滤另做 |
| Abp.OpenTelemetry/Probe.md | bea91498 → 26711bc2（2） | 404ef8c83782 | 探针说明含环境假设，未证实来源。弃用，另写文档 |
| Abp.OpenTelemetry/Tracing/Instrumentation.cs | 770a3724 → 54da112c（3） | 8f79e05680da | 原 Interceptor 路径，未证实示例来源。按 Activity 契约新建 Tracing |
| Abp.OpenTelemetry/Tracing/TracingAspect.cs | 770a3724 → 54da112c（3） | 538346d7975b | 原 Interceptor，I 的 AroundTests 3/22。后改记录提及模型建议，无授权链。重建 Tracing 与 Completion |
| Abp.OpenTelemetry/Tracing/TracingAttribute.cs | 770a3724 → f74503fd（2） | 01ab34c1ae90 | 原 Interceptor，I 提供 Injection 契约，不能证明实现来源。重建 Tracing |
| Abp.Serilog/Abp.Serilog.csproj | 04bfdb51 → 7785a13f（54） | 7ab4f1bbca29 | Abp.AspNetCore 10.5.0、Castle、Serilog、SQL 等。独立建工程 |
| Abp.Serilog/Abp.Serilog.csproj 导入 | 5ebc8296（1） | f71f0da44d27 | 仅制包点，选择 Du.Abp.AspNetCore 10.5.4 的私有条件，不带入 |
| Abp.Serilog/AbpAspNetCoreSerilogOptions.cs | 04bfdb51 → 15eb26c0（2） | cd86e9f49d92 | B 同名选项 7/11，重建 Logging 默认值 |
| Abp.Serilog/AbpSerilogMiddleware.cs | 04bfdb51 → 15eb26c0（3） | 5782031a8868 | B 同名中间件 13/27。改用经典会话，重建 Logging |
| Abp.Serilog/AbpSerilogModule.cs | 04bfdb51 → 100fc879（2） | 7489db66caf1 | B 的 AbpAspNetCoreSerilogModule 0/6，命名近似不足以追溯。重建经典模块 |
| Abp.Serilog/SerilogConfigurer.cs | e3f7222e → 79b0191b（8） | e844b4516f84 | 配置、Castle 与 sink 组合未证实来源。仅重建 Logging 入口，设施另做 |
| Abp.Serilog/Sql/DbUpdateExceptionDestructurer.cs | 67e80910（1） | 5225e593b7e0 | S 的 EntityFrameworkCore 同名类 20/22。Database 仅留类型与操作 |
| Abp.Serilog/Sql/SqlExceptionDestructurer.cs | 67e80910（1） | f6e641669c9b | S 的 MsSqlServer 同名类 19/21。Database 仅留类型与错误号 |
| Abp.Serilog/Sql/readme.md | 67e80910（1） | ed6230c1a16c | 指向 S，不能补足修改权链。弃用，另写说明 |

## 公开对照与声明

沿用[设计](design.md)的去空白、跳过注释和短行口径。分数是本地行的命中数与样本数。源码与许可证取同一快照，按文件核对 GitHub 路径历史的作者、提交和版本，记录在私有 upstream/*.history 和 *.json。该历史按当前公开路径查询，可能不涵盖改名之前。候选和声明仅用于排除旧实现，未推定为精确源版本或授予本地改动公开权。

- S 为 [Serilog.Exceptions 8.4.0](https://github.com/RehanSaeed/Serilog.Exceptions/tree/98b7a4b8790544615bd7afd38c81639bff394081/Source)，[MIT](https://github.com/RehanSaeed/Serilog.Exceptions/blob/98b7a4b8790544615bd7afd38c81639bff394081/LICENSE.md)，版权 2015 Muhammad Rehan Saeed。若再用代码须保留版权和许可文本。原异常展开包含不允许输出的细节，选择独立字段实现。
- A 为 [Autometrics.Instrumentation](https://github.com/autometrics-dev/autometrics-cs/tree/e9a6d2e6c5290704ecd1793dc48e19774a05da0f/src/Autometrics.Instrumentation)，[根目录](https://github.com/autometrics-dev/autometrics-cs/blob/e9a6d2e6c5290704ecd1793dc48e19774a05da0f/LICENSE.txt)与项目 LICENSE.txt 均为 Apache-2.0。短枚举也单独核对。
- B 为 [ABP 8.0.0](https://github.com/abpframework/abp/tree/3b3fcd533851d3d8fb9ebfbcadadc951c20f2195/framework/src/Volo.Abp.AspNetCore.Serilog)，[LGPL v3 文本](https://github.com/abpframework/abp/blob/3b3fcd533851d3d8fb9ebfbcadadc951c20f2195/LICENSE.md)。不带入该实现或 Volo 依赖。
- O 为 [OpenTelemetry 语义约定历史版本](https://github.com/open-telemetry/opentelemetry-specification/tree/11cc73939a32e3a2e6f11bdeab843c61cf8594e9/specification)，核对部署、主机和 HTTP 文档。[Apache-2.0](https://github.com/open-telemetry/opentelemetry-specification/blob/11cc73939a32e3a2e6f11bdeab843c61cf8594e9/LICENSE)。保留常量不代表允许采集该字段。
- I 为 [AspectInjector 2.9.0](https://github.com/pamidur/aspect-injector/tree/fb24e3ce40b99e15d2af3cd40e0f0821ddafa197)，[Apache-2.0](https://github.com/pamidur/aspect-injector/blob/fb24e3ce40b99e15d2af3cd40e0f0821ddafa197/LICENSE)。对照 Broker 的 Advice、Injection 和运行测试，版本来自当前依赖，不推断为首次引入版本。A、I、O 查阅范围内未见单独根 NOTICE。若后续引入第三方实现，须重审授权、保留适用声明与许可、修改说明及随附 NOTICE。
- W 为 [WebScheduler 示例](https://github.com/web-scheduler/web-scheduler-api/blob/212967f83ca7c127eb82cd312c986f662430ad81/Source/WebScheduler.Api/CustomServiceCollectionExtensions.cs)。根 LICENSE 与仓库许可查询均返回 404，授权未确认。

工程按 P0 依赖图核对，私有 notices.json 保存实还原包的作者、声明和通知文件索引。Castle.Core-Serilog 5.2.1、Serilog 4.4.0、对应配置和 sink、OpenTelemetry 1.17.0 系列与 Hangfire 1.17.0-beta.1 的包声明为 Apache-2.0，Serilog.Exceptions 系列为 MIT。包声明不覆盖私有配置。传递依赖、符号、通知和预发布项仍需按真实候选复核。

## 分模块决定

独立原型以 P0 公开元数据、调用观测和设计要求为输入。允许后包按 ObsP1/allow.sha256 逐件复核后取用下列源码，工程、依赖选择、测试和说明另建。禁止复制整个目录。完整差异见[验证记录](receipt.md)。

- Abp.Serilog 允许 Logging.cs、Database.cs。仅验证本机调用、匿名作用域和异常字段。Castle 注册、文件目标、会话增强及管线安全仍待实现。
- Abp.OpenTelemetry 允许 Names.cs、Objective.cs、Metrics.cs、Tracing.cs、Completion.cs、Setup.cs。Names 由公开常量与枚举生成。仅验证关闭导出和探针、织入与代表性调用。开启路径明确拒绝，待后包实现。

两项均只通过 P1 源码筛选。未形成实际候选，未切换旧消费者，未确认公开发行。
