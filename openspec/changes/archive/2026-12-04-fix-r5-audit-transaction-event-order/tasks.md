# Tasks

## 1. Samples 核验与离线回归

- [x] 1.1 在 `verify_call` 检查同次调用的事务内读数早于唯一终态。在 `test_audit_rollback.py` 增加设计列出的成功、回滚倒序两例，确认拒绝原因指向标记和倒序事件。沿用原四例，并用夹有其他运行记录的正例核对报告。
- [x] 1.2 在 Samples README 登记六例命令，用普通克隆从样例根目录复跑。用正式 CLI 重放单租户原件及双租户四笔原件，完整输出与各自归档结果相符。分别在副本只对调成功、回滚的两条观测，核对两次 CLI 均退出 1，记录输入及具体诊断。

## 2. 交接受验提交

- [x] 2.1 按授权交付 Samples，从登记远端取得同一提交并复跑六例，记录用例名、提交和退出码。将可重放的证据写入主仓样例页，与 B 的同一主仓接入提交核对 gitlink。

## Workflow follow-up

- 与 B 的接入结果一同复核 A 的 gitlink，归档时同步终态要求，更新维护计划和活动变更链接。

## 验收记录

登记远端 Samples 六例通过。单租户两笔和双租户四笔均与归档报告相同，原字节只对调两行的成功和回滚副本各退出 1。 主仓 `4a8f16faddbe6db1ec3e341b4e6dfc617f77c8d5` 接入 Samples `8c6cef4dde0174f580fb19c02327c23bafcfffa5`，两仓已从登记远端回读。[复跑命令与证据](../../../../docs/validation/samples.md#审计事件顺序十七例与原件重放) · [真实推送作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47266596821/job/144818616190)
