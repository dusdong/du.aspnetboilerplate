# Spec Delta

## MODIFIED Requirements

### Requirement: 主仓 CI 按事件提交的 Samples gitlink 运行双库离线回归

主仓 SHALL 支持手动运行，并在 `main` 的推送更新 Samples gitlink、双库离线工作流或其逐例判定脚本时自动运行。作业 SHALL 核对事件 SHA、实际主仓 SHA、该树的 gitlink 和实际 Samples SHA，并分组报告双库样例中 DB-05 四例、DB-07 三例的名称、结果及命令退出状态。

#### Scenario: 手动运行固定版本

- **WHEN** 维护者选择含该工作流及离线入口的主仓版本手动触发作业
- **THEN** 作业检出事件指定的主仓提交及其固定的 Samples，运行两条随仓命令，日志可定位本次运行和两端实际输入

#### Scenario: 接入新 gitlink 自动运行

- **WHEN** 推送到主仓 `main` 的变更更新了 `aspnetboilerplate-samples` gitlink
- **THEN** CI 自动对新主仓提交所固定的 Samples 运行两组用例，按实测登记 DB-05 和 DB-07 各自结果，两组全部执行并通过时作业成功

#### Scenario: 输入或任一组回归未通过

- **WHEN** 固定提交取件失败、身份不符，或任一组命令退出非零、约定用例缺失或跳过
- **THEN** 作业失败，日志区分输入错误与具体测试组的失败，标明已执行的结果及未执行项

#### Scenario: 变更主仓判定逻辑时复跑固定样例

- **WHEN** 一次推送到 `main` 的变更涉及 `.github/workflows/verify-r5-db-offline.yml` 或 `eng/r5_db_offline.py`，推送前后 Samples gitlink 相同
- **THEN** 推送自动触发双库作业，日志可核对事件 SHA 与实际主仓 HEAD、gitlink 与实际 Samples HEAD，并分别判定 DB-05 四例及 DB-07 三例

## ADDED Requirements

### Requirement: 普通主仓克隆可复验双库离线判定入口的失败结果

主仓维护回归 SHALL 在无子模块、无验收机原件的普通克隆中调用正式判定入口，分别复验 DB-05 的断言失败、跳过与漏跑，并检查每次 DB-07 仍完整执行。

#### Scenario: DB-05 的断言失败

- **WHEN** DB-05 一个约定用例断言失败，DB-07 三例通过
- **THEN** DB-05 子进程退出 1，总入口标出失败用例并退出 1，DB-07 三个约定标识各报告一次通过、子进程退出 0

#### Scenario: DB-05 子进程成功退出但覆盖不全

- **WHEN** 分别跳过或漏跑 DB-05 一个约定用例，DB-05 子进程各自退出 0
- **THEN** 两轮均报告该标识未按约定通过，总入口各退出 1。每轮 DB-07 三个约定标识各通过一次且子进程退出 0
