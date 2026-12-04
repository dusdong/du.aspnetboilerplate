# Tasks

A（Samples）与 B（主仓）可并行。二者约定复用现有七例命令及 JSON 输出。C 使用同时包含 A、B 的主仓候选及其 gitlink。

## 1. A · Samples 七例完整性

- [x] 1.1 在 `SimpleTaskSystem/validation/check_query_receipts.py` 逐名核对实际完成次数，沿用每例现有诊断和正式报告比较。用已有 14 份原件验证摘要全数吻合、两笔报告一致、六个预期拒绝各命中对应诊断，总入口退出 0。
- [x] 1.2 在两份独立副本分别漏掉“错误方法”、以第二次“HTTP 500”替代“错误方法”。保留缺失和重复名称及总入口非零退出回执，在 Samples 指南说明如何识别用例完整和不完整。

## 2. B · 主仓工作流

- [x] 2.1 在 `.github/workflows/verify-r5-db-offline.yml` 增加独立七例步骤，复用固定版本检出和 Python 准备。核对手动事件以及 `main` 对 gitlink、工作流、升级审计原件目录（含摘要）和实际新增主仓入口的路径触发配置。
- [x] 2.2 扩充作业摘要及最终检查，分别记录十九例、双租户重放、查询七例的状态。用定向检查验证公共输入失败时标记未执行、任一业务步骤失败时其他步骤可继续且作业失败；在样例指南标明三项结果的查阅位置。

## 3. C · 共同候选与托管验收

- [x] 3.1 在已初始化固定 Samples 的普通克隆核对主子仓身份，使用托管的同一命令验收七例。在仅损坏一份升级审计原件一个字节的隔离副本，确认在业务重放前点名摘要错误，十九例与双租户重放仍通过，最终检查退出非零。
- [x] 3.2 从登记远端核对受验 Samples 可取得，用 `git ls-tree` 核对主仓候选 gitlink。以实际交付的 `main` 推送取得自动触发回执，核对事件与检出主仓 SHA、gitlink 与 Samples HEAD、14 份摘要、七例逐名结果和另外两项通过。在维护计划及样例指南登记普通克隆结果、托管运行链接与实际提交。

## Workflow follow-up

- 取齐回执后同步稳定规范并归档，复核严格校验和归档后的指南链接。

## 验收记录

2026-12-04，主仓 `e3d71504ea14403d83b976050f42fe01700fd97a` 固定 Samples `0c20b1f7aa8e2a527a2b9bdd46b0b76ce1c81d7b`。普通克隆、真实推送和手动作业均通过三个业务步骤，14 份摘要及七例逐名结果一致。漏项和重复替代各退出 1。隔离副本仅改动一个字节后，查询步骤点名 `http.json` 摘要不符，另两项通过，最终检查退出 1。[指南与原始摘要](../../../../docs/validation/samples.md#simpletasksystem-查询七例托管验收) · [推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47280663309/job/144865184979) · [手动作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47280668340/job/144865207113)
