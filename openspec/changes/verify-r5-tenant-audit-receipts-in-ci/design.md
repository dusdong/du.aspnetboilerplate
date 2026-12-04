# Design

## Context

基线为主仓 `03807f2`、Samples `6ff76c3a`。工作流 `.github/workflows/verify-r5-db-offline.yml` 已核对事件 SHA、主仓 HEAD、gitlink、Samples HEAD。主仓 `eng/r5_db_offline.py` 逐组检查用例名和子进程退出状态，`eng/tests/test_r5_db_offline.py` 以隔离输入覆盖六轮失败。双租户公开回执在 `docs/validation/tenant-audit/`。

## Goals / Non-Goals

普通克隆和真实推送作业分别报告四组具名用例的结果，以及固定 Samples 对历史 SQL 原件的判定。本批重放只读跟踪文件，使用 Python 标准库。

## Decisions

1. 在回滚组的正式清单及主仓测试夹具接入 A 的两个用例名，保留现有四组、六轮反例及总命令。测试组顺序为 DB-05、DB-07、审计参数、回滚审计，数量各为 4、3、4、6。
2. 在主仓增加可从根目录执行的 `python3 -B eng/replay_r5_tenant_audit.py`。读取 `docs/validation/tenant-audit/sql.json` 中的库名、标记、期望和 `receiptSha256`。核对 `receipts/` 内文件集合与清单的 13 项完全相符，逐件重算原字节摘要。清单缺项、缺件或摘要不符须在调用核验器前报告。
3. 依次将 `tenant-audit-sql-b-rollback.log` 与 `tenant-audit-wrong-owner.log` 传给固定子仓的 `verify_tenant_audit.py`。正例核对退出 0 及完整 JSON 对象，与 `evidence` 中的 `database`、`tenantB`、`administrators`、`calls` 一致。`migrationCounts` 由当时的迁移流程产生。反例核对退出 1 及 `wrongOwnerDiagnostic` 的完整诊断，其他错误也使重放失败。
4. 工作流增加独立重放步骤，在摘要中分列十七例、原件校验、正常重放及预期拒绝。输入检出失败时标明未执行，任一必要步骤失败均使作业失败。保留手动和既有推送路径，增加 `eng/replay_r5_tenant_audit.py`、`docs/validation/tenant-audit/sql.json` 与 `docs/validation/tenant-audit/receipts/**`。Samples 核验器的变动由 gitlink 触发。

## Risks / Trade-offs

归档 JSON 中的 `samples` 指历史取证提交，CI 检出的 Samples 是本次核验器版本。分别记录两者，避免升级核验器后误拒历史原件。对摘要拒绝路径的验证使用仅改一个字节的临时副本。按授权先交付 A，确认该提交可从登记远端取得，再用同一主仓提交接入 gitlink 和 B，避免在旧的十五例候选上启动十七例作业。
