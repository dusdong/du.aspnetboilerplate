# 预发布制备与交接回执

## 制包路径和符号

2026-12-11 在 macOS ARM64、SDK `10.0.404` 对[原 C3](../2026-12-11-target-next-major-core-net10-only/receipt.md) 的十一对归档复算 22 份摘要。新核对器逐包拒绝 11 份 DLL 的 CodeView 路径、11 份 PDB 的 Source Link 键和 871 条文档中的物理路径。原输入未改动。

实际编译器参数显示后置目标里的 CI 设置晚于确定性源根求值。框架 `ec117b29612af02926397217c6e8efb7648d7862` 在显式入口提前传递属性，分别映射仓内源码与中间目录。即使使用默认 `obj`，ConfigureAwait.Fody 编织时仍通过 Cecil 重新写入物理路径。保留原编织。在复制输出前，仅对通过路径、未签名状态、CodeView ID 与 PDB 校验和检查的编译中间产物，将路径规范为符号文件名并清空原占位。独立探针逐字节比对，只改变 CodeView 路径字段，PDB 字节与 ID 不变。归档后不修补成品。

- 两个不同长度的绝对检出根分别制成 11 对归档。各根的 871 条记录、Source Link、PDB 和调试 ID 完全对应。DLL 及主包因路径占位造成的布局差异而不同，4 份符号归档整件相同。第二组独立检出使用等长路径，DLL 和 PDB 均相同，压缩包仍有差异。按实物清单验收，不承诺任意路径下逐字节可重建。
- 显式入口以外的普通构建通过，历史 R4 入口重制 10 对归档并复算 20/20。原 R2、R4、R5 验收输入均保留。
- `672f88046d18fb6cccd9f73e77bc87d1115736eb` 进一步区分 HTTP 短读与摘要不符。两个独立目录的受控响应各通过 871/871，另以真实 HTTPS 核对指定历史提交的已知文件，未推送试制 SHA 返回 404 并保持待取件。正式批次的真实远端核验单列。
- 框架 `python3 -B -m unittest discover -s nupkg/tests -p test_next_major_symbols.py -v` 通过 11/11。覆盖仅 DLL 或 PDB 残留路径、同名符号错放、映射及提交错误、嵌入和生成文件、摘要错误、取件中断和续核。实际试制文件全部为外部源码，嵌入与生成分支由夹具覆盖。
- 独立复审复现了 `core.autocrlf=true` 下的资源差异。干净树也可能签出不同字节，制包在基线检查处退出 1。`c51034ad` 补齐 LF 克隆及分支校验。在全局 CRLF 设置下按新指南复跑两次，各有 20/20 份核心嵌入资源匹配 Git 对象。

诊断原件按工作目录 `.git/next11-delivery-20261211/` 下的 `B1/`、`review/peer/` 和 `review/trial-pairs.json` 取件。复跑按框架 `nupkg/README.next-major.md` 执行。CLI、校验输入和维护仓库映射均以本批登记为准。

## 正式生产及消费

