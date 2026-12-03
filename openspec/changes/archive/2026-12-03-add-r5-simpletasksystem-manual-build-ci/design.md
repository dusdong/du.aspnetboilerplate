# Design

## Context

修订版 Samples 指南已经给出两个项目各自的还原和构建命令。主仓现有维护 CI 验证 Python 工具；样例离线核验器的通过数不能回答当前提交能否从公开源编译这两个 .NET 项目。[Samples 指南](../../../../aspnetboilerplate-samples/SimpleTaskSystem/README.md#r5-公开包入口) · [既有 CI](../../../../.github/workflows/verify-maintenance-python.yml)

## Goals / Non-Goals

本地与托管作业执行同一条主仓命令，分别报告 Web.Host 和 Migrator 的结果。原版兼容检查以两个入口在默认属性下的目标框架求值为限。SQL Server、宿主启动、Angular、测试项目和发行走各自已有的验收入口。[样例业务验收](../../../../docs/validation/samples.md#simpletasksystem-r5-公开包采用)

## Decisions

1. **由主仓提交选择样例。** 在主仓读取 `git rev-parse HEAD` 与该提交的 `git ls-tree HEAD -- aspnetboilerplate-samples`。从登记的子模块取得该 gitlink 对象，记录完整对象 ID，从该对象为两个入口分别导出 SimpleTaskSystem 源码。这样可避开子模块工作树中的本地修改，也能跟随未来的 gitlink 更新。普通克隆的说明给出初始化这一子模块的命令，构建无需历史验收机的私有目录。
2. **从各自的工作目录核对 SDK 和目标。** 在临时复跑目录固定 `10.0.404` 与 `rollForward=disable`，从实际执行目录读回 `dotnet --version`。清除继承的 `R5Sample` 后分别求值两个入口的 `TargetFramework`，再带显式属性求值 R5 目标。还原和构建都传 `-p:R5Sample=true`。项目位于样例 `aspnet-core/src` 下，按各自的项目文件构建，避免解决方案引入缺失的测试依赖。
3. **每个入口独立冷还原。** 为各入口分配新的源码、`bin/obj` 和包、HTTP、插件、scratch 缓存目录。显式指定清空源与回退目录、只列出 nuget.org 的配置，禁用 HTTP 缓存。记录有效包源，分别执行 restore 和 `build -c Release --no-restore`，核对对应的 `bin/Release/net10.0/<项目名>.dll`。复用现有维护工具中适用的 NuGet 配置或隔离逻辑，具体包版本由本次 gitlink 的项目声明确定。
4. **逐项目保留结果。** 记录主仓 SHA、gitlink、取用的 Samples SHA、实际 SDK、项目与两种目标、源、已执行命令的退出码及产物。共有前置条件失败时列出未执行项目。单个项目失败时保留诊断，并在另一项目的前置条件具备时继续验证。总体退出码反映任一失败；摘要和日志只含复跑所需的输入和诊断。
5. **托管 CI 只编排。** 新工作流仅声明 `workflow_dispatch`，沿用既有维护作业的 macOS runner 与只读仓库权限，安装固定 SDK 后调用本地入口。结合作业摘要与日志记录事件、运行链接、实际检出和逐入口结果。准备输入失败时也保留阶段信息。首次远端验收须先将工作流交付到默认分支，再手动选择该分支，核对事件 SHA 与实际检出、gitlink 与实际取用源码。授权交付前可完成本地验收，远端任务保留待执行。[GitHub 手动运行工作流说明](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

## Risks / Trade-offs

- nuget.org 中断或 SDK 不可用可能使有效源码无法构建。回执保留具体失败阶段和原始诊断。重跑使用新的空缓存，两次结果分别记录。
- 托管镜像会更新。记录 runner、实际 SDK 与目标框架，结论限定于本次运行。运行时、数据库和恢复能力须查对应现场证据。
