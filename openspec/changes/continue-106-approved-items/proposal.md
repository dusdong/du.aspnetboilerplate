## Why

核准范围限原批第 10–12 件。旧例外只读者要求整账恰有九件，追加本次意向后无法再作前置检查。原登录动作丢弃了签发响应的到期时点，两种角色的实际处置仍不可由上传结果推断。

## What Changes

- 对照[历史准入决定](../archive/2026-12-28-gate-release-on-item-acceptance/design.md)按批准时点重放第 9 件，独立验当前两账及追加部分。旧读者、旧证据不变。
- 仅对这三件接入同次签发的期限、可信取证与届期判断。原实测结果不变，缺来源、冲突、未决或超范围均停。

## Capabilities

### Modified Capabilities

- `public-package-release` 涵盖预检、审批、提交、既有工作流和验收。

## Impact

仅发行仓。原批 Du.Abp.HangFire.AspNetCore 0.2.0 符号及 Du.Abp.MailKit 0.2.0 主符，复用原签后消费要求。无子模块、目标框架、传递依赖和使用方改动。默认仍为 v10.5.4，不含线上试点、派发或上传。
