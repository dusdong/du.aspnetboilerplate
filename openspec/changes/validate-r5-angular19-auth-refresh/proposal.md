# Proposal

## Why

AUTH-01 验证了成功请求的认证头。页面同时加载多份数据时，若登录状态已过期，消费者还需知道哪些请求会恢复、哪些会向页面报告失败，以及下一次操作能否继续。兼容清单将这条路径列为 AUTH-02。[AUTH-01 实测](../../../docs/maintenance/r5-angular19-request-authorization.md) · [Angular 验收清单](../../../docs/compatibility/angular-ecosystem.md#72-首轮验收用例)

## What Changes

- 在公开锁和封存双包两个 Angular 消费夹具上，通过正常的 HttpClient 入口核对默认配置向调用方交付 HTTP 401，以及接入可选刷新服务后共享一次刷新、恢复各自请求的行为。夹具在订阅外记录观察截止，可检出只有夹具超时的待决请求。
- 对刷新返回 `false` 和 Observable 报错分别验证首轮两个调用方的真实错误，以及同一应用内第三个请求能否独立续期并取得自己的结果。保留首轮待决订阅，核对后续续期期间有无迟到重试。每种包来源分列基线测试执行状态和行为判定，记录偏差，修复候选另行登记。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加 Angular 消费者在登录过期时的请求恢复与错误交付验收。

## Impact

主仓以 `bc8c098` 的验证工具为起点，沿用 Angular `19.2.1`、`abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0` 的公开锁与封存组合。免费模板 `870828ac` 注册了 HTTP 拦截器，模板源码中未见具体的 `RefreshTokenService` 提供者。有刷新服务的结果归属于配置该扩展的包级消费者。AUTH-01 已记录的自定义认证头偏差继续按其原输入追踪。[模板启动入口](../../../module-zero-core-template/angular/src/main.ts) · [刷新服务契约](../../../abp-ng2-module/projects/abp-ng2-module/src/lib/interceptors/refresh-token.service.ts)

真实样例正常任务查询的采集与离线核验已独立归档，样例回执计入该次样例运行的覆盖。[样例续期证据归档提案](../archive/2026-12-01-add-sample-auth-refresh-evidence/proposal.md)
