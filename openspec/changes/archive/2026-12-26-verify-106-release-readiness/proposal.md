# Proposal

## Why

10.6 的冻结索引登记 26 对新归档，部分同版已可匿名下载。维护者需要知道下一件应当核对哪份实物、已有公开结果的可信范围，以及现有单件工具能否接续。计划快照里的缺件记录不能反映另行保管的定稿，发行前置也不能直接和 nuspec 依赖比较。误判会造成同版重制或重复上传。

## What Changes

- 增加面向 10.6 的离线核验结果，分别列出定稿、独立修订和复用引擎的身份、依赖、观察与消费证据。
- 区分已占用、未取得、内容冲突和未核。列出写入工具的接续限制，不改变其连续序号、单件审批和停止条件。
- 区分仓库签名、受控的测试作者签名和账户强制作者签名。缺失的必要证据按项报告。
- 在[标准队列](../../../../docs/maintenance/106-standard-batch-plan.md)记录可复核的迁移样例，不修改原索引、草稿、正式账本或历史回执。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `release-candidate-verification` 增加同版部分公开后逐件核验定稿、依赖、签名和真实消费证据的条件。

## Impact

发行仓负责核验。经典框架与 AutoMapper.Collection 提供固定生产对象，Du.AutoMapper 引擎只复用。七个子模块、包身份、依赖、源码及运行行为不变。拟验范围为 `net10.0` 最小消费者、受控闭包和代表性宿主，兼容范围按实际验证记录。

[双路径设计](../../define-dual-release-paths/proposal.md)定义通用状态与只读边界，[稳定版单件发行](../../prepare-106-stable-publishing/proposal.md)负责正式放行。本变更只增加发行前的只读核验，不实现上传、账户设置、重签、换批写入、Release 或生产切换。
