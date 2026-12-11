# 下一主版本源码交付回执

## A1 · 归档与消费复验

2026-12-11 从主仓 `1b470dd823cc10b1dd905abc63fbf953ea56a86f` 开始，核对 HEAD 和暂存区的六个 gitlink。普通克隆使用临时索引创建验证快照。框架 C3 生产提交为 `5bdb422883a63aed919891085c4962d29868be1c`、树为 `89228ba17dc188a37c2c6159df55cb201d9eaec1`。Samples 用独立克隆固定在主仓 gitlink 的 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。

在修复前的隔离克隆移走活动目录，原最小后端终止于 `candidate-input`，报 `core-baseline.json` 不存在。原 Samples 候选构建报 `candidate-mapping.json` 不存在。两条入口均退出 1。随后同步 [核心包消费规范](../../specs/core-package-consumption/spec.md)和 [运行时迁移规范](../../specs/runtime-migration/spec.md)，将 9/9 项验收和输入一并[归档](../archive/2026-12-11-target-next-major-core-net10-only/receipt.md)。

归档前后复算七份输入。基线 SHA-256 为 `712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498`，映射为 `1f7ce6b060d3abfc32f5b05bb25f253482b2bf5cf5ec23bb4e0f6486c13701ae`，与归档前两条入口的独立回执一致。API 文件五份和 C3 的 11 个主包、11 个符号包逐件复算，与[基线索引](../archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json)及[候选包清单](../archive/2026-12-11-target-next-major-core-net10-only/candidate-packages.json)一致。

在 macOS ARM64、.NET SDK `10.0.404` 及 .NET 和 ASP.NET Core `10.0.15` 上用普通克隆复验。克隆随附固定 API 基线、五份 API 文件及映射，另行提供 C3 主包、独立摘要与固定 Samples 源码，第三方依赖从 nuget.org 冷还原。

| 入口 | 读回结果 |
| --- | --- |
| 最小后端 | 退出 0，14 阶段通过。`net10.0` 解析 48 包、实载五个框架程序集，HTTP 写入 201、读取 200，独立 SQLite 对账一致。旧公开组合可还原，新组合两个直接包均报 `NU1202`，缺边对照定位 `Du.Abp.AspNetCore → Du.Abp` |
| Samples 构建 | 沿用原升级命令的实际构建阶段。Migrator 与 Web.Host 在各自空缓存还原 66 和 94 个包，发布并核对包源及发布字节，退出 0。两个入口分别选中 8 和 11 个框架候选包，均另选用两个独立映射包。数据库升级、HTTP 和原库回切实测见[原 C3 回执](../archive/2026-12-11-target-next-major-core-net10-only/receipt.md#两入口升级与回切) |

缺失归档输入、将原件错放回旧活动目录、替换归档输入、错放主包及混入同版本 C2 主包，均使两条入口退出 1，并指出相应路径或包。补回归档原件及 C3 包后，最小后端 14 阶段及 Samples 双入口再次退出 0。独立回读确认两次使用相同的候选框架字节，SQLite 与 HTTP 读数一致。

普通克隆的定向 Python 回归 18/18，维护 Python 全套 616/616，均无失败、加载错误或跳过。定向与全仓 OpenSpec 严格校验退出 0。对 23 份关联文档核对 942 个本地链接及 457 个锚点，差异与新增文件检查通过。

[最小后端复跑](../../../validation/minimal-backend/README.md#下一主版本候选) · [Samples 取件与演练](../../../docs/maintenance/next-major-samples.md#固定组合复跑)
