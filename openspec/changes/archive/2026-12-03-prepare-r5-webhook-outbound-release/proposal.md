# Proposal

## Why

R5 Webhook 回补已交付到框架提交 `4ee958b9`，冻结预发件已有固定模板、实际通知和受保护回退的回执。把补丁交给发布者前，需要明确单包升级能否取得完整保护，核对派生包来源与符号，并用最终待发实物重新验收。 [回补指南与证据](../../../../docs/maintenance/r5-webhook-outbound-protection.md) · [回补归档](../2026-12-02-backport-r5-webhook-outbound-protection/tasks.md)

## What Changes

1. 以公开 `v10.5.3` 的签后包和实际依赖图为基线，实测只升级核心、只升级 ASP.NET Core、成对引用和固定模板整组。确定支持的安装与升级方式、正式版号和各目标依赖契约。
2. 核定两个源码包的生产提交，以及六个依赖派生包的签后原件、载荷、许可和 PDB。明确派生包沿用公开符号或制备同版符号归档的适用条件和证据。
3. 制备八个主包，核验五个公开沿用包，冻结同批上传输入、逐项 SHA-256、独立的清单摘要和可移交原件。
4. 从冻结实物验证两个运行时的 Web.Host 与 Migrator、默认 Webhook 正常交付、拒绝零交付、#7223、SQL Server 新装和同库升级、带保护的公开回退，并复验 InterceptionDemo 十项既有场景和原版对照。
5. 为正式入口补齐现有 Python 集成入口可发现的轻量工具回归，按实测分别声明 macOS 原生、Linux 容器及可用时的 Windows 范围。
6. 用本地隔离发布替身演练逐件放行、异常和续作。交付普通克隆的安装、升级、定制传输、内网订阅迁移、回退和证据指南。批次终态为本地待发。真实 OIDC 登录、发布权限变更、公开 tag、上传、签后复验、发行后审查及部署分别由后续授权推进。

## Capabilities

### New Capabilities

### Modified Capabilities

- `release-candidate-verification`：Webhook 正式依赖契约、源码与派生载荷和符号、冻结清单、本地发布演练及交接。
- `template-maintenance-package-consumption`：同一正式冻结批次的四入口、正常业务和双保护回退。
- `core-package-consumption`：InterceptionDemo 从独立冻结源精确引用正式候选并复验原版对照。
- `maintenance-baseline`：现有持续验证入口可发现、运行并判定正式批次工具回归。

## Impact

- 主仓负责正式制备入口、消费与本地演练工具、回归和消费者指南。框架子仓涉及 `Du.Abp` 与 `Du.Abp.AspNetCore` 正式制备输入。其余六个新包以相应公开签后包为二进制来源，五个沿用包使用公开原件。包清单及各目标基线见[冻结候选矩阵](../../../../docs/maintenance/r5-webhook-candidate-matrix.json)。
- 消费输入为模板 `2e953687` 与 Samples `3cf1c6be` 的 InterceptionDemo。源模板和样例对照使用固定 Git 对象，测试引用变更落在隔离副本。支持范围以实际记录的目标、入口、平台、包源和配置为准。
- 正式版号、正式制备提交及依赖边待第一、二工作包核定。外部发布按[公开发行规范](../../../specs/public-package-release/spec.md)另行推进。

## 2026-12-03 接续说明

本地制备 17/17 已完成，四份稳定规范已同步，制备变更已归档。冻结的 `10.5.4` 处于本地待发。主仓交付及回读由公开发行计划的第一包登记，后续按独立授权推进 [`publish-r5-webhook-outbound-release`](../2026-12-03-publish-r5-webhook-outbound-release/proposal.md)。Samples 公开包采用由[样例采用计划](../2026-12-03-adopt-r5-webhook-packages-in-samples/proposal.md)接续。 [冻结批次与交接](../../../../docs/maintenance/r5-webhook-stable-handoff.md)
