# Design

## 设计冻结边界

本变更冻结长期发行设计，不实施代码和外部写入。现有 10.6 历史入口继续按照其原 OpenSpec 和正式账本运行。新设计用于后续日常发行和新的异常恢复批次，待实现阶段逐项接入并按实测结果更新。

## 目标和原则

目标是让单人维护者用少量固定入口完成可追溯发行。每一件包都拥有明确的身份、状态和证据位置，主包与符号包各自作出决定。公开发行、GitHub Release、默认版本和生产切换保持独立边界。

设计原则如下。

- 先计划和预检，再授权和上传。
- 状态由证据推动，不由脚本意愿推动。
- 日常路径可以批次编排，上传仍按包逐件记录。
- 异常路径停止后续件，沿用原意向查证。
- 官方 CLI 是唯一 NuGet 上传实现。
- API key 只在运行时注入，使用后撤销。
- 设计优先复用现有工具，统一入口只做路由和门禁。

## 两条路径的状态模型

### 日常发行

```text
PLANNED
  -> PREFLIGHTED
  -> AUTHORIZED
  -> UPLOADING
  -> ACCEPTED
  -> PUBLIC_VERIFIED
  -> CONSUMER_VERIFIED
  -> CLOSED
```

任一阶段遇到输入缺失、身份漂移、摘要变化、目标冲突或验收失败，转入 `BLOCKED`。进程中断、服务响应缺失或官方索引暂不可见时转入 `UNKNOWN` 或 `PENDING_PUBLIC_INDEX`。这些状态都停止后续件。

### 异常恢复

```text
UNKNOWN | CONFLICT | PENDING_PUBLIC_INDEX | RECOVERY_REQUIRED
  -> INSPECT_HISTORY
  -> RECONCILE
  -> RECOVERY_AUTHORIZED
  -> UPLOADING_ONCE
  -> ACCEPTED
  -> PUBLIC_VERIFIED
  -> CONSUMER_VERIFIED
  -> CLOSED
```

`INSPECT_HISTORY` 和 `RECONCILE` 是只读阶段。只有原完整尝试有明确未受理事实、目标未占用、摘要仍匹配并取得新的同件授权，才进入 `RECOVERY_AUTHORIZED`。`UPLOADING_ONCE` 消耗一次性意向。恢复再次失败或结果不明时回到查证状态，不产生第二次自动上传。

### 状态存储

状态记录采用追加式事件思路。当前状态可以由清单中的最后一条有效事件计算得到，但历史事件、原意向、CLI 启动事实和外部回执必须保留。任何工具不得用新的结果覆盖原始失败事实。

## 发行清单契约

清单采用 JSON。顶层字段如下。

| 字段 | 作用 |
| --- | --- |
| `schemaVersion` | 清单格式版本 |
| `batchId` | 批次唯一标识 |
| `mode` | `daily` 或 `recovery` |
| `product` | `Du.Abp` |
| `releaseLine` | 发行线，例如 `10.6` 或 `0.2` |
| `createdAt` | UTC 创建时间 |
| `source` | 工作区提交、发行仓提交和 gitlink |
| `toolchain` | .NET SDK、Python 和 OpenSpec 版本 |
| `sourcePolicy` | 仓库、分支、标签和生产或执行指针 |
| `packages` | 主包和符号包条目 |
| `policies` | 重复、重试、符号分离和外部写入策略 |

每个 `packages` 条目至少包含以下字段。

```json
{
  "sequence": 1,
  "packageId": "Du.Abp.AspNetCore.SignalR",
  "version": "10.6.0",
  "kind": "main",
  "fileName": "Du.Abp.AspNetCore.SignalR.10.6.0.nupkg",
  "bytes": 0,
  "sha256": "<64 位小写十六进制>",
  "sourceCommit": "<40 位提交>",
  "repository": "<已登记仓库>",
  "dependencies": [],
  "predecessor": null,
  "mainPackage": null,
  "status": "PLANNED",
  "evidence": {
    "preflight": "evidence/preflight.json",
    "authorization": "evidence/authorization.json",
    "cliReceipt": null,
    "acceptance": null,
    "consumer": null,
    "closure": null
  }
}
```

符号条目把 `kind` 设为 `symbols`，`mainPackage` 指向同批同 ID 同版本的主包条目，并补充 `pdb.path`、`pdb.sha256`、`pdb.guid`、`pdb.stamp` 和 `pdb.age`。清单不保存凭据、私有绝对路径、响应正文或未经固定的最新文件名。

## 工具职责和长期入口

### 现有工具职责

| 工具 | 现有职责 | 长期定位 |
| --- | --- | --- |
| `prepare_106_stable_packages.py` | 10.6 签前材料制备、验证和修订 | 历史批次制备器，保留兼容 |
| `release_plan.py` | 发行矩阵、依赖和源码预检 | 通用计划与只读预检能力来源 |
| `verify_106_signed_consumption.py` | 签名包和真实消费验证 | 消费验收实现，后续抽取通用接口 |
| `zero_workspace.py --check` | 工作区、来源和 gitlink 只读核对 | 工作区级前置检查 |
| `r5_oidc.py` | OIDC、草稿附件、官方 CLI 上传 | 唯一 NuGet 上传适配器 |
| `publish_106_stable.py` | 10.6 单件账本、恢复和外部事实核对 | 历史正式账本适配器 |

