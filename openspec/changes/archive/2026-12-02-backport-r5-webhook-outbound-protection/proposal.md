# R5 Webhook 出站保护回补提案

## Why

2026-12-02 的公开 `v10.5.3` 审查确认，`Du.Abp 10.5.1` 的默认发送器和 `Du.Abp.AspNetCore 10.5.2` 的具名客户端均缺少 #7221 所对应的出站保护。框架应默认只向策略允许的公开目标交付 Webhook，并保留既有正常通知和已发布的 #7223 应用视图保护。[公开审查及责任分工](../../../../docs/maintenance/r5-public-patch-review.md#2026-12-02-公开应用视图保护版审查)

## What Changes

- 回补经典框架核心发送器和 ASP.NET Core 具名客户端的默认出站保护。策略拒绝时无通知交付，按既有失败契约记录尝试。允许的正常通知保留请求内容、签名、头、结果和租户语义。
- **BREAKING（默认发送范围）** 依赖默认传输访问内网接收方的应用需要迁移。指明自定义客户端、处理程序、发送器和代理的责任边界。新增公共配置或放宽默认策略须另行决定。
- 用公开签后包、四张还原原图和固定模板引用核定最小本地候选。规划基线为两个源码回补包、六个仅调整依赖的候选包和五个沿用签后包。用两代 Host 与 Migrator 的实包消费确认闭包。
- 用维护方控制的接收端验证真实 Webhook 正常交付及策略拒绝，保留固定模板的正常业务、新库安装、同库接续和回退。回退到公开 `v10.5.3` 时仍须实际启用宿主视图保护和独立出站保护。

## Capabilities

### New Capabilities

### Modified Capabilities

- `core-package-consumption` 增加两条框架发送路径的默认出站契约及既有扩展兼容要求。
- `template-maintenance-package-consumption` 增加最小候选闭包与实际消费、候选 Webhook 交付及公开回退的专项要求。

## Impact

框架基点为 `aspnetboilerplate/dev@7d9a9d88`，公开对照为 `v10.5.3` 解引用 `791a6d46`。固定 `module-zero-core-template@2e953687` 的 Angular、SQL Server、`net9.0` 与 `net10.0` 四入口用于候选验收，`net9.0` 用于存量接续。固定模板只有相关迁移定义，实际通知可由 `aspnetboilerplate-samples@3cf1c6be` 的维护方消费项目补足。

保留 `Abp` / `Abp.*` 的程序集、命名空间和既有公开接口。AUTH-02 与 ERROR-01 沿各自活动变更推进。新归档的身份为本地候选，正式版本、tag、公开发布与签后复验由独立发行授权决定。
