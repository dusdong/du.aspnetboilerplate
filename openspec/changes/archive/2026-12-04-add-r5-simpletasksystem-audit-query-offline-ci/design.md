# Design

## Context

主仓 `af8f6f6` 固定 Samples `22fdffe9`。[七例入口](../../../../aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py) 先验证归档清单，再记录实际完成的每次业务重放，输出 `verifiedFiles`、`cases` 和耗时。[现有工作流](../../../../.github/workflows/verify-r5-db-offline.yml) 已在同一作业内核对两仓身份，为十九例和双租户重放准备相同的 Python 环境。[规划依据](proposal.md)

## Goals / Non-Goals

子仓负责让执行命令本身能识别覆盖不全，主仓负责选择事件版本并判断三个步骤的结果。离线重放消费既有公开 R5 v10.5.4 回执及 Python 标准库。恢复补录的数据库演练仍按需运行。

## Decisions

1. **把完整性检查放在 Samples 入口。** 用一份明确的七个预期名称核对实际完成调用产生的记录，逐名比较次数。预期名单独立于执行循环；从当次循环或输出反推预期会重现漏跑仍成功的问题。沿用每例现有的报告、退出码和具体诊断校验，保留 JSON 字段供本地和托管共同使用。
2. **主仓复用子仓命令。** 从检出并初始化 Samples 的主仓根目录执行下列命令。子仓取件和 Python 准备完成后，业务重放只读仓内原件，反例在临时副本运行。无需另设主仓业务核验器。

   ```sh
   python3 -E -S -B aspnetboilerplate-samples/SimpleTaskSystem/validation/check_query_receipts.py docs/validation/simpletasksystem-upgraded-audit
   ```

3. **在现有工作流增加独立步骤。** 沿用手动和 `main` 推送入口、固定版本检出及 Python 准备。路径包括主仓 gitlink `aspnetboilerplate-samples`、工作流文件和 `docs/validation/simpletasksystem-upgraded-audit/**`（涵盖 `SHA256SUMS`）；若引入主仓调度脚本，其路径一并纳入。子仓内部脚本随 gitlink 更新。公共输入就绪后，各步骤可独立报告；最终检查须汇总三个步骤的实际状态，保留失败命令的退出码和诊断。
4. **分别记录历史与候选。** 历史回执给出固定输入及预期业务结果。新托管回执记录事件与检出的完整 SHA、受验 gitlink、实际 Samples HEAD、14 份摘要结果、七例名称和三项结果。使用实际接入提交验证自动触发，各路径规则可以在本地检查；手动回执可以使用同一提交。

## Risks / Trade-offs

- 单看成功退出或总数会漏掉重复替代。两轮隔离实验分别移除“错误方法”、以第二次“HTTP 500”替代“错误方法”，检查诊断与非零退出。
- 工作流中的日志管道可能掩盖失败，前序业务步骤失败也可能导致后续步骤被跳过。用单字节损坏副本验证七例在业务重放前失败、其他两项仍有结果且最终检查失败。
- 验收采用已有 14 份原件和两份正式报告。归档的 0.293 秒用于估计运行成本，耗时不参与通过判定。
