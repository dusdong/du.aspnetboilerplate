## REMOVED Requirements

### Requirement: Mit14 源码候选可分开选择稳定观测与预览插桩

**Reason**: 两套插桩路径导致稳定宿主丢失追踪。
**Migration**: 使用 Stable 即可保留原自动插桩，历史批按原提交复验。

## ADDED Requirements

### Requirement: Mit14 源码候选统一作业追踪

Mit14 的稳定目标和原源码入口 SHALL 使用同一作业插桩声明，正常解析声明版本，保留既有调用。无需选择独立追踪通道。

#### Scenario: 运行观测模块

- **WHEN** 冷还原并运行 OpenTelemetry、Serilog 与 Both
- **THEN** 单装不夹带另一模块，合装收到相同服务身份的三种信号且无重复导出，关闭导出后无外发，本地日志仍可读

#### Scenario: 执行隔离作业

- **WHEN** 在稳定目标或原 Mit14 启用追踪并执行带合成参数的作业
- **THEN** 作业执行成功，恰有一个名为 Hangfire 的作业跨度，导出不含参数标记
