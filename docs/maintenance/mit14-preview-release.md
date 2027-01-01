# Mit14 预览 10.6.0-preview.2 的接收与放行

**[10.6.0-preview.2](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.2) 已于 2026-12-22 公开。** .NET 10 隔离试用请看[安装与回退](#安装与回退)，生产默认使用 [v10.6.0 正式版](106-stable-guide.md#生产默认组合)，旧目标保留[原组合](r5-public-install.md#webhook-出站保护安装)。[公开验收记录](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公开验收)列出 27 个签后主包和公开 PDB 的核验范围及附件摘要。

[标签固定提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a8c8a99753772d579d267a7e923fc0f5f7578817)保留发行时的指南与工作流。维护分支的[发行入口](../../eng/next_major_hosted.py)、[运行身份核对](../../eng/r5_oidc.py)和[符号复取](../../eng/next_major_public.py)包含标签之后的修复。集合单次续作许可已用完。以下登录和上传命令仅用于说明发行流程，本批已完成，禁止重复派发。

## 先核对版本与生产来源

[27 个包的逐件表](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/inventory.md)列出 40 条精确直接依赖、许可、通知及冻结时的七个 gitlink。批次参数统一为 `10.6.0-preview.2`，各包使用下表自己的版本。

| 归档 | 包版本 | 生产仓库与提交 |
| --- | --- | --- |
| Du.AutoMapper，仅复取，禁止上传 | `14.0.2` | AutoMapper `c83883c944a898cbaca4a86f1da5a9312dbadddf` |
| Du.AutoMapper.Collection | `11.0.2-preview.1` | AutoMapper.Collection `2348eabcbb04040d4dbcf760072c96f71c458ea7` |
| 经典十一件，含 Du.Abp.AutoMapper | `10.6.0-preview.2` | aspnetboilerplate `ddc17c19d2aa18c43e8cfedc8a6dbed2ad0a93f4` |
| 八件集成及两件观测 | `0.2.0-preview.1` | 同上 |
| Du.Abp.Extension、Du.Abp.Infrastructure、Du.Abp.SqlSugar、Du.Abp.Web.Extension | `0.2.0-preview.2` | aspnetboilerplate `88f14c4f86dc326eb7b19cef32e0821c925ec9e5` |

冻结基线为发行仓 `b00e82dfc1fd7372bf41df88771f141e5aebeb4a`。协调提交仅把经典仓指针前进到四扩展生产提交，另六项保持原值。经典、集成和观测共 21 对仍产自父提交。引擎沿用签后件，生产提交与协调指针也不同。禁止以检出时的指针反填成品来源。

从完整发行仓根操作。按[离线接收步骤和独立摘要](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#离线接收)核交接目录及独立引擎。只接受[清单](../../eng/mit14-preview/inventory.json) SHA-256 `3e40e84ff1dc0079ddaa3c8bb13e06fdfbf6eca41116f08a840ad466079d7840` 和对应[复用记录](../../eng/mit14-preview/reuse.json)。上一份清单的 ZIP 字节相同但复用前置错误，禁止使用。四扩展首制的 `0.2.0-preview.1` 已拒收。旧批按其原提交、工具和回执复查。

## 交付回读与仅登录

1. 交付后从登记源回读 `dusdong/du.aspnetboilerplate` 的 `main` 完整提交，逐项对照 `git ls-tree "$WORKFLOW_SHA"` 的七个 gitlink、子仓登记来源及生产提交。保留实际提交、树和后续运行回执，不将待生成的提交号写回同一提交。
2. 核 26 个新版本的规范化编号、排序、已列出和未列出记录、历史意向及在途草稿。按 ID 记录账号、owner、scope、包名前缀、首发资格、主包及符号权限、环境审批和有效期。制备时 12 个已有 ID 由维护方确认可更新，14 个新 ID 的包页和索引均返回 404。申请权、匿名未见和 OIDC 登录成功均不能证明可首发。公开写入前须按当时状态复核。
3. 核已批准的发布者 `dusdong`、[工作流](../../.github/workflows/publish-next-major-preview.yml)、`nuget-r5` 环境及可信发布策略。使用已获准的 GitHub CLI 身份，在 Unix 环境从仓根运行 Python 3。变量 `WORKFLOW_SHA` 必须是已核准且仍为当前 main 的完整 SHA。

**仅登录需要单独授权。** 在 Actions 中手动选择 main、`mode=login-only`、`workflow_commit=$WORKFLOW_SHA` 的实际值，其他输入留空。也可用下面的命令触发一次，两种方式只选一种。无需标签、草稿、附件和上传意向。

```sh
gh workflow run publish-next-major-preview.yml --repo dusdong/du.aspnetboilerplate \
  --ref main -f mode=login-only -f workflow_commit="$WORKFLOW_SHA"
```

等待本次运行完成，按其数字 ID 设置 `LOGIN_RUN`，从相同提交执行[托管入口](../../eng/next_major_hosted.py)。版本参数放在子命令前。

```sh
python3 -B eng/next_major_hosted.py --release-version 10.6.0-preview.2 check-login \
  --workflow-commit "$WORKFLOW_SHA" --login-run "$LOGIN_RUN"
```

仅接受首次手动运行。核检出和远端提交、七个指针、实际 OIDC 交换、凭据非空与登录后 main 复核成功，单件准备、写入复核和上传均跳过。留存运行 URL、提交、结果和脱敏证据，不记录凭据。main 前移后停止用旧 SHA 放行，按新获准提交重做仅登录。

## 另获公开授权后逐件放行

以下操作涉及外部写入，须另核授权、标签、草稿、附件和逐件审批。使用 GitHub CLI、Python 3、.NET SDK 10.0.405。只从已核验的 ZIP 解压目录 `BUNDLE` 读 `feed` 和 `symbols`，全批共用同一持久目录 `LEDGER`。不得重建空账本绕过旧意向。

- `TAG_OBJECT` 为附注标签 `v10.6.0-preview.2` 的对象 SHA，`TAG_COMMIT` 为它指向的协调提交。两者分别核对，不用工作流 SHA 代填。若工作流提交已前移，须核后继关系、工作流文件相同、七个指针不变、原标签和原草稿附件身份不变，并重新审批。
- `DRAFT_ID` 指向该标签的预发布草稿，附件恰好为 52 份新归档。逐件核长度和 SHA-256。按逐件表的前置顺序选取一个 `ARCHIVE` 文件名和对应 `ASSET_ID`。主包等待直接依赖公开验签，符号包等待对应主包。适配器须等核心、复用引擎和新集合。
- 每件先向新文件 `APPROVAL` 输出底稿。核对包 ID、实际版本、来源提交、上传摘要、批次和托管身份。独立核准原件及其 SHA-256 后才可赋值 `APPROVAL_SHA256`。底稿本身不授予上传权限。

```sh
python3 -B eng/next_major_hosted.py --release-version 10.6.0-preview.2 plan \
  --workflow-commit "$WORKFLOW_SHA" --login-run "$LOGIN_RUN" \
  --tag-commit "$TAG_COMMIT" --tag-object "$TAG_OBJECT" \
  --archive "$ARCHIVE" --draft-id "$DRAFT_ID" --asset-id "$ASSET_ID" > "$APPROVAL"
```

核准后只调用一次 `submit`。它先持久化意向，再派发并绑定该运行的单次放行。禁止在 Actions 直接派发 `publish` 或重跑旧作业。

```sh
python3 -B eng/next_major_hosted.py --release-version 10.6.0-preview.2 submit \
  --work "$LEDGER" --bundle "$BUNDLE" --approval "$APPROVAL" --approval-sha256 "$APPROVAL_SHA256"
```

等原运行终态后查账。若派发响应丢失，仍按原意向查证。提交命令成功只代表已放行。

```sh
python3 -B eng/next_major_hosted.py --release-version 10.6.0-preview.2 reconcile \
  --work "$LEDGER" --archive "$ARCHIVE"
```

- `verified` 才计该件已验。已受理但尚未可见时只续查。受理不明或冲突时停发并保全原件。404、超时或缺少本地回执均不能证明未受理。
- 需外部凭证时，给 `reconcile` 同时追加 `--proof "$PROOF" --proof-sha256 "$PROOF_SHA256"`。凭证须绑定原运行的完整 `binding`，列明 `source`、`outcome`、独立脱敏原件的相对文件名 `reference` 和 `referenceSha256`。已受理 `confirmed` 可由 `nuget.org-publisher` 或 `nuget.org-support` 证明，未受理 `not-accepted` 只接受后者。
- 明确未送出或未获受理且目标当前不可见，查账结果为 `retryable` 才能给新底稿的 `plan` 追加 `--retry-of "$PRIOR_INTENT"`，重新审批并执行全部门禁。该状态也会返回退出码 0，不能当作已验。

### 集合主包的单次关联续作已用完

以下为历史处置，禁止再次使用。仅限 [运行 50986642216](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50986642216) 的 `Du.AutoMapper.Collection.11.0.2-preview.1.nupkg`。首次作业的上传前检查均成功，唯一主包请求返回 403。原发布策略的精确包名未包含该包，已核实修复。保留首次受理不明记录，任何其他 403、冲突或未知状态均不得套用。此处不使用 `--proof`。

取五份已独立复核的原件到同一证据目录 `EVIDENCE`，分别为脱敏上传阶段记录 `push.log`、首次作业步骤 `jobs.json`、策略修复记录 `policy.json`、修复前后精确范围 `before.txt` 和 `after.txt`。核对原计划、原回执、运行、身份、最新授权和目标仍缺。证据不齐、已出现目标或收到相反信息即停。

1. 当时按一次性授权沿用原绑定，使用 `--retry-of "$PRIOR_INTENT" --collection-403 "$EVIDENCE"` 另存关联底稿，独立核准证据和完整 SHA-256。
2. 仅对新底稿执行一次上文 `submit`，追加 `--collection-403 "$EVIDENCE"`。原账本内追加新意向即用完授权。中断后仍按新意向 `reconcile`，不得重跑、再次申请或改用普通重试。
3. 保留原件。新意向未达 `verified` 时全批停发，即使结果是 `retryable` 也不得派发。[关联运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50999009711)验收通过后才继续放行其他件。

## 签后复取与公开验收

使用[匿名核验入口](../../eng/next_major_public.py)。每次 `--work` 都用新目录。先核唯一复用件。新件按 `PACKAGE_ID` 逐一复取，尚待符号时可先去掉 `--symbols` 核主包。下列最后一条使用同一新件的完整主符 `receipt.json`，不能传摘要附件。

```sh
python3 -B eng/next_major_public.py --release-version 10.6.0-preview.2 verify-reuse \
  --package Du.AutoMapper --symbols --work "$ENGINE_OUT"
python3 -B eng/next_major_public.py --release-version 10.6.0-preview.2 verify \
  --package "$PACKAGE_ID" --symbols --work "$PAIR_OUT"
python3 -B eng/next_major_public.py --release-version 10.6.0-preview.2 check-receipt \
  --package "$PACKAGE_ID" --symbols --receipt "$PAIR_OUT/receipt.json" --work "$RECHECK_OUT"
```

逐包记录上传和签后摘要，验 nuget.org 仓库签名、所有者、生产来源、除新增签名外的成员及字节。以 DLL 调试标识查公开 PDB，摘要一致才能沿用已验源码证据。退出码 2 表示待查，1 表示失败。不得以离线演练代替实际签后结果。

另从 nuget.org 独立冷还原并核实最小后端、映射、SimpleTaskSystem Migrator 和 Web.Host、十四件增量及组合消费。复审后再按授权公开 GitHub 预发布，保持稳定入口不变。更新草稿和公开时均显式传入原 `tag_name` 和完整 `target_commitish`，复核附注标签对象、目标提交、正文和唯一校验附件。匿名按标签和发行 ID 回读正文、固定到提交的指南、脱敏校验附件和摘要，重新核安装与回退说明。缺项时保留待验。

## 安装与回退

以下为 `net10.0` 工程从 [nuget.org](https://www.nuget.org/packages/Du.Abp/10.6.0-preview.2) 试用的示例。按实际角色选择直接引用，所有可达 Du 包与逐件表对齐。

```xml
<ItemGroup>
  <PackageReference Include="Du.Abp.AspNetCore" Version="[10.6.0-preview.2]" />
  <PackageReference Include="Du.Abp.EntityFrameworkCore" Version="[10.6.0-preview.2]" />
  <PackageReference Include="Du.Abp.AutoMapper" Version="[10.6.0-preview.2]" />
</ItemGroup>
```

备份可启动的旧发布物、依赖锁、配置和数据恢复点。将引用放入项目，使用独立空缓存和只含 nuget.org 的配置，禁止附加源及回落。核还原图、来源、签后摘要、发布资产和进程实际加载。

```sh
dotnet restore "$PROJECT" --configfile "$NUGET_CONFIG" --packages "$EMPTY_PACKAGES" --no-http-cache
```

- 从 `10.6.0-preview.1` 迁移时整批替换，移除原引擎 14.0.1 和集合 11.0.1 的旧约束。直接使用 AutoMapper 16 专有 API 的调用方须[迁移并重编](../compatibility/automapper.md)。保留 Abp 命名空间，禁止并装同名程序集。旧目标继续选兼容的 10.5.x。
- 使用 `Du.Abp.OpenTelemetry 0.2.0-preview.1` 时会引入 Hangfire 观测依赖。本批实载 `OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1`，制备时未见稳定版。该组合仅供预览试用，稳定晋级前须重新评估可用版本和兼容性。
- 单独使用 SimpleTaskSystem.Web.Core 时，原中间图的 Microsoft.Bcl.Cryptography 10.0.2 命中 GHSA-jhxf-6qff-p2jg。按原宿主下限直接引用 `<PackageReference Include="Microsoft.Bcl.Cryptography" Version="10.0.16" />`。仅副本冷还原、编译通过，原样例未改。原 Web.Host 已选 10.0.16。见[公告快照与限制](../../openspec/changes/archive/2026-12-22-prepare-mit14-public-preview/evidence.md#公告与依赖限制)，使用前仍须复核当时公告。
- 在隔离环境验证迁移、匿名和授权查询、旧记录与新增写入。失败时停写，按旧锁整批恢复旧应用和依赖，重新登录并对账。仅在结构及数据兼容时复用原库。若恢复备份，先明确恢复点后写入的保全方式或损失范围。
