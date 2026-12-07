# R5 存量部署从 .NET 9 迁至 .NET 10 的现场记录

**Samples 自维护部署已于 2026-12-07 完成 .NET 9 到 .NET 10 同库接续、业务读回和前后两份恢复点验证，验收 5/5，OpenSpec 已归档。** 本轮覆盖 SimpleTaskSystem、公开 R5 `v10.5.4` 签后包及所登记的隔离环境。12 月 5 日的固定模板演练另列于本页。其他采用方按自己的发布物、宿主、SQL Server、备份和业务键复验。[归档验收任务](../../openspec/changes/archive/2026-12-07-verify-r5-site-runtime-migration/tasks.md) · [普通克隆复跑](r5-site-runtime-replay.md)

## 实际采用方的准备记录

每次演练按源端 `net9.0`、目标 `net10.0` 分别填写。Web.Host、Migrator 各保留自己的输入。共享材料可引用同一份脱敏回执。

| 对象 | 部署方填写的值和证据 | 当前可用信息 |
| --- | --- | --- |
| 应用与宿主 | 源码或发布物标识、构建参数、SDK、部署方式、OS/RID 与两套共享框架 | Samples 自维护部署使用 macOS 27.2.1 ARM64、SDK `10.0.404` 和框架依赖部署。源端实载 `9.0.10`，目标实载 `10.0.15`。微软于 2026-11-10 结束 .NET 9 支持，2026-12-07 按微软支持策略核对 .NET 10 LTS 最新服务补丁为 `10.0.15`。[微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) |
| 公开包 | 两代两入口还原图、所选维护包、EF Core 和 SQL Server Provider | 四入口从各自空缓存构建并对照 `v10.5.4` 签后组合。源端 EF Core 和 SQL Server Provider 为 `9.0.18`，目标端为 `10.0.15`。[签后包清单](r5-webhook-public-evidence/README.md) |
| 数据与恢复 | 脱敏实例与隔离库标识、备份时间及摘要、实际恢复读回位置 | 本机环回专用 SQL Server Developer `16.0.4236.2`。源部署备份已在候选库恢复，升级前恢复点已在同实例另一个独立库读回。 |
| 业务基线 | 客户端版本、租户、授权查询、业务键及预期记录 | 冻结 Python `3.14.7` HTTP 客户端请求，`Default` 租户 ID `1` 的管理员 ID `2` 获 `Pages.Users`，唯一返回用户 ID `3`。 |

仓内保留脱敏结论和证据索引，连接凭据及备份由部署方保管。

## 实际采用方的演练回执

