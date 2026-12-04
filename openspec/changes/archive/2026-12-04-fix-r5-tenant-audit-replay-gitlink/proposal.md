# Proposal

## Why

主仓 `042a6c9` 固定 Samples `8c6cef4d`。在同一主仓改检出 `6ff76c3a` 后，单独运行双租户重放脚本仍能成功。维护者需要从命令退出码判断使用的核验器是否与此次主仓版本匹配。

## What Changes

- 在正式重放入口读取主仓 HEAD 的 Samples gitlink 和子仓实际 HEAD。完整原件通过摘要校验后，先判定提交身份，再调用业务核验器。
- 在普通克隆覆盖匹配和错版本两个组合，保留摘要损坏的独立诊断，并更新本地复跑指南。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-baseline` 新增直接执行双租户重放入口时核对本地主仓固定版本的要求。

## Impact

范围为主仓 `eng/replay_r5_tenant_audit.py`、维护测试与样例复跑文档。输入沿用已归档的 SQL 原件和固定 Samples 核验器。本变更可独立于中文参数实测交付。
