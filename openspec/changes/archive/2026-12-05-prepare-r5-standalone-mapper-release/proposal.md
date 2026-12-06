# Proposal

## Why

直接引用 `Du.AutoMapper 14.0.2-local.1` 的消费者已验证 #4604 修复。稳定版会改变包身份中的版本和随包说明，维护者需要用拟上传的确切归档重新建立来源、符号、修复及回退证据。[范围评估](../../../../docs/maintenance/r5-mapper-4604-release-scope.md#供维护者选择的发行路径)

## What Changes

- 将独立引擎的制包与消费入口整理成可在普通克隆运行的步骤。可先用已登记的本地候选演练。
- 维护者选定直接引擎和稳定版号后，冻结一个主包和一个符号包，用同批实物验证冷还原、正常业务与回退。交给发行方的终点为本地待发。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `release-candidate-verification` 增加独立引擎稳定包制备及从精确旧闭包升级、回退的验收场景。

## Impact

AutoMapper 子仓负责生产源码、Release、ApiCompat、主包与符号包。主仓负责独立消费、冻结清单和交接。沿用签后 `14.0.1` 作为旧版对照。Collection、两版适配器及模板和样例六个历史入口保留各自的支持范围。选择联动发行时另按已选根包修订计划。

## 归档结果

2026-12-05 本地制备 6/6。稳定版 `Du.AutoMapper 14.0.2` 的主包和符号包处于本地待发。独立引擎验收的一项需求与三个场景已同步。[制备任务](tasks.md) · [稳定规范](../../../../openspec/specs/release-candidate-verification/spec.md#requirement-独立映射引擎的待发归档可由直接消费者验证) · [冻结清单与回退](../../../../docs/maintenance/r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) · [公开发行任务](../2026-12-06-publish-r5-standalone-mapper-release/tasks.md)
