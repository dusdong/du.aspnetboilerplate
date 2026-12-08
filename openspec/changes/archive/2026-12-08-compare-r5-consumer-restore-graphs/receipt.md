# SimpleTaskSystem 两代还原图断网对账回执

2026-12-08，Web.Host 和 Migrator 分别运行采用方指南中的单角色命令，均退出 `0`。逐项核对 207 行包身份、解析版本及分类，357 条存在侧路径都能从根项目回指原图。核对了 1,321 次相邻边，按四份图分别去重共 369 条。[采用方命令](../../../../docs/maintenance/r5-site-runtime-migration.md#比较同一入口的两代还原图)

## 输入与执行

四份最终 `project.assets.json` 来自 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`、SDK `10.0.404`。根项目分别为 `SimpleTaskSystem.Web.Host` 和 `SimpleTaskSystem.Migrator`，各自的完整 target 为 `net9.0 → net10.0`，两侧均无 RID。逐件用 12 月 8 日四入口归档的独立摘要确认原件，再交接字节相同的副本。公开包预检沿用仓内 `v10.5.4` 两份固定签后表。[四份独立摘要](../2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [签后表](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

接收环境为 macOS 27.2.1 ARM64、Python 3.14.7。用 `git clone --no-local --no-recurse-submodules` 创建普通克隆，固定本地验收快照 `2a605c7392261b8327d575e92fe8962e893726ef`，树为 `6ae07594c2f6f6539eb50044e96e860cd779f14d`。该快照以主仓 `c8d806663837a8dfecfe3c58bd2f4ed4cf34f648` 为父提交，仅加入比较命令和定向测试。比较命令 SHA-256 为 `209084e9236d3a6234400b99a369e044163f17b8cd3e05af5cd33bac159138bf`。执行的指南代码块 SHA-256 为 `8e6ed7ee6e48893762f5c4b6ac7d4944f01675d5821b9e8112a369944ee013ae`。

每次执行仅向接收进程提供该角色的两份副本和独立摘要。隔离允许读取克隆的比较工具、依赖脚本、固定表及该角色的两份副本。探针确认原构建材料、原构建及全局 NuGet 缓存、独立对照表及其工具和另一角色的材料均不可读，回环连接、非回环连接及回环绑定均被拒绝。两组使用含中文的收件及报告路径，均以 UTF-8 读回。报告生成后再用独立期望及原图核对。

## 两组实测

| 角色 | 源端包数 | 目标端包数 | 新增 | 移除 | 版本变化 | 版本相同 | 明细行 | 路径数 | 路径逐跳核对 | 退出 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Web.Host | 116 | 94 | 6 | 28 | 40 | 48 | 122 | 210 | 768 | 0 |
| Migrator | 81 | 66 | 4 | 19 | 30 | 32 | 85 | 147 | 553 | 0 |

每条路径都核对了根、终点及每个节点的原始 ID、解析版本和类型。第一跳回指根项目的 `PackageReference` 或 `ProjectReference`，其余相邻节点回指所选 target 的 `dependencies`。下表用项目和包名称展示报告实读路径，路径从该列根项目开始。

| 关注包 | 实测版本 | Web.Host 的引入节点 | Migrator 的引入节点 |
| --- | --- | --- | --- |
| `Microsoft.EntityFrameworkCore.SqlServer` | 两组均 `9.0.18 → 10.0.15` | `SimpleTaskSystem.Web.Core → SimpleTaskSystem.EntityFrameworkCore` | `SimpleTaskSystem.EntityFrameworkCore` |
| `Microsoft.Data.SqlClient` | 两组均 `5.1.6 → 6.1.7` | `SimpleTaskSystem.Web.Core → SimpleTaskSystem.EntityFrameworkCore → Microsoft.EntityFrameworkCore.SqlServer` | `SimpleTaskSystem.EntityFrameworkCore → Microsoft.EntityFrameworkCore.SqlServer` |
| `Microsoft.AspNetCore.Authentication.JwtBearer` | Host `9.0.10 → 10.0.15` | `SimpleTaskSystem.Web.Core` | 两侧均缺席 |
| `Du.Abp` | 两组均 `10.5.4 → 10.5.4` | `Du.Abp.Castle.Log4Net` | `Du.Abp.Castle.Log4Net` |

## 异常与逐案恢复

每案只改变 Web.Host 的收件副本或入参。失败报告都省略 `rows` 和 `counts`，同轮另行运行 Migrator 均退出 `0`。每案补回 Web.Host 的同轮原件及独立摘要后，两角色分别复跑，退出 `0`，完整报告与各自首次逐字节一致。

| Web.Host 副本或入参 | Host 退出 | 定位 | Migrator 退出 | 补回后的退出（Host / Migrator） |
| --- | ---: | --- | ---: | --- |
| 源侧放入完整的 .NET 9 Migrator 还原图及其正确摘要 | 1 | 源侧摘要吻合，根项目预期 `SimpleTaskSystem.Web.Host`，实际为 `SimpleTaskSystem.Migrator`。目标侧通过。 | 0 | 0 / 0 |
| 调换两代的图、完整 target 和摘要 | 1 | 两侧单入口预检通过，分别报告方向要求 `net9.0` 和 `net10.0`。 | 0 | 0 / 0 |
| 源图一个空白字节换成制表符，保留原摘要 | 1 | 源侧实际 SHA-256 与独立记录不符。目标侧通过。 | 0 | 0 / 0 |
| 目标图的 EF Core SQL Server 节点增加一条指向缺失节点的依赖，并提供该副本的正确摘要 | 1 | 目标侧摘要吻合，报告所选 `net10.0` 缺少 `R5.Acceptance.Missing.Dependency`。源侧通过。 | 0 | 0 / 0 |

## 回归与证据范围

新增比较、既有公告包图、单入口预检及发布采集定向回归共 73 项通过。维护 Python 全套 570 项通过，其中 CONF-01 另行运行也通过。定向及全仓 OpenSpec 严格校验、变更链接和 Git 差异检查均通过。

原始命令、隔离探针、逐次退出与报告、逐边对账、候选文件清单及两次隔离准备诊断保存在主仓 Git 目录下 `r5-compare-consumer-restore-graphs-20261208/C/`。本回执覆盖四份固定图的包身份、解析版本和引入路径。DLL 字节、进程实载、公告适用性和采用方现场的数据库及业务结果沿各自回执核验。[四入口发布回执](../2026-12-08-verify-r5-samples-preflight-handoff/receipt.md) · [现场演练回执](../../../../docs/maintenance/r5-site-runtime-migration.md#实际采用方的演练回执)

## 归档前返修

2026-12-08，在同一主仓基线和 Samples 原件上复核修订候选。比较命令 SHA-256 为 `edfd4e928c7b9f8f43048b2f9da7176fa0133751249aefc6b7349b74e061463b`，定向测试 SHA-256 为 `6d4b506f3fa8c9418ab953f98d1c66f120b8ebda5b4cc11ebaa54b2297f6d468`。

- 固定 SDK `10.0.404` 的 `NuGet.Versioning.dll` 对照了 61 个版本的解析与规范化，以及 12 组版本的等价关系。旧候选把 `01.2.003.0-BETA.01+source` 与 `1.2.3-beta.1+target` 归为版本相同。修订后，纯数字预发布段 `01` 使对应侧失败，报告给出包、原始版本和引入路径，保留另一侧结果。合法版本核心可以保留前导零，原始版本拼写仍随报告读回。
- 用已关闭读端的真实管道接收小报告和大报告。旧候选小报告退出 `120`，大报告退出 `1` 并出现异常回溯。修订候选在原本应成功或失败的四种组合中均退出 `1`，标准错误给出比较报告写出失败及系统原因。
- 逐件以四入口归档的独立摘要核验原件。返修候选在当前工作树经只读断网隔离分别读取两个角色的同轮原图，均退出 `0`。独立期望和原图对账结果为 Web.Host 122 行、210 条路径、768 次相邻边核对，Migrator 85 行、147 条路径、553 次相邻边核对。两次全量报告在对齐各自的六处文件路径字段后与首次逐字节一致。路径差异来自此次原图直读和仓内签后表路径，首次使用普通克隆、收件副本及克隆内签后表。

修订后的新旧定向回归 76 项通过，维护 Python 全套 573 项通过，单列的 CONF-01 49 项通过。定向及全仓 OpenSpec 严格校验、23 处变更文档链接和 Git 差异检查通过。

修订候选的 SDK 探针、真实进程回归、断网命令和隔离探针、报告及逐边复核保存在主仓 Git 目录下 `r5-compare-consumer-restore-graphs-20261208/归档前返修/实施/`。
