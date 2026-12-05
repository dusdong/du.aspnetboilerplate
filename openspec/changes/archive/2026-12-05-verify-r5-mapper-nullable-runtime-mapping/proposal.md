# Proposal

## Why

AutoMapper #4604 在历次公开补丁审查中持续待核实。上游示例的扩展方法返回 `int`，目的成员是 `int?`，成员配置启用 `MapAtRuntime()`。公开维护引擎尚缺这组正常映射的签后实包证据。

## What Changes

- 用一个直接消费签后 `Du.AutoMapper 14.0.1` 的最小消费者对照上游的非空与空输入，留下普通克隆可以复跑的材料。
- 将该配置的业务值、异常或缺项与包和实载 DLL 身份关联，按实测更新 #4604 的复查处置。
- 在已完成的两轮实测基础上，补齐普通克隆中公开复跑命令的验收。执行错误、缺失或矛盾的回执必须可见，选择的输出目录应能隔离上级 MSBuild 配置。
- 离线比较时核对每份回执所属的轮次，在复制或互换回执时指出错误。已有两份真实观测继续作为正例。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `automapper-package-consumption` 增加签后引擎在扩展方法与可空目标成员组合中的定向兼容验收。

## Impact

主仓维护消费者验收与兼容记录。参考源码为 AutoMapper 子仓固定的 `54f6277a` 和上游 #4604 合入提交 `d9c1fbb2`。本次检验引擎独立消费，模板、Collection 和适配器沿用现有验收范围。是否需要修改引擎由实包读数决定，若有偏差再独立评估。[12 月 5 日签后输入](../../../../docs/maintenance/r5-public-patch-review.md#2026-12-05-公开维护窗口决定)
