# Spec Delta

## ADDED Requirements

### Requirement: 主仓 CI 按事件提交的 Samples gitlink 运行双库离线回归

主仓 SHALL 提供手动及 `main` 更新 Samples gitlink 两种托管入口。作业 SHALL 核对事件 SHA、实际主仓 SHA、该树的 gitlink 和实际 Samples SHA，并分组报告双库样例中 DB-05 四例、DB-07 三例的名称、结果及命令退出状态。

#### Scenario: 手动运行固定版本

- **WHEN** 维护者选择含该工作流及离线入口的主仓版本手动触发作业
- **THEN** 作业检出事件指定的主仓提交及其固定的 Samples，运行两条随仓命令，日志可定位本次运行和两端实际输入

#### Scenario: 接入新 gitlink 自动运行

- **WHEN** 推送到主仓 `main` 的变更更新了 `aspnetboilerplate-samples` gitlink
- **THEN** CI 自动对新主仓提交所固定的 Samples 运行两组用例，按实测登记 DB-05 和 DB-07 各自结果，两组全部执行并通过时作业成功

#### Scenario: 输入或任一组回归未通过

- **WHEN** 固定提交取件失败、身份不符，或任一组命令退出非零、约定用例缺失或跳过
- **THEN** 作业失败，日志区分输入错误与具体测试组的失败，标明已执行的结果及未执行项
