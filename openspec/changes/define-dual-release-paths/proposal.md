# Proposal

## Why

Du.Abp 已经具备冻结包、单件授权、官方 NuGet CLI、公开回读和真实消费验收等能力。现有入口按历史批次逐步形成，日常发行与异常恢复的状态、清单字段和脚本边界仍分散在多个工具中。单人维护时，这种分散会增加查找成本，也容易把一次查证误当成重新上传许可。

固定 10.6 的只读核验已联验。版本、包数、依赖和历史特例仍散在多处脚本，连普通补丁也难以复用。沿用本变更的两条路径，把版本差异放入数据，让单人维护者核准一批明确对象后，按状态处理例外。

## What Changes

- 面向新批次按版本计划、变化和依赖闭包选件。用同一套工具制备、核验、公开回读和恢复，保留现有命令、工作流和历史读取。
- 以 `plan/build/verify/publish/status/recover` 约定动作与结果，发行仓独立提供选件、拓扑排序及执行能力，调用方只提供输入与证据、路由和展示。保留既有只读语义。
- 新批日常路径拟一次授权冻结清单，逐件自动留意向、放行和验收，常规不逐包人工审批。授权与凭据分开。未知先停，明确未受理才可另批一次恢复。
- 以不同版本、不同包数和普通补丁验证操作成本，分开记录模拟、候选和公开实包消费、真实发送与生产状态。符号分发选择须先实测再决定。

## Scope

本轮仅更新发行仓文档、设计、增量规范和后续任务。P1 的[已验范围](../../../docs/maintenance/106-release-readiness.md)不扩大。P2、P3 尚未实施。[10.6 单件授权](../prepare-106-stable-publishing/proposal.md)和[既存登记](../../specs/public-package-release/spec.md)继续按原规则执行，不能套用新批授权。[第 14 位独立符号](../prepare-106-independent-symbol-release/proposal.md)只处于提案阶段。

## Out of Scope

- 不替换 10.6 历史恢复入口，不重写历史账本，不重命名历史材料。
- 不新增常驻分支、服务、数据库、定时任务或发布平台。
- 不把 API key 写入脚本、NuGet.Config、工作流文件、清单或日志。
- 不自动创建标签、草稿、GitHub Release，不切换默认版本，不执行生产部署。

## Capabilities

### New Capabilities

- `dual-release-paths` 定义日常发行、异常恢复及共用的只读证据视图。10.6 具体核验见[候选核验变更](../archive/2026-12-26-verify-106-release-readiness/proposal.md)。

### Modified Capabilities

无。本轮先冻结独立契约，后续实现阶段再按验证结果提出对 `public-package-release` 的增量修改。

## Impact

后续按[实际调用链](design.md#现有工具职责)分组迁移发行仓工具。候选来自经典框架及适用的 AutoMapper、AutoMapper.Collection 等组件，以纯包 .NET 消费者和受影响的代表宿主验收 NuGet 主包、调试符号及传递依赖。下个版本、基线提交、包数、符号选择和支持范围须由当批确定。本轮不改七个子模块、npm 流程、依赖、工作流、冻结材料或正式账本，不授予任何外部操作权限。
