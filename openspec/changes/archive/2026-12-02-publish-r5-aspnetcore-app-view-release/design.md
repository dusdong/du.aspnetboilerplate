# Design

## Context

本批承接[正式制备归档](../2026-12-02-prepare-r5-aspnetcore-app-view-release/design.md)的第四工作包。制备任务已完成 11/11，三条稳定要求和八个场景已同步。最终本地消费回执 `7968fa123ae746c2` 的 SHA-256 为 `7933f8c890a6aef89b8108c6f017d9b85552e403fbc0eaff019157306ced440a`。回执保留原验收主仓 `299ed089047053da695f0ad38537c1a3938a7938` 及当时的 gitlink。后来完成协调交付的 `8fa9dac88688730a2a048d679420ffff0e5ec8d4` 已固定实际制包提交。两个提交各有独立用途。拟议 `v10.5.3` 的目标待批准。[本地消费验收与回执](../../../../docs/maintenance/r5-app-view-protection.md#正式候选的本地消费验收) · [验收机回执](../../../../docs/maintenance/r5-app-view-protection.md#正式候选的验收机回执)

| `git ls-tree 8fa9dac -- aspnetboilerplate AutoMapper AutoMapper.Collection` | gitlink |
| --- | --- |
| `aspnetboilerplate` | `7d9a9d88e491567bc36c7e8d14c5ed930574e69b` |
| `AutoMapper` | `54f6277af80783e5d07e896f75df0dcc0c4b4502` |
| `AutoMapper.Collection` | `d22aaf58469d760502864fbb6f575b6505dd8334` |

框架制包生产树为 `970666f7b225ff9fd5f3a8d0ff499a924d940e47`。沿用包中框架包的实际生产提交和公开证据逐件取自其公开发行清单。验收机主仓的冻结根为 `.git/prepare-r5-aspnetcore-app-view-release/package-2/frozen`，以下值来自该批次及独立交接。

| 冻结输入 | SHA-256 |
| --- | --- |
| `manifest.json` | `9f04e3c0c2aaf9a33d99276b3a432d3692a73371235d0220a2fbe657d5a9d712` |
| `archives/Du.Abp.AspNetCore.10.5.2.nupkg` | `891f8b2b0b3bb4f5dc8769180afe0a993ccc0dc77e5cc42955397caf8eedbe83` |
| `archives/Du.Abp.AspNetCore.10.5.2.snupkg` | `e0204f9995a3fb029530a3293409c60e298862ef19ecd9c22a8c0e390b8b48b4` |

## Goals / Non-Goals

从已验归档延伸到同一批实际公开实物和消费者证据。制包、前批本地验收和协调提交直接引用已验输入。业务验收限固定模板的正常视图、正常租户业务与隔离库。AUTH-02、ERROR-01、Samples 和部署走各自的交付入口。

## Decisions

### 1. 本地入口与隔离演练

- 用 `eng/r5_app_view_batch.py verify "$APP_VIEW_BATCH" --expected-sha256 "$APP_VIEW_MANIFEST_SHA256"` 从独立摘要复核原始清单、唯一归档对、两个目标 DLL/PDB 和十二份签后归档。命令以 `python3 -B` 调用。以该清单生成本批发行输入，独立登记发行输入摘要和运行回执，保存在冻结目录之外。十二个沿用包为 `Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1`、`Du.Abp.AutoMapper 10.5.2`，另有九个 `10.5.1`，即 `Du.Abp`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Castle.Log4Net`、`Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore`。[冻结核验入口](../../../../eng/r5_app_view_batch.py) · [本地冻结说明](../../../../docs/maintenance/r5-public-release.md#应用视图保护单包的本地冻结核验)
- 以本批显式入口绑定归档和批次，复用 `r5_public_release.py` 的回读、放行、持久记账和单件续作，以及 `r5_oidc.py` 的现有单次运行协议。现有 CLI 清单读取面向三映射包，现有 OIDC 固定旧 tag、六附件及其摘要。只提取本批需要共享的行为，保留原调用、清单和回执读取。新工作流拟用 `publish-r5-app-view.yml`，以独立的包和文件名约束批次。[现有发行命令](../../../../eng/r5_public_release.py) · [现有 OIDC 校验](../../../../eng/r5_oidc.py) · [映射工作流](../../../../.github/workflows/publish-r5-mapping.yml)
- 放行读取实际主包两个 nuspec 目标组。唯一直接内部依赖是 `Du.Abp.Web.Common`，裸版本 `10.5.1` 表示最低约束 `[10.5.1, )`，本批选定已公开的 `10.5.1`。缺席、版本错、验签或内容不匹配暂停主件。沿用 Web.Common 对 `Du.Abp` 亦保留裸版本 `10.5.1`，在沿用证据和消费包图核对，不为此增加上传件。符号放行以对应主包的公开验签和成员核对通过为前提。
- 用同一进度目录和锁将意向持久化在实际触发前。意向绑定批次、归档种类、ID、版本、SHA-256 和收据路径。分别演练主包、符号意向写入失败时零上传调用，以及上传已受理、记账前中断时主包 404、符号暂缺，重启上传计数仍为一次。演练同名冲突、缺少依赖、回执不明、索引延迟、已证实归属后的接续及明确未受理后的重新放行。沿用映射历史用例核对旧队列和旧批次读回。[现有恢复用例](../../../../eng/tests/verify_r5_public_release.py)

### 2. 按步骤授权并核对真实发布入口

- 独立记录 Git 工作流交付、Trusted Publishing 和 GitHub 环境写入、仅登录运行、附注 tag、草稿及附件、主包、符号包、公开 Release 的批准主体、目标和范围。可同一次批准涵盖已明确列出的动作。先用只读查询核对 GitHub 仓库、`main`、环境、精确 tag 和解引用及同名 Release，核对 NuGet 的包页、精确版本索引、所有者和可见的策略范围，登记 UTC 和结果。所有者信息用于核对归属，已登录身份的实际授权以对应权限记录和平台回执为准。未能读取的权限按项确认。暂缓外部动作时可继续完成本地入口、回归和公开消费入口的独立准备。
- 获批准交付新工作流后，回读最终工作流 `main` SHA 和工作流路径，核对三项 gitlink 与已验生产来源、冻结清单和两件摘要。查验并按授权配置 `dusdong/du.aspnetboilerplate` 的实际 NuGet Trusted Publishing 策略，绑定新工作流、实际 NuGet 发布者及环境 `nuget-r5`，范围为 `Du.Abp.AspNetCore` 主包及符号所需权限。核对 GitHub 环境的 `main` 分支限制，沿用当前发布所需的最小作用域，短期 OIDC 凭据仅供同一作业使用。映射策略有自己的包与路径范围。[上轮受信任发布记录](../../../../docs/maintenance/r5-public-release.md#nuget-受信任发布)
- 经批准在该最终 `main` SHA 发起真实仅登录运行，核对工作流路径、环境、账户、首轮运行、OIDC 交换及上传步骤明确跳过。仅登录模式独立于 tag 和草稿。后续上传运行使用同一工作流提交。`main` 前进时，在新 SHA 核对生产指针和冻结摘要，重新验证仅登录。另行记录维护者核定的完整 tag 目标提交及三项生产指针，协调提交、工作流提交和 tag 目标各自有证据。登录结果记录实际交换，主包和符号操作仍按批准和适用策略范围执行。

### 3. 真实单件上传与公开读回

- 相应授权齐备后核对同名占用，再创建或接续准确的附注 `v10.5.3`，回读 tag 对象与解引用 SHA。在目标 Release 草稿中暂存两份冻结归档，核对草稿 ID、tag、附件各自 ID 和摘要，拒绝其他附件。先确认十二个沿用包的签后身份和直接依赖证据，再放行主包意向。
- 复用先登记意向再触发的顺序。持久化 GitHub 运行 ID 后，将本次运行、意向和登录运行绑定到指定附件。runner 校验目标仓库、`main` SHA、首轮运行、tag、草稿与单件放行，下载并复算该件 SHA-256，仅推送这件到官方源。主件关闭自动推符号。分别回读 GitHub 与 NuGet 的状态和收据。
- 独立匿名下载实际主包，核对 NuGet 仓库信任及签名，逐路径比较冻结成员，记录上传和签后 SHA-256 及签名差异。该项通过后才能上传符号包。以公开主包各目标 DLL 的调试标识请求两份 Portable PDB，核对调试标识与冻结 PDB 的内容摘要，分别登记两个目标。汇总签后下载、验签、成员核对及沿用证据，单独保存下载登记摘要。
- 对同名版本、超时或索引延迟，先回读已有意向、运行与平台收据。当前匿名 404 或尚无 PDB 只表示未取得公开实物。证据不完整则保留意向待查。证实本次受理归属且实物匹配后接续。确证未获受理并通过原放行检查时才新建一次上传放行。有归属或内容冲突则保留证据并暂停该件。已确认状态持续有效。

### 4. 从签后实物验证公开组合并完成 Release

- 以本批下载登记及其独立摘要接入发布者 `install` 和 `upgrade`。现有 `r5_template_consumer.py` 的纯公开源模式和换包读入面向映射批次，复用其还原、资产和运行方法以及已封存的应用视图实测步骤，给新批次独立入口和回执身份。以 `2e9536872673a7ff1986a19e798c51684d16afe5` 导出模板，具体运行提交和冻结物随本轮登记。使用四个独立空缓存且仅配置 `https://api.nuget.org/v3/index.json`，清理回退目录和继承源。两代 Host 各十三包，两代 Migrator 各十包，按包记录 `project.assets.json`、源、签后缓存 SHA-256、依赖范围、选用资产、编译输入、Release 输出、PID 和实载程序集。按需依赖记录输出与加载状态。Web.Core 的 ASP.NET Core 引用改为 `[10.5.2]`，核对两个目标实载冻结 DLL，Migrator 图、输出和进程均无 AspNetCore、SignalR、Web.Common 组件。[现有消费入口](../../../../eng/r5_template_consumer.py) · [资产对账入口](../../../../eng/r4_template_assets.py)
- 以冻结 Angular 和隔离 SQL Server 实测两代 Host 的缺省关闭与按目录启用。在已登记正常视图上记录 404 且零选取、零渲染，允许目录内 HTTP 200、内容正确且发生选取和渲染。发布者实跑 `net10.0` 空库新装和 `net9.0 → net10.0` 同库升级，保存迁移历史、实际连接、`Default` 登录、`Pages.Users` 授权查询与页面/SQL 对账，核对业务行与登录行及升级前后恢复点。以本批实际 OS、SDK、共享运行时、Provider、SQL Server 和 Angular 版本声明范围。[正常视图配置](../../../../docs/maintenance/r5-app-view-protection.md#默认关闭与按目录启用)
- 用公开可匿名读取的固定指南提交及文件摘要独立新装。以现有安装草案为起点，确认命令和所有引用可取得，消费者自行准备 SDK、SQL Server 和空库。仅用 nuget.org 和独立空缓存，从空库迁移至 30 条模板历史，核对 Migrator 退出 0、Host Swagger HTTP 200 及两入口的实际包图与资产。以独立实跑的指南版本交付消费者。若原草案确需修订，文档变更的 Git 交付按其批准执行。[公开安装草案](https://github.com/dusdong/du.aspnetboilerplate/blob/791a6d46ff82c5de304ff132a396f456f82fd998/docs/maintenance/r5-public-install.md#应用视图保护单包安装草案)
- 新一批的真实公开主包、符号和三项消费验收通过后，整理主包、符号与 PDB、十二个沿用包及实际运行范围的校验附件和说明。记录实际目标、三个生产提交、公开包页面、下载与成员摘要、固定指南、`net10.0` 安装和 `net9.0` 存量接续实测及其支持周期。区分本地候选的两条历史回退与本批公开源实测。移除草稿的两件暂存附件，按公开授权发布同一 Release，匿名回读附注 tag 对象和目标、Release 正文、附件清单与校验附件字节。[本批公开消费规则](specs/public-package-release/spec.md#requirement-公开源消费结果决定发行完成状态)

## Risks / Trade-offs

- 受理、版本索引和符号索引可能在不同时点可见。按件保留意向、运行和收据，实物尚不可取时维持待查与可续作状态。
- 签后 nupkg 和上传原件有不同摘要。消费对账使用签后下载摘要，成员比对使用已核实的冻结文件。
- 本批结果只覆盖登记运行环境。配置了旧视图的派生宿主按其实际启用和允许目录验收。

## Migration Plan

新装用公开指南的 `net10.0` 流程，存量通过同库接续及核验后的恢复介质升级。正式本地待发候选已用隔离恢复点分别切换到公开 R4 `v10.5.1` 和 R5 映射补丁 `v10.5.2` 的完整组合。两条路径切回 `Du.Abp.AspNetCore [10.5.1]`，R4 再成组恢复映射版本。宿主侧在接收请求前关闭模板对应视图 action，并观测正常视图拒绝且零渲染。各自在新登录会话中读回两条候选业务记录，保留 30 条迁移历史，新增一条成功登录记录。发行说明引用该正式本地验收的环境、输入与恢复点，并注明恢复早期备份会舍弃之后的写入。[本地正式候选与回退结果](../../../../docs/maintenance/r5-app-view-protection.md#正式候选的本地消费验收)
