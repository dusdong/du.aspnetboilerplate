## ADDED Requirements

### Requirement: Mit14 源码候选可分开选择稳定观测与预览插桩

宿主 SHALL 可使用无 beta 的稳定观测依赖图，或显式选择含 Hangfire 插桩的预览组合。必须说明两者的作业追踪能力和迁移方法，保留既有调用。

#### Scenario: 选择稳定依赖

- **WHEN** 冷还原并运行 OpenTelemetry、Serilog 与 Both
- **THEN** 受测稳定图、输出及运行依赖无 beta 或残留预览插桩。单装不夹带另一模块，合装收到相同服务身份的日志、追踪、指标且无重复导出
- **AND** 关闭导出后无外发，本地日志仍可读。该选择不提供自动 Hangfire 作业跨度

#### Scenario: 保留或显式恢复作业追踪

- **WHEN** 用原 Mit14 和 HangfirePreview 分别启用追踪并执行隔离作业
- **THEN** 两者均可观察到作业跨度，名称保持 Hangfire，未泄露作业参数。更换为 Stable 后作业仍可执行，不再产生该自动跨度
