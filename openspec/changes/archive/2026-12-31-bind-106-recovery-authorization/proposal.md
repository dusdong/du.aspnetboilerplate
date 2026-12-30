## Why

**已撤回专用登记与阶段许可的部署方案。** 原意向和首次作业已有可核的原始回执。独立安装、许可代次和已用目录增加了部署与复读负担，也不能证明 NuGet 当前是否已受理。

## What Changes

移除本地专用登记、计时预算、按阶段消耗及其接入代码。普通发行的既有时限和原账锁保留。现行决定见[第 10 件专项评审](../2026-12-31-recover-106-unsent-item-10/design.md)。

## Capabilities

### Modified Capabilities

- `public-package-release` 保留[停止条件](design.md)，撤回旧方案的专属前置要求。

## Impact

保留原件与 Git 历史。怀疑回退或结果不明时，先核对真实运行及发布渠道。禁止用旧登记恢复发送权。不授权任何现场操作。
