# Tasks

## 1. 首轮原件与比较基准

- [x] 1.1 在独立目录用首轮 ZIP、工件元数据和原作业回执建立对照表。复算 ZIP、报告及三份 TRX 的摘要，按用例明细核对三套计数和历史未执行用例名，定位固定框架源码第 158 行。记录两种提交、运行/attempt/作业/工件 ID、SDK 和运行时，向[事件页](../../../../docs/maintenance/r0-coordinator-ci-2026-12-05.md)交接表与原件位置。

## 2. 同提交托管复跑

- [x] 2.1 取得仅限原 R0 失败作业一次的授权后，回读 `47498867812`、`dbde3ccc` 和最新 attempt。已有对应复跑即跟踪；确需发起时仅提交一次。跟踪至终态，留存新作业与 attempt 身份、UTC 及回执。未获授权时保留待办。
- [x] 2.2 独立下载并校验该 attempt 的工件，按报告、原始日志和 TRX 对照 1.1。登记每套通过、失败和未执行数，以及同一断言、其他失败、取消或缺件的实际情况。部分工件只支持部分结论。

在主仓协调提交 `dbde3ccc2438bc69be512fc902fd2c501db20feb` 上，首轮和复跑属于同一个工作流运行 `47498867812`。原作业只提交一次重跑请求。

| 尝试 | 作业 | 工件 | 通过 / 失败 / 未执行 |
| --- | --- | --- | --- |
| 1 | `145608110551` | `verify-r0-1`（`15923324319`） | 1,312 / 1 / 2 |
| 2 | `145619780856` | `verify-r0-2`（`15924983778`） | 1,313 / 0 / 2 |

两轮均取得 ZIP、`report.json` 和三份 TRX（`Abp.Tests`、`Abp.AspNetCore.Tests`、`Abp.EntityFrameworkCore.Tests`）。各 1,315 条结果逐名对照，唯一状态变化是 `Abp.Tests.Runtime.Caching.Memory.MemoryCacheManager_Tests.DefaultAbsoluteExpireTimeFactory_Test` 从失败转为通过。[首轮作业、工件和原件摘要](../../../../docs/maintenance/r0-coordinator-ci-2026-12-05.md#首轮证据) · [复跑作业、工件和原件摘要](../../../../docs/maintenance/r0-coordinator-ci-2026-12-05.md#同提交托管复跑)

## 3. 结果处置与交接

- [x] 3.1 按[复跑结果的处置](../../../../docs/maintenance/r0-coordinator-ci-2026-12-05.md#复跑结果的处置)执行实际命中的分支。同断言再现时提交原样定向复验和带时间观测的隔离诊断；其他分支说明证据及剩余缺口。并列保留首轮、复跑和诊断结果，更新维护与发行交接，运行本变更和全仓严格校验。

同提交复跑通过，首轮原因未定。定向时序诊断未触发。结果已纳入[维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md)和[发行交接](../../../../docs/maintenance/r5-mapper-4604-public-handoff.md#两仓交付与公开发行的顺序)，定向严格校验通过，全仓严格校验 20/20。
