## Why

10.6 的稳定制备删掉了现有作业追踪。宿主升级会失去自动作业跨度，且维护者需管理两套观测路径。复用原声明可消除这一行为差异，减少后续维护工作。

## What Changes

- 沿用 Mit14 已声明的第三方依赖，恢复自动插桩与许可声明。
- 仅重制观测包及符号，隔离验证签后副本，离线核对未决首件与两批顺序。保留历史入口和正式托管绑定。

## Capabilities

### Modified Capabilities

- `framework-observability` 统一源码作业追踪。
- `release-candidate-verification` 修订签前与签后验收，增加换批离线核对。

## Impact

涉及经典仓源码验证、发行仓制备和消费工具。无对外写入、版本切换或历史覆盖。
