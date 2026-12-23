# 10.6 稳定版单件发行准备

**当前已完成工具和离线演练。** [最终工作流的登录验收](../../openspec/changes/prepare-106-stable-publishing/tasks.md)须在工程交付后独立完成。策略或环境变更、附注标签、草稿和暂存附件、逐件上传及公开 Release 均需分别获准。没有可沿用的稳定上传许可。预览、演练、旧仅登录及测试签名回执均不能补证。生产与默认组合另决。

## 定稿与离线复核

[固定索引](../../eng/stable_106_inventory.json)只列 26 对新归档。11 对框架为 10.6.0，14 对组件为 0.2.0，Du.AutoMapper.Collection 为 11.0.2。已签 Du.AutoMapper 14.0.2 和原符号只复取。生产提交、七个 gitlink、40 条精确受控边、逐件签前摘要、主包成员与 PDB 摘要均可由[定稿原件](106-final-materials.md)复算。

| 输入 | 独立 SHA-256 |
| --- | --- |
| 定稿 manifest.json | `40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41` |
| 版本表 | `03950c3955bf3ef74f7a5c7274676af374fec47c1309a7dfcf9e40c4a4e1994e` |
| 托管索引 | `66467da7e61d964a5541d2363a3cc0d6e549bafeb284f0179ff53d60d2b01f1d` |

在完整发行仓根使用 Python 3.12、Git、Ruby。定义 `BUNDLE` 为定稿目录，`VERSIONS` 为版本表，`OUT` 为仓外本批独占空目录。核对命令退出码及索引完整字节。

```sh
set -eu
python3 -E -S -B eng/stable_106_inventory.py "$BUNDLE" "$VERSIONS" > "$OUT/index.json"
cmp eng/stable_106_inventory.json "$OUT/index.json"
python3 -E -S -B -m unittest -v eng.tests.test_106_stable_publishing eng.tests.test_106_stable_login eng.tests.test_next_major_hosted_titles
python3 -E -S -B eng/tests/rehearse_106_hosted.py "$BUNDLE" "$VERSIONS" "$OUT/simulation" -v
```

演练隔离进程环境，GitHub、OIDC 结果、网络、NuGet 签名和调试标识检查均用替身。新件使用真实归档、成员和 PDB 字节。复用引擎用原已签主包，原符号摘要单列模拟。模拟记录标明 `offline-106-simulation`，禁止移入正式账本。该检查不能证明实际权限、服务协议可用性或真实签后结果。

## 取得授权后才能执行的条件

1. 核同批[本地签后消费](../../openspec/changes/archive/2026-12-23-finalize-106-package-materials/tasks.md#2026-12-23-主审独立复核与联合验收)、许可、版本占用、在途意向及实际发布权限。逐一复查 26 个精确包 ID 与所有者、账号、Trusted Publishing 策略、符号和主包权限、环境与有效期。不得试传。缺证停止。
2. 工程交付后，从登记源核最终 `main` 完整 SHA、相同提交的工具及七针。维护者以 `dusdong` 操作，核 `nuget-r5` 环境及[登记手动工作流](../../.github/workflows/publish-next-major-preview.yml)。按[稳定仅登录](106-stable-login.md)另行授权并派发一次。新布局中 `publish` 和 `stable-publish` 均须明确跳过且无执行步骤。核首次运行、环境、登录前后检查、交换及非空结果。仅登录不得传单件字段。
3. 核另批的附注标签 `v10.6.0` 对象及目标提交、后继关系、同版工作流文件和七针。登记输入 `draft_id` 沿用预览时期的字段名与提示。稳定草稿须 `draft=true`、`prerelease=false`，`target_commitish` 为完整标签目标 SHA。只暂存定稿 52 件，核所有附件 ID、名称、长度、摘要和状态。不得暂存引擎或测试签名件。标签、附件创建及后续移除均在本工具之外。
4. 全批由单人从同一持久目录执行。先独立核历史，首次在专用证据目录内建立唯一空子目录 `LEDGER`，续作沿用原路径。保留同级 `gate-*` 证据及每次查账目录。文件锁只保护该目录。不得换目录绕过历史。目录丢失、内容不全、main 前移、权限漂移或冲突先停发。后继提交需复核原标签、工作流文件、七针、草稿附件和已有受理记录，另行核准新提交、同提交稳定仅登录和单件审批。

## 单件底稿与查账

本机使用与审批相同的 GitHub 身份、已配置的 GitHub CLI、.NET SDK 10.0.405，按现有受控方式为获准进程提供临时 `GH_TOKEN`。不在命令或回执中填写令牌。只从索引按序选一件文件名 `ARCHIVE`，配套该件附件 ID。以下命令分阶段使用，禁止串联批量派发。

```sh
python3 -B eng/publish_106_stable.py plan --workflow-commit "$WORKFLOW_SHA" --login-run "$LOGIN_RUN" \
  --tag-commit "$TAG_COMMIT" --tag-object "$TAG_OBJECT" --archive "$ARCHIVE" \
  --draft-id "$DRAFT_ID" --asset-id "$ASSET_ID" > "$APPROVAL"
```

底稿用新文件。另行核准发布主体、操作、批次、来源、目标、登录、单件字节和独立摘要 `APPROVAL_SHA256`。底稿自身不授予权限。只在获得本件明确许可后调用一次。

```sh
python3 -B eng/publish_106_stable.py submit --work "$LEDGER" --bundle "$BUNDLE" --versions "$VERSIONS" \
  --approval "$APPROVAL" --approval-sha256 "$APPROVAL_SHA256"
```

`submit` 先查前置公开验签及目标，再记意向，派发首次运行并用附件标记绑定放行。保存派发返回的运行号后，首次身份核对最多只读查询 5 次。身份仍不符或不可见时不放行，保留原意向查证。直接手动派发上传、重跑和重复放行均禁止。主包和符号分别向官方地址发一次 PUT，主包仅接受 HTTP 201 或 202，符号仅接受 201。派发成功只表示已放行。待首次运行结束后按原件查账。

```sh
python3 -B eng/publish_106_stable.py reconcile --work "$LEDGER" --archive "$ARCHIVE"
```

查账只读外部状态。原意向缺运行号时从同提交同标题查唯一首次运行。无唯一结果、超时、403、409、服务未索引或冲突均保留原件停发。失败步骤须核脱敏 HTTP 阶段记录。404、未取得 PDB、拒绝、旧集合例外均不准重投。若发送结果不明而发布者后台或 NuGet 支持明确证实受理，可独立核准脱敏 JSON 后添加 `--proof 文件 --proof-sha256 独立摘要`。补证须含原账本完整 `binding`、`source` 为 `nuget.org-publisher` 或 `nuget.org-support`、`outcome` 为 `confirmed`、`reference` 为同目录的 `意向ID.txt` 及其 `referenceSha256`。维护者另核原件真实性。未受理另决，工具不提供重投入口。

返回 2 表示待查，1 表示冲突或检查失败。仅查账返回 0 且本件 `verified` 方可另批下一件。主包核匿名复取、仓库签名与时间戳、所有者、生产来源及除新增签名外的全部成员。符号按同版 DLL 调试标识和校验和取回 PDB，须与原 PDB 摘要一致，沿用同字节源码证据。52 件全部已验后另行核公开源独立冷还原、构建及实包消费，复核标签和草稿，按授权移除暂存归档、核对最终说明与校验附件并读回公开 Release。
