# Proposal

## Why

CONF-01 已在旧版公开构建的登录后业务请求中观测到 Bearer。AUTH-01 要验证调用方与存储均提供认证值时接收端得到哪个值，并查清兼容清单中“业务主动设置的头”适用于哪些输入。[已有现场记录](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#conf-01-随身份变化加载用户配置) · [Angular 验收清单](../../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)

## What Changes

- 对公开锁与封存双包分别运行 Angular HttpClient 消费夹具，核对无认证头、按需补入 Bearer、保留业务 Bearer，以及一个固定的非 Bearer 业务头在有无存储令牌时的行为。
- 在固定公开模板上登录 `Default` 租户，本轮新做一次面向唯一目标的只读 Users 筛选，验证该业务请求实际携带 Bearer 并取得预期结果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加固定 Angular 消费者对正常请求认证头来源与优先级的验收。

## Impact

基线为主仓 `b91c7ff`、模板 `870828ac`、Angular `19.2.1`、`abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0` 与公开 R5 Host。主仓维护夹具、判定及指南，本轮规划沿用既有包、模板与成功响应。401 和令牌刷新归入现有 AUTH-02。[双包消费基线](../../../../docs/maintenance/r5-angular19-package-pair.md)
