# R5 公开应用视图保护版审查设计

## Context

`v10.5.2` 是上轮审查对象，`v10.5.3` 是本轮待核对的公开基线。历史回执覆盖固定模板、macOS ARM64、SDK `10.0.404` 和隔离 SQL Server。两代实测共享框架分别为 `9.0.10`、`10.0.15`。源码、包与符号读回、公开消费及发行收尾各自有回执。[公开发行规范](../../../specs/public-package-release/spec.md) · [v10.5.2 审查归档](../2026-11-27-review-r5-public-patch-baseline/design.md) · [v10.5.3 发行归档](../2026-12-02-publish-r5-aspnetcore-app-view-release/tasks.md#4-公开源消费与发行收尾) · [维护计划](../../../../docs/maintenance/du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## Goals / Non-Goals

沿用[维护审查记录](../../../../docs/maintenance/r5-public-patch-review.md)，待实施时追加独立日期的 `v10.5.3` 审查节，引用原发行、历史证据、完整对照和查询回执。原章节及原 `v10.5.2` 清单按各自输入保留。复用公开资料、原件和现有工具，省去独立台账、凭据和自动化。审查结论只覆盖当轮证据支持的组合。

## Decisions

### 工作包 3 · 固定公开输入

以公开 Release、Git tag 和发布附件互验发行身份。可在普通克隆取得两个 tag 后执行 `git rev-parse 'v10.5.3^{}' 'v10.5.2^{}'`，再用 `git ls-tree <发行提交> -- aspnetboilerplate AutoMapper AutoMapper.Collection` 对账。读回发布 ID、资产摘要、签后包 ID、版本、来源、签名、归档字节与 nuspec 来源。沿用包按上一版的同一签后归档核对，逐条说明源码生产提交或原已验编译来源。符号使用公开附件已登记的路径、摘要及已验回执。符号核验器独立修订和发行文档独立收口均有各自入口。[v10.5.3 Release](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) · [v10.5.3 附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) · [v10.5.2 附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.2/R5-PACKAGE-CHECKSUMS.json)

| 公开身份 | 已登记值，待审查时复核 |
| --- | --- |
| `v10.5.3` Release、附注 tag 对象、解引用提交 | `465909963`、`7a8ada8d12b2bcbdc7f8e3bd968d9deb8bd913f9`、`791a6d46ff82c5de304ff132a396f456f82fd998` |
| `v10.5.3` 校验附件 SHA-256、收尾归档提交 | `f9d7ec13ade1b74d8463b6d179b304c30040507da176258860b5d06948d566e4`、`71dd590ad888c453f87bdc53d234864e897ff4eb` |
| `v10.5.2` Release、附注 tag 对象、解引用提交 | `460000507`、`b08cd8ae03cb47bc6f01fa0a0d0065efc3c78b43`、`cebc3e38a511783092963893bf5ad3161d0f0a19` |
| `v10.5.2` 校验附件 SHA-256 | `be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5` |
| `aspnetboilerplate` gitlink，旧 → 新 | `7933e71f5646d2447af3502ecbea9a3f1aba8184` → `7d9a9d88e491567bc36c7e8d14c5ed930574e69b` |
| `AutoMapper`、`AutoMapper.Collection` gitlink | `54f6277af80783e5d07e896f75df0dcc0c4b4502`、`d22aaf58469d760502864fbb6f575b6505dd8334`，两版相同 |
| 两版固定消费模板提交 | `2e9536872673a7ff1986a19e798c51684d16afe5`。`v10.5.3` 发行树另登记模板 gitlink `870828ac916c8a7e56e320777a904232f9d64aca` |
| 新签后主包 | `Du.Abp.AspNetCore 10.5.2`，SHA-256 `5f252be5452f7e20a416c29d5b52556b87077cea5f276b8b24686b1ab44681d1` |
| 十二个沿用包 | `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`，以及 `Du.Abp`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Castle.Log4Net`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore` 各 `10.5.1`。精确摘要读取两版附件 |

### 工作包 3 · 原图、运行回执和定向补图

发布者原件由 `git rev-parse --absolute-git-dir` 定位。在验收机 Git 目录下，`publish-r5-aspnetcore-app-view-release/package-4/formal.xaXJps3z/` 含 `handoff.md`、`publisher.sh`、`publisher-verified.json`、`acceptance-summary.json` 及校验附件。其 `publisher/r5-app-view-public-build-pzlsu2k0/` 下以 `matrix.json` 定位四份 `<TFM>-<入口>/report.json`。复算矩阵所指报告的 SHA-256，与 `publisher-verified.json` 的 `reportSha256` 对账。各报告登记了 `build-assets.json`、选用资产、模板、TFM、入口、公开源和空缓存，也在 `rawAssets[入口]` 登记原图。旧版四图按上轮原报告及已登记摘要定位。[v10.5.2 原图和报告](../../../../docs/maintenance/r5-public-patch-review.md#四入口的原始还原图) · [v10.5.3 公开消费入口](../../../../docs/maintenance/r5-public-release.md#应用视图保护单包的公开消费)

| 入口 | 相对矩阵目录的原图 | `v10.5.3` 原图 SHA-256 |
| --- | --- | --- |
| `net9.0` Web.Host | `net9.0-Web.Host/raw-assets/Web.Host.project.assets.json` | `4f965a04a7572663b2c65ed3551a95ca01b85d0c27539de87d4c6f8b0b400696` |
| `net9.0` Migrator | `net9.0-Migrator/raw-assets/Migrator.project.assets.json` | `e529bbd9f9b2b0af7985021280ea12c131d5334f235fba7a9998adde87220611` |
| `net10.0` Web.Host | `net10.0-Web.Host/raw-assets/Web.Host.project.assets.json` | `4a0b59b8e8341734fe94e0511b38c6c2ac5b41c4d5af04218af27caed1d2419b` |
| `net10.0` Migrator | `net10.0-Migrator/raw-assets/Migrator.project.assets.json` | `1c94353a3481846846211ed95313d8b9e532ce52b5bd7f0510ca10c5a7df618a` |

公布维护包和全闭包的两层对照。按 `project.frameworks[TFM].dependencies` 判定入口直接依赖，以 `targets[TFM]` 及实际 RID 目标还原解析版本、项目和包边、声明区间及引入路径。比较新增、移除、改版、改边和资产变化，分别标记应用、构建工具、引用包及共享框架。包 ID 忽略大小写，版本和资产按实际值对齐。按原有 `assets-inventory.json`、`*-output.json` 及 `build-assets.json` 比对编译、分析器和 Release 输出。用签后主包对应目标成员核对 Web.Host 实载 DLL。取 `publisher/r5-app-view-public-install-qliv3w6z/` 和 `publisher/r5-app-view-public-upgrade-9zu2qh0h/` 的原 `report.json` 和 `*-loaded.json`，经 `publisher-verified.json` 的报告摘要与运行 ID 核对两代两入口进程，记录三项 Web 组件在两代 Migrator 的包图、输出及进程核验。按固定组合引用已验正常视图、迁移、业务和恢复点范围。[选用资产入口](../../../../eng/r3_web_host.py) · [输出和实际加载核验](../../../../eng/r4_template_assets.py) · [发布者四入口构建](../../../../eng/r5_app_view_consumer.py)

缺原件时只补受影响的版本、TFM、入口。若验收机原输入齐备，沿各自发行的原构建入口找回图或重跑，保留新输出的身份。普通克隆可从公开附件回读基线及签后包，从 [固定模板归档](https://codeload.github.com/dusdong/module-zero-core-template/tar.gz/2e9536872673a7ff1986a19e798c51684d16afe5) 解包到独立临时目录，使用 SDK `10.0.404` 和[公开指南的引用及冷还原步骤](../../../../docs/maintenance/r5-public-install.md#取得模板并固定引用)补图。保持 Core、Web.Core、Web.Host、Migrator 的维护包引用映射，其中第一个版本的 Web.Core 使用 `Du.Abp.AspNetCore [10.5.1]`，第二个使用 `[10.5.2]`。对 `net9.0` 维持六个工程原 TFM 和指南所列 Microsoft 直接引用的 `9.0.5`，对 `net10.0` 使用指南的 `net10.0` 与 `10.0.15`。按[公开还原命令](../../../../docs/maintenance/r5-public-install.md#仅从-nugetorg-还原并构建)以对应工程、独立空缓存、单一 nuget.org 源运行 `dotnet restore`，保存入口和相关项目的 `obj/project.assets.json` 以及命令、输入提交、缓存及归档来源和摘要。资产确需验证时沿同节执行 Release build。补图以自身实际解析值支撑包图判断，原历史进程和业务证据仍按原回执归属。断档或当前公开源解析差异进入审查记录。

### 工作包 4 · 逐来源接续

北京时间 2026-12-01 18:16 记录保留如下六个起点。逐分支比较已记录起点和实际终点，逐仓读完相关提交、发行、标签及仓库公告；遇历史改写或分页缺口，记录分支及查询状态。重新看 #7223 在本版生产源码、签后包与实载 DLL 的对应关系，并复查 AutoMapper #4604、#4607／#4567、#4605、#4655 的原条件，即使相关分支无前移。[18:16 原记录](../../../../docs/maintenance/r5-public-patch-review.md#1816-增量复核) · [原上游事项与条件](../../../../docs/maintenance/r5-public-patch-review.md#三仓六分支与上轮未决项)

| 公开上游分支 | 18:16 完整 SHA |
| --- | --- |
| `aspnetboilerplate/aspnetboilerplate master` | `6c4580c5e7ea41154696c071a53fd200059a768b` |
| `aspnetboilerplate/aspnetboilerplate dev` | `a03ffc894799715ac87ef42140ec9014084c7dee` |
| `LuckyPennySoftware/AutoMapper release/15.x` | `c73acdd92eb1b57a4a152ed678bea68321aac895` |
| `LuckyPennySoftware/AutoMapper release/16.x` | `c121622bb1644728ea50e8f35ff1488145db187a` |
| `LuckyPennySoftware/AutoMapper main` | `586532c663fb48393f38b35664b3f446fa455c42` |
| `AutoMapper/AutoMapper.Collection master` | `5301edbc689a9696bdd7c396452669434e75989a` |

| 来源 | 重叠起点及查询口径 |
| --- | --- |
| NuGet VulnerabilityInfo | 从上轮完整索引和全部页摘要比对，`base=2026-11-30T23:39:07.7194407Z`、`update=2026-12-01T05:39:09.3447037Z`。按服务索引发现实际页面，记录请求状态、地区跳转及官方全球端点补读，合并有效页面再比较新增、修订与撤回。区分基页合并和公告真实变化。 |
| GitHub Advisory Database（NuGet） | `2026-12-01T10:16:35Z`。重叠查询更新及撤回，沿原记录核对分类、按 ID 复读既有项并完成分页。 |
| Microsoft 服务公告 | `2026-12-01T10:16:31Z`。复查 .NET、ASP.NET Core、SDK 与 EF Core 发行元数据、公告和修订，按实际运行时及资产、平台和 RID 判断。CVE-2026-56158 的原组件／版本／RID 单项缺口另接 `2026-11-30T23:05:28Z` 的最后完整服务查询参考，核对 MSRC、CVRF、CVE Program 和现代 .NET 两份原发行资料。 |
| 主仓公开 Issues 与评论 | 两者各从 `2026-12-01T10:16:39Z` 重叠并各自完成分页，跟进新增或修订的升级、回退和使用反馈。保留上轮 Discussions 未启用的观察，当前可见性以本轮结果为准。 |

对完整有效的公告库重算两代四入口的直接及传递包。普通依赖按实际 ID／版本，维护包还按对应上游原 ID／基点版本匹配。保留实际两组身份和命中区间，结合代码、实包和进程证据判断处置。上轮的 403 条是 `v10.5.2` 审查的逐入口匹配记录，本轮使用重新计算的数量。复查 .NET 9 退出支持、两种实际共享框架、发布时运行时记录与现场环境差异。部署入口暴露、有效 Razor 运行时编译及 CVE 缺口由能取得对应证据的负责方继续核对。

### 工作包 4 · 交付审查决定

新增审查节关联公开附件、原图和精简差异、逐项处置，以及机器验收目录中实际请求、UTC 起止、页数、响应状态、摘要、命令、退出码和失败记录。维护包实证确认需修复时记为需补丁并列拟修复仓、影响、兼容或回退及定向实包验收。证据支持继续使用现版时记为无需补丁。关键缺项影响判断时记为暂不能判定。四方行动按维护包、模板、运行环境、消费者记录责任和复查触发条件。分支列完整终点和下一轮比较点，各来源注明本轮覆盖与各自下次重叠起点。未完成来源沿用最后完整位置并单列补查条件。[现行补丁判断规则](../../../specs/maintenance-release-review/spec.md#requirement-首轮有可交接的补丁决定)

## Risks / Trade-offs

- 历史原件随验收机保留，普通克隆可取得公开输入和定向补图入口。重建可能因 SDK、RID 或公开源解析变化出现差异。复跑摘要、与历史差异的解释及缺少实际进程证据的入口随结果登记。
- 公开源短时不可用、分页不全或厂商范围缺失时，只对已覆盖范围作结论，保留各来源最后完整位置。支持范围按实测组合登记。

## Migration Plan

审查本身仅产生维护记录。实际升级或回退按既有固定模板、宿主保护和隔离库证据判断。R4、R5 映射补丁的历史回退各按已验宿主保护和恢复点引用，部署方用自己的包图、运行时、数据及正常业务验证采用范围。[历史回退和恢复点](../../../../docs/maintenance/r5-consumer-package-rollback.md) · [公开新库安装](../../../../docs/maintenance/r5-public-install.md#应用视图保护单包安装)
