# Design

## Context

AutoMapper 上游合入提交 `d9c1fbb2` 的用例 `MapAtRuntimeWithExtensionMethodAndNullable.cs` 使字符串经 `ExtractInt()` 返回整数，再映射到可空整数。维护源码 `54f6277a` 的 `ExpressionBuilder.ContextMap` 和上游改动存在差异，需用公开包运行判断消费者可观察的结果。[上游用例与改动](https://github.com/LuckyPennySoftware/AutoMapper/pull/4604/files)

## Goals / Non-Goals

用固定签后引擎回答 #4604 对上述成员配置的影响。新包候选、源码回补、模板及集合映射的扩展验收由本次观察到的差异决定。

## Decisions

1. 沿用 #4688 的实包核验方式。独立 `net10.0` 消费者从 nuget.org 精确引用 `Du.AutoMapper [14.0.1]`，记录包图、签后主包、所选 `lib/net8.0/AutoMapper.dll` 和进程实际加载文件的摘要，核对发行清单中的同一资产。[签后包清单](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json)
2. 保留上游的 `MapFrom` 调用、返回 `int` 的扩展方法和成员上的 `MapAtRuntime()`。用同一配置对两个输入分别执行；创建配置或映射计划失败时注明阶段，逐例区分得到的值、异常及未执行。记录执行所用的 SDK、运行时与平台。
3. 独立消费者和精简回执沿用主仓消费验收布局。关联原始输出、输入和复跑命令。主仓记录处置；出现可重复的差异时，另行评估 AutoMapper 子仓的修复、兼容和回退范围。
4. 双轮入口已为 `first`、`repeat` 分配各自的输出目录。单轮已核对唯一实载 DLL 的绝对路径属于该轮输出。离线 `--compare` 应利用已记录的 `Loaded[0].Location`，核对轮次目录及其后的消费者 Release 相对路径，并确认两个记录来自同一批次的不同轮次。比较使用采集时的路径结构，允许整批证据搬到其他父目录，兼容现有回执。相同的包、DLL 摘要和业务异常是两轮各自应有的结果；PID 可被操作系统重用。

## Risks / Trade-offs

12 月 5 日复审在临时目录将签后清单替换为合法 JSON `null`，两轮各因类型错误退出 1，未生成回执，README 整段命令却退出 0。单轮按结果返回退出码。正常业务符合预期为 0，身份核对完整且有业务偏差为 1，用法、执行或证据无效为 2。公开旧版的双轮复验命令须读两份完整回执，按冻结预期比较包和 DLL 摘要、两例输入、预期、阶段、有无目标、实际值和异常类型。保留每轮原始状态，允许 PID、时间、输出路径与原图摘要不同。

另一项复审在输出目录的上级放置设置 `AssemblyName` 的 `Directory.Build.props`，实际求值的文件名变为 `WorkspaceConsumer.dll`。在 SDK 导入前为 restore 与 build 设置隔离属性，并在有上级配置的目录完整运行公开命令，核对还原与产物均来自本轮消费者。

手动把扩展方法改为返回 `int?`、直接写空值分支或加载本地构建的 DLL，都会改变待核实条件。复核时对照上游两条样例和签后实物；证据不符时保留待核实状态。
