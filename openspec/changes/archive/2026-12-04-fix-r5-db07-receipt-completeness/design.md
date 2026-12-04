# Design

## Context

在 Samples `581ccb54`，`verify-r5.py --mode db07` 检查 Probe 退出、包加载与 Second 库快照后，调用 `verify_tenant_roles(output, snapshots, database, marker)` 生成报告。该函数检查完成事件、租户 B、SQL 阶段名和两次交叉更新的调用方，随后直接收录列表观测与阶段内的 SQL 行。现场 Probe 已逐项核对这些业务值。[缺损回执实测](../../../../docs/validation/samples.md#收尾审查与回执完整性)

## Goals / Non-Goals

修正 Samples 的 Python 汇总函数，使现场命令和离线测试采用同一套判据。支持输入为现有 DB-07 事件、快照和角色服务语义，完整历史输入仍可重放。业务回执来自既有公开 R5 `v10.5.4`、共享 Default 库和 SQL Server 组合。

## Decisions

1. **从本轮业务事件确定期望值。** 以三方 `db07-created` 的角色 ID、名称、租户归属和创建显示名建立对应关系，以 A、B 的 `db07-own-updated` 更新显示名。业务角色必须可区分，宿主归属为 NULL。按身份和操作检查三方各一次 `list` 及两租户各一次 `read-own`，比较各自唯一可见角色及该时点的值。对应操作应能关联到原会话观测，交叉更新应能关联到对方的角色。本次运行的 ID 和标记作为数据读取。
2. **逐阶段核对 SQL。** 沿用既有阶段顺序，检查每阶段的目标库和实际角色行。对照下表按 ID 比较三条记录的租户、名称及显示名。行数相同但重复一个 ID 的副本也无法满足该角色集合。阶段行取自 Probe 独立连接产生的 `db07-sql`。外部最终快照保留作独立对照，其 `ROLE|` 记录中没有显示名。

   | 阶段 | 三条角色行的期望值 |
   | --- | --- |
   | `created` | 对应宿主、A、B 的创建结果。 |
   | `own-updated` | 宿主保持创建值，A、B 分别采用本方成功更新并读回的显示名。 |
   | `after-a-to-b`、`after-b-to-a` | 每个阶段都与 `own-updated` 核实的三行一致。 |

3. **固定两个对照，分别验证错误原因。** 工作包 B 在 Samples 的独立测试文件中沿用 DB-05 的标准库方式加载实际函数。构造输入采用区别于现场的 ID 和标记，独立定义期望业务值。两个反例各从完整输入复制一次，只删一条列表事件或一条阶段 SQL 行，保留其余证据。测试按身份／操作或阶段／角色核对拒绝原因，其他异常计为测试失败。
4. **用同一候选完成交叉验证。** A 改汇总逻辑，B 写独立测试及 Samples README，两者可并行。工作包 C 在 A、B 合并后用干净 Samples 克隆复跑 DB-07 三例、DB-05 四例。现场原件位于主仓 `.git/validate-r5-multiple-dbcontext-tenant-roles/samples/db07/run-20261203T224430Z_df83fb/`。从 `inputs.json` 取得库名与标记，用 `probe.log` 和两份 `tenant-roles-final-*.log` 重放，将角色报告与留存的 `assertions.json` 对照。其中 `migrationCounts` 由外层流程追加。再以两个内存副本验证缺证拒绝。

## Risks / Trade-offs

若汇总器从待校验的末阶段 SQL 行推断应有角色，删除一行就会同时缩小期望集合。因此创建与本方更新的业务事件必须独立提供期望值。Python 汇总及测试变更使用原件重放即可验收。若实施中改变 Probe 业务调用、SQL 采集或回执格式，另在专用 SQL Server 上复跑受影响的入口并保留新回执。
