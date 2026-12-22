## Why

10.6 的 Mit14 公开预览通过观测模块传递引入 Hangfire beta 插桩。框架动态查询、HTML 清洗和解析器的更新需要验证真实调用。SimpleTaskSystem.Web.Core 独立还原时，宿主解析到的较高版本也不能保证中间工程的依赖下限。另有后台工作者引用的 94pm 文章尚待核实。

## What Changes

- 为下一候选增加显式 Mit14 源码验证入口，分开稳定依赖与自选 Hangfire 预览插桩，保留已有入口。按实测确定查询、清洗和解析器版本。
- 复核 Abp.Extension 后台工作者的来源、实际使用范围及通知，单列未证实事项。
- 仅在 SimpleTaskSystem 的 .NET 10 维护入口提高 Web.Core 的 Microsoft.Bcl.Cryptography 和 Microsoft.AspNetCore.Mvc.NewtonsoftJson 下限，并提高 Web.Host、Migrator 的 log4net 下限。独立验证三个工程。

## Capabilities

### Modified Capabilities

- unified-mit-components 规定候选源码选线、依赖行为和扩展来源证据。
- framework-observability 规定 Hangfire 插桩选择和三信号兼容。
- template-maintenance-package-consumption 规定维护样例独立依赖下限。

## Impact

涉及 aspnetboilerplate 的 Abp、Abp.HtmlSanitizer、Abp.OpenTelemetry、Abp.Serilog 联验和 Abp.Extension 来源说明，以及 aspnetboilerplate-samples 的 SimpleTaskSystem。限 .NET 10 隔离开发验证。保留 v10.5.4 稳定组合与既发预览、既有锁和历史回执。本次不冻结、制包、发布、切换默认版本或部署。
