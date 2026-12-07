# 经典 ASP.NET Boilerplate 阶段回顾 · 2026-12-07

**建议继续 R5 维护。** 从首次引入六个子仓到公开发行，项目已走通保留旧应用程序集身份、从公开源安装、升级既有业务库和按恢复点读回数据的路径。R0–R4 可按各自验收范围结项。下一项最有价值的现场工作是验证一个真实采用方的升级和恢复。消费图报告的包数校验已有本地验证的修复候选。现有证据支持保留六仓分工及公开包组合，R6 仍按具体采用需求独立决策。[问题清单与验收条件](r0-r5-review-findings-2026-12-07.md)

## 审查取样

范围从主仓首提交 `ab30b672`（11 月 24 日）到 `473deac0`（12 月 7 日），共 195 个可达提交。本轮抽查每个阶段的交付入口、六个子仓的固定提交和四条实现路径。发行事实取自标签、包及其清单，历史运行结论取自当次记录，本轮实跑单列在下表。审查开始时已有五份未提交的 R5 文档改动，作为工作稿阅读。[首提交](https://github.com/dusdong/du.aspnetboilerplate/commit/ab30b672dcc5046fd2a43ba6c555ba3169cb6956) · [审查终点](https://github.com/dusdong/du.aspnetboilerplate/commit/473deac0eb86992de5c435d417c306a53a283f4d)

| 阶段 | 当时解决的问题 | 可复核的交付 |
| --- | --- | --- |
| R0 | 原版在什么输入上工作 | 固定上游、程序集、初始五包闭包、构建环境及原版行为，保留历史跳过项。[基线清单](release-baseline.json) |
| R1 | 既有查询行为能否延续到新运行时 | 主仓 `9964e31` 接入查询过滤修复，`7f969af` 接入 .NET 10 迁移。两次验收分别登记版本和 Provider。[查询过滤验收](r1-efcore-query-filter.md) · [运行时迁移](r1-dotnet10-runtime-migration.md) |
| R2–R3 | 外部应用能否只用制出的包组合运行 | R2 验证核心包身份与精确依赖，R3 扩展至 Web.Host、Module Zero、映射和模板。模板换包与升框架分别验收。[核心消费](r2-core-package-consumption.md) · [Web.Host](r3-web-host-baseline.md) · [模板升级](r3-template-net10-upgrade.md) |
| R4 | 干净消费者能否从公开源安装 | `v10.5.1` 首发 13 个主包及配套符号，留下安装命令、包清单和数据库实跑入口。[发行候选验收](r4-release-candidate.md) · [公开安装](r4-public-install.md) |
| R5 | 如何修复已发版本并保护存量业务 | `v10.5.2` 修正映射，`v10.5.3` 加入应用视图保护，`v10.5.4` 加入 Webhook 默认出站保护，`v10.5.5` 单发引擎。12 月 7 日 GitHub 仍将 `v10.5.4` 标作 Latest。[历次发行验收](r5-public-release.md) · [公开发行列表](https://github.com/dusdong/du.aspnetboilerplate/releases) |

## 架构与兼容契约

主仓负责选择可搭配的提交与包，源码和组件测试归各子仓，模板与 Samples 提供应用侧对照。用 `git ls-tree <提交或标签>` 读取下表，六个终点提交另经 GitHub Git 对象接口逐一读回。版本行表示协调仓选中的输入。具体发布了哪些包，可查对应发行清单。[子仓来源](../../.gitmodules) · [维护基线规范](../../openspec/specs/maintenance-baseline/spec.md)

| 主仓输入 | 框架 | 引擎 | Collection | Angular 模块 | 模板 | Samples |
| --- | --- | --- | --- | --- | --- | --- |
| 首提交 `ab30b672` | `6c4580c5` | `79d10dee` | `5301edbc` | `24adbe22` | `2e953687` | `e53d6089` |
| 首发 `5758c818` | `bed57726` | `f646d492` | `306b49d7` | `24adbe22` | `2e953687` | `e53d6089` |
| 完整框架 `77727703` | `4ee958b9` | `54f6277a` | `d22aaf58` | `24adbe22` | `870828ac` | `3cf1c6be` |
| 独立引擎 `dbde3ccc` 及审查终点 `473deac0` | `4ee958b9` | `c83883c9` | `d22aaf58` | `24adbe22` | `91dffff6` | `ca9eb2e9` |

旧应用引用的 `Abp.*` 命名空间、程序集名和公共类型是兼容契约。`Du.*` 标识维护包。一个可直接观察的例子是引擎升级后仍加载 `AutoMapper, Version=14.0.0.0`，DLL 摘要随修复变化。完整框架清单中，适配器 `10.5.4` 精确依赖引擎 `[14.0.1]` 和 Collection `[11.0.1]`，Collection 也精确依赖引擎 `[14.0.1]`。直接引擎消费者有单独升级路径。已装适配器者继续使用对应闭包。[程序集与映射兼容](../compatibility/automapper.md) · [签后精确依赖](r5-webhook-public-evidence/package-evidence.json) · [下游发行范围](r5-mapper-4604-release-scope.md)

Angular 也要按实际消费身份判断。首提交和审查终点固定的模块相同，R0 的 Angular 19 兼容参考另指 `afbd23ea`。已交付的公开重建使用 Angular `19.2.1`、`abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`，1,193 个产物与冻结基线一致。该结果覆盖构建可重复性。浏览器的并发刷新和错误恢复各有单独的行为证据。[基线中的组件与参考](release-baseline.json) · [重建实物](r5-public-angular-rebuild.md) · [浏览器活动任务](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md)

## 四条实现路径

| 路径 | 从实现到消费者 | 本轮结果及边界 |
| --- | --- | --- |
| R1 的 EF Core 查询过滤 | 选项扩展装饰 EF 服务，保留 Provider 的缓存键。开关和自定义服务的行为在框架测试中有独立断言。原 R1 验收固定 .NET 9 与 SQLite。[选项扩展](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/src/Abp.EntityFrameworkCore/EntityFrameworkCore/AbpDbContextOptionsExtension.cs) · [缓存键](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/src/Abp.EntityFrameworkCore/EntityFrameworkCore/AbpCompiledQueryCacheKeyGenerator.cs) | 在完整框架固定的 `4ee958b9` 源码检出，用 SDK `10.0.404` 编译并运行 SQLite 定向测试，13 通过，0 失败，0 跳过。含普通查询、同步与异步编译查询、开关及自定义服务。其他 Provider 按其独立验收判断。[测试源码](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/test/Abp.EntityFrameworkCore.Tests/Tests/CompiledQueryFilter_Tests.cs) |
| 完整框架的 Webhook | 核心默认发送器和 ASP.NET Core 命名客户端是两个入口。发行时用核心和模板核对了允许投递、正文签名及投递记录，并用隔离租户验证订阅路径。[默认发送器](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/src/Abp/Webhooks/DefaultWebhookSender.cs) · [宿主发送器](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/src/Abp.AspNetCore/AspNetCore/Webhook/AspNetCoreWebhookSender.cs) · [历史业务验收](r5-public-release.md#隔离租户订阅验收) | 按同一发行清单逐包核对，13 个签后主包、6 个派生原件和 10 份 PDB 取得成功回执。两次整批下载出现网络错误，按包合并成功回执。业务投递和租户数据沿用 12 月 3 日的实跑。[复验命令和清单](r5-webhook-public-evidence/README.md) |
| 独立引擎的升级与回退 | `ContextMap` 在可空源表达式与原泛型参数相符时取值，沿用外层空值处理。直接消费者加载公开包，写入和读回同一订单。[表达式实现](https://github.com/dusdong/AutoMapper/blob/c83883c944a898cbaca4a86f1da5a9312dbadddf/src/AutoMapper/Execution/ExpressionBuilder.cs) · [组件回归](https://github.com/dusdong/AutoMapper/blob/c83883c944a898cbaca4a86f1da5a9312dbadddf/src/UnitTests/Bug/MapAtRuntime/RuntimeNullableMemberMapping.cs) | 三段复验通过。`14.0.1` 的新配置在构造时报告预期异常，`14.0.2` 的同一 Mapper 对 `"1"` 和 `null` 得到 `1` 和 `null`。还原完整旧闭包后，原配置读回订单 4604，数量为 2，状态为 `dispatch-confirmed`。[公开包三段命令](r5-mapper-4604-release-notes.md#独立复跑公开包) |
| 业务库升级、中断与恢复 | SimpleTaskSystem 保留 .NET 8／ABP 9.1.0 源端，用 `R5Sample` 构建目标 Host 和 Migrator。历史实跑在同库保留 28 条迁移并追加第 29 条，也将升级前备份恢复到独立库。[Host 依赖](https://github.com/dusdong/aspnetboilerplate-samples/blob/ca9eb2e994be69e8c059b85204e5412cf28227be/SimpleTaskSystem/aspnet-core/src/SimpleTaskSystem.Web.Host/SimpleTaskSystem.Web.Host.csproj) · [样例与 SQL 读回](../validation/samples.md#simpletasksystem-r5-公开包采用) | 从仓内原件重放创建落库后的中断，核对前批 18 件、本批 21 件。待办为 2 → 1 → 0 → 0，全程一次更新、一次创建，重启后零写尝试。另跑 10 个反例，均按预期拒绝。本轮未连接业务库。截至该次回顾，现场仅完成准备清单。12 月 7 日稍后完成的自维护隔离迁移另见现场回执。[重放实现](../../eng/replay_r5_restore.py) · [归档现场任务](../../openspec/changes/archive/2026-12-07-verify-r5-site-runtime-migration/tasks.md) |

## 文档、规范与维护成本

`473deac0` 中有 15 份稳定规范、121 个含任务表的归档、3 个活动变更、74 篇直接位于 `docs/maintenance/` 的 Markdown 和 10 个主仓工作流。全仓严格校验覆盖 15 份稳定规范和 3 个活动变更，18/18 通过。归档保留它所验收的版本。在该提交的记录中，现场迁移为 1/5、AUTH-02 为 2/4、冻结 ERROR-01 为 4/5。后续 Samples 现场迁移结果见[Samples 现场回执](r5-site-runtime-migration.md)。本次用总计划标明 R0 工作流观察的日期，并从文档首页增加阶段回顾入口。[总计划](du-abp-maintenance-plan.md) · [稳定规范](../../openspec/specs/) · [活动与归档](../../openspec/changes/)

GitHub 回读 `473deac0` 的三项推送作业均于首次尝试成功。维护工具全套 448 例，用时 113 秒。R5 匿名回归 54 例，用时 7 秒。R0 固定基线 12 个阶段，用时 151 秒，其中 .NET 测试 1,313 通过、2 项历史跳过。三项并行，这是一轮作业耗时样本。维护工具的 5 项消费图和 13 项快照测试已计入 448。R0 数字属于冻结输入。现有数据支持保留这三项检查。单人维护更值得先解决的问题是读者能否快速找到对应版本的决定，以及接手者能否取得重算所需的原件。[维护工具作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037171/job/146289212138) · [R5 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037161/job/146289212166) · [R0 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037123/job/146289212164)

在历史消费图审查中，69 件材料与独立摘要一致，重算 30 个图引用、1,799 个包引用，与已有报告逐字节相同。审查版本 `473deac0` 在清单包数写错时仍把报告标为“完整”。原始 30 个图引用的登记计数均正确。修复候选重算原件后报告逐字节一致，用错误登记值的副本复跑时退出 `1`。八个已验入口沿用无需补丁的决定，两版适配器仍待取得指定宿主的严格还原证据。[工具问题及最小复算](r0-r5-review-findings-2026-12-07.md#消费图报告会接受错误的包数) · [逐入口判断](r5-public-patch-review.md)

## 复核入口

从经典框架子仓的 `4ee958b9` 检出运行第一条。在主仓 `473deac0` 的根目录运行其余三条。引擎三段验证以 `v10.5.5` 的脚本为准，Webhook 使用 `v10.5.4` 的工具依赖和发行清单。本轮结果摘要保留了签后包身份、TRX 统计、逐图计数和重放结果，便于对照。[本轮机器可读回执](../validation/r0-r5-review-2026-12-07.json) · [引擎复验入口](r5-mapper-4604-release-notes.md#独立复跑公开包) · [Webhook 复验入口](r5-webhook-public-evidence/README.md)

```sh
dotnet test test/Abp.EntityFrameworkCore.Tests/Abp.EntityFrameworkCore.Tests.csproj -c Release \
  --filter 'FullyQualifiedName~CompiledQueryFilter' -p:GeneratePackageOnBuild=false

python3 -E -S -B eng/replay_r5_restore.py handoff
python3 -E -S -B eng/check_r5_restore_counterexamples.py
python3 -I -B eng/replay_r5_adapter_receipts.py --target-host
```

本轮的 TRX、引擎三段报告、成功下载回执、两轮下载日志、原图与单字段改动的输出及其余离线回执留在验证机的 `.git/r0-r5-review-20261207/`。在该目录运行 `shasum -a 256 -c SHA256SUMS` 可核对 33 件文件。清单 SHA-256 为 `891ecd9c8c321cc3d87ef7ba60c4ea4ecb4146b6454d6fe7f72a48e2fd5d5fff`。普通克隆内可直接取得上方的机器可读摘要。
