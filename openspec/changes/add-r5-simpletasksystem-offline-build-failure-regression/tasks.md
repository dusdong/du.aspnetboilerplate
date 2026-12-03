# Tasks

## 1. 从命令入口复验两种失败

- [x] 1.1 在 `eng/tests/test_r5_simpletasksystem_build.py` 中建立隔离的本地 Git 夹具，从未初始化 Samples 的临时主仓启动实际脚本。断言共享输入失败、两个项目均未执行、没有还原或构建调用，进程退出 `1`。
- [x] 1.2 在第二例中提供可导出的本地 Samples 提交，使用离线 dotnet 替身只让 Web.Host 的 Release 构建失败。核对子命令退出码、Host 产物检查未执行、Migrator 实际调用还原与构建且通过产物检查，以及整个进程退出 `1`。
- [x] 1.3 在主仓样例验证页加入前置条件、两种预期结果和定向命令。从普通克隆运行 `python3 -E -S -B -m unittest discover -s eng/tests -p 'test_r5_simpletasksystem_build.py' -v`，确认两例均实际执行并通过，记录环境与结果。注明离线夹具和公开包手动构建各自验证的内容。

## 2. 核对主仓维护回归

- [x] 2.1 从普通克隆运行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py`。在全套输出中逐名核对两个新增用例均执行通过，记录 CONF-01、全套的实际计数与退出码。以一次隔离的对照验证漏跑 Migrator 或错误返回成功会被新增断言检出，随后用正式版本核对通过结果。

## Workflow follow-up

- 四项通过后，同步增量要求到稳定规范，归档并更新文档链接，执行全仓及历史归档严格校验。经授权交付主仓时，核对推送提交的维护工具 CI 回执。
