## Why

经典仓的两个工程链接同一批源码，分别以不同包名输出 Abp.AutoMapper.dll。统一工程已能处理两代引擎的配置构造差异。保留第二个生产入口会让应用选到重复程序集。

## What Changes

- **BREAKING** 移除产品专用适配器工程，停止从当前工作树制备旧五包。历史批次按原锁定提交复验。
- 默认和统一构建共用 Abp.AutoMapper，制包只允许 Du.Abp.AutoMapper。保留现有程序集、命名空间和公开接口。
- 增加生产工程唯一性检查，更新选包、源码与历史复验说明。

## Capabilities

### Modified Capabilities

- `automapper-package-consumption` 约束经典适配器的来源及输出身份。

## Impact

影响经典仓的适配器、制包脚本、回归测试及发行仓指南。引擎和集合扩展仍为各自独立的依赖。已交付包、批次清单和验收记录保持原样。
