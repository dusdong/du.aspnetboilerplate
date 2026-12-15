# Spec Delta

## ADDED Requirements

### Requirement: 经典 HangFire 与 TestBase 可按测试角色分别选用

经典框架仓 SHALL 支持从已有 net10.0 工程显式制备 Du.Abp.HangFire 和 Du.Abp.TestBase 的本地候选及其符号包，保留原程序集、命名空间和公共 API。两包均只精确引用选定的 Du.Abp 基础包作为框架依赖，第三方保持原身份。

#### Scenario: 独立测试工程从空缓存同时引用两件实包

- **WHEN** 仅从受控包源还原并运行测试消费者
- **THEN** AbpIntegratedTestBase 可建立测试模块和会话，HangfireIocJobActivator 能通过该容器解析作业并在作用域结束时释放实例
- **AND** 解析与实载的三件框架程序集和 Hangfire.Core 各自可从唯一来源追溯，未引入旧框架、工程引用或宿主版 HangFire

#### Scenario: 交接输入不匹配

- **WHEN** 基础包或离线资产缺失、摘要变化、内部版本范围错误或模块被替换
- **THEN** 核验失败并指出异常输入，原批次和普通源码入口保持可用
