## MODIFIED Requirements

### Requirement: R5 多 DbContext 样例使用可追溯的公开包

主仓 SHALL 提供原版对照和公开包消费的复验记录，固定样例源码、包输入及实际运行环境。兼容结论限定于 `net10.0`、EF Core SQL Server `10.0.15` 与该次实跑环境。主仓 SHALL 按输入分别保存首轮公开包对照与 Samples 维护分支采用 Webhook `10.5.4` 的本地候选和签后复验记录。

#### Scenario: 固定原样例复现行为

- **WHEN** 从登记的 Samples 原样例还原并运行 `net8.0`、ABP `9.3.0` 对照
- **THEN** 记录所用 SDK、运行时、实际依赖、命令和退出码，以及两库迁移、种子、仓储路由和连接的观察结果，包括原版已有的差异或失败

#### Scenario: 从空缓存运行公开 R5 消费入口

- **WHEN** `net10.0` 样例从独立空缓存按 R5 `v10.5.2` 公开清单还原、构建并运行
- **THEN** 所需公开包的版本、来源与归档摘要可核对。映射三包解析到 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1`，实际使用的沿用 Du 框架包解析到 `10.5.1`
- **AND** 定向消费入口与 Migrator 的依赖图、所选资产和实际加载的框架及 Provider 程序集可互相追溯。每个框架程序集来源唯一，所加载的框架程序集保留既有身份
- **AND** 包输入、依赖或加载证据有冲突或缺失时，验收记录定位失败并保留实际得到的结果和未执行事项

#### Scenario: 样例维护分支采用 Webhook 10.5.4 批次

- **WHEN** 从登记的 Samples 维护提交以 `R5Sample=true` 还原定向 Probe 及其实际引用的 Migrator
- **THEN** Core 的 `Du.Abp.AutoMapper`、`Du.Abp.ZeroCore.EntityFrameworkCore` 与 Migrator 的 `Du.Abp.Castle.Log4Net` 均声明精确范围 `[10.5.4]`，使用 `net10.0` 与 EF Core SQL Server `10.0.15`。默认原版入口继续使用 `net8.0`、ABP `9.3.0`、EF Core SQL Server `8.0.7`
- **AND** 本地候选的实际闭包和所选资产与已核验的 `10.5.4` 冻结批次相符，实际从 nuget.org 独立冷还原的公开验收另以同批固定签后校验材料核对。两入口各自核对依赖图、包来源与摘要、运行资产和实际加载 SHA-256，登记未加载的已解析项
- **AND** 两个专用 SQL Server 空库以正常 Migrator 分别完成迁移和种子初始化，两个仓储在各自工作单元提交且在新上下文读回，连接归属正确。同一对库重跑 Migrator 后，各库的迁移历史、种子及业务行与重跑前一致
- **AND** 回执分别保留固定原版观察及其已知差异、本地候选和公开包结果。任一必需证据缺失、入口错批或 SQL 断言失败时，对应组合验收失败

### Requirement: 拦截样例的原版与 R5 公开包对照可追溯

主仓 SHALL 保存 InterceptionDemo 首轮 INT-01 至 INT-05 在同一固定 Samples 工作树上的原版和目标实测，结论限于实跑的包、运行环境和场景。主仓 SHALL 按输入分别保存首轮公开包对照与 Samples 维护分支采用 Webhook `10.5.4` 的本地候选和签后复验记录。

#### Scenario: 先运行固定原版

- **WHEN** 在登记的 Samples 提交与目录树上，以原 `net8.0`、ABP `9.0.0` 运行定向入口
- **THEN** 保存该入口实际还原的包图、所选资产和关键程序集加载身份，并登记源码输入、命令、退出码、SDK、运行时和平台
- **AND** 逐项保留实际返回值、调用方终态、事件及已有失败，形成目标运行前可复核的原版记录

#### Scenario: 使用同一验证逻辑运行公开 R5 包

- **WHEN** 原版结果已保存，维护者在同一 Samples 工作树以 `net10.0` 从独立空缓存还原并运行同一定向用例
- **THEN** 实际消费的 `Du.Abp.AutoMapper 10.5.2`、`Du.AutoMapper 14.0.1`、`Du.AutoMapper.Collection 11.0.1` 及实际使用的 `10.5.1` 沿用 Du 框架包均可按 R5 公开清单核对来源与摘要，实际加载的关键程序集可追溯到该次选中的资产，框架程序集来源唯一并保留既有身份
- **AND** 按用例对照两侧结果，保留偏差、失败和未执行项。要求的运行或身份依据缺失时，相关验收保持未通过

#### Scenario: 同一交付入口对照原版与 Webhook 10.5.4 批次

- **WHEN** 从登记的 Samples 维护提交运行默认和 `R5Sample=true` 两种定向入口
- **THEN** 默认入口以 `net8.0`、ABP `9.0.0` 运行。R5 入口以 `net10.0` 对 `Du.Abp.AutoMapper` 和 `Du.Abp.ZeroCore.EntityFrameworkCore` 声明精确范围 `[10.5.4]`，并从该批次解析核心
- **AND** 本地候选以已核验的 `10.5.4` 冻结批次对账。公开验收仅从 nuget.org 独立冷还原，使用绑定同批冻结实物的固定签后校验材料核对包图、包摘要、所选资产及实际加载的核心路径和 SHA-256
- **AND** 每组对照的十个固定标识各留一条 `PASS`，汇总为执行 10、通过 10、失败 0，探针及复跑入口退出 `0`。漏跑、重复、未知标识、断言失败、异常退出、错批或实载证据缺失使对应组合验收失败
