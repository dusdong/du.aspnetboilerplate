# Design

## Context

主仓起点 `d754f73ae0f7c7d0c69229965afc046d20474274` 的 Samples gitlink 指向 `f228feecfe55b2fa42bb76f5ab318026d8ebe83a`。该提交与上游参考 `e53d60895d354eb066c39d73c9e38c0c133fc69b` 的 `InterceptionDemo` 目录树均为 `532e85f638af7731ce18406c86314202d2200295`。原 Core 声明 `net8.0`、`Abp.AutoMapper 9.0.0`、`Abp.ZeroCore.EntityFrameworkCore 9.0.0` 和 `Castle.Windsor.MsDependencyInjection 4.1.0`，Application 引用 Core。现有测试覆盖用户、会话及 Home 控制器，首轮拦截器对照尚待实跑。[样例 Core 项目](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Core/InterceptionDemo.Core.csproj) · [样例测试与计划](../../../../docs/validation/samples.md#下一轮拦截器验收计划)

Application 模块在 `PreInitialize` 接入注册器。Castle 注册事件根据实现类型是否实现 `IApplicationService` 添加 `AbpAsyncDeterminationInterceptor<MeasureDurationWithPostAsyncActionInterceptor>`。在框架源码中，异步分派器经 Castle 选择签名分支，`AbpInterceptorBase` 将内部异步方法的任务交回代理调用方。[Application 模块](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/InterceptionDemoApplicationModule.cs) · [注册器](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/Interceptors/MeasureDurationInterceptorRegistrar.cs) · [异步分派器](../../../../aspnetboilerplate/src/Abp/Dependency/AbpAsyncDeterminationInterceptor.cs) · [拦截器基类](../../../../aspnetboilerplate/src/Abp/Dependency/AbpInterceptorBase.cs)

## Goals / Non-Goals

- 在精简的进程内消费入口复用真实样例模块和 Castle 代理，逐次观察 INT-01 至 INT-05 的调用。
- 验收结论限于定向入口和实测组合。其他拦截器、取消、工作单元与审计组合、并发隔离、数据库和 UI 另行验收。

## Decisions

### 在现有工作树按顺序还原两侧输入

先核对 Samples HEAD、主仓 gitlink、样例树和工作树差异，在原 Core 与 Application 源码及项目声明上接入定向入口。完成原版还原、构建与运行后保存输入及原始结果，再在原工作树切换到目标 `net10.0`。同一入口和断言用于两侧。按需调整目标编译或包引用，保留变更差异，复用同一模块、注册器及拦截器源码。

目标 Core 固定 `Du.Abp.AutoMapper [10.5.2]` 和 `Du.Abp.ZeroCore.EntityFrameworkCore [10.5.1]`，保留原 Castle 直接引用。核对传递的 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1` 和 `10.5.1` 沿用包 `Du.Abp`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`。保留 Core 的原依赖职责，定向入口只启动 Application 与其模块依赖。公开依赖表作为核对依据，Castle 及其他传递依赖以该入口的实测解析为准。[公开校验清单及发行身份](../../../../docs/maintenance/r5-public-release.md) · [公开依赖参考表](../../../../docs/maintenance/r5-public-patch-dependencies.tsv)

两侧使用相互隔离的包缓存和输出，限定 `nuget.org`，目标从空包缓存和空 HTTP 缓存还原。保存 `project.assets.json`、入口 `.deps.json`、依赖边与所选编译及运行资产。目标实际取得的维护包按公开清单对账 SHA-256。采集样例模块、`Abp`、Castle Core、Windsor、异步拦截分派以及模块启动涉及的映射程序集的实际加载情况。对实际加载的程序集记录全名、加载路径和文件摘要，并与本次输出和资产对账。仅存在于输出的程序集按静态资产记录。每侧保存 SDK、运行时、操作系统、架构、入口命令和退出码。

### 通过真实代理观察局部事件顺序

定向启动模块依赖实际 `InterceptionDemoApplicationModule`，用 `AbpBootstrapper` 初始化独立容器。待样例注册器生效后注册并解析最小 `IApplicationService` 实现和普通服务对照，调用经解析取得的服务。检查真实代理链中默认计时拦截器的身份，并按调用核对日志与目标事件。普通服务只验证该计时拦截器未参与。探针方法使用简单参数和受控返回，按需仅在探针关闭无关的工作单元业务。

使用可控任务和 Castle `ILogger` 的真实日志作观察点，按调用归属记录目标进入、目标返回或原任务终态、附加动作起止、成功计时以及调用方返回或失败。同步路径的目标执行成功后直接计时，再返回原值。异步路径先 `proceed`，再等待 `TestActionAsync`，最后等待原任务。分别让目标在附加动作执行中完成，以及将目标挂起至附加动作记录结束。核对代理返回的实际任务状态，确认调用方可先取得待完成的任务，待两项均成功结束且记录成功计时后才观察成功与泛型结果。时序由事件和任务状态判定，超时只用于结束挂起的验收进程。[默认拦截器实现](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/src/InterceptionDemo.Application/Interceptors/MeasureDurationWithPostAsyncActionInterceptor.cs)

同步异常在 `proceed` 处中止，调用方应直接收到对应异常。异步异常用实际返回的可控原任务触发，令其在附加动作结束前失败，检查代理任务会等附加动作结束，然后以 `Faulted` 传播原异常。以发出端异常和调用方实际收到的类型及标记对账，观察有无成功值和计时日志。按这组源码推导的约束记录原版实测，再用同一判据核对 R5。

## Risks / Trade-offs

- 原版还原、启动或行为可能偏离源码预期。保留失败命令、退出码、原始异常和可用的事件，按场景注明失败或缺证据。修复目标兼容问题后仍保留原始偏差与前后结果。
- 异步目标与附加动作可能重叠。只对事件之间有因果依据的先后关系和任务终态作断言，计时文本的数值仅用于记录。
