# Du.AutoMapper 14.0.2 公开发行交接

`Du.AutoMapper 14.0.2` 已完成本地制备 **6/6**，支持直接引用引擎的消费者。制备已归档。正式工作流、公开源消费者和主仓独立复跑已验收 **5/5**。公开发行当前 **2/8**，对应 C 批离线演练。公开 Collection 和两版经典 ABP 适配器仍按各自锁定的 `14.0.1` 说明。[四个入口的实际包图](r5-mapper-4604-release-scope.md#各入口能取得什么)

## 上传前的三个工作包

| 工作包 | 输入与负责人 | 可交接的结果 |
| --- | --- | --- |
| 制备归档 | 已完成，D 批继续本地待发 | 制备 6/6 已归档，一项需求和三个场景已同步。归档后用独立清单摘要复核两件归档和 49 项证据。[制备归档](../../openspec/changes/archive/2026-12-05-prepare-r5-standalone-mapper-release/tasks.md) · [候选验收稳定规范](../../openspec/specs/release-candidate-verification/spec.md#requirement-独立映射引擎的待发归档可由直接消费者验证) · [冻结交接步骤](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) |
| 正式工作流 | D 批两份冻结归档，AutoMapper 生产提交 `c83883c9` | 主仓离线复跑正式 YAML 所用的命令，8/8。仅登录发送 0 件，正常顺序为主包、符号包各一次。错批、错摘要、目标不符、符号先行均被拒绝。受理后缺回执和索引延迟时，两件均重传 0 次。历史六件映射批次通过 23/23。[正式工作流](../../.github/workflows/publish-r5-standalone-mapper.yml) · [逐件操作与中断续查](r5-mapper-4604-hosted-entrypoint.md) |
| 公开源消费 | 普通克隆、nuget.org、独立的空缓存和公开 `14.0.1` 签后摘要 | 严格还原且验签通过，四个包均来自 nuget.org。签后包的 DLL、两份 Release 输出与两进程各自的唯一实载一致。七种拒绝用例均退出 2，均未生成通过报告。D 批本地三段再次读回回退订单。[公开源和本地命令](../../eng/r5-mapper-nullable-runtime/README.standalone.md) |

## 主仓独立复跑回执

2026-12-05 08:07:33–08:07:59 UTC，主仓从 `112db068` 的普通克隆覆盖本轮待交付的入口文件，在新的工作目录执行下表命令。工作流按 YAML 调用真实准备和上传程序，GitHub、OIDC、NuGet 接收与索引使用本地替身。公开消费使用真实 nuget.org。本机为 macOS ARM64，消费者使用 SDK `10.0.404` 及运行时 `10.0.15`。[入口准备任务](../../openspec/changes/prepare-r5-mapper-public-entrypoints/tasks.md) · [公开发行任务](../../openspec/changes/publish-r5-standalone-mapper-release/tasks.md)

| 命令及输入 | 退出码与结果 |
| --- | --- |
| [发行操作说明](r5-mapper-4604-hosted-entrypoint.md#核对冻结输入)中的 `mapper_input manifest`、`mapper_release queue`，随后执行 `python3 -B "$REPO_ROOT/eng/tests/verify_r5_standalone_mapper_entrypoints.py" --batch "$D_DELIVERY" --evidence "$PWD/standalone-mapper-workflow-evidence" -v` | 0。实际工作流路径为 `.github/workflows/publish-r5-standalone-mapper.yml`，生产入口为 `eng/r5_public_release.py --standalone-mapper`，队列与替身原始收件记录顺序一致。派生清单 SHA-256 为 `b2190f30643cd44853985b549426bd3713d661dd582eb265167bff023dd44293`。 |
| `python3 -B eng/r5-mapper-nullable-runtime/verify_standalone.py --public --version 14.0.1 --signed-package-sha256 e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4 --output "$OUT/baseline"` | 0。DLL SHA-256 为 `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0`。旧版两例均在配置阶段抛出 `System.ArgumentException`，映射探针退出 1。正常旧配置读数为 `4604 / 1 / dispatch-confirmed`。 |
| [公开拒绝用例](../../eng/r5-mapper-nullable-runtime/test_public.py) 加 `--unavailable`，另以 D 批主包复跑[本地三段](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) | 两条总命令均为 0。拒绝用例的入口均为 2，精确还原公开 `14.0.2` 返回 `NU1102`。本地 D 批的同一 Mapper 生成两个目的实例，值为 `1`、`null`。完整旧闭包回退读回 `4604 / 2 / dispatch-confirmed`。 |

实际工作目录、完整参数、UTC、退出码与原始输出位于本地 `.git/r5-4604-standalone/entrypoints/review/3.1/`。其中 `workflow.json` 和 `workflow-offline.sh` 记录发行命令，`consumer.json`、`local-d.json`、`public-negatives.json` 记录消费命令。`readback.json` 的 SHA-256 为 `d7d6bbdb22d6382b4c050e45be71056e936d5348bf48a81e5943a043d893ccb3`，内含证据摘要及逐场景发送计数。独立清单 `bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c`、冻结双包及 49 份证据复算一致。公开 `14.0.2` 的三段验收待主包上架并取得独立签后摘要后执行。[冻结双包摘要](r5-mapper-4604-hosted-entrypoint.md#核对冻结输入) · [签后消费命令](../../eng/r5-mapper-nullable-runtime/README.standalone.md)

## 两仓交付与公开发行的顺序

| 阶段 | 前置条件与可核验结果 |
| --- | --- |
| Git 清单与两仓交付 | 本地先按路径区分前序待交付改动、本批工作流、消费工具和文档，列明拟提交或推送的提交、分支和远端。取得对应 Git 授权后，先从子仓 `maintenance/v14` 交付生产提交 `c83883c944a898cbaca4a86f1da5a9312dbadddf`，从 `.gitmodules` 的指定仓库验证能检出。再接入主仓 `main`，对已交付协调提交执行 `git ls-tree <协调提交> AutoMapper`，核对完整生产 SHA，并回读该提交的 CI。D 批时主仓 HEAD 与索引的 gitlink 均为 `54f6277a`。[主子仓约定](../../AGENTS.md#主仓与子仓) |
| 正式输入与授权 | 发布方复算 D 批清单、主包和符号包摘要。重查 NuGet 的精确版本和 GitHub 拟用标签 `v10.5.5`，记录 UTC、实际目标、工作流身份、环境、包权限及获准执行的动作。12 月 5 日 07:13 UTC 的未占用结果用于对照；标签目标以实际交付的协调提交为准。相同批次已受理时沿原回执续查，实物或目标冲突时交维护者处理。[D 批只读查询与冻结摘要](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验) |
| 标签、草稿、登录及主包 | 按相应授权绑定标签与草稿原始双包，在同一工作流提交核对仅登录回执，再逐件放行。上传使用 D 批冻结归档。匿名下载主包、验证 nuget.org 仓库签名，逐成员对账并独立登记签后归档摘要。上传意向、原运行和受理回执随件保留。[发行任务 2.1–2.3](../../openspec/changes/publish-r5-standalone-mapper-release/tasks.md) |
| 符号和消费 | 主包签后核对通过后，两项可并行。发布方按授权发送符号包，按签后 DLL 的调试标识从官方符号服务取回并比对 PDB。消费方从普通克隆仅用 nuget.org 严格冷还原 `14.0.1 → 14.0.2 → 14.0.1`，核对实际来源和实载，验证同一 Mapper 生成两个目的实例、值为整数 `1` 与 `null`，完整旧闭包读回订单 `4604 / 2 / dispatch-confirmed`。已受理未可见的件继续等待读回。[签后验收](../../openspec/changes/publish-r5-standalone-mapper-release/tasks.md) |
| 发布说明与归档 | 符号及消费均通过后，在授权范围内发布 Release，匿名回读标签目标、正文及校验附件。注明支持入口和回退时所需的旧配置。发行任务按凭据完成后同步规范、归档并更新维护计划。[公开发行稳定规范](../../openspec/specs/public-package-release/spec.md) |

实际采用方迁移独立保持 **1/5**。应用版本、两代 Host/Migrator 资料、隔离库、可恢复备份和同租户业务键齐备后从 1.2 接续。遇新公告、采用方反馈或下游联动需求，沿对应维护检查点处理。[现场准备](r5-site-runtime-migration.md#实际采用方的准备记录) · [维护计划](du-abp-maintenance-plan.md#可批量下达的-r5-工作)
