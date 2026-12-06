# 2026-12-05 协调提交的 R0 基线复核

**同提交复跑通过，首轮原因未定。** 两仓 Git 交付已完成。主仓 `main` 的协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 记录 AutoMapper 生产提交 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。该次推送首轮两项 CI 通过，R0 首轮失败，原作业复跑通过。独立引擎 `Du.AutoMapper 14.0.2` 已本地待发，公开发行进度为 **2/8**。[协调提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dbde3ccc2438bc69be512fc902fd2c501db20feb) · [发行交接](r5-mapper-4604-public-handoff.md#两仓交付与公开发行的顺序)

## 首轮证据

| 原运行 | 已核对结果 |
| --- | --- |
| [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867800) | BOOT-01、TENANT-01、LANG-01 共 54 项通过。 |
| [维护工具 Python 回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867763) | CONF-01 的 49 项、全套 418 项均通过。 |
| [R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867812/attempts/1) | attempt 1，作业 `145608110551`。Python 定向验证、两次还原、依赖核对、Release 构建和 API 对照均通过。完整复验退出 1，证据上传成功。 |

### 并列对照

| 项目 | 已接受的固定基线 | 首轮 attempt 1 | 同提交复跑 attempt 2 |
| --- | --- | --- | --- |
| `Abp.Tests` 通过 / 失败 / 未执行 | 1,105 / 0 / 2 | 1,104 / 1 / 2 | 1,105 / 0 / 2 |
| `Abp.AspNetCore.Tests` 通过 / 失败 / 未执行 | 150 / 0 / 0 | 150 / 0 / 0 | 150 / 0 / 0 |
| `Abp.EntityFrameworkCore.Tests` 通过 / 失败 / 未执行 | 58 / 0 / 0 | 58 / 0 / 0 | 58 / 0 / 0 |
| 合计 | 1,313 / 0 / 2 | 1,312 / 1 / 2 | 1,313 / 0 / 2 |
| 完整复验 | 退出 0 | 退出 1，作业失败，证据已上传 | 退出 0，作业通过，证据已上传 |

首轮按 1,315 条 `UnitTestResult` 明细统计，并与套件日志核对。`Abp.Tests` 的 TRX 汇总栏仍将 `notExecuted` 写为 0，明细中的两项 `NotExecuted` 均逐名匹配基线及首轮套件日志。固定基线记录了对应的历史原因。[固定基线输入](release-baseline.json) · [历史 TRX 计数说明](baseline-evidence/README.md#三套回归)

- `Abp.Tests.Dependency.Unicode_Naming_Tests.Castle_Should_Register_Unicode_Names_In_Conventions` 受 Castle Windsor 的 Unicode 命名约定支持限制。
- `Abp.Tests.Localization.ResourceFileLocalizationSource_Tests.Test_GetAllStrings` 等待上游问题处理。[上游问题 #1995](https://github.com/aspnetboilerplate/aspnetboilerplate/issues/1995)

固定基线的主仓输入为 `cf1420d6dc967fe2b34b52c0409e8407140e917e`。首轮运行检出协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb`，其框架 gitlink 与现场检出均为 `4ee958b9747dbff17030aa470a15750d5b513d2c`。完整复验实际使用隔离目录中的固定框架 `6c4580c5e7ea41154696c071a53fd200059a768b`。

首轮作业于 2026-12-05 08:23:47–08:26:47 UTC 在 GitHub Actions `macos-26` 上运行。报告记录现场为 macOS 26.7.2 ARM64、Python `3.12.10`、SDK `9.0.306`，`Microsoft.NETCore.App` 和 `Microsoft.AspNetCore.App` 均为 `9.0.10`。Python 定向验证 17 项通过，三套 .NET 命令依次退出 1、0、0。完整复验在测试阶段报错，末尾的输入复核阶段未执行。[首轮失败作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867812/job/145608110551) · [统一复验入口](baseline-evidence/README.md#统一入口)

唯一失败是 `Abp.Tests.Runtime.Caching.Memory.MemoryCacheManager_Tests.DefaultAbsoluteExpireTimeFactory_Test`。固定源码为键 `A` 设置 800 毫秒绝对有效期，第一次十次读取后断言值工厂累计调用 1 次，等待一秒后再读取十次。第 158 行断言累计 2 次，首轮实测 3 次，TRX 记录用例耗时 1.9893912 秒。TRX 未记录逐次读取时间，首轮原因未定。[固定源码第 158 行](https://github.com/dusdong/aspnetboilerplate/blob/6c4580c5e7ea41154696c071a53fd200059a768b/test/Abp.Tests/Runtime/Caching/Memory/MemoryCacheManager_Tests.cs#L158)

工件 `verify-r0-1`（ID `15923324319`）原始 ZIP 的 SHA-256 与 GitHub 元数据相同。验收机上的独立复核位于主仓 Git 目录下的 `r5-4604-standalone/coordinator-review/A/`，包含 `handoff.md`、可供复跑对照的 `comparison.json`、逐例表 `test-cases.tsv`，以及 `originals/` 内的 ZIP、作业与工件回执、报告及三份 TRX。原交付目录 `r5-4604-standalone/git-delivery/` 仍存有首次下载原件。[工件元数据入口](https://api.github.com/repos/dusdong/du.aspnetboilerplate/actions/artifacts/15923324319)

| 证据 | 复算 SHA-256 |
| --- | --- |
| `r0-artifact.zip` | `0f36f683e8e2ab4fdf1e9d5dedc651878def99396ae9b2791e13cbb35377053c` |
| `report.json` | `db0e6ac2312652408a5a544165d42f6d39f166ca5d8a30a813e2aae7460449a9` |
| `Abp.Tests.trx` | `bebda0e1153c467f7cdd8ef0bfd5671e79e04f7279e50f1b62200fc95950c8dc` |
| `Abp.AspNetCore.Tests.trx` | `f41dec492de49e81b19f010b90b3d318d8599820c86826a11b50c79ae06311a6` |
| `Abp.EntityFrameworkCore.Tests.trx` | `ed541019c7cb754e57004f7a1825be22379a595c554ad58f6de3addafd9f4dfe` |

## 同提交托管复跑

2026-12-05 09:07:37 UTC，再次核对仓库 `dusdong/du.aspnetboilerplate`、原运行 `47498867812`、完整协调提交和首轮失败作业 `145608110551` 后，只向该作业的重跑端点提交一次。GitHub 返回 HTTP 201，命令退出 0。新 attempt 2 保持 `main` 的原 `push` 事件和完整协调提交，唯一作业为 `145619780856`，09:07:43–09:09:21 UTC 运行并通过。工件 `verify-r0-2`（ID `15924983778`）于 09:09:12 UTC 创建。作业上传日志、工件 API 元数据和独立下载的 650,096 字节 ZIP 三方核对一致。[复跑作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867812/job/145619780856) · [复跑工件](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47498867812/artifacts/15924983778)

两轮报告的环境字段一致，均为 GitHub Actions `macos-26`，macOS 26.7.2 ARM64、Python 3.12.10、SDK 9.0.306、两种 .NET 运行时 9.0.10。实际框架仍为 `6c4580c5e7ea41154696c071a53fd200059a768b`，源码树 `77ebbd3dbd293fff4c57b5e741919407995579e8`。两次还原、依赖比较、组件身份、Release 构建和 API 核对均退出 0。复跑 Python 定向验证 17 项通过，三套 .NET 命令和末尾输入复核均退出 0。EF Core 的 SQLite 内存连接、包版本及原生库摘要与首轮相同。

两轮各有 1,315 条具名结果。按套件和用例全名逐项比较，名称及出现次数全部一致。两项历史 `NotExecuted` 均与套件日志和固定清单相符，复跑的 `Abp.Tests` TRX 汇总仍记 `notExecuted=0`。唯一状态变化是 `DefaultAbsoluteExpireTimeFactory_Test` 从失败转为通过，复跑 TRX 记录耗时 2.0180124 秒。按本次通过分支完成复核，定向时序诊断未触发，首轮原因仍未定。

复跑证据保存在主仓 Git 目录下的 `r5-4604-standalone/coordinator-review/r0-rerun/`。其中 `handoff.md` 索引调度回执、终态、工件元数据、原始 ZIP、报告、三份 TRX、作业日志及逐例对照。首轮原件继续由同级 `A/` 保管。

| 证据 | 复算 SHA-256 |
| --- | --- |
| `attempt2-r0-artifact.zip` | `c1b5f6bdafe8230fc36a4993953f625642ea6e638a93a955d6ad267adbef48b3` |
| `report.json` | `fa6f8a9b1a6cfddc1ce69fdf0ddea7646ec27b713610fddc46f1fa1347a523de` |
| `Abp.Tests.trx` | `aa38e800cb784f35fd36e4d69e613493a848748d1b5929fab340306920a6a065` |
| `Abp.AspNetCore.Tests.trx` | `e548f5e1d755168ee6596b223a155bf8b618d261576a9d3b6f0f15e1de00db37` |
| `Abp.EntityFrameworkCore.Tests.trx` | `abdf1691fc5188292d3d3dc721f474d8b360a3b1f5e06080230128ee5a51e609` |

## 复跑结果的处置

本次按通过分支收口。下表保留首轮为单作业复跑制定的处置标准。[归档的四项实施任务](../../openspec/changes/archive/2026-12-05-review-r0-coordinator-ci-rerun/tasks.md) · [维护基线的复跑要求](../../openspec/specs/maintenance-baseline/spec.md#requirement-同提交的-r0-复跑保留每次尝试及可归属的结论) · [工作流的工件命名](../../.github/workflows/verify-r0.yml)

| 新 attempt 的结果 | 处置与可交付结论 |
| --- | --- |
| 通过，完整证据匹配 | 核对三套计数、冻结基线的两项历史跳过和目标用例。登记「同提交复跑通过，首轮原因未定」，同时保留首轮失败。 |
| 同一断言再次失败 | 在固定源码的隔离副本先运行原样定向用例，再记录每次读取、创建和绝对到期的时序。附命令、差异和原始记录；若无法复现则指明条件，若能定位再提出相应修正。 |
| 出现其他断言或其他阶段失败 | 按新失败的套件、阶段和输入单独定位，并注明目标缓存用例是否运行及其实际结果。 |
| 取消、运行未启动、归属不符或工件缺失 | 登记作业终态、已取得材料和缺口。调度回执不明时先查询原运行，新的外部重跑由维护者另行决定。 |

## 同期工作结果

- **入口准备归档。** 5/5 的准备任务对应 `public-package-release` 的一项需求和三个场景。发布变更继续维护自己的增量规范。[入口准备归档任务](../../openspec/changes/archive/2026-12-05-prepare-r5-mapper-public-entrypoints/tasks.md)
- **发行预检。** 2.1 的只读部分已完成。D 批双包与清单吻合。12 月 5 日 08:52 UTC 的公开查询未发现 NuGet `14.0.2` 或标签 `v10.5.5`。拟用标签目标与已交付的工作流提交均为 `dbde3ccc`，公开发行保持 2/8。签后结论待主包上架、验签并取得独立摘要后登记。[只读预检回执](r5-mapper-4604-public-handoff.md#发行任务-21-的只读预检) · [冻结双包](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) · [正式发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)
- **Webhook 正式历史补测已完成。** 在协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 从主仓根目录断网运行历史发行入口，8/8 通过、0 跳过，退出 0。协调复核另在新证据目录断网运行，同样通过八项。此前预发清单 `020abe525a73cec94d8dec6124e8fd2650636c9f0ceec6d3be58aee0c73db1a9` 与正式摘要不符，八项均在初始化时被拒绝，退出 1。本轮用实际冻结件及隔离的 GitHub、NuGet 和 .NET 替身验证发行流程。[冻结材料交接](r5-webhook-stable-handoff.md#固定输入和接收材料) · [历史补测入口](../../eng/tests/verify_r5_webhook_public_release.py)

  原归档位于仓库根目录下的 `.local-release/prepare-r5-webhook-outbound-release/package-6/webhook-10.5.4-frozen.tar.gz`，SHA-256 为 `192015239f004f26bdc9d0f9d71c9f665ab1d00ae5550257346a2c9c159263e5`。从该归档解出的冻结清单 SHA-256 为 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6`。官方入口核验全部 66 个登记成员，退出 0，确认八个主包、两个符号归档、五个沿用主包和六份派生公开 PDB。

  | 历史用例 | 结果 |
  | --- | --- |
  | 单件授权及草稿 | 通过。错误授权、超额附件、摘要或字节不符均在派发前拒绝。 |
  | 两个目标框架的签后上游 | 通过。上游缺失、内容不符或选中旧版均阻断下游，匹配签后证据后放行。 |
  | 意向写入失败 | 通过。零派发，未设置放行标签。 |
  | 派发响应丢失 | 通过。先查原意向，确认未受理后才放行一次重试。 |
  | 受理尚不明确 | 通过。阻止重投，核对原运行及包后确认，实际模拟提交一次。 |
  | 非首次托管运行 | 通过。拒绝放行，未调用推送。 |
  | 托管工作流 SHA 与下载内容 | 通过。SHA 或字节不符均拒绝，未调用推送。 |
  | 主包及符号受理后中断 | 通过。核心与 ASP.NET Core 各一主一符号均恢复收据，四件各模拟提交一次。 |

  从主仓根目录执行，复跑时使用新的输出目录。

  ```sh
  D="$PWD/.git/r5-4604-standalone/coordinator-review/D"
  BATCH="$D/received/frozen-10.5.4"
  OUT="$D/historical-eight-replay"
  profile='(version 1) (allow default) (deny network*)'
  /usr/bin/sandbox-exec -p "$profile" python3 -E -S -B \
    eng/r5_webhook_release_batch.py verify "$BATCH" \
    --expected-manifest-sha256 6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6 &&
    /usr/bin/sandbox-exec -p "$profile" python3 -E -S -B \
      eng/tests/verify_r5_webhook_public_release.py "$BATCH" "$OUT"
  ```

  本地证据相对于仓库根目录位于 `.git/r5-4604-standalone/coordinator-review/D/`。其中 `commands.jsonl` 记录命令、cwd、UTC 及退出码，`delivery-check.stdout.log`、`received-verify.stdout.log` 留存输入核验，`historical-eight.stderr.log`、`historical-eight/` 和 `readback.json` 留存实跑、逐项凭据及读回。协调复核日志位于同级 `review/webhook.stderr`，历史预发输入拒绝位于 `.git/r5-4604-standalone/entrypoints/workflow/logs/webhook.stderr.log`。
