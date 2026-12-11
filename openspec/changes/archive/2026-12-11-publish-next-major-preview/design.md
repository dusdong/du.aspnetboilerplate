# 从冻结归档到公开预发布

## Context

协调仓 `0feb0adee7c4b60f27c77f5e103306af1de903e3` 已归档本批。清单中的 `mainCommit` 是首次接入框架的 `e927ee95`，框架生产 SHA 是 `377d7accb604d5b740a4bd9389e438a7d3a207dd`，Samples 是 `19de4d9f`。协调仓此后交付发行工具会产生新的提交。发布记录应分别登记上述输入、正式工作流 SHA、附注 tag 对象和剥离后的目标提交。[交付回执](../2026-12-11-deliver-next-major-core-source/receipt.md) · [冻结清单](../2026-12-11-prepare-next-major-preview-packages/manifest.json)

2026-12-11 13:47–13:51（北京时间）核对时，三处 NuGet 版本索引均未列出十一包的目标版本，GitHub 认证读取未返回同版 tag、拟用工作流运行或草稿。首次写入和续作均重新读取。GitHub 已确认的权限限当时账号和读取结果。NuGet 策略、包写权限和待处理上传待在发布账号内核实。[实际版本和权限记录](../../../../docs/maintenance/next-major-preview-inventory.md#公开版本和托管发行观测)

## Goals / Non-Goals

本轮交付对象是 nuget.org 上精确版本 `11.0.0-preview.1` 的十一对实物，以及协调仓的同版 GitHub 预发布。`Du.AutoMapper 14.0.1` 与 `Du.AutoMapper.Collection 11.0.1` 属于沿用包。稳定版升级、生产部署及后续 preview 版本按采用反馈和新批次决定。

## Decisions

1. **以获准批次的冻结原件为上传输入。** 初次演练使用框架 `377d7acc` 的归档，当时核对 ZIP SHA-256 `9ad1d1c1ea2c5b6df22a9d4bbaa3c965dd0ab3a3414246913f82d465144cd13f`、清单 SHA-256 `e380b491f75a3c9c445ba16d2a02c495588bd7263da197b1fd368a577da548fd`，并运行 `eng/verify_preview_handoff.py`。[依赖修订](../2026-12-11-remediate-next-major-preview-dependencies/tasks.md)完成后，正式上传改用新生产提交、新 ZIP 与清单摘要、最终工作流提交及其仅登录回执。输入含 `feed/`、`symbols/` 及四类回执。CI 从已核对的草稿附件取本件实物。完整内部交接包留在取件端，公开附件按发行证据选择。[取件命令](../2026-12-11-prepare-next-major-preview-packages/receipt.md)
2. **在主仓交付预发布专用工作流。** 现有 `publish-r5-*.yml` 分别限定历史批次。建议新入口 `publish-next-major-preview.yml`，复用 `eng/r5_oidc.py` 中可共享的仅登录、附件身份、单件首次运行及依赖判断。沿用受保护的托管环境前，确认策略实际绑定仓库、工作流文件名、发布账号和该环境。主包命令显式关闭自动附带符号上传，符号另走单件意向。验证实际工作流调用的出站入口在演练模式下的行为。仅登录运行在正式工作流提交上完成，真实上传步骤应显示跳过。所需授权包括 Git 交付、策略配置或登录、tag 与草稿、NuGet 上传、Release 公开；可一次按清单授权。[现有 Webhook 工作流](../../../../.github/workflows/publish-r5-webhook.yml) · [NuGet Trusted Publishing](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing)
3. **由依赖决定每件的最早放行时间。** 首件为 `Du.Abp`。公开签后核实后，Web.Common、EntityFramework.Common、Zero.Common、Castle.Log4Net、AspNetCore.SignalR 和 AutoMapper 适配器的框架前序均已满足；适配器另需两件独立映射包的公开回读。AspNetCore 等待 Web.Common 和 Du.Abp，EntityFrameworkCore 等待 EntityFramework.Common，ZeroCore 等待 Zero.Common，ZeroCore.EntityFrameworkCore 等待 ZeroCore 和 EntityFrameworkCore。实施从冻结 nuspec 生成并校验队列。可并行读取签名、依赖及 PDB，上传遵循发布环境的串行规则；某个符号索引等待期间可核验其他已受理件。[精确依赖与入口清单](../2026-12-11-target-next-major-core-net10-only/candidate-mapping.json)
4. **原运行负责续作。** 每次发起上传前，持久化批次、文件名、SHA-256、动作、意向 ID，关联一次 GitHub run 与 attempt。交班或机器中断后可取回此登记。已受理或结果不明时先查原运行、NuGet 回执和匿名端点。404、索引延迟、重复版本响应分别记录；已存在的同版本须证明来源、签名和冻结载荷。确认未受理才按授权另行提交。附注 tag 采用通过检查且含正式工作流的主仓提交，执行时登记完整 SHA；已有 tag 或草稿先核对象、目标、附件与批次。原子性以逐件回执为单位。[已有发行续作规范](../../../specs/public-package-release/spec.md#requirement-部分发布后可以安全续作)
5. **公开消费使用真实签后包。** 当前 `eng/next-major-samples/build.py` 显式写入 `next-major-local`，最小后端入口也使用候选文件源。保留其冻结复跑用途，为公开验证准备仅含 nuget.org 的配置、独立缓存及包签名对照。每个缓存框架包与匿名签后下载摘要相等，包内 DLL 与冻结成员相等。符号服务用实际下载 DLL 生成查询，核对调试 ID、冻结 PDB 摘要与对应生产源码。已复核的同内容 Source Link 记录可按摘要引用。最小后端、映射和 Samples 的实测只覆盖各自实际加载的成员。[最小后端](../../../../validation/minimal-backend/README.md) · [Samples 指南](../../../../docs/maintenance/next-major-samples.md) · [NuGet 符号服务](https://learn.microsoft.com/en-us/nuget/create-packages/symbol-packages-snupkg)
6. **从接收者视角结束发行。** 普通克隆照固定版本说明独立安装，公开读回已通过的包、PDB 和两入口运行结果。发布校验附件列明上传、签后、PDB 三类摘要，列出两个沿用版本、运行环境、既有跳过及实际回切条件。草稿清理逐件核实归属，公开时设置 prerelease，保留稳定安装入口并核实 GitHub 的 Latest 状态。主仓后续文档提交与既有 tag 各自保留精确身份。

## Risks / Trade-offs

- **复用旧版流水线时误选批次** → 对同名 C3、错误 tag/工作流 SHA、历史工作流的包和混入的独立引擎设置拒绝用例。工作流、tag 或生产输入变化后，重新核实受影响的授权与验收。
- **网络中断或接收方缺少权限** → 只暂停对应外部动作。保留已完成的逐件状态和取件途径，继续离线回归及已公开文件的独立核验，交接时列出具体待查项。
- **239 条历史 Windows 构建警告影响发行判断** → 复用已审结论。冻结最小后端及 Samples Host 命中 NewtonsoftJson，Samples Host 另命中 Bcl.Cryptography，冻结共享运行时另受运行时公告影响。本轮排期先修复并重制，4.1–4.2 再核对公开签后包的实际解析图和实载运行时。[已知命中和证据](../../../../docs/maintenance/next-major-preview-inventory.md#相关依赖审计)
- **公开索引晚于上传** → 允许渐进补齐校验附件底稿，Release 公开以十一签后主包、十一 PDB 和公开消费全部通过为准。

## 准备结果与交接

- 修订批次已从框架 `42f4ecca481971d0d76009064ab235b77ed48ee2` 冻结，当前托管和公开核验读取该批次。原冻结批次的制备、演练及仅登录回执按原提交复算。修订批次的正式工作流 SHA 与仅登录回执在协调仓合入后登记。[修订冻结回执](../../../../docs/maintenance/next-major-preview-revision/receipt.md)
- 按包 ID、版本和归档类型识别的[逐件清单](../../../../docs/maintenance/next-major-preview-inventory.json)由冻结 nuspec 生成，同一份清单用于托管放行和公开核验。
- [托管演练](../../../../docs/maintenance/next-major-preview-hosted.md#断网演练)复现 `main` 在登录后或首件后前移。保留原 tag 和已受理件，按原运行和公开字节对账。续作绑定新核准的工作流 SHA 并重新仅登录。2.1 已回读合并提交与两条推送 CI。2.2 已验证实际仅登录和上传跳过，并在账号内回读生效策略对十一包的 owner、scope 和精确包名覆盖。[交付回读](../../../../docs/maintenance/next-major-preview-hosted.md#21-交付回读) · [仅登录复验](../../../../docs/maintenance/next-major-preview-hosted.md#22-首次仅登录及复验) · [中断接续](../../../../docs/maintenance/next-major-preview-hosted.md#中断和接续)
- 五核心公开通过即可跑最小后端和旧目标 `NU1202` 对照。映射等适配器及依赖公开核实。签后验签及 PDB 的旧版公开正例已在 macOS ARM64、SDK `10.0.404` 实跑，本版签后核验和消费继续按 3.1–4.3 登记。[公开安装与核验](../../../../docs/maintenance/next-major-preview-public.md)

## Migration Plan

在专用 SQL Server 库按冻结组合用 `10.5.x` 的 .NET 10 应用写入 K1，实际验证备份可恢复。公开版 Migrator 接续，Host 受保护查询获得匿名 401 和有效会话 200，独立 SQL 核实 K1 和新增 K2。用原版 Host 回切并核对数据库身份、迁移历史及两键去向。若必须使用升级前恢复点，恢复到独立库并记录 K2 的处置。生产采用方按自己的备份、业务键和宿主另验。

若预发布受阻，保留既有 tag、已受理包和发行账目，对外说明实际可用范围。改变版本或包内容时由新批次接续并重新取得相应验收。
