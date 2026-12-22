# 10.6 本机源码验证记录

2026-12-22，基于[设计所列四仓提交](design.md)及本轮工作副本差异。三子仓源码快照 SHA-256 为 `78a988fa143d45391243ed3a98e67416a7586caefb1ea556ee636e47824d9002`，验证脚本为 `8715891950d9f586f90eeeaac1766e51fe957b836d917b676bda7ad790e08a75`。按 Git 索引和工作副本核对 3,905 个输入文件，经典仓 3,236、引擎 598、集合 71。快照标识定位本轮验证，重新导出会受文件时间影响。按[操作指南](../../../../docs/maintenance/local-106-validation.md)复跑需准备同版源码。

## 双平台实测

两端在独立输出目录执行 `python3 -B verify_local_106.py --snapshot input.zip "$SHA256" --output check --package-cache "$CACHE"`，分别复用各自专属包缓存。每仓实际 SDK `10.0.405`，两种共享运行时均有 `10.0.16`。成功轮均限制 .NET 可用处理器数为 3，并禁用 MSBuild 节点复用。耗时含解压和验证，受磁盘、网络和缓存影响。

| 环境 | 耗时 | 命令 | 生产 DLL | 三套测试通过 / 失败 / 跳过 | 映射行为 |
| --- | ---: | ---: | ---: | --- | --- |
| macOS 27.2.1 ARM64 | 170.39 秒 | 25/25 | 48 | 1,380 / 0 / 2 | 两项通过 |
| Ubuntu 24.04.5 ARM64 独立客体 | 38.97 秒 | 25/25 | 48 | 1,380 / 0 / 2 | 两项通过 |

- 两端实际目标路径相同，45 个 `net10.0`、1 个 `net9.0`、2 个 `net8.0`。默认解 41 个生产工程，解外 5 个工程和映射双仓各自有实际产物。逐端校验探针执行目录与生产 DLL 的摘要。
- 三个扩展都直接引用同树 Abp.Extension。Infrastructure、SqlSugar 和 Web.Extension 的还原目标分别为 91、65、59 个项目或包条目，两端逐项一致。SqlSugar 包含 NoDrive 和显式驱动，未引入 Oscar。两个观测工程使用原 Source 选项，未切换候选依赖。
- 核心 1,124、ASP.NET Core 171、EF Core 85 通过。核心的 `Unicode_Naming_Tests.Castle_Should_Register_Unicode_Names_In_Conventions` 与 `ResourceFileLocalizationSource_Tests.Test_GetAllStrings` 保持跳过。重复 ID 提示未计入通过数。
- 两映射仓验证配置、对象原位更新、查询投影和集合按键增删改。引擎 API 兼容检查实际取用并核对 AutoMapper 13.0.0 基准。源码快照无 Git 元数据，MinVer 与 Source Link 的提示保留。经典仓原有重复引用、裁剪及平台警告未作全仓处理。

## 拒绝与复跑

1. 原三个扩展默认还原报 `NU1102`，缺少 `Du.Abp.Extension [0.1.0-preview.2]`。补充显式源码入口后，三个工程分别核对默认、源码与统一 Mit14 的 MSBuild 求值，9 项符合预期。三个工程分别混入 `DuUnified`、`DuNextMajorPack`、`GeneratePackageOnBuild`，9 次均被拒绝。
2. 开发期 macOS 默认解首次完整入口出现 `MSB4166`，子节点提前退出，缺少后续诊断文件，根因未确认。旧客体输入在还原阶段停止，未完成的还原随后报 `NETSDK1004`。保留初次记录，核实最后一处测试工程差异后，两端按相同终态输入重跑。
3. Ubuntu 首次终态验证在引擎兼容检查报 `unzip: not found`。客体临时目录补齐 `unzip` 后完整重跑通过，未关闭兼容检查。客体验证使用临时文件系统，回收了当次报告、日志、TRX 与还原图。包源存在区域重定向，结论只覆盖源码维护路径。
4. 独立反例分别使用实际 SDK `10.0.404`、缺少 SqlSugar、缺少映射引擎仓，均在构建前返回 1。运行 `python3 -E -S -B -m unittest discover -s eng/tests -p 'test_verify_local_106.py'`，11 项通过，覆盖漏跑、替代、缺产物、异常测试结果和快照篡改等拒绝场景。

## 独立复审与集成校验

主审核对了双平台的 3,905 个源码文件、每端 25 步命令及三套 TRX 的用例名称和结果，均一致。随后在 macOS ARM64 上用专属缓存副本执行 `eng/verify_local_106.py --include-changes`，完整入口通过，耗时 74.60 秒。与首次成功的 macOS 快照运行相比，3,905 个文件和 `input.json` 逐字节相同，48 个目标相对路径一致。

两次 macOS 构建使用不同输出根目录。48 个 DLL 均记录了对应 PDB 的绝对路径，跨目录比较时 48 对 DLL 的摘要均不同。启用参数名检查的严格 ApiCompat 比对通过 48/48。源码快照、DLL、PDB、报告和原始日志仅供本地验证，公开记录不披露本机路径。验证产物不得用于发行，不能据此证明跨目录构建可逐字节复现。

发行仓 OpenSpec 全量严格校验通过 28/28。使用 Python `3.12.14` 执行维护工具回归，CONF-01 定向 49/49、全套 789/789，均无跳过。

## 待验范围

两映射仓工作流按 YAML 解析核对了维护分支、PR、标签、只读权限和执行步骤。未触发托管 CI，Windows PR 和发行仓原有必需作业保持待验。未验证其余套件、遗留 IdentityServer4 工程、数据库宿主或制品发行。本轮未制包、发布或变更默认选版。
