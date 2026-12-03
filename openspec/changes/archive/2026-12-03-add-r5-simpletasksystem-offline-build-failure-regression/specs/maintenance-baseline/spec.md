# Spec Delta

## ADDED Requirements

### Requirement: 普通克隆可离线复验 SimpleTaskSystem 双入口构建的失败结果

主仓 SHALL 随仓提供两项离线回归，用普通克隆中的实际构建命令复验共享输入失败和单入口失败，检查进程退出码及各入口的阶段结果。两项回归 SHALL 由现有维护工具 Python 全套自动发现并执行，运行只需 Git、Python 与随仓材料。

#### Scenario: Samples 未初始化时两个入口均未执行

- **WHEN** 离线用例在记录了 Samples gitlink、但未初始化 Samples 的主仓中运行实际构建命令
- **THEN** 命令在共享输入阶段报告原因，Web.Host 和 Migrator 均标记为未执行，两个项目均未调用还原或构建，进程退出码为 `1`

#### Scenario: Web.Host 构建失败后 Migrator 仍独立完成

- **WHEN** 离线用例提供有效的本地 Git 输入，在受控工具调用中仅令 Web.Host 的 Release 构建返回非零
- **THEN** 命令标出 Web.Host 的失败阶段和子命令退出码，其产物检查标记为未执行
- **AND** Migrator 继续完成受控还原、Release 构建和产物检查，其入口结果为通过，整个进程退出码为 `1`

#### Scenario: 全套回归在普通克隆中执行两项用例

- **WHEN** 维护者从普通主仓克隆运行既有维护工具 Python 全套
- **THEN** 运行记录可按用例名找到上述两例及其执行结果，二者无需访问 NuGet、启动 SQL Server 或读取验收机私有原件
- **AND** 任一用例观察到的退出码或必需阶段结果与约定不符时，该用例和全套均报告失败
