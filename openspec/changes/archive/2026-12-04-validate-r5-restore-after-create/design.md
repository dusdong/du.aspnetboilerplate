# Design

## Context

[恢复入口](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/restore.py) 已有更新后停 Host、重新登录、按中间清单创建的路径。`create_and_read` 把创建、再登录、查列表连在一起。[Lab](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/lab.py) 的 HTTP 列表在成功收到响应后记录。归档现场 `restorebfaba65d7d79` 的新任务在升级库为 2、恢复库为 4。[归档取证](../../../../docs/validation/samples.md#恢复文件与不同任务-id-的验收结果)

## Goals / Non-Goals

验证单操作者在隔离 SQL Server 2022 恢复库中的接续。通过可控的流程中断模拟“创建已提交、确认尚未交给接续方”。网络传输故障、并发操作者及通用 CreateTask 接口的幂等性在此演练范围之外。

## Decisions

1. **复用更新后中断的场景。** 在现有分段入口上增加可选的第二个中断点。第一段更新旧任务，第二段只执行中间清单中的创建。在正常的创建后确认与业务读回之前停下第二段。验收侧记录请求和状态，经独立 SQL 按标记查询本次已提交行并保留其 ID。将写入见证留给复审，第三段的操作决策只读取备份及重新采集的两库快照。
2. **离线与现场共用零待办分支。** 用归档的 `backup.json` 配合终态 `source-final.json`、`after.json` 验证不调用写入口。再用同轮 `source-resumed.json`、`target-resumed.json` 验证恰调用一次创建。离线只替换发请求的边界；实际选择操作的代码与现场共用。[复跑输入](../../../../docs/validation/simpletasksystem-restored-task-ids/sql/SHA256SUMS)
3. **单独记录尝试和结果。** 按 Host 和阶段在发送任务请求前记录方法、目标库与标记，事后关联脱敏 HTTP 状态。第三段重新启动绑定恢复库的原版 Host，以同一账号登录，重新采集快照并执行接续分支。记录零待办、该段零写尝试以及最后 GetTasks 与 SQL 的两条同标记读数；登录 POST 单独归为认证。在样例中，成功 HTTP 列表本身无法判定失败发送的次数。
4. **按现场实得值验收。** 整轮恢复侧任务写入为一次 PUT、一次 POST，均为 200。新任务须在中断点及接续终态各恰有一行、恢复库 ID 相同，旧任务保留备份 ID，升级侧任务自停写至终态相同。记录同次运行的备份、两库、阶段顺序、实际 ID 对及专用资源回收。登记受验 Samples，再从主仓普通克隆复算。该演练直接复用现有对账器，可独立于离线 CI 工作包进行。

## Risks / Trade-offs

若在成功提示、创建后读回或本地完成标记写入之后才停止，演练会遗漏所要证明的中断点。把中断放在向操作流程交付确认之前，重启时丢弃上一段的返回值、会话和旧清单。历史两种命令及各自的结果仍作为兼容回归。
