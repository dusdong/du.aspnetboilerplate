# Spec Delta

## ADDED Requirements

### Requirement: 可观测性模块按来源独立交接

维护者 MUST 分别登记 Abp.Serilog 和 Abp.OpenTelemetry 的文件来源、修改、声明、接收决定、唯一生产仓和旧版取件路径。源码接收、本机候选和公开发行 SHALL 各有证据。

#### Scenario: 部分文件来源不清

- **WHEN** 一个模块仍含无法确认公开条件的文件
- **THEN** 该模块保留原生产仓，不进入公开树或公开包，另一模块可独立审查

#### Scenario: 完成交接

- **WHEN** 某模块获准接收且经典仓独立还原及兼容验证通过
- **THEN** 新修复只从经典仓生产，原产品可按固定输入恢复，公开发行仍需单独核验
