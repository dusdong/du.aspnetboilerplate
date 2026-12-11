# 下一主版本源码交付回执

## A1 · 归档与消费复验

2026-12-11 从主仓 `1b470dd823cc10b1dd905abc63fbf953ea56a86f` 开始，核对 HEAD 和暂存区的六个 gitlink。普通克隆使用临时索引创建验证快照。框架 C3 生产提交为 `5bdb422883a63aed919891085c4962d29868be1c`、树为 `89228ba17dc188a37c2c6159df55cb201d9eaec1`。Samples 用独立克隆固定在主仓 gitlink 的 `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。

在修复前的隔离克隆移走活动目录，原最小后端终止于 `candidate-input`，报 `core-baseline.json` 不存在。原 Samples 候选构建报 `candidate-mapping.json` 不存在。两条入口均退出 1。随后同步 [核心包消费规范](../../../specs/core-package-consumption/spec.md)和 [运行时迁移规范](../../../specs/runtime-migration/spec.md)，将 9/9 项验收和输入一并[归档](../2026-12-11-target-next-major-core-net10-only/receipt.md)。

归档前后复算七份输入。基线 SHA-256 为 `712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498`，映射为 `1f7ce6b060d3abfc32f5b05bb25f253482b2bf5cf5ec23bb4e0f6486c13701ae`，与归档前两条入口的独立回执一致。API 文件五份和 C3 的 11 个主包、11 个符号包逐件复算，与[基线索引](../2026-12-11-target-next-major-core-net10-only/core-baseline.json)及[候选包清单](../2026-12-11-target-next-major-core-net10-only/candidate-packages.json)一致。

在 macOS ARM64、.NET SDK `10.0.404` 及 .NET 和 ASP.NET Core `10.0.15` 上用普通克隆复验。克隆随附固定 API 基线、五份 API 文件及映射，另行提供 C3 主包、独立摘要与固定 Samples 源码，第三方依赖从 nuget.org 冷还原。

| 入口 | 读回结果 |
| --- | --- |
| 最小后端 | 退出 0，14 阶段通过。`net10.0` 解析 48 包、实载五个框架程序集，HTTP 写入 201、读取 200，独立 SQLite 对账一致。旧公开组合可还原，新组合两个直接包均报 `NU1202`，缺边对照定位 `Du.Abp.AspNetCore → Du.Abp` |
| Samples 构建 | 沿用原升级命令的实际构建阶段。Migrator 与 Web.Host 在各自空缓存还原 66 和 94 个包，发布并核对包源及发布字节，退出 0。两个入口分别选中 8 和 11 个框架候选包，均另选用两个独立映射包。数据库升级、HTTP 和原库回切实测见[原 C3 回执](../2026-12-11-target-next-major-core-net10-only/receipt.md#两入口升级与回切) |

缺失归档输入、将原件错放回旧活动目录、替换归档输入、错放主包及混入同版本 C2 主包，均使两条入口退出 1，并指出相应路径或包。补回归档原件及 C3 包后，最小后端 14 阶段及 Samples 双入口再次退出 0。独立回读确认两次使用相同的候选框架字节，SQLite 与 HTTP 读数一致。

普通克隆的定向 Python 回归 18/18，维护 Python 全套 616/616，均无失败、加载错误或跳过。定向与全仓 OpenSpec 严格校验退出 0。对 23 份关联文档核对 942 个本地链接及 457 个锚点，差异与新增文件检查通过。

[最小后端复跑](../../../../validation/minimal-backend/README.md#下一主版本候选) · [Samples 取件与演练](../../../../docs/maintenance/next-major-samples.md#固定组合复跑)

## 发行线和恢复点

2026-12-11 由 GitHub 仓库、分支 API 和 Git 远端头交叉确认。协调仓 `dusdong/du.aspnetboilerplate` 独立维护，默认 `main`。框架 `dusdong/aspnetboilerplate` 分叉自 `aspnetboilerplate/aspnetboilerplate`，默认 `dev`。开工时两目标分支均未开启保护，框架允许合并提交，Windows 工作流已启用。框架 `master` 停在 `3c9aecf3303658fe7cf6d6b8e9ca34cf65f2102a`，为旧 `dev` 的祖先，左右独有计数 0 与 4,896。本轮保留 `master`，按实际补丁需求从下述旧提交分支。

从远端普通克隆检出协调仓 `1b470dd823cc10b1dd905abc63fbf953ea56a86f`，六个 gitlink 与开工记录一致。用 `git submodule update --init --no-recommend-shallow -- aspnetboilerplate` 取得 `4ee958b9747dbff17030aa470a15750d5b513d2c`，树 `77cd3c4491201f412e7c57e0bff5c2eb8b8aa2b7`。在 macOS ARM64 的独立目录用 SDK `10.0.404` 和 `dotnet msbuild <项目> -nologo -getProperty:TargetFrameworks` 对五个核心分别得到 `net9.0;net10.0`。新建 `net9.0` 项目直接引用该检出的 `src/Abp/Abp.csproj`，用 `dotnet restore Old.csproj -p:GeneratePackageOnBuild=false --force --packages "$PWD/packages10" --no-http-cache` 退出 0，资产中 `Abp/10.5.1` 为 `project`，实际框架为 `.NETCoreApp,Version=v9.0`。先前默认 SDK 11 的还原单列，不计入 SDK 10 结论。首次读取框架远端头连接超时，重新读取及独立克隆成功。此处是源码恢复点，公开签后包分别以历史库存中的生产提交为准。

原候选 `5bdb4228` 保留在框架提交链中。前三个提交为五核心与调用方迁移 `de0009d7`、宿主文件名规则与缓存边界测试 `12771994`、Windows 测试回环代理配置 `5bdb4228`。后续仅变更显式制包目录、构建说明和根 README。符号路径与逐文档取件见[独立复验](../2026-12-11-prepare-next-major-preview-packages/receipt.md)。`8c222877` 将 MIT 许可链接修正为仓内实际的 `LICENSE.md` 并补充 Windows 工件回读方法。`c51034ad` 仅明确了制包检出须与 Git blob 同字节。

## Windows x64

框架维护仓 [PR #2](https://github.com/dusdong/aspnetboilerplate/pull/2) 从 `codex/net10-next11` 指向 `dev`。每个工作流运行都分别比对 PR 头、GitHub 合并测试提交的双亲和被测树，下载当次工件复算 ZIP 长度与 SHA-256，再核对 `input.log`、`assemblies.log`、三阶段日志和原始 TRX。

| 运行及尝试 | PR 头 | 实际检出 | 源码树 | 结果 |
| --- | --- | --- | --- | --- |
| [48695368024 / 1](https://github.com/dusdong/aspnetboilerplate/actions/runs/48695368024) | `8c2228778d15e0b9628cf207c0b502ac949ba32e` | `4ecde06d1995c110a9cea3c8be05d22874952ea0` | `7786cf9e24fd824347e9e410fb72d6980c55c245` | 1,736 通过，7 跳过，0 失败 |
| [48696492933 / 1](https://github.com/dusdong/aspnetboilerplate/actions/runs/48696492933) | `c51034ad66ce2a289b57c858fb32aa0af69b34f8` | `ae14651032b5cb68d69063c75b2a168b18331cbd` | `10d7ade134382e12d07187c7901708cacdebca46` | 1,736 通过，7 跳过，0 失败 |

两次均为 Windows x64，SDK `10.0.404`、.NET 和 ASP.NET Core `10.0.15`。默认解还原、Release 构建和测试均成功。两次构建各 239 条警告、0 错误，包含既有包审计、重复引用和平台分析警告。未在本轮调整第三方版本。每次按 18 份 TRX 的完整用例名、参数、重复次数、结果和跳过理由对照[既有 ARM64 记录](../2026-12-11-target-next-major-core-net10-only/candidate-tests.json)及两端原始 TRX，无新增或丢失用例。核心测试 1,121 通过，ASP.NET Core 171 通过，EF Core 85 通过，包含 22 个查询过滤用例。Module Zero 四个批量更新用例均命中并通过。核心既有 Castle 和资源本地化两项跳过、Demo 五项 OData 跳过不变。`Abp.MailKit.Tests` 无活动用例，计为零。

[逐项目结果、工件与 DLL 摘要](windows-x64.json)分别对应两次真实运行。取件时从相应运行的 `windows-release-1` 核对 ZIP 摘要，原始材料本地位于 `.git/next11-delivery-20261211/A2/run-<运行号>-1/`。两次均为初次尝试，第二次由制包指南变更触发。

## 生产提交

2026-12-11 按最终 PR 头匹配后，以合并提交 [377d7acc](https://github.com/dusdong/aspnetboilerplate/commit/377d7accb604d5b740a4bd9389e438a7d3a207dd) 接入维护仓 `dev`。双亲为 `4ee958b9` 与 `c51034ad`，实际树 `10d7ade134382e12d07187c7901708cacdebca46`，与最终 PR 的 Windows 检出树相同。由协调仓 `.gitmodules` 指定的 HTTPS 地址独立克隆 `dev`，以 `git merge-base --is-ancestor` 和 `git show -s --format='%H %T %P'` 确认旧版、C3、PR 头和生产提交均可取。C3 树仍为 `89228ba17dc188a37c2c6159df55cb201d9eaec1`。生产目录在制包前工作树干净，使用 `core.autocrlf=false`、`core.eol=lf`。

预发布生产提交固定为 `377d7accb604d5b740a4bd9389e438a7d3a207dd`。即使树相同，PR 头和合并测试提交均不能用作该批包的生产 SHA。

## 主仓接入与普通克隆

[协调仓接入提交 e927ee95](https://github.com/dusdong/du.aspnetboilerplate/commit/e927ee9511411fc95e780aef9c7958cba392aef2) 为 `94805eb5` 的归档与消费工具、`122d710a` 的交接核对器接入已发布到维护仓的源码。主仓 `main` 推送后按远端头独立克隆，使用 `git ls-tree HEAD` 比对下表。六个模块均经 `.gitmodules` 实际初始化并逐个对照检出 SHA 和来源。仅框架指针变化。

| 路径 | 接入提交的 gitlink |
| --- | --- |
| `AutoMapper` | `c83883c944a898cbaca4a86f1da5a9312dbadddf` |
| `AutoMapper.Collection` | `d22aaf58469d760502864fbb6f575b6505dd8334` |
| `abp-ng2-module` | `24adbe2222c0965c3957cc6b45a59f8eb1dd6001` |
| `aspnetboilerplate` | `377d7accb604d5b740a4bd9389e438a7d3a207dd` |
| `aspnetboilerplate-samples` | `19de4d9f0c2caaeb69af31a52fe3633d37750c15` |
| `module-zero-core-template` | `91dffff659ce485207874b7f74af7e726d79d412` |

普通克隆中无原活动目录，归档内五个 API 文件、契约基线与候选映射逐件复算一致。第一次本地包装脚本将 22 份外部包清单也交给归档目录核对，按缺件退出 1。分开核对仓内七个文件与 A1 提供的外部包后均成功。按[历史复验工作流](../../../../.github/workflows/verify-r0.yml)执行 R0 自检 17/17、全流程 12 个阶段。固定框架 `6c4580c5e7ea41154696c071a53fd200059a768b` 的双次还原、构建、API、测试和输入回读通过，1,313 通过、2 项跳过、0 失败。

该次推送触发的 [R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48697664645)、[维护 Python](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48697664905)和 [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48697664745) 均成功。运行头与接入提交一致。本地 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 合入交接工具后 635/635。接入和历史回读证据位于 `.git/next11-delivery-20261211/A3/`。

独立复审核实两个 Windows x64 运行、两代可达 Git 对象、实际子模块检出、普通克隆中的两条消费路径及 R0 历史回读。最终维护 Python 640/640 通过。仅交付维护 fork 的 `dev` 和协调仓 `main`，原始发行历史及其余五个 gitlink 保持不变。
