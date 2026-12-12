# Proposal

## Why

维护者需要从当前主仓独立运行私有 Zero 模板，摆脱对产品工作树和开发机缓存的依赖。[上轮复验](../../../../docs/maintenance/abpcore-zero-nuget-run.md#zero-1051-独立复验)覆盖了源码构建、包消费夹具和迁移器早退，尚缺同一版本真实 Web.Host 在新库上的登录与授权证据。

## What Changes

- 将模板和 Utilities 的主源分别迁到 GitHub 私仓 `dusdong/abpzero.template`、`dusdong/abpzero.utilities`。模板按维护者决定在 GitHub 建立脱敏新基线，完整历史及旧产品取件路径留在 Forgejo。Utilities 按原提交迁移。
- 主仓继续公开，默认递归检出保留六个公开子模块。维护者在主仓内按需取得两个独立私仓和固定依赖。正式私有 gitlink 与主仓可见性调整留待后续决策。
- 先在模板维护版跑通源码宿主，再接入 Du 包。围绕模板实际用到的五个 AbpCore 工程分配源码，复用经典仓现有实现，优先解决映射适配和设置转换兼容性。首轮无需另建扩展仓。
- 使用实际六层私有包，在无旧框架源码的独立目录复验真实 Web.Host、Migrator、SQL Server 和 Redis。Utilities 单独验证，不成为模板启动前置条件。

## Capabilities

### New Capabilities

- `zero-template-runtime` — 从私有模板独立启动后端，验证数据库、缓存、身份、授权及回退。免费启动模板仍按既有规范验收。

### Modified Capabilities

- `abpcore-module-ownership` — 增加主源交接、可选私仓检出及五个依赖逐项迁入经典仓的条件。
- `zero-binary-consumption` — 增加真实 Host 与 Migrator 的独立包消费、单一程序集提供方和 Utilities 分离验收。

## Impact

首轮面向 macOS ARM64 上的 .NET 10 后端。以模板 `9483371`（ABP 10.5.1）为对照，复用 `17af9f8` 的制包能力，Du 采用已发行的 10.5.4 组合及独立本机候选。实现时冻结实际提交、SDK、包版本、原厂依赖来源和测试环境。详见[设计与基线](design.md)及[开发任务](tasks.md)。

涉及公共子仓 `aspnetboilerplate`、两个私仓和过渡期原 AbpCore。Plastic 等产品保留既有引用。此次不切换生产应用、不迁移公开发行、不发布远端 NuGet，也不调整 10.6 预发布或 Angular 任务。