[主仓 e927ee95](https://github.com/dusdong/du.aspnetboilerplate/commit/e927ee9511411fc95e780aef9c7958cba392aef2) 的框架指针为 [377d7acc](https://github.com/dusdong/aspnetboilerplate/commit/377d7accb604d5b740a4bd9389e438a7d3a207dd)。生产检出来自维护 fork 的 `refs/heads/dev`，树 `10d7ade134382e12d07187c7901708cacdebca46`。本轮使用新输出目录和空缓存，版本仍为 `11.0.0-preview.1`。仅本地文件源，不上传、不作公开安装指引。

1. 依次执行框架 `nupkg/pack-next-major.py` 的 `core`、`modules` 和 `mapping`，指定上述完整提交、分支及[归档映射](../2026-12-11-target-next-major-core-net10-only/candidate-mapping.json)，均退出 0。原始记录在 `.git/next11-delivery-20261211/B2/` 各阶段的 `source.json`、`commands.jsonl` 和 `logs/`。
2. [22 件归档与成员摘要](artifacts.json)的 SHA-256 为 `0dbdfd560acbb097bd5cdb6ec9292a532f6452febfd98fce2b49d6029ee9e0aa`。每件均核对维护仓 URL、提交、分支、版本、目标和成员。十一主包许可、主页、图标与安装说明已核实。[与 C3 的逐包差异](c3-comparison.json)保留两批长度、归档与 DLL/PDB 摘要。规范化后的源码路径与文档摘要、依赖、程序集身份和资源与原批相符。旧件不得替换本批同名文件。
3. 独立解包重算五个核心的 1,054 个可见类型、8,216 条公共与受保护 API 和 39 份清单资源，均匹配签后基线。只有 `net10.0` 组和对应的编译及运行资产，五条核心直接依赖均精确绑定本批版本。五个先行主包与符号包未因模块生成而变化。
4. 映射探针实耗四份框架候选及签后 `Du.AutoMapper 14.0.1` 与 `Du.AutoMapper.Collection 11.0.1`。六份包、发布字节和实际加载身份逐件对应。配置启动、对象原位更新、集合成员保留和增删通过，SQLite 查询真实执行并投影三行。消费原件见 `B2/mapping/`。

## 远端逐项取件

在独立目录只放生产提交的三个检查文件和 SDK 固定配置，输入来自实际十一对归档。按照 PDB 声明解析到 `raw.githubusercontent.com/dusdong/aspnetboilerplate/377d7accb604d5b740a4bd9389e438a7d3a207dd/src/` 下的 871 个不同地址。所有 871 份均为非嵌入源码，嵌入、生成、未解释、摘要不符与待取件均为 0。[分包统计与网络结果](source-link-summary.json)

单次建连的首轮遇到超时，主动中断时只有 23 项已证实，退出 130。随后从另一个空目录开始，仅在下载层复用同源、验证证书和主机名的 HTTPS 连接。完整轮次累计 933 次请求，62 次超时，871 次返回 200。按命令轮次从 849、868、869 续至 871 项，前三轮各退出 1，最后退出 0。对每一行复核实际 URL、响应长度、原始字节 SHA-256 与 PDB 声明摘要，再由生产提交原版 CLI 对全部缓存字节重新验算，退出 0。未将 Git 检出或模拟响应作为网络证据。原始网络日志位于 `B3/linkcheck/fetch.jsonl`，逐项结果为 `actual-5.json`，原版 CLI 回读为 `actual-6.json`。复跑实际远端时使用全新工作目录。

## 两条实际消费路径

- [独立最小后端](../../../../validation/minimal-backend/README.md#下一主版本候选)首次执行 14/14 阶段均通过。空缓存实际选中 48 包，五个实载 DLL 对应同批主包。HTTP 201 绑定活动 SQLite 事务和工作单元提交，第二请求在不同作用域和上下文中返回 200，独立 SQL 得到唯一一行。`net9.0` 公开组合 66 包还原成功，新组合的两个直接包均报 `NU1202`。缺少 `Du.Abp.AspNetCore → Du.Abp` 时仍可达五包，检查器退出 1 并定位缺边。
- [SimpleTaskSystem 升级与回切](../../../../docs/maintenance/next-major-samples.md)首次执行两个阶段均退出 0。旧应用在 Default 租户创建 K1，备份实恢复至不同 GUID 的库，原库由候选 Migrator 接续。Web.Host 同一受保护查询分别返回匿名 401 和有效会话 200。候选读回 K1 并新增 K2。随即回切旧版宿主，原库与独立 SQL 均确认 ID 3 和 4 两条记录。29 条迁移与列、键、索引、外键摘要未变。实际回切没有覆盖原库。若使用升级前备份则只能恢复 K1，需要另行处理 K2。
- Migrator 还原 66 包，发布 8 个框架候选及两个映射包，其中 7 件候选实载。Web.Host 还原 94 包，发布 11 个框架候选及两个映射包，11 件候选和映射引擎实载。Collection 两端均仅发布。实测限 macOS ARM64、.NET 及 ASP.NET Core 10.0.15、Linux amd64 SQL Server Developer 16.0.4236.2。封存原件在 `D/` 和 `E/run-1/`，后者 316 份摘要复核通过，合成数据备份独立保管。专属进程、容器、卷与私密目录均已收回。

## 普通克隆取件

本机保管目录为 `.git/next11-delivery-20261211/`。接收者另行取得 `Du.Abp-11.0.0-preview.1-377d7acc.zip`，其 SHA-256 为 `9ad1d1c1ea2c5b6df22a9d4bbaa3c965dd0ab3a3414246913f82d465144cd13f`。仓内保留[独立交接清单](manifest.json)及其 SHA-256。包和私密原始材料不提交到 Git。将 ZIP 解压到新目录，令 `pickup` 指向解压根目录。在含接入提交 `e927ee9511411fc95e780aef9c7958cba392aef2` 的普通协调仓克隆执行以下命令。

```sh
bundle="$pickup/preview-377d7acc"
python3 -B eng/verify_preview_handoff.py --repo "$PWD" --bundle "$bundle" \
  --manifest-sha256 e380b491f75a3c9c445ba16d2a02c495588bd7263da197b1fd368a577da548fd
```

`feed/` 和 `symbols/` 各有十一件，`evidence/` 包含最小后端、映射、Samples 和逐文档 Source Link 回执。复跑消费时使用 `$pickup/checksums/` 的 `core-nupkg.sha256` 或 `nupkg.sha256`。离线检查确认原件与登记回执匹配，重新取件及业务实测分别使用框架与消费指南。

从普通克隆核对原件及重新解压的副本均退出 0。在副本混入同版本 C3 主包、C3 符号包、旧批 SQL 回执、错放映射回执、移走映射或符号文件，六次均退出 1 并定位具体文件。每次补回后均退出 0。实测记录在 `B3/checks/`。初次核对器的定向回归 19/19，包括实际 gitlink 不符、缺少映射及同内容但日期错放等情形。

## 独立复审与本地待发决定

独立复审从实际 PDB 重新解析全部文档，复核 TLS 下载记录与响应字节，另以独立 HTTPS 客户端抽查生产文件。22 件归档、映射实耗、事务读回、升级和回切原始证据与同批清单相符。先前的换行检出说明已修订。对照另一份同提交真实源码 URL 时，旧版离线工具在为错行回执重新生成测试清单后未拒绝。协调仓 `f5c328fd` 已按文档名逐行重建并比对目标 URL，核对 DLL/PDB 成员路径。使用该提交或后续收尾提交的[离线工具](../../../../eng/verify_preview_handoff.py)。独立复跑原件退出 0，测试副本退出 1 并定位 `Du.Abp` 第 1 行，恢复退出 0。修订后定向 24/24、维护 Python 全套 640/640，均无跳过。重新生成交接目录与修订前批准的正确原件逐字节一致。

**决定为本地待发冻结。** 版本、生产提交、源码树、归档、映射、四类回执均以[本批清单](manifest.json)为准。公开预发布流程具备启动条件。发布版本和远端发布授权仍需另行确定。未创建发行 tag 或 GitHub Release，未上传 NuGet 主包或符号包，未验证托管签后取件或公开符号服务，未执行生产部署。变更生产提交或版本时重新制包并重验受影响路径。
