# Proposal

## Why

12 月 5 日的六入口审查继续要求两个历史 .NET 9 入口迁往 .NET 10。模板实测已给出同库升级和回退路径，当前交接仍缺具体部署的源版本、目标组合和可恢复备份。部署负责人需要能先交付准备结果，取得输入后再按同一份记录验收。

## What Changes

- 为实际采用公开 R5 包的存量应用登记 Web.Host 与 Migrator 各自的源码、包图、宿主、共享框架、数据库和恢复点。
- 在已确认的隔离库串行复验源端基线、目标 Migrator 接续和目标 Host 同租户读回，把证据、未执行阶段和恢复边界交给采用方。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 扩展“存量应用可按已验组合判断迁移准备情况”，补充现场输入不齐及输入到齐后的交接场景。

## Impact

主仓维护现场记录和证据入口。免费模板作为 12 月 5 日历史对照，12 月 7 日选定的现场应用为 Samples 自维护的 SimpleTaskSystem。包以 `v10.5.4` 签后组合及现场实际解析图为准。经典框架、AutoMapper 与 AutoMapper.Collection 沿用公开包。范围限于所登记的 SQL Server 隔离演练，部署名称、SDK、目标补丁和 OS/RID 见现场记录。[现场输入与验收记录](../../../../docs/maintenance/r5-site-runtime-migration.md)
