# R5 应用视图保护公开版的维护审查

## Why

公开 `v10.5.3` 已发行。2026 年 12 月 1 日 18:16 的审查针对上一版 `v10.5.2` 作出补丁决定，其包图和公告匹配需要按新公开组合复核，后续查询则继续沿用该轮完整的分支和来源检查点。

## What Changes

- 核对 `v10.5.3` 公开身份和三个生产 gitlink，以签后实物区分新发的 `Du.Abp.AspNetCore 10.5.2` 和十二个沿用包。按两代 Web.Host 与 Migrator 四入口对照 `v10.5.2` 的维护包和完整依赖闭包，并记录原图、进程证据及缺项的可复跑入口。
- 从 18:16 逐来源接续上游、包公告、Microsoft 服务公告及公开消费者反馈。以新图和双重包身份重新匹配，逐项复查未决事项，交付本轮证据、三态补丁决定、各方行动和下一轮起点。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-release-review` 补充单包公开补丁后的四入口证据与跨版续查场景，沿用既有历史场景。

## Impact

本次覆盖 `aspnetboilerplate`、`AutoMapper`、`AutoMapper.Collection` 三个生产子模块的发行身份及官方上游，两个公开发行、十三个维护包及固定模板的 `net9.0`／`net10.0` 两种入口。支持范围引用已核对的消费与运行证据，部署暴露、有效 Razor 配置和其他环境按各自证据判断。

本变更对应工作包 3 和 4。三份发行文档收口（包 1）与符号核验器遇 404 时的大写 GUID 回退（包 2）分别沿用现有发行规范，审查可直接使用现有公开附件和已验回执。AUTH-02、冻结中的 ERROR-01、生产部署、产品与工具修复、子仓变更、发包与发行另有边界。[公开发行记录](../../../../docs/maintenance/r5-public-release.md#应用视图保护单包公开发行结果) · [18:16 检查点](../../../../docs/maintenance/r5-public-patch-review.md#1816-增量复核)
