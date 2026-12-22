## Context

[托管工具](../../../../eng/next_major_hosted.py)的 `Ledger.submit` 在派发前、取得运行号后、尝试放行前分别保存。查账先写入 `pending`，再读回公开状态并更新。因此缺少运行号、仅有放行标记、已受理但未核验都需要继续查证。[原有操作指南](../../../../docs/maintenance/mit14-preview-release.md)限定集合主包只有一次关联续作。

## Goals / Non-Goals

一次读入指定快照，发现批次错配、意向断链和未决归档。只说明账内记录。外部摘要必须由调用者从独立记录提供，同一文件现算的摘要不能证明来源。离线无法证明快照最新、审批原文、远端归属、依赖顺序、签名、PDB 和回执内容。沿用既有在线门禁，不生成续发清单或新许可。

## Decisions

1. 统一入口 `python3 -B eng/release_plan.py --ledger FILE SHA256` 延迟调用 `eng/release_ledger.py` 的 `inspect_ledger(path: pathlib.Path, expected_sha256: str) -> dict`。仅从文件读取一次字节，先比对 SHA-256 再解析同一份 JSON，拒绝重复键。文件不可读、摘要不符、格式或身份矛盾均抛脱敏 `ValueError`。不实例化可写账本，不加锁，不打开记录指向的路径，不执行外部命令或联网。
2. 用 `next_major_hosted.Release(next_major_public.MIT14)` 复用本地冻结校验、`identity`、`items` 和 `fixed_fields`。逐层核对 schema、批次、生产提交、版本、归档种类、长度、摘要、标签、草稿与全量唯一附件映射。核对运行、仅登录、工作流提交的格式及绑定，允许原规则下的工作流前移，不推断其远端合法性。对布尔、整数和字符串严格区分。只接受清单列出的归档，缺少某件尝试按未登记列示，空历史或损坏条目报错。
3. 按每件数组原序审阅。校验意向、审批摘要、首跑编号、收据名与唯一性，禁止复用运行和外部凭证摘要。首个 `retryOf` 为空，普通续作只接本件上一条 `retryable/not-accepted`。集合特例仅接受托管工具钉住的原意向、运行、审批、相同实物与托管绑定、原 `pending/uncertain` 及匹配的 `collection403` 回执和证据摘要，追加一次即耗尽。与原约束冲突的重试链拒绝解析。
4. 区分已持久化未查账、明确派发拒绝、已查账三类。核对 `runId`、`permitAttempted`、`runCompleted`、`outcome`、`status` 及凭证、回执字段是否自洽。`verified` 要求已受理、运行结束且登记公开核验回执。单有运行号、放行或历史回执路径均不足以认定已验。重新查账中断时保留的旧路径不能提升当前状态。合法 `conflict` 或 `retryable` 返回阻断报告，捏造状态、互斥标志和身份矛盾报错。
5. 仅返回可 JSON 序列化的汇总和来自已核清单的逐件信息。`expected` 为 52，`recorded` 为有记录的归档数，`attempts` 为所有尝试次数，`latest` 按末次状态计数并包含未登记项，`archives` 按归档名排序，保留尝试序号、状态、关联和下一步。`blocked` 仅在全数末次已验时为假。禁止回显路径、自由文本、凭据和原始记录。定位历史时用归档名及尝试序号查原账本。

## Risks / Trade-offs

绑定当前 Mit14 格式，未来批次和未知结构会明确拒绝，以免错误复用旧规则。完整性检查只针对输入字节与账内可验证关系。回退时停用审阅选项即可，无数据迁移或账本恢复步骤。
