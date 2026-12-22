# Design

## Context

[适配器工程](../../../../aspnetboilerplate/src/Abp.AutoMapper/Abp.AutoMapper.csproj)的普通构建引用上游包，原统一构建检查同日 16/13，并选择带日志工厂的构造路径。两条路径都不能直接证明签后 14.0.2 的消费。已发 Collection 11.0.1 的精确依赖也不能由应用顶层覆盖。

## Goals / Non-Goals

在同一经典源码上建立可显式选择的 14/11 本地候选，按实际归档验证依赖升级和业务兼容。保留已发版本、默认锁及历史批次。16/13 只限原有本地研究或原批复验，禁止外发衍生源码、补丁及产物。不会据此授权任何组件再分发。

## Decisions

### 输入与来源

| 受控件 | 来源与约束 |
| --- | --- |
| Du.AutoMapper | [MIT 基点](../../../../docs/maintenance/r3-automapper-engine.md) v14.0.0 `bf76a5819e1bad7af7db5382bf0f3a0178048a15`。核 R3 安全修复、R5 集合上下文及 #4604 至[生产提交](../../../../docs/maintenance/r5-mapper-4604-public-handoff.md) `c83883c944a898cbaca4a86f1da5a9312dbadddf`。只取 [14.0.2 签后主包与对应符号证据](../../../../docs/maintenance/r5-mapper-4604-release-notes.md)，主包 SHA-256 为 `1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180`。核仓库签名、成员、DLL 与 PDB，不重制引擎 |
| Du.AutoMapper.Collection | [MIT 基点](../../../../docs/compatibility/automapper.md) v11.0.0 `eafbf005becf73f989e1b1c0d52e8699439f837c`，从 maintenance/v11 的生产源码制备。仅依赖 `Du.AutoMapper [14.0.2]`，保留 net8.0 资产、原程序集身份和许可。建议 `11.0.2-preview.local.YYYYMMDD.N` |
| 十包和 Du.Abp.AutoMapper | 按[十包及直连表](../../../../aspnetboilerplate/nupkg/README.base.md)保留全部内部边，加适配器直连 Du.Abp、引擎、集合。逐边用方括号精确版本，十一件只提供 net10.0，同用 `10.6.0-preview.1.unified.YYYYMMDD.N`，两件映射依赖由 .NET 10 消费 net8.0 |

逐件核上游原始许可、作者、变更说明和补丁来源，区分独立实现与引用代码。引擎工作树当前提交不能代替签后包生产提交。新制件先核本地占用，N 为正整数，重制换号并联动依赖方，保留原件。日期及序号仅用于本地辨认，未预留发行版本。

### 显式选择与验收

1. 在 `DuUnified=true` 下为新路线增加明确选择和精确版本检查。隔离 16 专用条件编译。Source 引用同树 Abp 工程及两件 Du 映射包。制包启用 `DuUnifiedPack=true`，改用同批 Du.Abp。包消费者只读受控包。缺参、错配、混用旧模式均失败。原普通构建和历史入口按原语义运行。
2. 逐项比较基础十包直接依赖的当前值、可用稳定版、兼容约束及实选值，核同族包、传递图、最低声明、公告与进程共享框架。对保留旧版给出具体阻断证据。不引入预览第三方包规避兼容性问题。
3. 以生产提交、树、分支、来源和实际输入逐件绑定清单。未提交改动另存差异、增删文件及实际字节摘要，核制包工具、还原资产和外部归档。只在隔离目录制备，制备后复核。保留原工具对历史输入的检查。
4. 逐根冷还原和整图验收分开，先核主包及符号、ApiCompat，再核旧调用方、映射和最小后端。按[原统一批](../../../../docs/maintenance/unified-framework-source.md)保留源码和制包两种构建、单根及整图、换载和负例的验证深度。

## Risks / Trade-offs

14 与 16 的引擎直接调用存在差异。分开报告适配器二进制兼容、单参数构造和 16 专属 API。程序集同名也可能来自不同包或不同加载上下文，必须逐一核来源和实载字节。旧公告修复证据只在实际包、路径与条件匹配时适用。

## Migration Plan

先验这十三件。后续消费者须按受影响边重新制备、独立验收，再决定是否更换整批。失败时停用候选，保留首败和原件，按原锁恢复原入口。正式待发和[公开发行](../../../specs/public-package-release/spec.md)另核生产提交、版本权限、冻结交接、签后消费及恢复。生产仍用 v10.5.4。
