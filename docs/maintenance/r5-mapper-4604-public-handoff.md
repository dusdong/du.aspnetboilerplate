# Du.AutoMapper 14.0.2 公开发行交接

`Du.AutoMapper 14.0.2` 已公开，正式发行 **8/8**，适用于直接引用引擎的消费者。已复核 nuget.org 签后主包与官方 PDB、三段公开消费及 GitHub Release 的附注标签、正文和三件附件。公开 Collection 和两版经典 ABP 适配器仍按各自精确依赖的 `14.0.1` 还原。[公开 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [公开回执](#公开-release-回执) · [四个入口的实际包图](r5-mapper-4604-release-scope.md#各入口能取得什么)

## 上传前的三个工作包

| 工作包 | 输入与负责人 | 可交接的结果 |
| --- | --- | --- |
| 制备归档 | 制备时 D 批为本地待发 | 制备 6/6 已归档，一项需求和三个场景已同步。归档后用独立清单摘要复核两件归档和 49 项证据。[制备归档](../../openspec/changes/archive/2026-12-05-prepare-r5-standalone-mapper-release/tasks.md) · [候选验收稳定规范](../../openspec/specs/release-candidate-verification/spec.md#requirement-独立映射引擎的待发归档可由直接消费者验证) · [冻结交接步骤](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) |
| 正式工作流 | D 批两份冻结归档，AutoMapper 生产提交 `c83883c9` | 主仓离线复跑正式 YAML 所用的命令，8/8。仅登录发送 0 件，正常顺序为主包、符号包各一次。错批、错摘要、目标不符、符号先行均被拒绝。受理后缺回执和索引延迟时，两件均重传 0 次。历史六件映射批次通过 23/23。[正式工作流](../../.github/workflows/publish-r5-standalone-mapper.yml) · [逐件操作与中断续查](r5-mapper-4604-hosted-entrypoint.md) |
| 公开源消费 | 普通克隆、nuget.org、独立的空缓存和公开 `14.0.1` 签后摘要 | 严格还原且验签通过，四个包均来自 nuget.org。签后包的 DLL、两份 Release 输出与两进程各自的唯一实载一致。七种拒绝用例均退出 2，均未生成通过报告。D 批本地三段再次读回回退订单。[公开源和本地命令](../../eng/r5-mapper-nullable-runtime/README.standalone.md) |

## 主仓独立复跑回执

2026-12-05 08:07:33–08:07:59 UTC，主仓从 `112db068` 的普通克隆覆盖本轮待交付的入口文件，在新的工作目录执行下表命令。工作流按 YAML 调用真实准备和上传程序，GitHub、OIDC、NuGet 接收与索引使用本地替身。公开消费使用真实 nuget.org。本机为 macOS ARM64，消费者使用 SDK `10.0.404` 及运行时 `10.0.15`。[入口准备归档任务](../../openspec/changes/archive/2026-12-05-prepare-r5-mapper-public-entrypoints/tasks.md) · [公开发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

| 命令及输入 | 退出码与结果 |
| --- | --- |
| [发行操作说明](r5-mapper-4604-hosted-entrypoint.md#核对冻结输入)中的 `mapper_input manifest`、`mapper_release queue`，随后执行 `python3 -B "$REPO_ROOT/eng/tests/verify_r5_standalone_mapper_entrypoints.py" --batch "$D_DELIVERY" --evidence "$PWD/standalone-mapper-workflow-evidence" -v` | 0。实际工作流路径为 `.github/workflows/publish-r5-standalone-mapper.yml`，生产入口为 `eng/r5_public_release.py --standalone-mapper`，队列与替身原始收件记录顺序一致。派生清单 SHA-256 为 `b2190f30643cd44853985b549426bd3713d661dd582eb265167bff023dd44293`。 |
| `python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py --public --version 14.0.1 --signed-package-sha256 e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4 --output "$OUT/baseline"` | 0。DLL SHA-256 为 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。旧版两例均在配置阶段抛出 `System.ArgumentException`，映射探针退出 1。正常旧配置读数为 `4604 / 1 / dispatch-confirmed`。 |
| [公开拒绝用例](../../eng/r5-mapper-nullable-runtime/test_public.py) 加 `--unavailable`，另以 D 批主包复跑[本地三段](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) | 两条总命令均为 0。拒绝用例的入口均为 2，精确还原公开 `14.0.2` 返回 `NU1102`。本地 D 批的同一 Mapper 生成两个目的实例，值为 `1`、`null`。完整旧闭包回退读回 `4604 / 2 / dispatch-confirmed`。 |

实际工作目录、完整参数、UTC、退出码与原始输出位于本地 `.git/r5-4604-standalone/entrypoints/review/3.1/`。其中 `workflow.json` 和 `workflow-offline.sh` 记录发行命令，`consumer.json`、`local-d.json`、`public-negatives.json` 记录消费命令。`readback.json` 的 SHA-256 为 `d7d6bbdb22d6382b4c050e45be71056e936d5348bf48a81e5943a043d893ccb3`，内含证据摘要及逐场景发送计数。独立清单 `bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c`、冻结双包及 49 份证据复算一致。公开 `14.0.2` 的三段验收待主包上架并取得独立签后摘要后执行。[冻结双包摘要](r5-mapper-4604-hosted-entrypoint.md#核对冻结输入) · [签后消费命令](../../eng/r5-mapper-nullable-runtime/README.standalone.md)

## 发行任务 2.1 的只读预检

2026-12-05 08:52:36–08:54:46 UTC，复算 D 批独立清单和原始双包，按文件名及长度对账，49 项随附证据一致。正式发行工具的 `manifest` 与 `queue` 分别退出 0，派生清单摘要与主仓独立复跑一致，队列仅含本批主包和符号包。完整命令、UTC、退出码、响应和各文件摘要保存在本地 `.git/r5-4604-standalone/coordinator-review/C/`。[冻结输入与复核命令](r5-mapper-4604-hosted-entrypoint.md#核对冻结输入)

| 冻结文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 9,490 | `bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c` |
| `feed/Du.AutoMapper.14.0.2.nupkg` | 136,524 | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| `symbols/Du.AutoMapper.14.0.2.snupkg` | 148,606 | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |

| 检查 | 本轮回读 |
| --- | --- |
| NuGet 精确版本 | `curl` 从官方 V3 服务索引读取下载和注册入口。V3 请求经 HTTP 302 到 `nuget.azure.cn`，包版本索引 HTTP 200，仅含 `14.0.0`、`14.0.1`。`14.0.2` 的精确注册、归档 GET 和 Gallery V2 均为 HTTP 404。`14.0.1` 三项控制均为 HTTP 200，实际下载 149,011 字节，SHA-256 `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4` 与历史签后原件一致。查询仅反映当时的公开可见性，版号仍须在授权动作前重查。[V3 服务索引](https://api.nuget.org/v3/index.json) · [包版本索引](https://api.nuget.org/v3-flatcontainer/du.automapper/index.json) · [公开旧版控制](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) |
| 远端及生产 gitlink | Git HTTPS 和 GitHub REST 一致。指定 AutoMapper 远端的 `maintenance/v14` 为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，GitHub 已读回该对象及其树。指定主仓 `main` 为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`，用 `git ls-tree` 和 GitHub 提交树读回同一个 `160000` 生产 gitlink。[子仓生产提交](https://github.com/dusdong/AutoMapper/commit/c83883c944a898cbaca4a86f1da5a9312dbadddf) · [协调提交](https://github.com/dusdong/du.aspnetboilerplate/commit/dbde3ccc2438bc69be512fc902fd2c501db20feb) |
| 拟用标签 | `v10.5.5` 拟指向上述协调提交。精确检查本地引用退出 1，指定远端 `git ls-remote` 退出 2，GitHub REST 返回 HTTP 404。本次未发现标签引用或可解引用对象。[GitHub 标签引用入口](https://api.github.com/repos/dusdong/du.aspnetboilerplate/git/ref/tags/v10.5.5) |
| 已交付工作流与托管身份 | `dbde3ccc` 中的 `.github/workflows/publish-r5-standalone-mapper.yml` 与 GitHub 回读字节一致，Git blob 为 `66a035d3262a1e63343c5a5ec26c8e1dd099307b`。GitHub 登记为 `active`（ID `441813948`），`nuget-r5` 的当前自定义部署分支策略仅含 `main`。按完整提交查询该发行工作流返回 0 条运行。账户持有人随后确认已核实 NuGet Trusted Publishing 策略。托管 OIDC 登录和实际包推送分别等待对应运行回执。[固定提交中的工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/dbde3ccc2438bc69be512fc902fd2c501db20feb/.github/workflows/publish-r5-standalone-mapper.yml) · [GitHub Actions 工作流](https://github.com/dusdong/du.aspnetboilerplate/actions/workflows/publish-r5-standalone-mapper.yml) |
| 三个 push CI | 完整提交、`main`、`push` 及各作业回读均匹配。R5 匿名回归 `47498867800` 和维护工具 Python 回归 `47498867763` 首轮通过。R0 `47498867812` 的 attempt 1 缓存用例预期工厂累计调用 2 次，实测 3 次。后续按单次授权复跑原作业，attempt 2 完整通过，作业 `145619780856`，工件 `15924983778`。同提交复跑通过，首轮原因未定。[协调提交 CI 与复跑证据](r0-coordinator-ci-2026-12-05.md) |

本次只读预检之后，正式发行按动作取得授权并追加回执。遇到同名标签、同版本实物或原运行已受理时，先核对目标、原运行和接收证据。[附注标签与双包草稿回执](#附注标签与双包草稿回执) · [托管仅登录回执](r5-mapper-4604-publication-readiness.md#托管-oidc-仅登录回执) · [按件授权与托管流程](r5-mapper-4604-hosted-entrypoint.md) · [发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

## 附注标签与双包草稿回执

2026-12-05 23:41–23:43 UTC（北京时间 12 月 6 日），从干净的协调提交检出运行正式工具。D 批清单、两件归档、49 项证据及派生发行清单均匹配。写入前本地和 GitHub 均无同名标签或 Release。NuGet `Du.AutoMapper 14.0.2` 的 V3 注册、归档 GET 和 Gallery V2 精确查询均返回 404，`14.0.1` 三项正控均返回 200，旧版下载与历史签后归档一致。[NuGet 版本索引](https://api.nuget.org/v3-flatcontainer/du.automapper/index.json) · [公开旧版](https://www.nuget.org/packages/Du.AutoMapper/14.0.1)

按维护者授权推送附注标签 `v10.5.5`，对象 `7316d833c3d8664068316ae15dd3c30430131336`，解引用提交与实际工作流提交同为 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。GitHub Release `470744021` 读回为 `draft=true`，恰好包含下表两件 D 批原件。[附注标签对象](https://api.github.com/repos/dusdong/du.aspnetboilerplate/git/tags/7316d833c3d8664068316ae15dd3c30430131336) · [GitHub Release 草稿](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/untagged-4bc12f213c184c2b5d5f)

| 冻结归档 | 资产 ID | 字节数 | GitHub 下载 SHA-256 |
| --- | ---: | ---: | --- |
| `Du.AutoMapper.14.0.2.nupkg` | `838693111` | 136,524 | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| `Du.AutoMapper.14.0.2.snupkg` | `838693236` | 148,606 | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |

正式 `mapper_release check-draft` 和 `login-receipt` 均退出 0。资产端点另行下载的实物与正式工具回执一致。仅登录运行 `47582680709` 绑定同一 `main`、生产 gitlink 与 `nuget-r5`，报告 `oidc=success`、`upload=skipped`。完整参数、UTC、退出码、两件下载原件和复核清单见本地 `.git/r5-4604-standalone/publication-preparation/tag-draft/handoff.md`。[正式操作入口](r5-mapper-4604-hosted-entrypoint.md#取得同提交仅登录回执并核对草稿) · [仅登录回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47582680709)

该轮完成时正式发行进度为 **4/8**。随后主包进入 2.3 单件放行。公开 Release 属于任务 3.2。[逐件验收条件](r5-mapper-4604-publication-readiness.md#登录之后的依赖) · [正式发行任务](../../openspec/changes/archive/2026-12-06-publish-r5-standalone-mapper-release/tasks.md)

## 主包受理与签后回执

2026-12-05 23:55 UTC（北京时间 12 月 6 日），按维护者授权复核 D 批、目标提交、附注标签、草稿两件资产及同提交仅登录回执，登记主包单件意向。托管运行 `47585001454` attempt 1 只发送 `Du.AutoMapper.14.0.2.nupkg`，NuGet `package-push` 于 23:56:08 UTC 返回 HTTP 201，正式 `workflow-receipt` 退出 0。[主包运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47585001454)

2026-12-06 00:06:04 UTC，正式 `verify --main-only` 从 nuget.org 匿名下载签后主包并退出 0。NuGet 仓库验签通过，nuspec 为 `Du.AutoMapper 14.0.2`，签名及公开索引的所有者均为 `dusdong`。签后主包为 149,609 字节，独立 SHA-256 为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`。9 个冻结成员逐字节一致，唯一新增成员为 `.signature.p7s`，SHA-256 为 `9294419abcf1bb16f7e54ac91d58bee0162688ca326e057f5f3f2bd48a1de2e6`。[签后下载](https://www.nuget.org/api/v2/package/Du.AutoMapper/14.0.2) · [NuGet 版本页](https://www.nuget.org/packages/Du.AutoMapper/14.0.2)

本地原件与复验入口在 `.git/r5-4604-standalone/publication-preparation/nuget-main/handoff.md`，后续符号发布沿用该目录中的 `standalone-mapper-progress`。公开源消费以已验的签后 SHA-256 为输入。主包核验时 GitHub Release `470744021` 仍为草稿。

## 符号包回执

沿用主包的持久进度与 D 批清单。放行前复核同提交登录与草稿的冻结附件 `838693236`，正式闸门确认主包签后验收通过。2026-12-06 00:14:26 UTC，唯一托管运行的 `symbol-push` 返回 HTTP 201，NuGet CLI 退出 0。送出的单件为 `Du.AutoMapper.14.0.2.snupkg`，148,606 字节，SHA-256 为 `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9`。原意向 `49d171b1cdcc4fb7a0169966190e6b04` 的正式回执已登记为 `accepted`。[运行 47586645955](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47586645955)

首次受理后读回为 HTTP 404，沿原意向续查。2026-12-06 00:19:59–00:20:05 UTC，第六次受理后正式 `verify` 退出 0。按签后 `lib/net8.0/AutoMapper.dll` 的 CodeView 取得官方 Portable PDB，HTTP 200，202,080 字节，SHA-256 为 `fff1f3b8265ee1553034ff40aab19d5269d29cc004d66069c5fb25f0716ce603`。下载原件和冻结 PDB 逐字节一致，GUID `CB5D2B07C3D842CD91359E72B0A2E25F`、stamp `3731786340`、age `1` 及调试 SHA-256 一致。符号授权、运行日志和逐次读回保存在本地 `.git/r5-4604-standalone/publication-preparation/symbols-consumer/`。[官方 Portable PDB](https://symbols.nuget.org/download/symbols/automapper.pdb/cb5d2b07c3d842cd91359e72b0a2e25fFFFFFFFF/automapper.pdb)

## 公开消费回执

2026-12-06 00:13:14–00:13:34 UTC，从 GitHub 普通克隆固定协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb`，其生产 gitlink 为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。macOS ARM64 上用 .NET SDK `10.0.404`、运行时 `10.0.15` 和 `net10.0` 执行公开入口，退出 0。三段各用独立空缓存、启用验签，仅声明 nuget.org。每段引擎和三个 Microsoft.Extensions 依赖均来自 nuget.org，两个 Release 输出与各自新进程在 `Default` 中唯一实载的引擎 DLL 均与包内 `lib/net8.0/AutoMapper.dll` 一致。[公开消费命令](../../eng/r5-mapper-nullable-runtime/README.standalone.md#仅用-nugetorg-验收公开签后包)

公开 `14.0.2` 使用 2.3 独立签后归档摘要。同一 Mapper 两次映射创建不同目的实例，值分别为 `1` 与 `null`。订单 `4604` 原地从数量 `1` 更新为 `2`，完整旧闭包在新进程用可启动旧配置读回 `4604 / 2 / dispatch-confirmed`，订单文件字节一致。旧版基线和回退的两个输入在构造 #4604 配置时均观察到 `System.ArgumentException`。本地 `.git/r5-4604-standalone/publication-preparation/symbols-consumer/consumer/report.json` 的 SHA-256 为 `9afd2263db044bbee5a65cd53299ed677bfffd63d1d4bb096522d912dd536b8a`。独立的引用身份补验复用候选阶段的还原图及验签 DLL，在同目录的命令原件中记录。

## 发行材料与证据来源

面向直接引用 `Du.AutoMapper` 的消费者，材料准备已完成 **4/4**。说明给出精确版本安装步骤、同一 Mapper 对 `"1"` 和 `null` 的预期结果，以及还原完整旧闭包、用可启动旧配置读回同一订单的方法。公开 Collection 11.0.1、适配器 10.5.4 和 10.5.2 仍精确依赖引擎 14.0.1。[发行说明底稿](r5-mapper-4604-release-notes.draft.md) · [校验附件底稿](r5-mapper-4604-release-checksums.draft.json) · [材料任务](../../openspec/changes/archive/2026-12-06-prepare-r5-mapper-release-evidence/tasks.md)

试填结果以当时的离线快照为准。工作树的发行说明底稿随归档仅更新任务链接，正式说明及正式校验附件与公开原件逐字节一致。

主仓独立复算 D 批清单、主包和符号包，与上节三份摘要一致。在新目录用底稿副本试填，仅冻结、模拟仅主包签后两例分别退出 0。使用上传前主包摘要、旧版签后摘要错填新版 `public.main.downloadSha256`，使用离线 PDB 或离线消费结果错填 `public.symbols.pdbSha256`、`public.consumption.reportEvidence`，四例分别退出 1。模拟主包按 9 个冻结成员逐项对账，正式底稿的公开回执字段均保留待填。本地 `.git/r5-4604-standalone/publication-preparation/C/handoff.md` 留存原件来源、试填副本、复跑命令、逐项退出码与失败字段。

| 正式任务 | 底稿回填栏 | 以何种原件验收 |
| --- | --- | --- |
| 2.3 主包 | `public.main` | 主包受理记录、匿名下载的签后归档与独立 SHA-256、nuget.org 仓库验签日志、逐项冻结成员对账。 |
| 2.4 符号 | `public.symbols` | 同版符号包受理记录，按签后 DLL 的 CodeView 从官方符号服务读回的 PDB、地址、标识和字节摘要。 |
| 3.1 消费 | `public.consumption` | 普通克隆及生产 gitlink，以 2.3 的签后摘要仅从 nuget.org 严格冷还原旧版、稳定版、旧版。保留三段包图、Release 输出、唯一实载、两个目的实例及回退订单 `4604 / 2 / dispatch-confirmed` 的读回。 |
| 3.2 对外说明 | `public.release` 与发行说明 | 汇入两路签后原件，按授权公开后匿名读回实际标签对象及目标、Release 正文和校验附件字节。公开附件自身的摘要保存在独立回执中。 |

## 公开 Release 回执

维护者授权的原草稿 `470744021` 于 2026-12-06 00:48:16 UTC 发布为 `Du.AutoMapper 14.0.2`。2026-12-06 00:48:19 UTC 以匿名 GET 按 Release ID 与标签取得同一公开发行，`draft=false`、`prerelease=false`，正文与仓库内正式说明字节相同。附注引用 `v10.5.5` 对象为 `7316d833c3d8664068316ae15dd3c30430131336`，由 GitHub REST 和远端 Git 引用独立解引用到 `dbde3ccc2438bc69be512fc902fd2c501db20feb`。GitHub Latest 继续标记完整框架发行 `v10.5.4`。[公开 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5) · [正式发行说明](r5-mapper-4604-release-notes.md) · [正式校验附件](r5-mapper-4604-release-checksums.json)

| 匿名读回对象 | 资产 ID | 字节 | SHA-256 |
| --- | ---: | ---: | --- |
| Release 正文 | — | 7,661 | `c76a1d8a29e8930a7bb661af6d734ae9116d0498751b5dabfccc2c4c4b010430` |
| [Du.AutoMapper.14.0.2.nupkg](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/Du.AutoMapper.14.0.2.nupkg) | 838693111 | 136,524 | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| [Du.AutoMapper.14.0.2.snupkg](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/Du.AutoMapper.14.0.2.snupkg) | 838693236 | 148,606 | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |
| [r5-mapper-4604-release-checksums.json](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.5/r5-mapper-4604-release-checksums.json) | 838876422 | 19,672 | `cfe805faa87de4e844efc461125562edd9636339ac5b3e3a1d0e148456dab757` |

GitHub 上的两件归档与 D 批的上传原件逐字节一致。nuget.org 安装使用仓库签后的主包。正式附件的三段消费字段可用固定公开入口重算。匿名 HTTP 原件、上传与更新回执、完整命令和 UTC 均保存在本地 `.git/r5-4604-standalone/publication-preparation/public-release/`。[签后主包与消费复验](r5-mapper-4604-release-notes.md#独立复跑公开包)

## 两仓交付与公开发行的顺序

R0 复核 4/4 已本地归档。12 月 6 日（北京时间）已按授权新增并回读活动策略 `r5-standalone-mapper-release`，随后在协调提交上执行一次 `login-only`。运行 `47582680709` attempt 1 通过，正式工具复验退出 0，上传步骤跳过，发送 0 件。随后复验标签、草稿及两件资产，任务 2.1 和 2.2 已完成。草稿回执登记时，待交付文档沿用前序 34 个状态路径，两仓暂存区为空。[托管仅登录回执](r5-mapper-4604-publication-readiness.md#托管-oidc-仅登录回执) · [相对协调提交的待交付文件与验证](r5-mapper-4604-publication-readiness.md#相对协调提交的待交付文件)

| 阶段 | 前置条件与可核验结果 |
| --- | --- |
| Git 交付与协调提交 CI | 两仓已按清单推送。子仓 `maintenance/v14` 的 `c83883c944a898cbaca4a86f1da5a9312dbadddf` 已由指定远端独立检出。主仓 `main` 的 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 含清单中的 78 个文件及该生产 gitlink。首轮 CI 两项通过，R0 的缓存断言失败。R0 原作业在同一提交复跑通过，首轮原因未定。[协调提交与 R0 复跑](r0-coordinator-ci-2026-12-05.md#同提交托管复跑) |
| 正式输入与授权 | D 批原件已复算，同一协调提交的来源、实际工作流和首轮 CI 已回读。按获准动作重新核对当时的 NuGet 精确版本、标签引用、当前 `main` 与相应权限。相同批次已受理时沿原回执续查，实物或目标冲突时交维护者处理。[本轮只读预检](#发行任务-21-的只读预检) |
| 标签、草稿、登录及主包 | 已复核标签、草稿及同提交仅登录回执。主包获 NuGet 受理并经匿名下载、仓库验签和冻结成员对账。上传意向、原运行和受理回执随件保存。[主包受理与签后回执](#主包受理与签后回执) |
| 符号和消费 | 符号包已受理，官方 PDB 与冻结字节和签后 DLL 调试标识一致。独立公开消费和完整旧闭包回退已通过。[符号包回执](#符号包回执) · [公开消费回执](#公开消费回执) |
| 发布说明与归档 | 正式发行 8/8。已发布并匿名核对同一个 Release 的标签目标、正文和全部附件。发行材料准备 4/4、正式发行 8/8 已同步规范并本地归档，归档已随主仓 `f2b01620` 交付。[归档交付与 CI](r5-public-release.md#归档交付与同提交-ci) · [公开 Release 回执](#公开-release-回执) · [公开发行稳定规范](../../openspec/specs/public-package-release/spec.md) · [归档后的待交付范围](r5-mapper-4604-publication-readiness.md#归档后的待交付范围) |

实际采用方迁移独立保持 **1/5**。应用版本、两代 Host/Migrator 资料、隔离库、可恢复备份和同租户业务键齐备后从 1.2 接续。遇新公告、采用方反馈或下游联动需求，沿对应维护检查点处理。[现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) · [维护计划](du-abp-maintenance-plan.md#可批量下达的-r5-工作)
