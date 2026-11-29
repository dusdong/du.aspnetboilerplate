# R5 匿名验收判定接入主仓 CI

## Why

`bc55f69` 的 GitHub Actions 回执只发现 `test_verify_r0.py`，维护者无法从该回执核对 BOOT-01、TENANT-01 和 LANG-01 的匿名证据判定回归。现有单次通配发现即使漏掉其中整组测试也可能返回成功，需要按组确认执行结果。[主仓维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md) · [LANG-01 既有 CI 证据](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#lang-01-匿名宿主语言切换)

## What Changes

- 为主仓增加独立的 GitHub Actions 检查 `verify-r5-anonymous`，从完整主仓检出使用 Python 3.12 和标准库执行同一个本地可复跑入口，复用现有三组判定用例。
- 逐组显示用例发现数、实际执行数、失败数、错误数和跳过数。整组缺失、零项或全跳过，或任一断言、加载、执行出错时，检查返回失败。
- 让匿名脚本及其共享依赖、测试与夹具、CI 入口和工作流变更触发该检查。优先复用符合条件的仅修改匿名实现脚本的 GitHub 推送，按各自对应的 SHA 登记实施运行和自动触发证据。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加可单独识别、逐组校验、自动触发且可追溯的 R5 匿名 Python 回归检查。

## Impact

实施落点是主仓 `eng/tests/`、`.github/workflows/` 和现有匿名验收指南。规划基线为主仓 `92d1c9e103004964b70d46cc5dfca3545e17e000`，首个干净检出的 Python 3.12 结果和实际 GitHub 检查身份在实施时登记。

固定 Angular 19.2.1 模板的双包 production 和全公开冻结前端、公开 R5 `v10.5.2` Web.Host、Chrome 与 SQL Server 的正式验收继续按现有指南取证。R0 复验继续使用原入口。本次实施范围限于主仓 CI 和证据登记，组件子模块、NuGet/npm 产物和消费项目无需改动。CONF-01 仍是独立的后续候选。[匿名验收指南](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md) · [消费者稳定规范](../../../specs/template-maintenance-package-consumption/spec.md)
