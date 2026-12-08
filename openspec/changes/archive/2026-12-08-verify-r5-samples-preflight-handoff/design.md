# 两代应用发布物的采集与四入口复核

## Context

主仓 `2a7ca2ec3bc482e52225a5f7c094cba8e1ac6357` 已有单入口 `graph`、`publish`、`capture`。接收端用 `aee291bc` 即可读三件材料。上一批的两包样例验证了格式和传递依赖，本次要在真实应用的两代、两种角色间确认交接归属。[前序采集回执](../2026-12-08-capture-r5-consumer-preflight-evidence/tasks.md) · [采用方命令](../../../../docs/maintenance/r5-site-runtime-migration.md#构建侧采集与交接)

## Goals / Non-Goals

交付四行实测回执、每行可取回的原件和一个可复制的接收示例。示例在旧克隆中逐行调用已交付的 `publish`，沿用现有三文件格式及独立构建记录；单入口使用者仍可按原指南运行。结论覆盖本轮采集时的发布字节和接手后的摘要。应用进程、数据库和恢复点另有现场验收入口。

## Decisions

### A、B 按目标框架独立发布

以主仓 gitlink 固定的 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 为源码，取其跟踪的 `SimpleTaskSystem`。SDK 固定 `10.0.404`，普通 Release 框架依赖发布，不指定 RID。每行有自己的源码副本、还原中间目录、包缓存、发布目录、交接目录和外置记录路径，避免两个项目共享中间产物。历史归档和成功记录用作只读对照。[样例项目与构建属性](../../../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#r5-公开包入口) · [历史材料边界](../2026-12-08-verify-r5-consumer-package-preflight/design.md#验收材料与交接)

| 工作包 | 两个入口分别使用的属性 | 固定样例的历史参照 |
| --- | --- | --- |
| A · 源端 | `R5Sample=true`，`R5SampleNet9=true`，target `net9.0` | Web.Host 13、Migrator 10 个维护运行成员 |
| B · 目标端 | `R5Sample=true`，`R5SampleNet9=false`，target `net10.0` | Web.Host 13、Migrator 10 个维护运行成员 |

在各副本的 `SimpleTaskSystem/aspnet-core` 下，对 `src/SimpleTaskSystem.<角色>/SimpleTaskSystem.<角色>.csproj` 运行 `dotnet restore`，再以相同的 R5 属性运行 `dotnet publish -c Release --no-restore --self-contained false` 并指定独立输出目录。核实本次 assets 中的根名与完整 target。样例的 `validation/build.sh` 提供还原和 build 示例；采集输入取自本次成功的 **publish**。两个工作包使用相同输入版本，并在各自行中登记 SDK、包源、命令、退出码和三份材料的身份。

规划时已逐件复算 Git 目录下 `r5-samples-site-20261207/p1/signed/` 中的 13 个原包，均与冻结表的 `downloadSha256` 一致。对照历史 assets 盘点常用缓存和这 13 个原包，另有 `log4net 3.3.2`、`Microsoft.AspNetCore.Authentication.JwtBearer 9.0.10` 两项需补取；2026-12-08 已从 NuGet 公共源读到两份原包并核对 nuspec 身份。实施时可从公开源还原，或用来源及身份可核的原包组成只读本地源，在新缓存中还原。实际依赖闭包、签名诊断与是否还原成功按各行登记。[公开维护包的签后表](../../../../docs/maintenance/r5-webhook-public-evidence/verified-downloads.json) · [log4net 包](https://www.nuget.org/packages/log4net/3.3.2) · [JwtBearer 包](https://www.nuget.org/packages/Microsoft.AspNetCore.Authentication.JwtBearer/9.0.10)

### 每一行有两份可独立核对的读数

先用 `publish --publish-dir` 重读真实目录，再运行 `capture`。另从该行的 assets、deps 识别选中的维护成员，读取发布文件和已核原包中的精确 ZIP 成员并散列，与 `signedMembers` 及 CLI 报告对账。核对包 ID、版本、包内成员、发布相对路径、SHA-256；另核入口 deps、入口 DLL、两份 JSON 副本的原字节和独立构建记录的三个摘要。参考清单长度是每代 Host 15、Migrator 12（各含入口 deps 和入口 DLL）。13／10／13／10 合计 46 指四行维护成员的对照次数。差异须定位到具体成员或构建输入后再作覆盖结论。[签后成员表](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json)

### C 按接收方预定的四行复核

指南用一个短示例列出四行的代际、角色、预期项目、程序集、完整 target、材料位置和独立记录位置。示例先比较记录中的三个身份字段，再用预定身份与记录中的三个摘要运行留存 `publish`。每行保留报告和实际退出码，记录缺失或身份不符时写明该行原因，继续检查其余行。示例固定检查四个位置，重复收到同一套有效交接时在放错的行报告错配。既有 CLI 和 `capture.json` 格式足以支持这一做法。

接收验收用固定 `aee291bc` 的普通克隆，只向接收进程提供示例、四组材料及独立取得的记录。验明禁网、原始发布树及包缓存不可读。将一份完整材料连同其有效记录复制到错误行，分别覆盖同代异角色、同角色异代。另测单行清单多一个换行、构建副本缺少一个 DLL，并恢复。记录各行和整批的退出、诊断、其余三行通过结果以及恢复后的原成员读数。[接收方既有命令](../../../../docs/maintenance/r5-site-runtime-migration.md#接收侧留存复核)

## Risks / Trade-offs

新构建的绝对路径、入口 DLL、deps 或 assets 字节可能与 12 月 7 日不同；本轮以自己的记录绑定材料，历史回执保留原构建身份。真实还原若有缺包或失败，登记该行缺项和责任来源，其余可核入口继续。存在待核行时，整批状态为待补。外部应用可复用流程，其项目名、闭包及到件时间按实际输入确定。
