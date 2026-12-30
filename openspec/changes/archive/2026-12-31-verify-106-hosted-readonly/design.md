## Context

2026-12-29 撤回专用只读工作流。原方案仅作[历史对照](https://github.com/dusdong/du.aspnetboilerplate/blob/b74063cb5f332907d73cb7897926d9ea941260e5/openspec/changes/verify-106-hosted-readonly/design.md)，[隔离记录](tasks.md)不作为现场条件。

## Decisions

移除本地专用只读工作流、独立观察、入口和相关测试。未变更远端分支、规则和原发布工作流。保留三件共用的登录身份、运行状态和日志核验。另行实现不具上传能力的诊断后，按本件实际登录和执行提交验证。

## Risks / Trade-offs

后续工作统一见[最小恢复方案](../2026-12-31-recover-106-unsent-item-10/design.md#2-第-10-件最低恢复条件)。未验证的事实仍须补证，不能据此放行。
