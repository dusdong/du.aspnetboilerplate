## ADDED Requirements

### Requirement: 经典映射适配器只有一个生产工程

经典框架 SHALL 只从 `src/Abp.AutoMapper/Abp.AutoMapper.csproj` 构建映射适配器，只以 `Du.Abp.AutoMapper` 制包，保留 `Abp.AutoMapper.dll`、`Abp.AutoMapper` 命名空间及经典接口。版本或产品差异在该工程内处理。

#### Scenario: 同一工程适配两代引擎

- **WHEN** 选择默认 14/11 源码构建或统一 16/13 构建
- **THEN** 两者使用同一份适配器源码，分别通过对应的映射回归。引擎和集合扩展各自独立提供
- **AND** 若其他生产工程输出同名程序集、复用该适配器源码另行制包或恢复产品专用适配器，仓内检查失败

#### Scenario: 复验历史产品组合

- **WHEN** 需要复建历史五包或验证原产品适配器
- **THEN** 使用该批锁定的历史提交、工具和依赖，不从当前工作树生产第二个适配器，也不改写已交付清单
