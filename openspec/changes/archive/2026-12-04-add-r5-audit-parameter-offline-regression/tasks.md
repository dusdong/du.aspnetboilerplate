# Tasks

## 1. Samples 离线回归

- [x] 1.1 用随仓合成数据构造完整回执，通过 `verify_audit_parameters.verify` 核对两个标记、两个 ID、归属、全文与截断结果。用同一函数为缺一行、等长错文、错误用户或租户各加一个独立具名用例，逐例断言具体拒绝原因。
- [x] 1.2 在双库 README 写明普通 Samples 克隆的定向 unittest 命令。在只用跟踪文件和 Python 标准库的环境运行，确认四例各执行一次、无跳过、全部通过且进程退出零，留存逐例输出。

## 2. 主仓接入

- [x] 2.1 按授权交付并核对登记远端 Samples 提交和主仓 gitlink，在样例页与维护计划登记四例回执和复跑命令，并链接既有 SQL 实测。

## Workflow follow-up

- 四个离线用例验收后同步 `maintenance-baseline`、归档并严格校验。
