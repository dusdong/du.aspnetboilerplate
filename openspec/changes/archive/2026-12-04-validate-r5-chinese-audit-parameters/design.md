# Design

## Context

起点为主仓 `042a6c9` 固定的 Samples `8c6cef4d`。现有 `verify-r5.py --mode audit` 在隔离 SQL Server 上启动 Migrator、调用 Probe、独立查询并汇总包与实载程序集。Probe 用实际 `IAuditSerializer` 序列化，显式要求 ASCII，Python 核验器也检查 `isascii()`。当前推送入口逐名核对 4＋3＋4＋6 例。[ASCII 取证说明](../../../../docs/validation/samples.md#旧库审计参数实际落库)

## Goals / Non-Goals

C1 覆盖常用汉字在 SQL Server 2022 的 Default 历史列上的存储，C2 让普通克隆能重放同一轮 SQL 原件。代理对跨截断点、数据库迁移和维护包发行另行评估。

## Decisions

1. **从业务输入取得长度和表示。** 在 Samples 的 `MultipleDbContextEfCoreDemo/aspnet-core/validation` 为现有编排增加中文选择（拟用 `--mode audit-zh`）。复用受审代理、种子管理员和 SQL 查询。以不同标记和真实汉字构造两个业务值，调节填充直到实际序列化结果符合目标；记录保留前缀内的汉字或完整转义位置。保留原 `audit` 入口的 ASCII 约束。仅移除 `isascii()` 会让纯 ASCII 输入也能冒充中文场景。
2. **以独立连接取证。** 核对 `nvarchar(1024)` 实际列定义，保存调用前后 SQL 快照、探针原文、两次完整返回、包与实载程序集信息及输入版本。按 UTF-16 代码单元核对全文与前缀，可用无 BOM 的 UTF-16LE 表示计数。脱敏时保留试验用标记、身份对应和全文。两次调用各一行，核对独立的审计行 ID、服务、方法、租户及用户。
3. **用实跑输入检验离线判定。** 在 Samples 跟踪 C1 的最小探针及 SQL 输入和预期报告，普通克隆仅需 Python 标准库。在现有 `test_audit_parameters.py` 新增两个具名用例，分别核对两笔正式报告，以及只改超长记录保留前缀的一处错文。反例使用副本。正例与反例均调用实跑使用的核验器。
4. **同一次主仓接入更新清单。** 当前总入口会拒绝清单外的用例。接入含 C2 的 Samples gitlink 时一并更新 `eng/r5_db_offline.py`、工作流步骤及汇总标签、维护工具测试中的组清单。独立的双租户原件重放继续单列。用真实推送回执核对四组共十九例。按提交保留历史十七例记录。

## Risks / Trade-offs

序列化器可以输出字面汉字或转义序列。构造输入时以实际输出校准；脱离本次序列化器重新生成文本会掩盖差异。如果 C1 实际结果偏离预期，保留原件和差异，让 C1 保持待判定，在决定兼容行为后再开展 C2。

## Migration Plan

C1 记录实际执行 SQL 的 Samples 版本和样例树。C2 记录离线用例及其引用的 C1 输入版本。若 C2 改动影响 SQL 路径，用最终候选重新取证。主仓在授权交付时核对登记远端可取得的 Samples 提交及实际 gitlink。
