## ADDED Requirements

### Requirement: 10.6 本机源码验证逐仓核实工具链和实际覆盖

发行仓 SHALL 提供可重复执行的单一入口，核对三个子仓的源码身份、实际 SDK `10.0.405`、构建产物和指定行为验证。仅在所有必需检查通过时命令退出零。

#### Scenario: 维护源码在两个 ARM64 平台复验

- **WHEN** 维护者在 macOS ARM64 与独立 Linux ARM64 上以相同源码输入分别运行入口
- **THEN** 每份报告可核对提交和工作副本差异、平台、SDK、运行时、实际命令、结果及证据。经典仓默认解及五个解外模块、两映射生产工程均有当次 Release 产物，五个解外模块逐项为 `Abp.Web.Extension`、`Abp.Infrastructure`、`Abp.SqlSugar`、`Abp.Serilog`、`Abp.OpenTelemetry`
- **AND** 核心、ASP.NET Core、EF Core 三套真实回归有可复核的用例明细。映射配置、原对象更新、查询投影和集合增删改有实际运行结果。未执行项、Windows 及托管检查分别列示

#### Scenario: 输入或工具链不匹配

- **WHEN** 缺少子仓、源码身份与约定不符，或任一仓声明或实际使用的 SDK 偏离固定版本
- **THEN** 命令在受影响构建前非零退出，点名仓库和不符项，未执行的检查保留为未执行

#### Scenario: 进程成功但覆盖不足

- **WHEN** 漏跑或重复替代一个必需工程、未生成当次目标文件，或必需回归缺失、零匹配、失败或新增未说明的跳过
- **THEN** 命令非零退出，报告定位受影响的项目或用例。旧目录产物、其他项目成功和默认解通过均不能补足缺项

#### Scenario: 解外扩展显式引用同树源码

- **WHEN** 使用 `DuMaintenanceSource=true` 还原并构建 Web.Extension、Infrastructure、SqlSugar
- **THEN** 三个工程实际引用同树 `Abp.Extension`，SqlSugar 使用 NoDrive 与显式驱动且无 Oscar。该模式禁用制包，混用统一路线、候选或制包开关时验证失败。未开启时原引用条件保持不变

### Requirement: 映射维护分支仅自动执行验证

`AutoMapper` 与 `AutoMapper.Collection` 的维护 CI SHALL 分别覆盖 `maintenance/v14`、`maintenance/v11`，使用固定 SDK，以只读权限执行构建和测试。两个仓库的维护工作流 MUST 禁止自动发布包。

#### Scenario: 分支和标签事件

- **WHEN** 核对维护分支推送、以该分支为目标的 PR 及版本标签的工作流配置
- **THEN** 前两者运行相应生产工程和行为检查，任一步骤失败导致检查失败。三个事件均无推包步骤、发布凭据或间接发布调用，标签不触发旧发布作业

#### Scenario: 只有本地证据

- **WHEN** 两平台源码验证和工作流静态核对通过，但没有相同输入的托管运行
- **THEN** 报告保留原有必需检查及其待验状态，不宣称托管通过或具备发行资格
