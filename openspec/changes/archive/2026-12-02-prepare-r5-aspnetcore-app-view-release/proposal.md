# Proposal

## Why

应用视图保护已经回补并随主仓交付源码，本地预发行实物已通过固定模板的视图、业务和两条回退验收。消费者采用正式版本前，需要从可公开定位的生产提交制备单个正式版本的主包和符号包，并用这对实物复验既有业务。[源码交付与 CI](../../../../docs/maintenance/r5-app-view-protection.md#源码交付与-ci) · [正式发包准备](../../../../docs/maintenance/r5-app-view-protection.md#正式发包准备)

## What Changes

- 以公开 R5 `v10.5.2` 的十三包组合为基线，仅制备新版本 `Du.Abp.AspNetCore`。核对正式版号和主仓 tag 的可用性、生产提交所需授权和实际发布者权限，确定可单独制备正式包的入口。其余十二包沿用该公开组合。
- 从干净生产提交冻结一对实际 `.nupkg` 和 `.snupkg`。验证两个目标的依赖、程序集、调试符号和源码身份，留存预发行原件及其回补前基点元数据。
- 用待发主包和已核对的沿用归档复验两代四入口、正常视图、登录与授权查询、新装及同库升级，并分别实跑保留宿主保护的公开 R4、R5 同库回退。
- 交接待发实物、支持范围、安装说明草案及后续发行触发条件。前三个工作包验收通过即可完成本地待发交接。tag、主包与符号上传、公开回读及 GitHub Release 按第四工作包的触发条件接续。

## Capabilities

### New Capabilities

### Modified Capabilities

- `release-candidate-verification` 增加应用视图保护单包的正式制备、冻结、实际待发消费和本地交接要求。

## Impact

框架子仓涉及 `Abp.AspNetCore` 的单包正式制备和包内安装说明，保留 `Abp.AspNetCore.dll`、`Abp` 根命名空间及既有公开类型。主仓负责待发组合、来源核验及消费证据。模板固定为 `2e9536872673a7ff1986a19e798c51684d16afe5`，使用其 `net9.0` 和 `net10.0` Web.Host 与 Migrator、登记的冻结 Angular 实物与隔离 SQL Server。新安装以 `net10.0` 为目标，`net9.0` 实测覆盖存量接续。公开源发行按既有规范经相应批准后接续。[模板消费规范](../../../specs/template-maintenance-package-consumption/spec.md#requirement-冻结模板的两代-host-可追溯到同一应用视图保护候选) · [公开发行规范](../../../specs/public-package-release/spec.md)

公告水位续查、部署方的入口暴露与 Razor 运行时编译核实，以及 AUTH-02 和 ERROR-01 的活动验收按各自入口推进。[下一轮 R5 工作计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)
