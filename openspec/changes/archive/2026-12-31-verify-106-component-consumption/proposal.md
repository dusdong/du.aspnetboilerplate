# 10.6 普通组件的公开消费与逐件验收

## Why

原账 `verified` 和[离线单件报告](../../../../docs/maintenance/106-item-verification.md#离线报告)能证明受理和公开实物，仍需证明消费者能从公开源安装并调用该版本。第 9–12 件提供两个同为 `0.2.0`、受控直接依赖均为 `Du.Abp [10.6.0]` 的样本，可以用同一流程检验交付和复用成本。

## What Changes

- 为 HangFire.AspNetCore、MailKit 提供同一纯包消费入口和离线复核方式。按包键选择已登记场景，关联签后归档、实际还原图、实载程序集及调用结果。
- 主包与符号分件验收。将消费回执、单件报告及关闭依据放在账外，分列已验、待补和失败。缺证时保留已受理事实并停止后件。
- 按[验收指南](../../../../docs/maintenance/106-component-acceptance.md)先做隔离回归，再分件另批正式实测。操作成本单列，不能凭进度推断自动化效果。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加普通组件按精确版本验证公开消费、主符关联和断点续核的要求。

## Impact

范围限于发行仓的验收工具、测试和指南。输入为经典仓 `aspnetboilerplate` 产出的[冻结主符归档](../../../../eng/stable_106_inventory.json)、公开签后件和 `net10.0` 独立消费者。实际工作流提交、前置、账号条件和证据基线待当次核对。测试驱动沿用已登记的 Hangfire.InMemory，不加入产品依赖。

保留七个子模块、包身份、依赖锁、工作流、账本格式、原报告及授权边界。无需改模板或启动生产服务。本提案不授权联网验收、正式操作或自动放行后件，不改变[正式任务 3.2](../../prepare-106-stable-publishing/tasks.md)及原 13、14 禁发规则。
