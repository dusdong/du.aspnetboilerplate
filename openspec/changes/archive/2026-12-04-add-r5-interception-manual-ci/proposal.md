# Proposal

## Why

现有 InterceptionDemo 指南要求人工调整入口参数和回执目录才能分别跑完原版与公开 R5。一个随仓命令可以减少漏跑一侧的机会，并让维护者从真实手动作业核对指定 gitlink 的双侧行为。

## What Changes

- 将 Samples 指南的公开复跑步骤收为一个命令，分别输出两侧冷还原、Release 构建、实载包与逐例结果。
- 主仓增加仅手动触发的 GitHub Actions 工作流，运行该命令，核对事件与两仓提交身份。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加 InterceptionDemo 双版本复跑命令及手动 CI 的验收要求。

## Impact

涉及 Samples `InterceptionDemo` 的验证命令和使用说明、主仓工作流及回执入口。规划基线 `85c74c5` / `d4e6c6c0` 已有双侧十五例。首次托管验收接续工作单元变更取得双侧十七例回执并接入主仓后的提交。
