# Spec Delta

## ADDED Requirements

### Requirement: 双租户原件重放入口核对当前主仓固定的 Samples

独立运行双租户原件重放入口时，命令 SHALL 在首次业务核验前确认实际 Samples HEAD 等于当前主仓 HEAD 记录的 gitlink，分别报告期望提交、实际提交和原件的历史取证提交。

#### Scenario: 固定核验器可重放历史提交的原件

- **WHEN** 13 份归档文件完整，Samples HEAD 与当前主仓 gitlink 一致，且取证提交与核验器提交不同
- **THEN** 入口报告各提交，继续核对四笔完整报告和既有错归属诊断，两项均符合归档时总命令退出 0

#### Scenario: 错版本核验器在业务核验前被识别

- **WHEN** 同一主仓、同一套完整原件，实际检出的 Samples 改为另一个可读取这些回执的提交
- **THEN** 直接运行正式入口退出 1，诊断列出期望 gitlink 与实际 Samples HEAD，正常和错归属两次业务核验均未执行
