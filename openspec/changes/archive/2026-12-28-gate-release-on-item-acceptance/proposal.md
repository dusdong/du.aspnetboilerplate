# 用单件验收结果约束后续发行

## Why

正式账本可以先于消费和凭据核验达到 `verified`。[现行回放](../../streamline-106-release-approvals/evidence.md#13-怎样续验)依靠操作者在其他入口前停手，而且项目固定的登录动作没有输出逐次到期时间。需要让维护者能查明缺什么，并让程序在前件未关闭时拒绝启动后件。

## What Changes

- 在[单件验收](../../verify-106-component-consumption/proposal.md)之上增加逐运行凭据证据分类。保留现行实测规则，设计有来源的签发期限核验和受限历史例外，均需明确启用依据。详见[决策表](../../../../docs/maintenance/release-credential-evidence.md)。
- 增加只读准入判断，区分账本首阻与首个未关闭件。在下一件预检、底稿及正式提交入口复用判断，锁内重新核对。仅登录的外部手工入口单列覆盖边界。
- 先用第 9–12 件验证主符复用、独立运行和跨组件停止。未覆盖的后续场景须先明确其验收规则。将同一阻断样本交给[新批 P4](../../define-dual-release-paths/tasks.md#p4-新批正式接入准备)做隔离对照。
- 拟在第 9 件[同次只读复核](design.md#同次只读复核)中只做一次普通验收，分别返回原始缺证和独立历史决定。保留原调用、旧汇总的独立重算和全部写前检查。新接口须另核来源后才能接入。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加逐运行证据、关闭决策和后件准入要求，保留既有登录、单件放行、受理、既存登记与修订关联条件。

## Impact

涉及本仓 `eng/stable_106_consume.py`、`stable_106_report.py`、`stable_106_preflight.py` 和 `publish_106_stable.py` 的后续开发。样本为经典框架仓的 HangFire.AspNetCore、MailKit 两对 `0.2.0`，直接受控前置为 `Du.Abp 10.6.0`，消费方为独立 `net10.0` 纯包项目。保持七个子模块、生产与执行指针的分工、包内容和传递依赖。基线须按当次核准的冻结索引及工具复核。

本提案不更换登录动作、不改托管协议、历史回执或正式账本。工作流提供新元数据、接受具体历史例外、真实发行及新批托管均须单独决策。
