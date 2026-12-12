# Proposal

## Why

Zero 已能从 Rider 启动真实后端，但资源健康和控制台输出还不能回答一次授权请求执行了哪些 SQL。Plastic 已使用两个 AbpCore 模块，直接搬入经典仓会遇到来源不清、协议不匹配、日志重复及敏感字段外泄的问题。

## What Changes

- 逐项查清来源，允许接收后在经典子仓维护两个独立可选工程。保留旧产品固定输入、公共类型和配置，分别判定本机候选与公开发行。
- 为新模板开发入口选择 Serilog，提供显式 Log4Net 回退。复用现有框架能力，统一三类信号的服务身份、导出设置和脱敏规则。
- 在源码和纯包模式核对同一请求的日志、追踪、数据库调用与指标变化，并回归独立入口及 Plastic。

## Capabilities

### New Capabilities

- `framework-observability`：框架可选日志与遥测的注册、导出、安全和故障行为。

### Modified Capabilities

- `abpcore-module-ownership`：增加可观测性源码逐项接收条件。
- `zero-binary-consumption`：增加含可观测性组件的纯包批次与旧线切换验收。
- `zero-template-runtime`：增加真实 Web.Host 的三种编排组合和信号关联验收。

## Impact

拟面向 net10.0 的经典 aspnetboilerplate、私有 Zero 模板及 Plastic 后端。新增经典仓生产的 `Du.Abp.Serilog`、`Du.Abp.OpenTelemetry` 候选，涉及 Castle、Serilog、OpenTelemetry、SqlClient、EF Core 和织入依赖。新版本、可公开范围及平台支持待验证。保留既有五扩展、19 包、历史 Log4Net 独立宿主和无 Aspire 路径。以上为提案阶段范围，实施进展见[实测回执](receipt.md)和[维护指南](../../../../docs/maintenance/framework-observability.md)。
