# Spec Delta

## ADDED Requirements

### Requirement: 可观测性批次独立锁定和恢复

模板与 Plastic 消费者 SHALL 能从空缓存、限定来源按所选批次还原，每个可观测性程序集 MUST 只有一个提供方。

#### Scenario: 新批次通过纯包验证

- **WHEN** 无框架及模板层源码的消费目录使用新批次
- **THEN** Web.Host 实际加载锁定的 Abp.Serilog.dll 和 Abp.OpenTelemetry.dll，迁移器按需还原，不依赖宿主专用配置

#### Scenario: 拒绝混用并恢复

- **WHEN** 发现同名 DLL 多来源、缺包、错版或内容摘要不匹配
- **THEN** 拒绝该批，清空本轮生成物并换独立缓存后，模板可从原 19 包和 Log4Net 运行，Plastic 可恢复各自固定版本与配置
