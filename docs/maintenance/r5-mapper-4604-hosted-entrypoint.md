# 独立 AutoMapper 托管发行操作

`Du.AutoMapper 14.0.2` 使用 [独立引擎工作流](../../.github/workflows/publish-r5-standalone-mapper.yml)。工作流仅接受目标仓库 `dusdong/du.aspnetboilerplate` 的 `main` 首次手动运行，使用 `nuget-r5` 环境和 `dusdong` 的 NuGet Trusted Publishing 身份。发行方保留一个进度目录，按 `.nupkg → .snupkg` 放行。一并参阅[冻结实物交接](r5-mapper-4604-standalone-release-plan.md#稳定包待发清单与复验)和[两仓发行交接](r5-mapper-4604-public-handoff.md)。

## 核对冻结输入

从独立交接取得完整 D 批 `delivery` 目录。冻结清单及两件归档的 SHA-256 如下。

| 文件 | SHA-256 |
| --- | --- |
| `manifest.json` | `bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c` |
| `feed/Du.AutoMapper.14.0.2.nupkg` | `d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9` |
| `symbols/Du.AutoMapper.14.0.2.snupkg` | `619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9` |

在任意空工作目录执行。由发布方设置 `REPO_ROOT` 和 `D_DELIVERY` 为代码和冻结交付目录的绝对路径。

```sh
: "${REPO_ROOT:?需要已取得的主仓代码绝对路径}"
: "${D_DELIVERY:?需要 D 批冻结交付目录绝对路径}"
D_SHA=bd0d9de80a5bee328cd56e82c0ca8a62bd3c8d57bfcd1cf977a1418d66ca203c
RELEASE_MANIFEST="$PWD/standalone-mapper-release.json"
RELEASE_SHA=b2190f30643cd44853985b549426bd3713d661dd582eb265167bff023dd44293
PROGRESS="$PWD/standalone-mapper-progress"
mapper_input() {
  python3 -B "$REPO_ROOT/eng/r5_public_release.py" --standalone-mapper \
    --batch-root "$D_DELIVERY" --batch-sha256 "$D_SHA" --manifest "$RELEASE_MANIFEST" "$@"
}
mapper_release() {
  mapper_input --manifest-sha256 "$RELEASE_SHA" --work "$PROGRESS" "$@"
}
mapper_input manifest
mapper_release queue
```

`manifest` 检查两份完整归档、nuspec 包名与版本、生产提交、目标及 DLL/PDB 字节。派生清单摘要为 `RELEASE_SHA`。后续命令每次按独立摘要重验 D 批和派生清单。`queue` 的 `archiveUploadOrder` 给出两件的顺序。

## 取得同提交仅登录回执并核对草稿

在两仓交付、NuGet 策略与 `nuget-r5` 环境配置落实后，登记产生实际协调提交的 `TAG_COMMIT` 和获批准的当前远端 `main` 提交 `WORKFLOW_COMMIT`，均用完整 SHA。两者的 `AutoMapper` gitlink 必须为 `c83883c944a898cbaca4a86f1da5a9312dbadddf`。`v10.5.5` 须为附注 tag 并解引用至 `TAG_COMMIT`，该提交须已接入 `WORKFLOW_COMMIT`。仅登录可在标签和草稿建立前执行。

取得仅登录授权后，在 GitHub Actions 选择该工作流的 `main`、`login-only` 和实际 `workflow_commit`。取得运行 ID `LOGIN_RUN` 后回读，保存原始输出。更换 `WORKFLOW_COMMIT` 后重新取得该提交的登录回执。

```sh
mapper_release login-receipt --workflow-commit "$WORKFLOW_COMMIT" --login-run "$LOGIN_RUN"
```

取得标签和草稿写入授权后，用目标标签的同一个 GitHub Release 草稿暂存 D 批两件原件。将草稿数字 ID 设为 `DRAFT_ID`。下列只读命令核对标签对象、目标、草稿及两件附件的 ID、长度和实际下载摘要。

```sh
mapper_release check-draft --workflow-commit "$WORKFLOW_COMMIT" \
  --tag-commit "$TAG_COMMIT" --draft-id "$DRAFT_ID"
```

## 主包、签后读回和符号

逐件上传的授权文件为 JSON 对象。每件分别提供以下字段，由授权记录的持有人确认后计算该文件的独立 SHA-256。文件路径及独立摘要分别放在 `APPROVAL_FILE` 和 `APPROVAL_SHA`。

| 字段 | 内容 |
| --- | --- |
| `repository`、`publisher` | `dusdong/du.aspnetboilerplate`、`dusdong` |
| `batchSha256`、`manifestSha256` | `D_SHA`、`RELEASE_SHA` 的值 |
| `kind`、`package`、`version` | 当前的 `main` 或 `symbols`，`Du.AutoMapper`，`14.0.2` |
| `uploadSha256` | 当前归档的冻结 SHA-256 |
| `workflowCommit`、`tagCommit` | 本轮审核的实际完整 SHA |
| `draftId`、`loginRun` | 实际草稿和同提交成功登录的数字 ID，以 JSON 字符串填写 |
| `approvedBy`、`reference` | 本件授权主体和可查证的授权引用 |

先执行主包。仅在取得该件正式授权后执行 `upload`，它先持久化单件意向，再发起首次托管运行并将放行绑定到运行 ID 和草稿附件。托管端再次下载核对两件，上传步骤只接收已选中的一件，主包显式禁用自动上传符号。

```sh
mapper_release gate --package Du.AutoMapper
mapper_release upload --kind main --package Du.AutoMapper --owner dusdong \
  --oidc "$DRAFT_ID" "$LOGIN_RUN" --workflow-commit "$WORKFLOW_COMMIT" \
  --tag-commit "$TAG_COMMIT" --approval "$APPROVAL_FILE" "$APPROVAL_SHA"

# 待原运行结束，再回读并保存已受理收据。
mapper_release workflow-receipt --kind main --package Du.AutoMapper
mapper_release verify --package Du.AutoMapper --main-only
```

主包的匿名下载须通过 nuget.org 仓库验签和所有者核对。除仓库签名成员外，每个解压成员须与冻结主包逐字节一致。实际签后摘要见 `$PROGRESS/verified-downloads.json`，签名和成员回执在 `$PROGRESS/main/`。核验退出 0 后方可放行符号包。使用符号件自身的授权文件和摘要，刷新 `APPROVAL_FILE` 和 `APPROVAL_SHA`。

```sh
mapper_release gate --package Du.AutoMapper --symbols
mapper_release upload --kind symbols --package Du.AutoMapper --owner dusdong \
  --oidc "$DRAFT_ID" "$LOGIN_RUN" --workflow-commit "$WORKFLOW_COMMIT" \
  --tag-commit "$TAG_COMMIT" --approval "$APPROVAL_FILE" "$APPROVAL_SHA"

mapper_release workflow-receipt --kind symbols --package Du.AutoMapper
mapper_release verify --package Du.AutoMapper
```

最后一次 `verify` 使用已验签 DLL 的实际 CodeView 标识，从官方符号服务取得对应的 Portable PDB，并核对调试绑定与冻结 PDB 摘要。

## 中断后复跑

沿用原 `PROGRESS`。中断后先用对应 `--kind` 的 `workflow-receipt` 查询原运行，然后按相同核验范围执行 `verify`。`verify` 退出 2 表示仍待核验，退出 1 表示核验失败或冲突。已受理而索引未同步时，继续同一件的核验。运行失败或收据不明时，保留旧意向和原始凭据。明确回读到上传步骤 `push-skipped` 时，可用该次本地 `push-*.json` 走 `resolve --outcome not-accepted`。NuGet 官方明确证明未受理时也可按 `resolve --help` 和原意向登记脱敏原件及其独立摘要，再取得相应授权并重新放行。主包 404、暂未取得 PDB 或本地收据缺失仍属待查证。

```sh
# RECEIPT_NAME 取该件原意向中的 push-*.json 文件名，KIND 为原归档种类。
mapper_release resolve --kind "$KIND" --package Du.AutoMapper --outcome not-accepted \
  --receipt "$RECEIPT_NAME" --evidence "$PROGRESS/$RECEIPT_NAME"
```

## 从空目录离线复验

需要 Python 3、Git、Ruby 自带 YAML 解析器和 .NET SDK 10.0.404。测试在输出目录建立隔离 Git 仓库，分别生成临时协调提交和实际检出使用的工作流提交。证据目录由测试创建。它从 YAML 读取并执行同一 `check-head`、`prepare`、凭据检查和 `push` 命令，逐件使用 D 批原字节。GitHub 接口、NuGet 接收及索引、OIDC 交换和仓库签名响应使用本地替身。签后 ZIP 成员对账与 DLL/PDB 调试标识由真实验证器执行。

```sh
python3 -B "$REPO_ROOT/eng/tests/verify_r5_standalone_mapper_entrypoints.py" \
  --batch "$D_DELIVERY" --evidence "$PWD/standalone-mapper-workflow-evidence" -v
```

测试逐个记录实际命令、UTC、退出码、运行步骤、持久化意向及原始收据。接收记录 `gallery/receive-attempts.jsonl` 和 `counts.json` 可用于核对顺序与重发次数。
