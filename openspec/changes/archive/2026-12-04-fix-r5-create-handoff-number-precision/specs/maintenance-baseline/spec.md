# Spec Delta

## MODIFIED Requirements

### Requirement: 创建后中断的公开离线回执可从冻结原件复算

普通克隆及主仓离线 CI 的第六项 SHALL 将第三批公开回执 `offline-acceptance.json` 的完整 `result` 与同次独立重放输出逐字段核对，并保留对现场汇总 `acceptance.json` 的核验。核验两份汇总中的 JSON 数字时 SHALL 按其精确数值比较。

#### Scenario: 当前检出复验历史回执

- **WHEN** 普通克隆在含公开回执的受验提交，使用该提交的 gitlink 所固定的 Samples 重放冻结输入
- **THEN** 在两份汇总均与各自可复算内容一致时，正式入口退出 0，输出原有重放结果。公开回执保留采集提交 `70226ad` 的历史身份，CI 分别报告本次事件提交、主仓 HEAD、gitlink 和 Samples HEAD

#### Scenario: 只改公开回执中的第三段写尝试

- **WHEN** 保留冻结原件及现场汇总，只将公开回执副本的 `result.ordinaryClone.resumeAttempts` 从 0 改为 1
- **THEN** 正式入口退出 1，标准输出为空。诊断点名 `offline-acceptance.json`、字段路径、重算值 0 和归档值 1

#### Scenario: 无法取得完整的公开结果

- **WHEN** 公开回执缺失，或其 `result` 缺字段、多字段、值或 JSON 类型与重放结果不符
- **THEN** 核验失败，指出缺失的文件或存在差异的字段。对象成员顺序及 JSON 排版不影响判定，数组按重放顺序核对

#### Scenario: 两份汇总均接受等值数值写法

- **WHEN** 分别在现场汇总和公开回执副本中，将创建提交点的新任务 ID 写为 `2`、`2.0` 或 `2e0`，每次只改一份输入
- **THEN** 六次正式重放均退出 0，标准输出与冻结基线逐字节一致。布尔值替换数值仍按类型差异拒绝

#### Scenario: 精度差异可定位到具体汇总

- **WHEN** 两轮隔离重放分别只将现场汇总或公开回执中该 ID 的原始数字写为 `2.0000000000000001`，冻结原件与另一份汇总完好
- **THEN** 两轮均退出 1，标准输出为空。标准错误分别点名 `acceptance.json ordinaryClone.committedNewId`、`offline-acceptance.json result.ordinaryClone.committedNewId`，并给出重算值 `2` 和归档值 `2.0000000000000001`

#### Scenario: 第六项沿用同一入口和逐例判定

- **WHEN** 在输入有效的普通克隆、推送或手动作业中运行六项离线检查
- **THEN** 第六项执行两份汇总比对，既有八个反例与两个精度反例各执行一次并核对预期诊断。分别只改错其中一份汇总时，其余五项通过，第六项和最终作业失败。漏跑或意外通过的反例也使最终作业失败
