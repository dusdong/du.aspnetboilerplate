# 11.0.0-preview.1 依赖修订冻结回执

2026-12-11，框架 [PR #3](https://github.com/dusdong/aspnetboilerplate/pull/3) 以通过验证的精确头提交合入 `dev`。GitHub 回读生产提交为 `42f4ecca481971d0d76009064ab235b77ed48ee2`，树 `e1daddb1786d40ed124684405a061b9ae857facf` 与 [Windows x64 受测树](https://github.com/dusdong/aspnetboilerplate/actions/runs/48745782749/attempts/2) 相同。协调仓制备输入 `0d2c39ca28f4000bce499c43e49d9421f1f9e3e9` 记录实际六个 gitlink。协调仓 [PR #2](https://github.com/dusdong/du.aspnetboilerplate/pull/2) 经合并提交 `a885f992e74d4d110d9bbb6c38871831e5de208e` 接入受测树并保留制备输入。[取件与校验](../next-major-preview-inventory.md#取件和复算) · [逐件清单](../next-major-preview-inventory.json)

## 制包和取件

| 输入或实物 | 固定身份 |
| --- | --- |
| SDK 与共享框架 | SDK `10.0.405`，.NET 和 ASP.NET Core `10.0.16`，macOS ARM64 |
| 归档 ZIP | `Du.Abp-11.0.0-preview.1-42f4ecca.zip`，SHA-256 `504c19eb8e4ce72c24f8b80a968611a5ddb232c50efc34ed164b499e5133d8a2` |
| 独立清单 | [manifest.json](manifest.json)，SHA-256 `efc01ca69947d59fa022ed9a2a008ca7f08f7c84c99ddf79ac6704a71e43b5dd` |
| 逐件清单 | [next-major-preview-inventory.json](../next-major-preview-inventory.json)，SHA-256 `06b005f0655d1f2b3776c3de047da12c78257f7842b6c7b124f5e56ceba0cda2` |

保管方提供 ZIP 和独立 SHA-256。解包后，`preview-42f4ecca/feed/` 与 `preview-42f4ecca/symbols/` 分别包含十一件，`evidence/` 包含四类核对回执。根目录的 `checksums/` 登记五核心、十一主包和十一符号包的三份独立摘要表。沿用映射包由 NuGet 全球 CDN 匿名重新取得，`Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1` 的仓库签名、生产提交和冻结摘要均通过 [公开取件工具](../next-major-preview-public.md#主包与调试符号) 核对。

生产使用干净框架检出与既有 `pack-next-major.py`，顺序运行 `core`、`modules`、`mapping`，均退出 0。五核心的程序集身份、公开与受保护 API 及 39 项嵌入资源与签后基线相符，保留五条精确核心依赖。二十二件归档均为 `net10.0`，实际 nuspec、成员摘要和 PDB 文件名逐项复算。[归档物料摘要](artifacts.json) · [框架制包入口](https://github.com/dusdong/aspnetboilerplate/blob/42f4ecca481971d0d76009064ab235b77ed48ee2/nupkg/README.next-major.md)

从空目录读取 Portable PDB 的映射地址，通过真实 HTTPS 取得生产提交下 871 份源码。894 次请求中有 23 次超时，后续取件补齐。逐文件核对地址、TLS 回执、响应字节和 PDB 摘要，再用生产提交的原版符号 CLI 复算全部缓存。871 条文档均已核实，摘要不匹配与待取件均为 0。[Source Link 摘要](source-link-summary.json)

## 四入口消费

| 入口 | 独立空缓存包数 | NewtonsoftJson | Bcl.Cryptography | 进程 PID |
| --- | ---: | --- | --- | ---: |
| 最小后端 | 48 | `10.0.16` | 无 | 26364 |
| 映射探针 | 46 | 无 | 无 | 26607 |
| Samples Web.Host | 94 | `10.0.16` | `10.0.16` | 29336 |
| Samples Migrator | 66 | 无 | 无 | 28485 |

成品 `Du.Abp.AspNetCore` 主包和符号包均声明 NewtonsoftJson 最低版本 `10.0.16`。最小后端在无应用级覆盖时解出该版本。Samples Host 从固定源码导出的项目声明 Bcl.Cryptography 下限 `10.0.16`，本次业务记录为 `published-only`。与原图相比，最小后端、Host 的 NewtonsoftJson 和 JsonPatch 从 `10.0.15` 升至 `10.0.16`，Host 的 Bcl.Cryptography 从 `10.0.2` 升至 `10.0.16`。四份图按 NuGet 全球公告水位 `2026-12-11T05:33:20.636857Z` 与实际可达包匹配，结果均为零命中。四份图无 System.Text.Json 包节点。四进程的 CoreLib、System.Text.Json 与各自观察的 ASP.NET Core 程序集都实载于隔离宿主的 `shared` 目录，版本 `10.0.16`。[图读数](consumer-graph-audit.json) · [消费入口](../next-major-samples.md#固定组合复跑)

最小后端 14 项通过。HTTP 写入 201，另一作用域查询 200，独立 SQLite 读回同一行，五 DLL 与实际新主包一致。旧 .NET 9 公开组合解析 66 包，精确引用两个候选入口均报 `NU1202`。映射配置启动、在位对象更新、集合复用与增删以及三行 SQLite 查询投影通过。映射还原的独立签后包与重新取件相同。[最小后端复跑](../../../validation/minimal-backend/README.md#依赖修订后的冻结候选)

Samples 旧应用写入 K1，备份恢复至不同 GUID 的库并读回 K1。新 Migrator 接续原库，三条迁移 SQL 观察归属于该 PID 和原库。新 Host 对同一受保护查询返回匿名 401 和 Bearer 200，随后写入 K2。PID 29807 的旧发布副本用原宿主 `10.0.15` 回切原库，应用与独立 SQL 查询都读得 K1 和 K2（ID 3、4，Default 租户），库身份、29 条迁移和目录结构摘要吻合。两代进程、专属 SQL 容器、卷和私有工作目录已回收。此次兼容验证使用 Linux amd64 SQL Server Developer 16.0.4236.2。[程序与数据库复跑](../next-major-samples.md#固定组合复跑)

## 来源与历史回放

新入口拒绝同版本旧 ZIP、旧主包和符号包、旧正式 manifest 及它的独立摘要、旧逐件清单、旧授权、旧来源与工作流 SHA。真实运行 `48739203306/1` 在修订工作流输入下因提交不一致被拒。逐件副本恢复为新字节后交接复算通过，恢复新逐件清单后放行底稿与原读数一致。断网演练覆盖新身份的工作流、附件、单件意向及符号核对。

原冻结 ZIP 和清单保留。使用协调仓 `e9b017ca0d7a3b670dfc0f52f0dfa5853631156c` 的库存核对脚本复算原件，使用当前修订工具核对新 ZIP。无业务原料的接收者可先从新 ZIP 离线校验包、逐件摘要和规范化回执，实跑 SQL 则另向保管方领取历史两份发布物及取件索引。[原冻结回执](../../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md) · [旧版取件格式](../../../eng/r5-samples-runtime/README.md)

## 集成交接与待发状态

普通克隆用同一 ZIP 独立复算二十二件，逐字节比对逐件清单，再从四份独立空缓存重新运行。最小后端 14 项、映射配置和业务、Samples 两个入口、备份恢复、原库回切和独立 SQL 读回均通过。四图分别为 48、46、94、66 包，按上文同一公告水位复算均为零命中，四个候选进程实际加载 `10.0.16`。旧运行、旧授权、旧工作流提交、旧清单、同版旧包及旧符号件在正式入口被拒，恢复新实物后通过。定向 57 项、CONF-01 49 项、完整维护回归 655 项、断网托管 11 项和 OpenSpec 严格校验 19 项通过。

PR #2 的合并提交 `a885f992e74d4d110d9bbb6c38871831e5de208e` 通过了两条实际推送 CI。该提交的工作流 blob 为 `f8bdaa594f29f320f7d4bbf9d1d76afc05a6e7c7`。同一 SHA 的仅登录运行 `48754525744/1` 由 `dusdong` 在 `nuget-r5` 派发，OIDC 交换、凭据非空检查及登录后提交与六个 gitlink 复验成功，上传步骤为 `skipped`。账号页面显示 `next-major-preview-release` 生效，十一项精确包名仅允许推送已有包的新版本。[维护工具推送回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48753980183) · [R5 匿名推送回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48753980246) · [实际仅登录作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48754525744/job/149878463358)

上段记录 PR #2 合入时的回执。后继 `main@ba05ec3d68cf5bba66db9b72a087303b14271794` 的推送 CI 与仅登录已重新实跑。维护者随后按该 SHA 核准这批正式发行。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v11.0.0-preview.1) · [固定安装与核验](https://github.com/dusdong/du.aspnetboilerplate/blob/v11.0.0-preview.1/docs/maintenance/next-major-preview-public.md) · [匿名发布回执](../next-major-preview-release.md)
