# Spec Delta

## ADDED Requirements

### Requirement: 创建后中断的公开离线回执可从冻结原件复算

普通克隆及主仓离线 CI 的第六项 SHALL 将第三批公开回执 `offline-acceptance.json` 的完整 `result` 与同次独立重放输出逐字段核对，并保留对现场汇总 `acceptance.json` 的核验。

#### Scenario: 当前检出复验历史回执

- **WHEN** 普通克隆在含公开回执的受验提交，使用该提交的 gitlink 所固定的 Samples 重放冻结输入
- **THEN** 在两份汇总均与各自可复算内容一致时，正式入口退出 0，输出原有重放结果。公开回执保留采集提交 `70226ad` 的历史身份，CI 分别报告本次事件提交、主仓 HEAD、gitlink 和 Samples HEAD

#### Scenario: 只改公开回执中的第三段写尝试

- **WHEN** 保留冻结原件及现场汇总，只将公开回执副本的 `result.ordinaryClone.resumeAttempts` 从 0 改为 1
- **THEN** 正式入口退出 1，标准输出为空。诊断点名 `offline-acceptance.json`、字段路径、重算值 0 和归档值 1

#### Scenario: 无法取得完整的公开结果

- **WHEN** 公开回执缺失，或其 `result` 缺字段、多字段、值或 JSON 类型与重放结果不符
- **THEN** 核验失败，指出缺失的文件或存在差异的字段。对象成员顺序及 JSON 排版不影响判定，数组按重放顺序核对

#### Scenario: 第六项沿用同一入口和逐例判定

- **WHEN** 在输入有效的普通克隆、推送或手动作业中运行六项离线检查
- **THEN** 第六项执行公开回执比对，既有七个反例与新增的公开回执错值反例各执行一次并核对预期诊断。在隔离运行中只改错公开回执时，其余五项通过，第六项和最终作业失败；漏跑或意外通过的反例也使最终作业失败
