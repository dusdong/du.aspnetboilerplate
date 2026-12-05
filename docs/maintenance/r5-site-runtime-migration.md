# R5 存量部署从 .NET 9 迁至 .NET 10 的现场记录

**维护方已于 2026-12-05 整理现场准备清单，实际采用方输入待提供，迁移进度为 1/5。** 下表列出所需材料及提供方。收到可核对的实际应用、两代两入口资料、隔离库、备份及同租户业务键后，从任务 1.2 建立源端基线。固定模板隔离演练的结果另列于本页。[六入口决定](r5-public-patch-review.md#2026-12-05-公开维护窗口决定) · [现场验收任务](../../openspec/changes/verify-r5-site-runtime-migration/tasks.md)

## 实际采用方的准备记录

每次演练按源端 `net9.0`、目标 `net10.0` 分别填写。Web.Host、Migrator 各保留自己的输入。共享材料可引用同一份脱敏回执。

| 对象 | 部署方填写的值和证据 | 当前可用信息 |
| --- | --- | --- |
| 应用与宿主 | 源码提交或发布物标识、两入口构建参数、SDK、部署方式、OS/RID 与采集时间。登记目标两套共享框架的计划版本及官方支持依据 | 应用维护者提供部署标识和构建输入，部署负责人确认宿主、目标补丁与实际 RID。微软于 2026-11-10 结束 .NET 9 支持，2026-12-05 查询 .NET 10 LTS 最新服务补丁为 `10.0.15`。[微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) |
| 公开包 | 分别列出两代两入口还原图、所选维护包、EF Core 和 SQL Server Provider 版本，标明与签后组合的差异 | 已有 `v10.5.4` [签后包清单](r5-webhook-public-evidence/README.md)，实际采用方两代两入口包图待应用维护者提供 |
| 数据与恢复 | 脱敏实例与隔离库标识、升级前备份时间及摘要、实际恢复读回位置；记录升级后写入和对应恢复点 | 待数据库维护者提供可恢复备份及独占 SQL Server 隔离目标，并在该目标读回确认 |
| 业务基线 | 客户端版本、租户、授权查询、业务键及预期记录。以脱敏标识关联查询、Host 进程和数据库读数 | 待采用方指定客户端版本、租户权限及可对账的业务键 |

当前能交付准备记录。采用方补齐上述输入后，从源端基线开始验收。仓内保留脱敏结论和证据索引，连接凭据及备份由部署方保管。

## 实际采用方的演练回执

| 阶段 | 现场应能核对的结果 | 本次状态 |
| --- | --- | --- |
| 源端基线 | 升级前备份在隔离环境恢复可读。记录源端两入口实际加载的 `Microsoft.NETCore.App`、`Microsoft.AspNetCore.App`，以及隔离库的迁移历史、同租户查询和业务键 | 待实测 |
| 目标 Migrator | 目标进程连接同一隔离库。登记两套实载共享框架、EF Core 与 Provider，核对迁移前后 ID 和预期差异 | 待实测 |
| 目标 Web.Host | 新会话在同一租户按同一业务键读回，各自关联请求、实际进程、两套实载共享框架及独立 SQL 行 | 待实测 |
| 恢复与结论 | 升级后恢复点可在独立库读回。对照两个恢复点说明各自可保留的写入；逐项登记通过、偏差或待补证据 | 待实测 |

包引用、同库接续和受保护回退使用对应的 R5 指引。R4 模板的历史报告提供读数与取证方法示例，实际部署的支持范围按本次回执登记。[R5 存量接续与回退](r5-public-install.md#存量接续和受保护回退) · [双入口历史读数](r5-runtime-migration-review.md#公开发行和历史证据)

## 固定模板隔离演练

**2026-12-05 03:09:25–03:10:16 UTC 通过。** 使用 `module-zero-core-template` 提交 `2e9536872673a7ff1986a19e798c51684d16afe5`，Git 树 `b6a9e7386e3073e820eed83fe418d6c6096468bc`。两代均从独立模板导出和仅配置 nuget.org 的冷缓存构建 Release。七处直接维护包引用精确固定为 `[10.5.4]`，两代均采用同一签后组合。目标端把六个入口及依赖项目改为 `net10.0`，同步固定直接引用的 EF Core 和 JwtBearer `10.0.15`。[固定模板](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5) · [公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [固定引用与签后对账](r5-public-install.md#webhook-出站保护安装)

四入口统一使用 SDK `10.0.404`、macOS 27.2 ARM64（`osx-arm64`）和框架依赖部署。两套共享框架在各进程分别核对启动选择和实载程序集。EF Core、SQL Server Provider 和 SqlClient 的实载摘要各自与入口包图及 Release 文件对账。13 个维护包重新验签，四入口共核对 46 个包图、缓存归档和 DLL 实例。两代 Host 各实载 12 个维护 DLL，Migrator 各实载 7 个。

| TFM / 入口 | 原图包数 / 维护包数 | PID | 实载 .NET / ASP.NET Core | 实载 EF Core / SQL Server Provider |
| --- | --- | --- | --- | --- |
| `net9.0` Migrator | 81 / 10 | 22235 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` |
| `net9.0` Web.Host | 116 / 13 | 22321 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` |
| `net10.0` Migrator | 66 / 10 | 22818 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` |
| `net10.0` Web.Host | 94 / 13 | 22938 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` |

- **源端基线。** 本轮专用 SQL Server Developer `16.0.4236.2` 容器仅绑定环回地址。源端 Migrator 建立净库，源端 Host 在 `Default` 租户（ID `1`）通过用户创建入口写入合成业务键 `r5bfixture1c9eef767c`（ID `3`）。源端备份在本轮隔离候选库 `r5b_1c9eef767c_candidate` 恢复。源端两入口在该库退出 0，独立 SQL 读回业务身份和迁移清单。
- **同库接续。** 两个 Migrator 各有三条迁移 SQL 连接回执。目标 Migrator 退出 0，前后数据库 ID 均为 `6`，数据库 GUID 一致。30 条迁移 ID 和 EF 历史 `ProductVersion` 逐条相同，列、键、索引、外键目录摘要一致。
- **授权读回。** 沿用同一冻结 Angular 19 production 产物，仅重写两个环回地址所在配置。Chrome `158.0.8127.108` 两次分别新建浏览器会话，`Default` 管理员 ID `2` 均获 `Pages.Users`。两个 `GET /api/services/app/User/GetAll` 请求均为 HTTP 200，页面、响应和独立 SQL 各只命中业务 ID `3`。请求标识 `r5b-1c9eef767c-net9.0` 和 `r5b-1c9eef767c-net10.0` 分别关联其 Host PID、计数与取数 SQL 命令及同一候选库。
- **恢复边界。** 三份 `COPY_ONLY` 完整备份均通过 `RESTORE VERIFYONLY WITH CHECKSUM`，从实际留存字节恢复并查回迁移清单与同一业务记录。升级前备份在独立库 ID `7` 恢复，保留成功登录行 `1, 2`。升级后备份在独立库 ID `8` 恢复，保留 `1, 2, 3`。本轮目标 Host 的登录写入为行 `3`，选择升级前恢复点会舍弃该行。

本机复核材料位于 `.git/r5-window-1205-session/B/`。按 TFM 查看 `net9.0/evidence/`、`net10.0/evidence/` 的原始包图、入口构建和运行配置，并用 `verified-package-assets.json` 核对全部原图摘要。运行记录在 `runtime-1c9eef767c/`，其中 `report.json` SHA-256 为 `91dea91b62880e9325150afda6c8cc224bdc2ec837d225e869174d83d9722423`，同目录保留实际加载、数据库连接、请求、迁移目录、SQL 和三份合成备份。容器及环回进程已收卷。复跑步骤及失败轮排查见同级 `handoff.md`。实际采用方继续按本页准备记录补齐输入。[消费者复跑指引](r5-public-install.md#存量接续和受保护回退) · [固定模板历史复跑](r4-release-candidate.md#公开源模板消费)
