# R5 Webhook 保护公开版的维护审查

## Why

公开 `v10.5.4` 随 Webhook 保护更新了固定消费者实际解析的包。2026 年 12 月 2 日针对 `v10.5.3` 的审查留下独立的来源检查点和 AutoMapper #4688 待核实项，需要以签后新组合重新判断维护包是否需要再发补丁。[上轮审查](../../../../docs/maintenance/r5-public-patch-review.md#2026-12-02-公开应用视图保护版审查) · [本版公开发行](../../../../docs/maintenance/r5-public-release.md#webhook-1054-公开发行与运行验收)

## What Changes

- 固定两个公开发行及其源码、签后实物和原始消费记录。逐一比较固定模板的 `net9.0`、`net10.0` Web.Host 与 Migrator，用历史报告分别核对包图、输出和实际进程。
- 从 12 月 2 日各来源检查点续查三仓六分支、NuGet、GitHub 包公告、Microsoft 服务公告及主仓 Issues 和评论。在新四图上按实际解析包与上游原包身份和源码基点重新匹配，分别复核 Webhook #7221、视图 #7223、映射旧公告、未决事项和运行时适用性。
- 以签后 `Du.AutoMapper 14.0.1` 对 #4688 做有限正常对象的功能对照。记录结果和仍待补齐的证据后，按既有三态规则形成有条件的本轮补丁决定，并给出维护包、模板、运行环境、消费者行动及下轮起点。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 增加 Webhook 公开补丁的跨版四入口证据场景，以及固定映射引擎的兼容性复核场景。

## Impact

范围覆盖 `aspnetboilerplate`、`AutoMapper`、`AutoMapper.Collection` 三个生产子模块的发行身份和官方上游，Web.Host 的十三个维护包、Migrator 的十个维护包及所选的完整依赖闭包。运行判断按实际框架、平台和入口登记；Windows、其他 Linux 原生应用组合、其他数据库 Provider 和生产部署引用各自后续验收。AUTH-02 维持 2/4，冻结中的 ERROR-01 维持 4/5。[维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

规划阶段固定审查输入、验收口径和任务。实施阶段交付可复核的审查记录和补丁决定。源码或依赖修复、回补后的产品回归、补丁发行及生产采用由后续授权工作承接。
