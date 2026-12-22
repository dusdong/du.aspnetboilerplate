## ADDED Requirements

### Requirement: SimpleTaskSystem 维护版可独立还原 Web.Core

SimpleTaskSystem 的 .NET 10 维护入口 SHALL 在 Web.Core 直接要求 Microsoft.Bcl.Cryptography 至少 10.0.16，不依赖宿主抬升版本。

#### Scenario: 三个工程各自冷还原

- **WHEN** 按维护样例公开入口从各自空缓存还原并构建 Web.Core、Web.Host 和 Migrator
- **THEN** 三者均成功，Web.Core 声明下限生效，逐图列出实际版本和来源，任一图若含该依赖不得低于下限，不为无此依赖的入口补包

#### Scenario: 使用原版或历史入口

- **WHEN** 不启用维护模式或选择历史 net9.0 复验
- **THEN** 保留原目标和原依赖选择，不引入本次新增的直接引用

#### Scenario: 三路维护图的公告和运行资产

- **WHEN** 独立复核三个 .NET 10 维护入口
- **THEN** Web.Core 和 Web.Host 的 Microsoft.AspNetCore.Mvc.NewtonsoftJson 至少为 10.0.16，Web.Host 和 Migrator 的 log4net 至少为 3.6.0，保持原 Du 包版本
- **AND** 核实际运行资产、执行 JSON 往返和日志写入，复查直接与传递依赖公告，仍命中时明确阻塞
