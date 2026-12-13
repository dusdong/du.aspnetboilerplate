# `11.0.0-preview.1` 托管发行操作手册

本页记录历史发行操作与结果。该预发布已撤回，历史工作流按已提交版本复算。10.6 的真实托管上传和公开验收见[本批预发布回执](framework-10.6-preview-release.md)。[逐平台撤回](framework-preview-withdrawal.md) · [历史工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/ba05ec3d68cf5bba66db9b72a087303b14271794/.github/workflows/publish-next-major-preview.yml) · [10.6 本地冻结与断网演练](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md)

历史流程逐件提交十一份主包和十一份符号包。主包按冻结清单的直接前序放行，符号以自己的签后主包通过核验为前序。全批使用同一附注 tag、草稿和本地持久账目。[历史冻结清单](next-major-preview-inventory.md) · [历史公开核验](next-major-preview-public.md)

## 授权与交付

本次发行批次冻结于框架 `42f4ecca481971d0d76009064ab235b77ed48ee2`。主仓制包输入为 `0d2c39ca28f4000bce499c43e49d9421f1f9e3e9`。以待核准的当前完整 `main` SHA 回读通过的推送 CI 和仅登录，核对同一批次的 ZIP、独立清单、逐件清单和六个 gitlink。[取件和复算](next-major-preview-inventory.md#取件和复算)

`48739203306/1` 是原冻结批次在 `e9b017ca` 的历史回执。修订批次在主仓 PR #2 的合并提交已复核生效策略、工作流、环境和十一包权限，首次仅登录 `48754525744/1` 通过，上传跳过。后继提交的回执按当前 `main` 重取。提交、清单及仅登录回执一并列入第二段授权，随后执行 2.3。[修订批次集成交接](next-major-preview-revision/receipt.md#集成交接与待发状态)

| 阶段 | 操作与授权范围 | 交接证据 |
| --- | --- | --- |
| 2.1 Git 交付 | 已将发行准备合入 `dusdong/du.aspnetboilerplate` 的 `main`，并回读该提交的推送回归。 | [交付回读](#21-交付回读)登记工作流引入提交、合并提交、CI、六个 gitlink 和冻结摘要。 |
| 2.2 账号策略及仅登录 | 已按授权创建并核对本批专用策略，在核准的 `main` 提交运行 `login-only`。有策略或环境变动需求时按所需字段另行核准。 | [复验回读](#22-首次仅登录及复验)登记 OIDC、上传跳过及账号权限覆盖。 |
| 2.3 与 3.1–3.2 公开写入 | 已按本批核准范围执行。GitHub 操作者需要目标仓库 Contents 写权限建立附注 tag、管理草稿及附件、更新放行标签，并用 Actions 写权限派发单件。NuGet 策略须覆盖这十一包的新版本和符号提交。 | 核准的批次与审计处置、附注 tag 对象及目标、草稿和 22 个附件、单件意向与首次运行、受理和公开验真结果。 |
| 4.1–4.3 消费与公开 | 签后件齐备后可匿名验收。通过全批核验后，按公开授权，用 Contents 写权限清理草稿暂存件并公开 prerelease 及校验附件。 | 空缓存公开消费、回切和独立复核。匿名回读最终 tag、Release、校验附件及安装链接。 |

GitHub 的 `nuget-r5` 环境部署规则和 NuGet 账号中的受信任发布策略分别核对。每个阶段保留实际授权范围和足以重验的结果。[GitHub Actions 派发权限](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) · [草稿及附件操作](https://docs.github.com/en/rest/releases/assets#update-a-release-asset)

### 2.1 交付回读

本节记录原冻结批次的首次交付。

2026-12-11，工作流由 `1db0d58f35940508fa150c1775dd5a0018918e50` 引入，经 PR #1 合入 `main@789d50db1df7c4c509475ae865f7bb756be6c1bb`。合并树 `59298fcc694dcb4e508b72850d0cfb3774e5bf79` 与普通克隆的本地验收树逐字节一致，工作流 Git blob 为 `52f5fb0146bc0c3f853467832ab8512e23c78962`。普通克隆复算十一对归档与四类回执，macOS 和 Ubuntu 24.04 amd64 的断网演练各通过 11 项。[PR #1](https://github.com/dusdong/du.aspnetboilerplate/pull/1) · [固定工作流](https://github.com/dusdong/du.aspnetboilerplate/blob/789d50db1df7c4c509475ae865f7bb756be6c1bb/.github/workflows/publish-next-major-preview.yml)

两条实际 `push` CI 均在首次运行中检出该合并提交。维护工具通过 CONF-01 49/49 和全套 650/650，R5 匿名回归三组共 54/54。[维护工具回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48733352564/job/149807726966) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48733352514/job/149807726683)

| 子模块 | 合并树回读的 gitlink |
| --- | --- |
| `AutoMapper` | `c83883c944a898cbaca4a86f1da5a9312dbadddf` |
| `AutoMapper.Collection` | `d22aaf58469d760502864fbb6f575b6505dd8334` |
| `abp-ng2-module` | `24adbe2222c0965c3957cc6b45a59f8eb1dd6001` |
| `aspnetboilerplate` | `377d7accb604d5b740a4bd9389e438a7d3a207dd` |
| `aspnetboilerplate-samples` | `19de4d9f0c2caaeb69af31a52fe3633d37750c15` |
| `module-zero-core-template` | `91dffff659ce485207874b7f74af7e726d79d412` |

冻结 ZIP、独立清单及逐件清单的 SHA-256 分别为 `9ad1d1c1ea2c5b6df22a9d4bbaa3c965dd0ab3a3414246913f82d465144cd13f`、`e380b491f75a3c9c445ba16d2a02c495588bd7263da197b1fd368a577da548fd`、`6bb5c9544c653d44349dd1a8ea619834ad4f69722f4b35b6c7f9824dce8f4dd8`。仅文档收口提交 `7ec743969b971e55ad0a40aa636c92a6aaf26c4b` 通过推送 CI，是首次 2.2 核验的输入。工作流标题修复交付后，取通过推送 CI 且获核准的新 `main` 完整提交作为复验输入，复算工作流 blob、六个 gitlink 和冻结清单摘要。执行获准的 2.3 时，按另行核准的提交核对附注 tag 的实际目标。[冻结批次核对](next-major-preview-inventory.md#取件和复算) · [原收口 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48734380159)

## 账号及仅登录

| 核对项 | 工作流实际要求 |
| --- | --- |
| GitHub 仓库与分支 | `dusdong/du.aspnetboilerplate` 的 `main`，手动触发，首次尝试。最终获核准的完整 SHA 同时用于工作流执行和检出。 |
| NuGet Trusted Publishing | 发布账号和预期所有者均为 `dusdong`。Repository Owner 填 `dusdong`，Repository 填 `du.aspnetboilerplate`，Workflow File 填 `publish-next-major-preview.yml`，Environment 填 `nuget-r5`。 |
| GitHub 环境和并行规则 | `nuget-r5` 环境允许 `main` 部署，与 R5 使用同一串行组。作业有 `actions: read`、`contents: write`（读取草稿附件）和 `id-token: write`。操作账号须能触发和读取运行、读取草稿并更新该次附件放行。 |
| NuGet 范围 | 在登录后的账号内核对策略确实生效。记录策略实际 owner、允许发布现有包新版本的 scope、各 scope 下实际包名 glob，并逐个对照[逐件清单](next-major-preview-inventory.json)中的十一包 ID、包所有者、符号权限及可见待处理上传。两件独立映射包只匿名读取。 |

策略字段及范围以登录会话内实际页面为准。仅登录成功证明账号能用该运行的工作流身份换取临时凭据。对每个包的写权限在账号中单独核对。[NuGet Trusted Publishing](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing) · [GitHub Actions 环境](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

### 2.2 首次仅登录及复验

2026-12-11，原核验提交 `7ec743969b971e55ad0a40aa636c92a6aaf26c4b` 的 `48735614027/1` 在 `nuget-r5` 成功检出并核对六个 gitlink，OIDC 交换返回 HTTP 401 `Workflow mismatch`，上传步骤为 `skipped`。NuGet 响应列出的四条历史 GitHub Actions 策略分别是 `r5-mapping-patch`、`r5-app-view-release`、`r5-webhook-outbound-release` 和 `r5-standalone-mapper-release`，四条的工作流文件均与本次入口不匹配。GitHub 环境部署分支规则允许 `main`。[原运行及作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48735614027/job/149815204819)

同次 GitHub API 的 `display_title` 为 `"Next major preview NuGet login-only "`，引号内末尾有一个空格，发行工具会拒绝该标题。已修复工作流，使分隔空格仅随非空上传意向生成，运行身份仍逐字段精确核对。

2026-12-11，账号 `dusdong` 新建的 `next-major-preview-release` 在刷新后的 Trusted Publishing 页面显示为 Active。Package Owner 与 Repository Owner 均为 `dusdong`，发布方为 GitHub Actions，仓库为 `du.aspnetboilerplate`（GitHub ID `1469580541`），Workflow 为 `publish-next-major-preview.yml`，Environment 为 `nuget-r5`。唯一 scope 为 `Push only new package versions`（`package:pushversion`），包名规则逐条列出[冻结清单](next-major-preview-inventory.json)的十一 ID，全部为精确匹配。登录后的 Manage Packages 为每个 ID 提供现有版本管理入口，显示 0 个暂存组、0 个未列出包，未见本批待处理上传。NuGet Gallery 对同一包的符号上传也接受该 scope，实际提交与公开符号验证属于 3.2。[NuGet Trusted Publishing](https://www.nuget.org/account/trustedpublishing) · [包管理页面](https://www.nuget.org/account/Packages) · [NuGet 符号上传授权](https://github.com/NuGet/NuGetGallery/blob/c6744b62beab29a0704829fab6084d5cc760a143/src/NuGetGallery/Controllers/ApiController.cs#L434-L467)

复验在 `main@e9b017ca0d7a3b670dfc0f52f0dfa5853631156c` 执行，工作流 blob 为 `a9edd40f90e23a578f34a6198cf7d8c47e649665`。运行 `48739203306/1` 由 `dusdong` 派发，环境为 `nuget-r5`。交换前后两次提交、六个 gitlink 与冻结身份核对均通过，OIDC 交换及凭据非空检查成功，上传步骤为 `skipped`。GitHub 返回的标题精确为 `Next major preview NuGet login-only`，通过发行工具 `require_login` 的真实运行身份检查。[复验运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48739203306/job/149826986629)

如需在新核准提交复验，将其完整 SHA 设置为 `workflow_sha`，记录 run、attempt 1、环境、账号、六个 gitlink、冻结清单摘要、登录结论、上传步骤和账号权限。

```sh
gh workflow run publish-next-major-preview.yml --repo dusdong/du.aspnetboilerplate \
  --ref main -f mode=login-only -f workflow_commit="$workflow_sha"
gh api --hostname github.com "repos/dusdong/du.aspnetboilerplate/actions/runs/$login_run/attempts/1/jobs"
```

核对已结束的仅登录运行时使用真实 GitHub 回读。命令输出批次 ZIP、清单、gitlinks 和当前的获准工作流 SHA。

```sh
python3 -B eng/next_major_hosted.py check-login \
  --workflow-commit "$workflow_sha" --login-run "$login_run"
```

### 按当前 `main` 核对待发交接

在普通协调仓克隆用已登录的 `gh` 查询。将工作树检出至拟核准的完整 `main` SHA，先按[取件与复算](next-major-preview-inventory.md#取件和复算)比对三份摘要。命令返回精确提交的实际维护工具推送 CI、仅登录运行和作业步骤。把标题为 `Next major preview NuGet login-only`、`attempt=1`、结论为 `success` 的运行 ID 设为 `login_run`，再执行最后两条命令。

```sh
repo=dusdong/du.aspnetboilerplate
git fetch origin main
workflow_sha=$(git rev-parse origin/main)
git switch --detach "$workflow_sha"
git merge-base --is-ancestor 0d2c39ca28f4000bce499c43e49d9421f1f9e3e9 "$workflow_sha"
git ls-tree "$workflow_sha"
git rev-parse "$workflow_sha:.github/workflows/publish-next-major-preview.yml"
gh run list --repo "$repo" --workflow verify-maintenance-python.yml \
  --branch main --event push --commit "$workflow_sha" --json headSha,conclusion,attempt,url
gh run list --repo "$repo" --workflow publish-next-major-preview.yml \
  --branch main --event workflow_dispatch --commit "$workflow_sha" \
  --json databaseId,displayTitle,headSha,conclusion,attempt,url
gh api "repos/$repo/actions/runs/$login_run/attempts/1/jobs"
python3 -B eng/next_major_hosted.py check-login \
  --workflow-commit "$workflow_sha" --login-run "$login_run"
```

核对同一完整 SHA 的推送 CI 已通过且运行结论为 `success`，登录作业的 OIDC 交换、凭据检查和登录后提交复核均为 `success`，上传为 `skipped`。将完整 SHA、工作流 blob、六个 gitlink、三份摘要及 run、attempt、job 一起交给维护者核准。若 `main` 前移，以新完整 SHA 的推送 CI 和重新派发的仅登录验收为准。

### 2.3 修订批次 tag 与草稿

2026-12-11，维护者核准将修订批次用于 `11.0.0-preview.1`。发行工作流位于协调仓 `ba05ec3d68cf5bba66db9b72a087303b14271794`，Git blob 为 `f8bdaa594f29f320f7d4bbf9d1d76afc05a6e7c7`。同一提交的维护工具推送回归通过，仅登录 `48755470286/1` 的作业 `149881678211` 在 `nuget-r5` 通过 OIDC，上传步骤跳过。六个 gitlink、ZIP、独立 manifest 与逐件清单均与修订交接一致。[推送回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48754915462) · [仅登录作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48755470286/job/149881678211) · [修订取件及依赖审计](next-major-preview-revision/receipt.md)

写入前，NuGet 官方全球和区域 V3 与 Gallery V2 的十一份版本表一致，均无目标版，十一份 V2 精确查询为 HTTP 404。登录的 `dusdong` 账号可管理十一包，未列出包为零，账号页面未见目标版本或待处理上传。专用策略 `next-major-preview-release` 生效，`package:pushversion` 与十一条精确包名、仓库、工作流和环境相符。GitHub 当时仅见已终止的仅登录运行，同版 tag、草稿和单件意向均无记录。[NuGet 包管理](https://www.nuget.org/account/Packages) · [受信任发布策略](https://www.nuget.org/account/trustedpublishing)

附注 tag 对象为 `26ff4153e93a532564f7ce5c2f632fc2ad5e79a0`，剥离目标为同一核准提交 `ba05ec3d68cf5bba66db9b72a087303b14271794`。Release ID `477979244` 回读为 `draft=true`、`prerelease=true`。该草稿的十一份主包和十一份符号包均按[逐件清单](next-major-preview-inventory.json)核对附件 ID、长度、GitHub SHA-256 与重新下载的实际字节。稳定 Latest 在写入前后均为 `v10.5.4`（Release ID `467126422`）。此时 NuGet 上传待 3.1–3.2，GitHub Release 的公开待 4.3。[附注 tag 对象](https://api.github.com/repos/dusdong/du.aspnetboilerplate/git/tags/26ff4153e93a532564f7ce5c2f632fc2ad5e79a0) · [稳定 Latest](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4)

获权限的维护者可从普通克隆重新读取草稿附件 ID 与整件摘要。附件名和摘要取自固定清单，后续单件计划使用这次查询返回的 ID。

```sh
repo=dusdong/du.aspnetboilerplate
gh api "repos/$repo/releases/477979244" \
  --jq '{id,tag_name,draft,prerelease,assets:[.assets[] | {id,name,size,digest,state}]}'
```

## 准备单件并提交

公开发行获准后，按[修订批次取件回执](next-major-preview-inventory.md#取件和复算)验证实际 ZIP、冻结清单及全部实物。令 `bundle` 指向验收后的 `preview-42f4ecca/`。将意向、授权、收据与公开结果存到发行者可持久保存和交接的目录。整个批次由同一份 `ledger.json` 记账并锁定本地并行操作。接续发布者使用同一目录的最新状态。

公开写入前重查版本、已提交但未公开的文件、目标 tag、草稿和相关依赖的审计处置。确认附注 `v11.0.0-preview.1` 的 tag 对象 SHA 与其实际目标提交。正式提交含本工作流，安装指南由固定 tag 取得。暂存到同一草稿的附件应恰为 22 件冻结归档，并标记为 prerelease。核对每件附件 ID、长度和 GitHub SHA-256。取值 `asset_id` 是当前 `archive` 的附件 ID，`draft_id` 是同一发行草稿的 ID。单件授权底稿包含仓库、账号、tag 及对象、GitHub 运行基点、冻结清单及批次、全部六个 gitlink 和本件的长度与 SHA-256。

```sh
archive=Du.Abp.11.0.0-preview.1.nupkg
python3 -B eng/next_major_hosted.py plan --archive "$archive" \
  --workflow-commit "$workflow_sha" --tag-commit "$tag_sha" --tag-object "$tag_object" \
  --draft-id "$draft_id" --asset-id "$asset_id" --login-run "$login_run" > "$approval"
```

已有发行授权覆盖整批时，可按已核准的范围自动为每件生成绑定参数和授权文件摘要 `approval_sha`，并保存对应整批核准记录。仅覆盖部分实物或操作的授权按实际范围执行。每件依次执行一次提交和回读。

```sh
python3 -B eng/next_major_hosted.py submit --work "$ledger_dir" --bundle "$bundle" \
  --approval "$approval" --approval-sha256 "$approval_sha"
python3 -B eng/next_major_hosted.py reconcile --work "$ledger_dir" --archive "$archive"
```

提交方和托管作业都用公开核验器重新下载和验签前序。框架前序按 `verify` 检查签名及冻结成员，沿用两包按 `verify-reuse` 检查独立冻结签后摘要。准备阶段解析 `11.0.0-preview.1` 固定清单并逐件核对全部草稿附件元数据。runner 实际下载本件，并核对长度和字节。意向在派发前持久化，派发后把附件标签绑定到该意向、唯一 run ID、attempt 1、tag 对象、草稿、工作流 SHA 及归档摘要。登录后回读写入条件，主包使用 `--no-symbols`，符号单独核准和上传。

`submit` 成功表示派发及附件放行完成。请按真实 run 和 `reconcile` 回读 NuGet 受理及公开结果。GitHub 的受理步骤、NuGet HTTP 阶段及退出码留在原运行日志中，公开核验证据另存于本地账目。保存原始摘要、工作流日志、`ledger.json`、`receipt-*.json`、`gate-*/` 与 `public-*/`。有符号读回需按[公开指南](next-major-preview-public.md#精确引用和普通克隆)取得相应框架 Git 对象。候选准备需 Python 3.11+、已认证的 GitHub CLI 和可用的 .NET 10 SDK。Ubuntu 24.04 runner 以普通浅检出读取主仓工作流与冻结资料，并从 GitHub 树 API 核对全部六个 gitlink。仅登录使用 runner 的 Python 和 Git。主包作业另外安装 SDK `10.0.405`。符号作业使用同版 SDK，并初始化固定 `aspnetboilerplate` 子模块，以便目标 PDB 已经可见时复验生产 Source Link。

## 中断和接续

1. 派发响应丢失时按持久意向的标题、工作流、分支、目标仓库和首次尝试定位唯一运行，记录批准 SHA 和实际运行 SHA。重复执行原授权只返回原运行或保留待查意向。所有重启先用 `reconcile`。仍无可靠终态时保留原意向，并用可取得的原 ID 检查 GitHub 与 NuGet 账号的实际状态。找不到运行、读取 404 或超时均保留待查。未尝试附件放行的孤立意向只暂停该件，其他件仍须各自满足直接前序和公开核验条件。尝试附件放行后须先回读该运行终态，再派发后续件。
2. 成功上传仍可能暂时得到主包 404 或暂无 PDB。保存原 run 和受理收据并继续匿名回读该件。`reconcile` 退出 2 表示待查或待索引，退出 1 表示冲突或执行失败，退出 0 表示已公开核实或明确可重新发起，按输出和收据的状态区分。已公开字节相同但归属不明时，先补原运行的明确受理证据。
3. `reconcile` 会记录 GitHub 派发 POST 明确拒绝、上传步骤明确跳过，或派发时 SHA 漂移且已证实同一意向的作业全部跳过、附件未曾尝试放行且无对应放行标签。取得上述证据且匿名探测本件目标确切返回 404，才可用 `plan --retry-of 原意向ID` 生成新的绑定。进入上传步骤后报告失败、冲突、取消或断线时，只有原运行经 NuGet 支持证实未受理，且重新通过目标、前序和身份核对，才允许产生新意向。继续沿用原草稿、附件和 tag。旧 GitHub 运行的重跑不能使用旧放行。
4. 当 `main` 在仅登录或首件后前移，旧批准 SHA 的发布停止。按原运行收齐受理与公开证据。若维护者核准当前新 SHA，确认它接续原 tag 目标、工作流文件相同、六 gitlink 一致、原 tag 对象及草稿附件未变，并为新 SHA 重新核验仅登录及逐件授权。对有旧意向的件按第 3 项处置，其余件使用新 SHA 的获准意向。附注 tag 保留原对象和提交。
5. 需要外部证据时，将原意向的完整 `binding` 从账目原样复制到核对文件，并填写 `outcome`、`source`、`reference`、`referenceSha256`。参考文件是独立脱敏的原始 NuGet 凭证。确认受理用 `confirmed`，来源为 `nuget.org-support` 或 `nuget.org-publisher`。确认未受理用 `not-accepted`，来源为 `nuget.org-support`。在 `reconcile` 附 `--proof FILE --proof-sha256 SHA256`，再按该件真实公开回读结果登记。404、短时限流、重复版本响应和本地收据缺失均保留为原意向的查证依据。

## 3.1–3.2 托管上传与公开回读

2026-12-11，北京时间 18:06:55–19:26:01，按冻结 nuspec 的直接前序分批放行。十一份主包和十一份符号包均由固定工作流的首次托管运行分别上传，11 件主包收到 HTTP 201，11 件符号包收到 HTTP 201，NuGet CLI 均退出 0。每次指派意向与附件完成绑定后才放行。需要公开前序的后继包和符号包均在前序验签及冻结对账通过后放行。[逐件机器回执](next-major-preview-package-readback.json) · [首件托管作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48760437522/job/149898651369) · [末件托管作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48772893786/job/149941310553)

最后一件于 20:05:58 完成匿名核验。十一份签后归档均通过官方 nuget.org 仓库验签，签名所有者为 `dusdong`。除新加的签名成员外，归档中每个成员与冻结版逐字节相等。十一份公开 PDB 均用签后 DLL 的调试标识从符号服务取回，并核对 PDB SHA-256 和固定生产提交。公开 PDB 的 Source Link 指向原生产提交，关联冻结时的 871 条源码取件核验记录。两个沿用映射包按固定独立签后摘要匿名复验。[逐件机器回执](next-major-preview-package-readback.json) · [公开复跑指南](next-major-preview-public.md#主包与调试符号)

有 22 件产生过待公开回读，逐件共 545 次待查记录，随后均由同一上传意向续查通过。取件等待、实际请求地址和每件上传与下载摘要见机器回执。独立复核和公开消费已完成。维护者核准后，从原草稿移除本批 22 件暂存归档并公开校验附件，原始实物和账目按批次保管。[公开回执](next-major-preview-release.md)。

## 断网演练

从工作树根目录取当前冻结目录、实际同版本 C3 主包及两份公开沿用包，令 `out` 为新目录。测试用受控 GitHub、NuGet 服务、仓库签名和 SDK 上传响应；冻结归档、签后逐成员比较、Portable PDB 标识与 Source Link 校验走正式代码。两份沿用包沿用字节通过固定摘要核验。真实仓库签名正例参见[公开核验指南](next-major-preview-public.md#校验附件)。在 macOS 可用下列系统断网命令，其他系统使用等效的出站隔离。

```sh
/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' \
  python3 -B eng/tests/rehearse_next_major_hosted.py \
  --bundle "$bundle" --c3 "$c3_core_nupkg" \
  --reuse "$signed_engine" "$signed_collection" --evidence "$out" -v
```
