# Proposal

## Why

SimpleTaskSystem 已有真实 Angular 任务业务与 Identity 续期证据，现有后端仍为原版 .NET 8、ABP `9.1.0`。公开 `v10.5.4` 已供其他样例采用，本轮用 SimpleTaskSystem 验证完整任务应用从原版继续使用存量数据的条件，并为消费者留下可复跑的安装和恢复路径。

## What Changes

- 工作包 A 固定原版样例、Angular 19 冻结锁和隔离 SQL Server，执行原版 Migrator、默认登录、任务创建、指派、筛选及状态更新。记录实际迁移、种子、账号与任务，逐项目核实生产、构建工具、测试依赖及第三方兼容性，形成可复核的采用决定。
- 工作包 B 在 A 的原版实测和生产依赖决定可复核后，为同一样例增加可显式选择的 `net10.0` 公开包 Host 与 Migrator，保留可复跑的原版入口。仅从 nuget.org 冷还原，并逐入口核对所选签后资产、Release 输出、实际加载与 SQL Server 业务。
- 对公开入口分别验证 SQL Server 空库新装、原版任务在同库接续、默认登录及可选 Identity 自然到期续期。将原版恢复点还原至独立库，使用原版 Host 在新浏览器会话登录并核对原任务，逐项登记恢复点之后写入的保留边界。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加 SimpleTaskSystem 原版基线、公开包消费、任务和认证业务兼容及备份恢复的要求，沿用已有样例 Identity 与证据口径。[现行稳定规范](../../../specs/template-maintenance-package-consumption/spec.md)

## Impact

- 主仓规划基线是 `main@95cc272f31b8746d935cca8e0216f31c40eabe2b`，Samples 基线是登记的 gitlink `841814285e6a3663520d0b7fd1576ce2eb73c3c0`，目标目录为 `SimpleTaskSystem`。涉及 Samples 的六个后端生产项目、Angular 工作区及现有测试的兼容处置，以及主仓样例复验与文档入口。[样例说明](../../../../aspnetboilerplate-samples/SimpleTaskSystem/README.md)
- 公开目标以 `v10.5.4` 签后清单确定包身份，实际 Host 和 Migrator 图由样例的引用及所选目标资产确定。`Abp.TestBase` 与 `Abp.AspNetCore.TestBase` 的对应维护包缺少本批签后清单依据，按实际依赖边和公开可用性核实其影响。第三方依赖的具体版本、冲突和兼容结果在 A 核对、B 实测。[签后包证据](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)
- 拟声明范围为上述样例、冻结 Angular、受测 SDK 与运行时、浏览器和隔离 SQL Server 的实际组合。AUTH-02 共享失败及冻结 ERROR-01 沿各自活动任务执行。公告复查继续从现有审查检查点接续。[AUTH-02](../../validate-r5-angular19-auth-refresh/tasks.md) · [冻结 ERROR-01](../../validate-r5-angular19-user-error-recovery/tasks.md) · [维护审查规范](../../../specs/maintenance-release-review/spec.md)
