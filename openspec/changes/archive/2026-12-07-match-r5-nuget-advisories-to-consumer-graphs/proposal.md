# Proposal

## Why

维护者已经可以从普通克隆比较前后两轮 NuGet 公告。即使公告集合相同，消费者更换一个传递依赖也可能首次落入已有公告的版本区间。12 月 6 日曾按实际消费图做过这项判断，复算入口依赖验收机上的脚本和已编译的程序。[已交付的快照命令](../../../../docs/maintenance/r5-nuget-snapshot-diff.md) · [按原图抽查的实例](../../../../docs/maintenance/r5-post-release-review-2026-12-06.md#独立抽查与公开复跑)

## What Changes

- 让接手者在普通克隆中用一轮完整快照、指定消费图及有出处的上游映射，离线列出各入口实际包名和上游原名的版本区间命中。
- 区分每个入口的最终图和参与构建的项目子图，保留直接引擎三个运行阶段的归属。结果能定位到具体输入，材料不足时标明缺项。
- 用 12 月 6 日原件与小样本验收。下一次维护窗口沿现有检查点使用已验命令，维护者结合签后实物、实载、回补及其他来源更新包侧决定。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 扩充“上游修复及公告须按实际适用性判定”，使按入口匹配完整 NuGet 公告的结果可在普通克隆复核。

## Impact

交付范围为主仓维护工具、定向用例、消费图交接说明和历史复核记录。首批输入覆盖独立引擎、Collection、两版适配器、固定模板与 SimpleTaskSystem。各子仓、NuGet 包和应用部署继续使用各自已登记的基线。[输入范围与历史对照](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md)
