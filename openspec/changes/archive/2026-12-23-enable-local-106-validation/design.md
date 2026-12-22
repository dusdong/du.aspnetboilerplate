# Design

## Context

发行仓起点为 `82905077f9c95e5f26dd53e4ffe99e11cb121d6e`。按其 gitlink 核对下列源码，变更中的副本另记内容摘要。保留现有程序集、目标和项目引用或包引用模式，无新增发行物或传递依赖变更。

| 仓库 | 分支 | 起点 |
| --- | --- | --- |
| aspnetboilerplate | dev | `88f14c4f86dc326eb7b19cef32e0821c925ec9e5` |
| AutoMapper | maintenance/v14 | `a8884f38ee2550b2f7d58cff6d108b6fa538c61b` |
| AutoMapper.Collection | maintenance/v11 | `2348eabcbb04040d4dbcf760072c96f71c458ea7` |

## Goals / Non-Goals

以一次调用检查三仓源码，两个平台使用同一份输入清单。保留[运行时迁移规范](../../../specs/runtime-migration/spec.md)的托管与 Windows 要求。本地检查不承担发包、签后消费、数据库或全平台验收。沿用各工程现有版本管理。

## Decisions

1. 发行仓提供 `python3 -B eng/verify_local_106.py --output <新目录>`。核对仓库身份、gitlink 与实际提交，支持显式验证带变更的源码副本，记录与提交的差异和实际输入摘要。导出排除历史输出，独立 HOME、缓存和结果目录。在各仓工作目录核对 SDK 固定配置和 `dotnet --version`，记录系统、架构和运行时。用相同输入清单校验送往独立环境的源码。报告分列实际命令、退出码、日志、产物摘要、测试结果和未运行项。
2. 保持经典仓默认解和 Windows 作业原样。关闭自动制包，按 Release 还原、构建默认解，追加下列五个独立工程。核对 `src` 清单和实际生成的目标文件，防止单靠命令成功或按目录计数漏检。当前 47 个工程中解内 41 个，另五个为 `Abp.Web.Extension`、`Abp.Infrastructure`、`Abp.SqlSugar`、`Abp.Serilog`、`Abp.OpenTelemetry`。[遗留工程](../../../../docs/maintenance/fork-references.md) `Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 单列未验。按实际目标核对，保留 `Abp.Web.Resources` 的 `net9.0`。扩展按已有源码构建参数还原，明确所用引用方式。实跑 `Abp.Tests`、`Abp.AspNetCore.Tests` 和 `Abp.EntityFrameworkCore.Tests`，核 TRX 明细、失败和既有跳过。
3. 两映射仓分别用 `global.json` 固定 `10.0.405`，禁用滚动和预览。CI 只接受相应维护分支的 push 和目标为该分支的 PR，权限只读。复用本机可调用的构建和行为检查，验证各自 `net8.0` 生产工程及实际加载产物。覆盖配置、对象原位更新、查询投影与集合按键增删改。移除两仓工作流对旧发布脚本的调用及标签发布触发，保留历史脚本供追溯。CI 配置静态核查与本机执行结果分开报告。
4. macOS ARM64 和独占、非接单 Linux ARM64 客体各用新目录执行同一入口。回收日志、退出码和摘要，核对输入和实际覆盖。原始环境材料留在运行方，公开记录仅保留脱敏结论及复跑方法。

## Risks / Trade-offs

- 映射仓原有测试目标和维护工具链不同，使用 .NET 10 调用实际生产程序集做行为验证，明确未跑的旧框架和 SQL 套件。
- 本机通过仍可能遗漏 Windows 差异。继续要求原有托管检查，同一提交缺少结果时保持待验。
- 回退时可直接沿用经典仓原有构建命令及独立托管检查，移除新增验证入口并还原 SDK 选择。保持自动发布关闭，不重放历史发布。

## 解外扩展的独立源码入口

固定输入的 `Abp.Web.Extension` 默认还原报 `NU1102`，公开源缺少 `Du.Abp.Extension [0.1.0-preview.2]`。同一精确依赖也出现在 `Abp.Infrastructure` 和 `Abp.SqlSugar`。统一 Mit14 入口要求同批本地集合包，直接沿用会让源码检查依赖制包环境。

这三个工程仅在显式传入 `DuMaintenanceSource=true` 时复用现有同树工程引用。SqlSugar 沿用 Mit14 的 NoDrive 和显式驱动，不引入 Oscar。独立源码入口禁止制包，拒绝与统一模式、旧候选及制包开关混用。默认、历史和制包入口保留原条件。验收核对真实还原图、Release DLL、缺包首败和混用拒绝，另两项观测工程沿用 `ObservabilityLine=Source`。
