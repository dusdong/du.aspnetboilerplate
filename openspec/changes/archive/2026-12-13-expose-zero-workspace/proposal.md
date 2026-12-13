# Proposal

## Why

隐藏目录和主仓忽略规则让维护者难以发现 Zero 模板的本地改动。需要在日常工作区直接查看私仓源码和各仓进度，同时保持匿名检出和原有回退批次可用。

## What Changes

- **BREAKING** 私仓从 `.private/` 移到主仓根目录，保留独立 Git 根。同步初始化、模板路径、检索与操作指南。
- 提供多仓状态入口和本地编辑器配置，按仓展示进度。新运行产物放入 `.local-runs/`，历史批次保留原绝对路径。
- 保留公开子模块和主仓排除私有内容的规则。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `abpcore-module-ownership` 增加本地源码可见性、分仓进度与历史批次保护要求。

## Impact

涉及主仓、私有模板以及同级的 AbpCore、Utilities 和经典框架路径。现有六个公开 gitlink、包版本、发布和 CI 入口不变。验证本机存量工作树和临时仓初始化。
