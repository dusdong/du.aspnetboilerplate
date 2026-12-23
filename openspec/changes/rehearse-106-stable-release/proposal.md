# Proposal

## Why

[换版推演](../../specs/local-release-rehearsal/spec.md)给出依赖顺序，[签前复验](../../../docs/maintenance/prepare-106-stable-packages.md)核对整批实物。维护者还需要在完全离线时验证能否准确选中下一件、识别重复和错件，以及中断后从哪里继续。Mit14 预览账本只记录原批事实。

## What Changes

- 在发行仓新增 `eng/rehearse_106_stable_release.py`。只接受[已冻结的 10.6 签前批次](../archive/2026-12-23-prepare-106-stable-packages/tasks.md#2026-12-23-正式候选签前冻结)，复核实物后列出 52 件的顺序、摘要和前置。
- 默认只查看。显式选中下一件并核准摘要后，向独立目录新增一条本机演练记录。每次重新核对原件和已有进度。
- 不读取凭据，不登录、不上传、不制包或重签，不改旧入口、账本和冻结材料。演练不产生正式授权或公开验收结果。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `local-release-rehearsal` 增补稳定候选的离线单件选择与续演要求。

## Impact

发行仓新增 Python 入口、测试和维护指南。范围为 11 对框架 10.6.0、14 对组件 0.2.0 和 1 对 Du.AutoMapper.Collection 11.0.2。Du.AutoMapper 14.0.2 及原符号仅复用。只读核对发行仓和经典仓的 Git 对象及集合仓生产指针。七个子模块、包内容、消费项目与默认组合均不变。发布身份、实际写入及上架后消费另行验收。
