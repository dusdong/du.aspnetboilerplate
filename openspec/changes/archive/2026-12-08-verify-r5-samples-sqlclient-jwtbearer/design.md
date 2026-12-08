# 两代双入口的定向运行复验

## Context

12 月 8 日两组还原图已经逐项对账。本批直接复用同轮四份框架依赖发布目录、各自的 assets、deps、入口 DLL、独立构建记录和保管的 NuGet 原包。本机保管目录为主仓 Git 目录下的 `r5-samples-preflight-handoff-20261208`。取件方可用其中的 `C/取件索引.json` 中各位置的 `publish`、`assets` 和 `buildRecord` 定位原件，普通克隆从保管方另行取得所需文件。[四入口取件与摘要](../2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [还原图差异](../2026-12-08-compare-r5-consumer-restore-graphs/receipt.md#两组实测)

规划时逐项读取了下表的 nupkg 成员与发布文件，六项字节均相同。这是静态取件结果，进程实载和业务回执由 A、B 采集。

| 入口 | SqlClient 的版本和待核成员 | JwtBearer 的版本和待核成员 |
| --- | --- | --- |
| .NET 9 Migrator、Web.Host | `5.1.6`，`runtimes/unix/lib/net6.0/Microsoft.Data.SqlClient.dll` | 仅 Host，`9.0.10`，`lib/net9.0/Microsoft.AspNetCore.Authentication.JwtBearer.dll` |
| .NET 10 Migrator、Web.Host | `6.1.7`，`runtimes/unix/lib/net9.0/Microsoft.Data.SqlClient.dll` | 仅 Host，`10.0.15`，`lib/net10.0/Microsoft.AspNetCore.Authentication.JwtBearer.dll` |

## Goals / Non-Goals

本次 A、B、C 共同完成一次迁移交接。A 封存固定 .NET 9 源端，B 交付可独立重跑的 .NET 10 常规验收路径，C 核对两代材料。后续常规维护按影响运行 B 的相应入口。源端材料读取、迁移或回退路径变化，或具名旧应用受影响时，再选取 A 中对应的离线或现场复验。既有源码引用、包 TFM 及独立映射引擎按各自的发行承诺验收。[运行时支持政策](../../../../docs/maintenance/r5-runtime-support-policy.md) · [首批源码引用要求](../../../specs/runtime-migration/spec.md#requirement-同仓既有源码引用可继续使用-net-9)

交付一份采用方能复用的步骤和一份带实例的脱敏回执，供采用方核对进程加载的文件、入口实际连接的数据库，以及同一 Host 对有效会话与无凭据请求的处理结果。每代使用自己的新隔离库。12 月 7 日的同库升级、前后备份和恢复读回沿原回执保留。本批结论仅覆盖固定 Samples、macOS ARM64 和实际记录的 SQL Server 环境。[原现场验收](../../../../docs/maintenance/r5-site-runtime-migration.md#samples-目标接续与恢复回执)

## Decisions

1. **分代并行、代内串行。** A 运行 `net9.0`，B 运行 `net10.0`。每包先 Migrator、后 Web.Host。各用本轮新建并可核对归属的隔离实例和库、工作目录、环回端口及业务键。优先安排 B。资源有限时先跑 B，再执行 A 的一次性历史交接。规划时已确认本机有 .NET 与 ASP.NET Core 的 `9.0.10`、`10.0.15`，既有复跑指南固定摘要的 SQL Server Developer 镜像可在本地读取。执行时记录实际 SDK、共享框架、容器镜像和 SQL 版本。[隔离实例与入口](../../../../docs/maintenance/r5-site-runtime-replay.md#新建隔离实例并启动指定入口)
2. **先认发布物，再认实载。** 从预登记的项目、角色和完整 target 出发，用归档独立摘要核对 assets、deps、清单和入口 DLL，在工作副本上运行。对关注包记录解析版本、nupkg 文件摘要、精确成员、发布相对路径和实载路径。SqlClient 同名 DLL 有通用、Unix 和 Windows 资产，Host 还有编译引用。以对应 PID 实际加载的路径和 SHA-256 完成对账。JwtBearer 的包内 `lib/<tfm>/` 成员对应 Host 发布根目录文件。包文件摘要按实际字节计算，和资产内容哈希分栏记录。
3. **业务证明取自当前入口。** 复用仓内观察器采集 PID、加载位置、摘要、迁移命令连接和带请求标记的用户查询。每代 Migrator 运行到退出 `0`，将迁移命令实际连接与独立 SQL 取得的实例、库名及迁移历史对账。该代 Host 使用相同隔离库，以 `Default` 租户的获授权会话准备唯一业务键。在同一受保护的 `User/GetAll` 查询上，使用全新无凭据请求确认 HTTP 401，再用有效 Bearer 确认 HTTP 200、唯一业务行以及同库 SQL 读回的租户和用户 ID。用运行编号、Host PID、查询标记和连接关联成功请求，另行保存拒绝请求的状态与结果。只登记脱敏结果，凭据和完整令牌留在执行方私有临时材料中。[观察器](../../../../eng/r3-template-observer/StartupHook.cs) · [既有请求与独立 SQL 命令](../../../../docs/maintenance/r5-site-runtime-replay.md#请求备份和恢复)
4. **C 在两代完成后独立复核。** 交付可复跑的对账命令和脱敏证据索引，标明普通克隆所需的外置原件与独立摘要。断网逐行复算四项 SqlClient 和两项 JwtBearer，并核对两套迁移、授权、拒绝和 SQL 结果。用副本替换一项 Unix 成员证据为同名通用 DLL，或将另一代 Host 的请求记录放入该行，定位具体入口及不符项。补回同轮原件后结果可恢复。优先复用现有观察器和核对方法。[既有实载与原件核对](../../../../docs/maintenance/r5-site-runtime-migration.md#普通克隆核对)

## Risks / Trade-offs

- 同一个 `User/GetAll` 在授权前就可能失败。使用同租户、同参数、同一 Host 上的 401 和 200 配对，并核对成功响应中的业务 ID，避免把服务不可达或空结果记作认证通过。
- 若归档摘要、实际路径、PID、目标库或业务键有一处对不上，保留该入口诊断和另一入口的实测结果。补齐该行证据后再下整批结论。
- 归属标识用于同时运行与清理。结束时先正常停止 Host 以落盘观察结果，再清理本轮创建且核实归属的监听、凭据、容器及卷，另行保管脱敏回执与复核原件。
