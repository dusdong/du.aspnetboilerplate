# Design

## Context

主仓 `772bbd4` 固定 Samples `8740b09d`。历史中断批次和不同 ID 批次分别有 17、18 份原件。[现有核验器](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/check_restore_files.py) 按调用方提供的摘要清单读文件，用解析后的 JSON 比较三份报告。主仓 [离线工作流](../../../../.github/workflows/verify-r5-db-offline.yml) 已核对事件 SHA 和 gitlink，并分别执行十九例、双租户重放和查询七例。

## Goals / Non-Goals

从普通克隆以 Python 标准库复现文件与业务两项判定。SQL 现场采集由样例演练负责。本变更消费已冻结的原件，两项新检查可以在现有 gitlink 上完成。

## Decisions

1. **固定批次身份。** 从归档提交取出两份清单的独立基准。历史、本轮清单 SHA-256 依次为 `58055f5c9a6f4cfe3165d299943f6a06a6d458532358de2b266d4aa2d3e168de`、`da5a3622a8e8a954cde10b06c46e9816339531e20515a4234706491038834b63`。主仓入口要能逐名报告缺件。可按完整归档 SHA 定向取得清单，或随入口保存可追溯的冻结成员和清单摘要。CI 使用浅克隆时显式解决基线取件；对账器始终用事件树的 Samples gitlink，以后更新 gitlink 仍可复跑历史原件。
2. **复用实际对账入口。** 文件完整后，沿用 Samples 的三阶段输入和十个反例。对每阶段取正式命令的标准输出与归档文件逐字节比较，再核对待办数。按反例名称、次数、诊断、退出码和空标准输出验收。[历史清单](../../../../docs/validation/simpletasksystem-interrupted-restore/SHA256SUMS) · [不同 ID 批次清单](../../../../docs/validation/simpletasksystem-restored-task-ids/sql/SHA256SUMS)
3. **独立还原业务事实。** 用备份集、运行标记及数据库身份关联原件。在自增准备前后比较任务行，在更新提交点确认只有旧标记。在恢复侧按 Host、账号和次序筛出任务 PUT、POST 及创建后新登录的 GetTasks，按标记与 SQL 两端逐字段对照。对比停写、接续和终态的升级侧任务，再将推导出的 ID 对、写入次数及待办数与 `task-ids.json`、`business.json` 核对。[业务摘要](../../../../docs/validation/simpletasksystem-restored-task-ids/business.json)
4. **区分两类失败。** 文件反例通过正式归档入口验收。业务反例直接调用同一个业务判定函数，让改错的 ID 或移除的查询真正产生业务诊断。正式路径始终先核验所用原件的完整性，避免为测试增加跳过校验的运行参数。
5. **复用同一工作流。** 纳入两个完整证据目录、正式入口和冻结清单来源的路径变化。保留现有三个独立步骤，再单列文件与业务两项。公共输入无效时标明未执行；就绪后独立检查各自产出结果，最终步骤汇总五项。普通克隆先跑成功与受控失败，再核对同一受验提交的真实推送及手动作业。

## Risks / Trade-offs

按总数核对会漏掉等量替换，按 JSON 值比较会漏掉输出字节差异。冻结成员、逐阶段字节对照和逐例核对分别覆盖这三个问题。固定的 `1 → 1`、`2 → 4` 仅用于这次归档业务回归，新现场按实得编号验收。
