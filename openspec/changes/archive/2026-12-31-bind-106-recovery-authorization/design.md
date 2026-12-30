## Context

2026-12-29 撤回专用登记与阶段许可。原方案仅作[历史对照](https://github.com/dusdong/du.aspnetboilerplate/blob/b74063cb5f332907d73cb7897926d9ea941260e5/openspec/changes/bind-106-recovery-authorization/design.md)，[隔离记录](tasks.md)不作为现场条件。

## Decisions

移除本地专用登记、计时预算、按阶段消耗及其接入代码。普通发行的既有时限和原账锁保留。保留原件与 Git 历史。怀疑回退或结果不明时，先核对真实运行及发布渠道。禁止用旧登记恢复发送权。

## Risks / Trade-offs

后续工作统一见[最小恢复方案](../2026-12-31-recover-106-unsent-item-10/design.md#2-第-10-件最低恢复条件)。未验证的事实仍须补证，不能据此放行。
