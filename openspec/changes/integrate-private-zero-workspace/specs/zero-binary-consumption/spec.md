# Spec Delta

## ADDED Requirements

### Requirement: 真实模板入口仅从候选包取得框架依赖

在包消费模式下，模板 Web.Host 和 Migrator SHALL 能仅携带各自的入口、资源与配置，从空缓存按各自需要还原固定的模板层及框架依赖。使用真实私包和允许来源的原厂组件，保留历史源码构建入口。

#### Scenario: 移除框架和产品源码后发布

- **WHEN** 消费目录不含旧 AbpCore、模板库源码、Utilities 或业务产品目录，两入口各自执行还原与 Release 发布
- **THEN** Web.Host 通过 Web.Core 取得完整六层模板，Migrator 只取得迁移所需层，两份还原图均无回指源码的项目依赖
- **AND** 包来源、版本、归档摘要、发布 DLL 和实际装载的关键程序集可逐项核对，原厂授权保持生效

#### Scenario: 缺包或出现重复提供方

- **WHEN** 指定包缺失、来源不符，或经典包与 Du 包在同一目标下提供相同的运行时程序集
- **THEN** 验收失败并定位到对应入口、包和程序集，不借用其他批次、机器缓存或相邻源码补齐

#### Scenario: 产品适配器与公共适配器分别消费

- **WHEN** 分别还原产品用的 AutoMapper 16.2.0 与 Collection 13.0.0 组合，以及既有公共 14 与 11 系列组合
- **THEN** 各自仅加载一份与该组合匹配的 Abp.AutoMapper.dll、映射引擎和集合扩展，已验映射行为保持一致

### Requirement: Utilities 按实际使用的组件接入候选

模板核心消费 SHALL 不依赖 Utilities。可选组件可按契约引用模板包，不得从业务产品或模板源码目录取得依赖。

#### Scenario: 选装客户端与模板消费者

- **WHEN** 在不同的空缓存中分别还原独立 WebClient 和使用模板契约的 WebService
- **THEN** 前者无需模板层即可验证客户端配置，后者从指定候选取得 Application 及其依赖并验证用户与租户契约，均不引入无关工具组件

#### Scenario: Utilities 不可用

- **WHEN** 未检出 Utilities 且包源中没有 Utilities 包
- **THEN** 模板两入口仍可执行包消费和运行验收，未执行的选装测试单独登记
