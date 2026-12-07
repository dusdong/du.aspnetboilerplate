# 2026-12-07 R5 工具交付与维护复审

主仓 `main` 在本次复审时指向 `473deac0`。R0–R4 已完成，R5 的完整框架公开基线为 `v10.5.4`。标签 `v10.5.5` 单独发行 `Du.AutoMapper 14.0.2`，供直接引用引擎的消费者升级。Collection `11.0.1` 与适配器 `10.5.4`、`10.5.2` 的公开依赖仍锁定引擎 `14.0.1`。[框架发行与包组合](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [独立引擎发行与回退](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.5)

SimpleTaskSystem 已用公开包从 .NET 8／ABP 9.1.0 迁至 .NET 10。同库升级保留原有 28 条迁移并追加第 29 条，升级前的备份恢复到独立库后，原版 Host 可读回原任务。创建已落库后中断的演练中，重启接续阶段读到零待办、任务写尝试为零。免费模板另有 .NET 9 到 .NET 10 的隔离演练。截至该次复审，采用方源端基线仍待验证。12 月 7 日稍后完成的 Samples 自维护部署见[Samples 现场回执](r5-site-runtime-migration.md)。[样例升级与恢复](../validation/samples.md#simpletasksystem-r5-公开包采用) · [中断接续结果](../validation/samples.md#恢复证据离线-ci-与创建后中断接续) · [模板演练](r5-site-runtime-migration.md#固定模板隔离演练)

## 交付提交与 CI

两项工具已先后进入主仓。`5c3dc13f` 交付两轮 NuGet 公告的快照比较器。`473deac0` 交付按实际消费图匹配完整快照的工具。下表是后一提交推送到 `main` 后三个作业的首轮结果。[快照比较器提交](https://github.com/dusdong/du.aspnetboilerplate/commit/5c3dc13fafb0eafa5f202c8995caa1829defb42c) · [消费图匹配器提交](https://github.com/dusdong/du.aspnetboilerplate/commit/473deac0eb86992de5c435d417c306a53a283f4d)

| 托管作业 | 结果与范围 |
| --- | --- |
| 维护工具 Python 回归 | CONF-01 定向 49/49，全套 448/448。全套中消费图匹配 5 例和快照比较 13 例各执行一次，全部通过。[作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037171/job/146289212138) |
| R5 匿名回归 | 三组共 54/54 通过。[作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037161/job/146289212166) |
| R0 固定历史基线复验 | 12 个阶段通过。三份 TRX 合计 1,313 通过、0 失败、2 项历史跳过。[作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037123/job/146289212164) · [本轮 R0 报告与 TRX](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47715037123/artifacts/16015201407) |

## 交付后的历史复算

在 macOS ARM64 上使用 Python `3.12.14`、.NET SDK `10.0.404`，以 `473deac0` 的匹配器读取保管人留存的 12 月 6 日快照与消费图。65 件材料和 4 件历史对照的 SHA-256 均与独立清单相符。运行退出 `0`，输出 SHA-256 为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150`，与候选验收的报告逐字节一致。历史复算需取得同批材料，仓内另附可从普通克隆直接运行的小样本。[材料、摘要与复算命令](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

十个入口共计 12 份最终图、18 个项目子图引用、1,799 个包引用。按实际包名，最终图零命中。三个模板子图中的 `System.Text.Json 6.0.0` 命中同一公告，对应的 `net9.0` Web.Host 与 Migrator 最终均解析 `9.0.5`。按上游源码身份，`AutoMapper 14.0.0` 在 30 个图引用中各命中相同的三项公告。判断维护包是否需要修复时，沿用对应源码回补、签后包与实载证据。[逐入口结果与回补出处](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)

## 公开来源抽查与处置

北京时间 12 月 7 日 07:50 抽查 NuGet 全球 CDN。索引 SHA-256 为 `4c5774939f124f338ab1a22d631bb5fcad761b56c0ad811b89e24591a39bac75`，更新页时间推进至 `2026-12-06T23:44:47.4625503Z`。解压后，基础页与更新页正文的摘要各自与 12 月 6 日原件一致，更新页仍为空对象。按包 ID、公告 URL、版本区间及严重度核对，667 个包 ID、8,022 条有效记录均相同。[本轮基础页](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.03.23.44.28/vulnerability.base.json) · [本轮更新页](https://apiprod-mscdn.azureedge.net/v3-vulnerabilities/2026.12.03.23.44.28/2026.12.06.23.44.47/vulnerability.update.json) · [对照快照与数据页摘要](r5-nuget-snapshot-diff.md#获取原件与复核摘要)

同日通过 GitHub API 回读经典 ABP、AutoMapper 与 Collection 共六条上游分支，头提交与 12 月 6 日记录逐一相同。主仓全部状态 Issues 和仓库级 Issue 评论分别从 `2026-12-06T01:40:13Z` 重叠查询，两路均返回空页。`CVE-2026-56158` 已列入 .NET 10.0.10 的发行记录，本次 MSRC 与 CVE Program 单项接口均返回 HTTP 404。其对具体部署的适用性仍待官方组件、版本与平台范围确认。[分支、反馈与单项来源](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点) · [.NET 10.0.10 发行记录](https://github.com/dotnet/core/blob/main/release-notes/10.0/10.0.10/10.0.10.md)

本次抽查支持沿用上轮对十个入口的决定。八个已验入口无需补丁，两版适配器是否需要改包暂不能判定。指定 macOS 宿主的四次严格还原均在签名阶段失败。Windows 和 Linux ARM64 的通过结果各自适用于对应参考机。正式维护窗口仍从 12 月 6 日各来源的完整检查点接续，补查上游发行、标签及公告、GitHub NuGet 公告和 Microsoft 服务公告等来源。采用方迁移在本次复审时仅完成准备清单。后续 Samples 自维护部署的验收已单独记录。[适配器分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [下一轮 R5 工作计划](du-abp-maintenance-plan.md#下一轮-r5-工作计划) · [归档现场任务](../../openspec/changes/archive/2026-12-07-verify-r5-site-runtime-migration/tasks.md)