| 阶段 | 现场应能核对的结果 | 本次状态 |
| --- | --- | --- |
| 源端基线 | 升级前备份在隔离环境恢复可读。记录源端两入口实际加载的 `Microsoft.NETCore.App`、`Microsoft.AspNetCore.App`，以及隔离库的迁移历史、同租户查询和业务键 | 通过，见 [Samples 源端回执](#samples-自维护部署源端回执) |
| 目标 Migrator | 目标进程连接同一隔离库。登记两套实载共享框架、EF Core 与 Provider，核对迁移前后 ID 和预期差异 | 通过，候选库身份、迁移、结构和业务基线一致。 |
| 目标 Web.Host | 新会话在同一租户按同一业务键读回，各自关联请求、实际进程、两套实载共享框架及独立 SQL 行 | 通过，原用户 ID `3`、新增用户 ID `4` 均和独立 SQL 对账。 |
| 恢复与结论 | 升级后恢复点可在独立库读回。对照两个恢复点说明各自可保留的写入；逐项登记通过、偏差或待补证据 | 通过，两份介质在独立库恢复并用相应 Host 读回。分别登记了复验登录与审计。 |

包引用、同库接续和受保护回退使用对应的 R5 指引。R4 模板的历史报告提供读数与取证方法示例，实际部署的支持范围按本次回执登记。[R5 存量接续与回退](r5-public-install.md#存量接续和受保护回退) · [双入口历史读数](r5-runtime-migration-review.md#公开发行和历史证据)

## Samples 自维护部署源端回执

2026-12-07 01:29:44–01:30:09 UTC，部署标识 `du-r5-samples-356e565075`。Samples 以提交 `ca9eb2e994be69e8c059b85204e5412cf28227be` 加本轮源端构建改动为输入，固定源码快照 SHA-256 为 `0950f0af4fc3eb48fc2cc01ce07bb5675f38e4e8071539682f3778c54d731d00`。以 `R5Sample=true` 和 `R5SampleNet9=true` 生成源端。

| 候选库上的源端入口 | PID / 退出码 | 实载 .NET / ASP.NET Core | 实载 EF Core / Provider / SqlClient | 入口 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| Migrator | 36906 / 0 | `9.0.10` / `9.0.10` | `9.0.18` / `9.0.18` / `5.1.6` | `fb207f9ae119a2e9c112c3847c9fc7835e2331d95cc5bf69e6e3eb3edbeefbd3` |
| Web.Host | 37009 / 0 | `9.0.10` / `9.0.10` | `9.0.18` / `9.0.18` / `5.1.6` | `d47e479b69620f27c344544578a48d19ead929d1c77b6088118d4cbaeb2accca` |

- 源部署通过 `POST /api/services/app/User/Create` 在 `Default` 租户创建合成用户 ID `3`，业务键 `r5site356e565075`。候选 Host 使用独立 Bearer 会话确认租户 ID `1`、管理员 ID `2` 和 `Pages.Users`。同一客户端以业务键、`SkipCount=0`、`MaxResultCount=10` 调用 `GET /api/services/app/User/GetAll`，HTTP 200 唯一返回用户 ID `3`，与独立 SQL 一致。
- Migrator 有三条迁移命令连接回执，Host 的同一请求有计数和取数两条命令连接回执。实际 SQL 均指向候选库 ID `6`、GUID `EB1B19CE-1ECC-487B-97FC-58956E27B586`。候选库保留 29 条 `9.0.18` 迁移记录，包括 `20261203100303_R5SqlServerModelAlignment`。候选库在运行源端 Migrator 前后的迁移历史及业务记录一致。
- 源部署备份和升级前恢复点均使用 `COPY_ONLY, CHECKSUM` 并实际验证及恢复。源部署备份 SHA-256 为 `59da243d11f40052e0e904c932310387d0b8690daf692c1549d74698b3bb5bbc`，恢复到候选库后保留成功登录行 `1`。升级前恢复点 SHA-256 为 `04dff8acc655f542fb4301d4f55048ff7d5c922ccb7301dfefbb380b2f5eeb3b`，在独立库 ID `7` 恢复并读回相同的 29 条迁移、同一用户及成功登录行 `1、2`。本轮源端进程已退出，候选库保留供目标端接续。

复跑时先按 Samples 的 R5 公开包入口构建双方各自的 Web.Host 和 Migrator。用独占 SQL Server 实例，在恢复前后分别登记数据库 ID、GUID、备份集和实际介质摘要。将 HTTP 请求标识关联到 Host PID、同一 EF 命令的实际连接和独立 SQL 的业务记录。

## Samples 目标接续与恢复回执

2026-12-07 01:36:48–01:39:02 UTC，目标两入口沿用源端的 `v10.5.4` 签后包组，以 `R5Sample=true` 构建 `net10.0`。四入口从相互隔离的空缓存通过仅配置 nuget.org 的还原、Release 构建和框架依赖发布。官方源地址在验证机经区域重定向到 Azure 中国镜像，13 个不同维护包逐件重新验签。四份包图、版本、依赖边、所选资产及摘要可离线核对。[脱敏回执](r5-site-runtime-evidence/receipt.json) · [签后消费清单](r5-webhook-public-evidence/verified-downloads.json)

| 目标入口 | PID / 退出码 | 实载 .NET / ASP.NET Core | 实载 EF Core / Provider / SqlClient | 入口 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| Migrator | 50194 / 0 | `10.0.15` / `10.0.15` | `10.0.15` / `10.0.15` / `6.1.7` | `9f4a898c1f184651800a295b0deb8c7c691c1a21231f8a3de970e55ad5fda894` |
| Web.Host | 52326 / 0 | `10.0.15` / `10.0.15` | `10.0.15` / `10.0.15` / `6.1.7` | `e6f83f7e615bdd767bf70960112d4d65941abc6e8aea8b9e785b5c5f50d6dcec` |

目标 Migrator 的三条实际迁移 SQL 命令均指向候选库 ID `6` 和同一 GUID。前后 29 条迁移 ID 和原有 `9.0.18` 历史记录逐条一致，345 列、37 键、159 索引、27 外键及业务基线一致。目标 Host 的授权请求以计数和取数两条实际连接关联到该库，HTTP 200 和独立 SQL 均唯一读回源用户 `3`。同一会话通过 User 服务新增键 `r5upgrade356e565075`、用户 ID `4`，随后用同租户查询和独立 SQL 读回。目标操作新增用户、对应账户、登录行 `3` 及审计行 `9–13`。

| 恢复点 | 介质身份及实际恢复 | 复验前保留 | 复验自身写入 |
| --- | --- | --- | --- |
| 升级前 | 备份集 `E931E3F1-2AE7-43B2-B9EC-C6DCE4FD2B46`，SHA-256 `04dff8acc655f542fb4301d4f55048ff7d5c922ccb7301dfefbb380b2f5eeb3b`。原恢复控制库 ID `7` 保留，同介质另恢复到复验库 ID `9`。 | 用户与账户 `3`、登录行 `1、2`、审计行 `1–8`。.NET 9 Host 读回初始用户，按新增键查询返回零条。 | 库 `9` 登录行 `3`，UTC 时间 `01:38:56.0846820`，审计 `9–12`。 |
| 升级后 | 备份集 `C5070DE0-8FE5-42A8-BC69-13DA1A665EB5`，SHA-256 `4f24e9184dcc7f88fb107db9d314f77b27a70719341d1876d98340be6c03db36`，从留存字节恢复到新库 ID `8`。 | 用户与账户 `3、4`、登录行 `1、2、3`、审计行 `1–13`。.NET 10 Host 按各自键读回两个用户。 | 库 `8` 登录行 `4`，UTC 时间 `01:38:50.3305570`，审计 `14–17`。 |

两份介质均使用 `COPY_ONLY, CHECKSUM`，恢复时核对留存字节和备份集，并独立 SQL 读回完整的 29 条记录。候选目标登录行 `3` 的 UTC 时间为 `01:38:19.8283310`，与升级前复验库中同 ID 的登录各有库身份和时间。完整介质和凭据由验证机保管。生产切流、跨实例恢复、其他 RID 或应用负载需对应验证。

## 普通克隆核对

优先使用已发布的 Samples 提交 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。现场构建身份仍为基点 `ca9eb2e994be69e8c059b85204e5412cf28227be` 与验收补丁。两条路径已核对相同的 252 份构建输入文件。[发布的 Samples 提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/19de4d9f0c2caaeb69af31a52fe3633d37750c15) · [构建输入补丁](r5-site-runtime-evidence/samples-build-input.patch) · [复跑源码、部署与恢复](r5-site-runtime-replay.md)

```bash
(cd docs/maintenance/r5-site-runtime-evidence && shasum -a 256 -c SHA256SUMS)
python3 -E -S -B docs/maintenance/r5-site-runtime-evidence/verify.py
```

首轮离线 EF 检查改用已有 Design 引用的 Web.Host 后通过。固定构建脚本补上了新模式的环境隔离。首次源端认证因随机口令超过 API 长度限制返回 HTTP 400，缩短随机口令后复验通过。各项偏差均登记在脱敏回执，诊断原件保留在验证机。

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
