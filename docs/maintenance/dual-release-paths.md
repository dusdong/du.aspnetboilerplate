# Du.Abp 双发行路径设计冻结

状态为 **P0 设计冻结，尚未实现统一入口**。

本文定义日常发行和异常恢复的长期工程契约。它服务于单人维护场景，重点是减少入口分叉和重复查找，同时保留逐件审批、严格摘要、主包与符号包分离以及真实消费验收。

## 1. 路径总览

日常发行按以下顺序推进。

```text
PLANNED -> PREFLIGHTED -> AUTHORIZED -> UPLOADING
  -> ACCEPTED -> PUBLIC_VERIFIED -> CONSUMER_VERIFIED -> CLOSED
```

异常状态进入查证路径。

```text
UNKNOWN | CONFLICT | PENDING_PUBLIC_INDEX | RECOVERY_REQUIRED
  -> INSPECT_HISTORY -> RECONCILE -> RECOVERY_AUTHORIZED
  -> UPLOADING_ONCE -> ACCEPTED -> PUBLIC_VERIFIED
  -> CONSUMER_VERIFIED -> CLOSED
```

`BLOCKED`、`UNKNOWN`、`CONFLICT` 和 `PENDING_PUBLIC_INDEX` 都会停止后续件。状态只能由证据推动，不能由脚本直接跳转。

## 2. 清单和证据

每个批次使用 `<batch>-manifest.json` 和 `<batch>-ledger.json`。每个包条目包含包 ID、精确版本、`main` 或 `symbols` kind、文件名、大小、SHA-256、源码提交、依赖、状态和证据引用。符号条目另外包含同版主包引用和 PDB 的路径、摘要、GUID、stamp、age。

清单不保存 API key、OIDC token、私有绝对路径、响应正文或 `latest` 一类不可追溯标识。运行原件放在批次独占目录，草稿、账本和证据分开保存。

## 3. 工具分工

| 工具 | 设计定位 |
| --- | --- |
| `prepare_106_stable_packages.py` | 10.6 历史制备和验证，继续兼容 |
| `release_plan.py` | 发行矩阵、依赖和来源的只读计划检查 |
| `verify_106_signed_consumption.py` | 签名包和真实消费验收 |
| `zero_workspace.py --check` | 工作区、来源和 gitlink 只读检查 |
| `r5_oidc.py` | OIDC 和官方 `dotnet nuget push` 适配器 |
| `publish_106_stable.py` | 10.6 正式账本、单件恢复和外部事实核对 |
| `eng/du.py` | 后续薄路由入口，当前仅为设计契约 |

统一入口不复制上传、OIDC、账本、公开回读或消费实现。NuGet key 只在运行时注入，使用后撤销。

## 4. 命名规范

- 新 Python 工具使用 `snake_case.py`
- 新测试使用 `test_<subject>.py`
- 计划、验证、上传、查账和关闭分别使用 `plan`、`preflight`、`publish`、`reconcile` 和 `close`
- 证据目录使用 `<batch>-<package>-<kind>-<timestamp>/`
- 草稿使用 `.draft.json`
- 主包和符号包使用明确 `kind` 字段或目录
- 不新增 `final.py`、`new.py`、`fix2.py`、`latest.json` 等不可追溯名称
- 10.6 历史文件保持原名，不因本规范批量重命名

## 5. 统一入口契约

未来入口建议使用以下命令。

```text
python3 eng/du.py release plan
python3 eng/du.py release preflight --batch <batch-id>
python3 eng/du.py release status --batch <batch-id>
python3 eng/du.py release publish --package <package-id> --kind main
python3 eng/du.py release publish --package <package-id> --kind symbols
python3 eng/du.py release recover inspect --package <package-id>
python3 eng/du.py release recover prepare --package <package-id>
python3 eng/du.py release recover publish --package <package-id>
```

`plan`、`preflight`、`status`、`recover inspect` 和 `recover prepare` 默认只读。`recover prepare` 只输出恢复计划，不持久化意向。维护者按现有账本规则取得授权并保存一次性意向后，才可调用 `recover publish`。写入命令必须发现包级授权、有效意向、目标和运行时凭据。入口不得修改标签、草稿、Release、默认版本或生产指针。

## 6. ABP Framework 的借鉴边界

Du.Abp 采用 ABP 的阶段化入口、构建与打包分层、版本清单驱动和官方 NuGet CLI。Du.Abp 保留逐件审批、主包和符号包独立、短期凭据、摘要核对、公开回读和真实消费验收。`--skip-duplicate`、脚本层自动重试、本地 key 文件和自动公开 Release 不纳入本设计。

## 7. 验收矩阵

### 日常路径

| 阶段 | 必须通过的证据 |
| --- | --- |
| 计划和预检 | 清单格式、包身份、来源提交、依赖闭包、包摘要、PDB、Source Link 和工作区检查 |
| 授权和上传 | 包级意向、短期 key、官方源、固定 SDK `10.0.405`、官方 CLI 参数、单件进程和允许响应。主包接受 201 或 202，符号包接受 201 |
| 公开回读 | Registration、下载、仓库签名、成员对账、符号下载、PDB 摘要和调试标识 |
| 消费和关闭 | 干净缓存真实消费、还原摘要、运行结果、key 撤销和无范围外写入 |

### 异常恢复路径

| 阶段 | 必须通过的证据 |
| --- | --- |
| 查证 | 原账本、原意向、CLI 回执、上传次数、Registration、下载和官方事实 |
| 恢复准入 | 明确未受理、精确摘要、目标未占用、一次性授权和恢复意向 |
| 恢复上传 | 只启动一次官方 CLI，失败或未知立即停发 |
| 关闭 | 公开主包、符号、PDB、消费和原始历史均可对账 |

## 8. 本轮边界

本轮只建立设计文档和 OpenSpec 产物。没有修改脚本或工作流，没有上传、提交或推送，没有修改冻结件、正式账本、标签、草稿、Release、默认版本或生产状态。后续实现必须先完成 P1 只读整合，再进入任何真实上传。
