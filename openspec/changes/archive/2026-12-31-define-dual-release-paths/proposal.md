# 正式新批按冻结清单批量推送，失败按键重跑

## Why

10.6 普通余件由维护者一次核准范围。作业运行后，[控制端](../../../../eng/release_hosted_batch.py#L294-L306)自动复核并更新草稿附件标签，完成二次放行。独立主符、前置公开等待及逐件中断查证增加了维护成本。[P2–P6](tasks.md)验证了选件、实包消费和隔离执行，但没有验证新批正式推送。对尚未冻结且采用新契约的版本，决定复用既有制备和核验能力，按[新批规则](../../../../docs/maintenance/nuget-batch-policy.md)简化执行。

## What Changes

- 按[候选变更](../2026-12-31-compare-portable-pdb-delivery/proposal.md)接收每个新包版本一份主包的清单。按依赖排序，一次核准范围，在作业内按需 OIDC 登录，官方 CLI 逐件跳重、限流、有限退避。取消草稿二次放行、全批预记未决和前置公网索引等待。
- 失败按键汇总，独立件继续。授权内可重复请求同键同件，可筛选重跑。409 只记待核，批末用真实签后实物和消费决定结果。只读查证不授予写权限。
- 沿用原变更与证据，不把旧样例的禁止重发、双归档计数、逐件等待或一次性恢复套给新批。无需独立正式试点。

## Capabilities

### Modified Capabilities

- [dual-release-paths](specs/dual-release-paths/spec.md) 定义选件、冻结范围、日常执行、按键恢复、退出和旧路径隔离。
- [public-package-release](specs/public-package-release/spec.md) 定义新批正式授权、官方推送、失败分类、回读、签后复用和公开消费。现行[10.6 余件](../../plan-106-successor-acceptance/proposal.md)继续使用原契约。

## Impact

适用经典框架、AutoMapper 和 AutoMapper.Collection 的新 NuGet 版本及其传递依赖，以纯包 .NET 消费者与适用宿主核验。具体生产提交、签名策略、执行身份、范围和支持矩阵由各批核准。普通换版仅改数据，无需新增平台或常驻服务。旧版本、定稿和独立修订不迁移。发行仓已实现第三版选件、托管推送、按键恢复与批末核验，通过[隔离开发验收](tasks.md#p7-新契约实施与验收)。未改七个子模块、旧实物、登录策略或 npm。实际受信入口与公开消费未验，不授权外部操作。