### 薄入口契约

未来统一入口建议为 `eng/du.py`。它只路由和展示状态，具体命令如下。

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

前三个命令默认只读。`publish` 只在清单、包级意向、授权和运行时凭据齐备时委托底层适配器。`recover publish` 需要一次性恢复意向，不能由日常 `publish` 隐式触发。命令行不接收 API key 或 token 参数。

## 日常发行流程

1. `release plan` 读取版本、依赖、来源和目标，生成 `<batch>-manifest.json`。
2. `release preflight` 调用 `zero_workspace.py --check`、`release_plan.py`、包内容检查、PDB 和 Source Link 检查，写入预检证据。
3. 维护者取得包范围的短期 key，在运行环境中注入 `NUGET_API_KEY`。符号包需要独立的符号权限或同等短期凭据。
4. 用固定 SDK `10.0.405` 逐件执行官方 `dotnet nuget push`。主包显式使用 `--no-symbols`，不使用 `--skip-duplicate`，不由外层脚本重试。
5. 读取 CLI 结果和目标响应。主包只接受 HTTP 201 或 202，符号包只接受 HTTP 201。结果不明就停发并进入查证。
6. 回读 Registration、Flat Container、Gallery、仓库签名和包成员。符号包另读符号下载、PDB 摘要和调试标识。
7. 用独立空缓存做真实消费。消费的包源只包含规定源，实际还原文件摘要与公开下载摘要对账。
8. 撤销 key，写入关闭证据。只有主包、符号包和消费证据都闭合，批次才关闭。

## 异常恢复流程

1. 立即冻结后续件，保留原始清单、意向、附件和 CLI 回执。
2. `release recover inspect` 只读检查历史运行、原上传次数、Registration、下载、目标占用和发布者事实。
3. `reconcile` 区分未发送、受理前拒绝、已受理、受理未知、公开索引延迟和冲突。
4. 明确已受理时续验公开和消费。该路径不再次上传。
5. 明确未受理且所有恢复条件成立时，先由只读入口输出同件一次性恢复计划。维护者按现有账本规则取得授权并持久化恢复意向，再调用恢复上传入口。
6. 只启动一次官方 CLI。恢复失败或再次未知时停止，继续查证，不自动重传。
7. 公开和消费验收成功后关闭恢复件，原始账本历史字段保持不变。

## 命名和目录规范

新增工具使用 `snake_case.py`，新增测试使用 `test_<subject>.py`。动作词保持单一含义，`prepare` 只制备，`verify` 只核验，`publish` 只负责获准上传，`reconcile` 只查账和对账，`close` 只关闭已通过的批次。

推荐的私有运行目录布局如下。

```text
.local-runs/<batch>-<package>-<kind>-<timestamp>/
  <batch>-manifest.json
  <batch>-ledger.json
  intent/<intent-id>.json
  evidence/preflight.json
  evidence/authorization.json
  evidence/cli-receipt.json
  evidence/acceptance.json
  evidence/consumer.json
  evidence/closure.json
  drafts/<batch>.draft.json
```

历史 10.6 文件名保持不变。新文件不得使用 `final.py`、`new.py`、`fix2.py`、`latest.json` 等不可追溯名称。主包和符号包必须用 `kind` 字段或明确目录区分。

## ABP 经验的采用边界

采用阶段化总入口、取源与构建分离、打包与上传分离、版本清单驱动和官方 `dotnet nuget push`。这些做法减少单人维护时的路径分叉。

不采用 `--skip-duplicate` 掩盖未知冲突，不采用脚本层 4xx 自动重试，不把 API key 写入本地文件，不把 Git 提交或 GitHub Release 自动动作与包上传绑定。Du.Abp 的主包、符号包和公开 Release 继续分开决策。

## 迁移阶段

### P0 设计冻结

完成本变更的状态、字段、入口、命名和验收契约。只写规范和维护说明，不改现有脚本。

### P1 只读整合

实现 `release plan`、`release preflight` 和 `release status` 的薄路由，读取现有工具结果并生成清单，不执行外部写入。用历史 10.6 和新建演练记录验证状态机。

### P2 日常路径接入

接入包级授权、运行时 key、官方 CLI 和公开回读。先以单件新版本演练，确认消费验收后再扩大批次。

### P3 异常恢复接入

接入一次性恢复意向、查账和恢复上传。使用合成失败记录演练未知、冲突、索引延迟和再次失败路径，不动历史正式账本。

## 回退

后续实现若未通过任一验收矩阵，可停用统一入口，继续使用现有历史入口。设计文档和清单格式保留，已产生的历史证据不删除。任何外部写入仍按原授权边界处理。
