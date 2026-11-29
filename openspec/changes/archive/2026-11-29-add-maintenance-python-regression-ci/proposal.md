# Proposal

## Why

CONF-01 已随 `db01920` 交付，远端 R5 当次执行了 BOOT-01、TENANT-01 和 LANG-01 共 54 项。CONF-01 的 49 项判定测试，以及包含它们的主仓 Python 全套 192 项，当时只有本地回执。维护者需要在后续提交中看见这两个结果。[交付回执](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-github-ci-回执)

## What Changes

- 新增独立的 GitHub Actions 检查，覆盖主仓每次 `main` 推送。以同一次 Git 检出分别执行 CONF-01 定向和主仓 Python 全套，并报告实际执行、跳过及失败情况。
- 交付可在普通克隆运行的相同入口，用反例确认导入失败后全套仍实际执行可运行用例。按各自的推送 SHA 核对实施推送及后续仅更新验收回执文档的独立推送。CONF-01 已有的双侧浏览器与 SQL Server 结论继续引用原始现场报告。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加 CONF-01 定向和主仓 Python 全套提交检查的触发、判定与取证要求。

## Impact

本轮涉及主仓 `eng/tests`、GitHub Actions 和维护指南。输入为主仓普通浅克隆、Python 3.12 标准库和 Git。基线 `60ef394` 已在无子模块的干净浅克隆复跑通过。R0 完整复验、既有 R5 匿名三组和 Chrome for Testing／SQL Server 的现场验收仍各有独立回执。[既有 R5 工作流](../../../../.github/workflows/verify-r5-anonymous.yml) · [正式验收及复跑](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置)
