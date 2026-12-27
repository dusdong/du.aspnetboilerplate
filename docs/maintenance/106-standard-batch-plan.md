# 10.6 标准队列与公开核对

队列表和 GET 结果只记录定稿顺序及采样事实。正式进度以[原账只读状态入口](106-next-release-preparation.md)复核结果为准。

**2026-12-27 关联完成时的历史快照**　原账连续核至 6/52。第 3、4 件 SignalR 已逐件登记两条 `existingEvidence`，第 5、6 件 Log4Net 已逐件关联两条 `pairReference`。新进程复核通过，四件均未重发。当时只评估第 7 件 `Du.Abp.EntityFramework.Common 10.6.0`，其直接前置第 1 件已验，第 7 件尚未放行。

**先行核验时的进度。** 2026-12-26 UTC（东八区 12 月 27 日），第 5、6 件 [Du.Abp.Castle.Log4Net 10.6.0](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/10.6.0) 主包、符号归档、符号服务和断点通过核验。当时独立已验 `[5, 6]`，原连续进度为 2/52，首阻 3。见[安装与摘要](106-release-readiness.md#log4net-单库验收)、[正式回执和恢复](106-stable-publishing.md)。2026-12-27，第 3、4 件通过[匿名实物及功能验收](106-release-readiness.md#signalr-单库验收)，随后分别获准登记。以下 GET 结果保留原采样。

## 原始观察快照

以下三主包、两符号统计和逐件表保留首次观察结果。表内第 5、6 件的 `404 / 404` 仅反映发布前状态。本次未重新核验全部 26 对。

**2026-12-26 观察**　26 个目标版本中，3 个主包已 Listed 且可下载，2 个符号包可下载。原范围仍有 23 个主包和 24 个符号包未取得，共 47 件。数字只表示下载覆盖。实际可发送的件、逐件授权和整线消费能力须分别核对。

**同日后续复验**　[公开实物与消费复核](106-release-readiness.md)已核三主包仓库签名及两份公开符号归档。三主包在同一个公开源消费者中完成真实调用。另有本地 27 主包冷验，不计入公开覆盖。下文的初次下载记录保留原观察范围。

## 先判断范围

| 范围 | 定稿序号 | 主包 | 符号包 | 下一步 |
| --- | --- | --- | --- | --- |
| [Du.Abp 10.6.0](https://www.nuget.org/packages/Du.Abp/10.6.0) | 1–2 | 200 | 200 | 已占用，只续验 |
| [SignalR 10.6.0](https://www.nuget.org/packages/Du.Abp.AspNetCore.SignalR/10.6.0) | 3–4，属于标准队列 | 200 | 200 | 已占用，联合实测握手与消息，未验双进程 |
| 其他标准件 | 5–12、15–52 | 23 个 404 | 23 个 404 | 按定稿复核前置、当前占用及接续条件 |
| [OpenTelemetry 0.2.0](https://www.nuget.org/packages/Du.Abp.OpenTelemetry/0.2.0) | 13–14 仅作位置参考 | 200 | 404 | 主包只续验，符号按[独立修订](106-open-telemetry-revision-batch.md)单列 |
| Du.AutoMapper 14.0.2 | 无新序号 | 复用 | 复用 | 按原件核对，不重传，不计入 26 对 |

匿名 GET 使用精确版本的 `registration5-gz-semver2/{id}/{version}.json`、`v3-flatcontainer/{id}/{version}/{id}.{version}.nupkg`（均位于 `api.nuget.org`，ID 小写）及 `www.nuget.org/api/v2/symbolpackage/{id}/{version}`。三件可下载主包的 Registration 均为 200 且 `listed=true`，其余 23 件精确登记均返回 404。未列出、网络错误、404 和内容冲突必须分别记录。需要作出发行决定时重新核实。

## 逐件对照

定稿、版本表及索引的独立摘要和复算命令见[单件发行指南](106-stable-publishing.md#定稿与离线复核)。已用 `prepare_106_stable_packages.py verify` 复验完整 27 个主包和 26 个新符号，定稿索引重算与[登记索引](../../eng/stable_106_inventory.json)逐字节一致。标准 48 件可按其原始路径、长度、SHA-256、生产来源核对。定稿实物在交接目录中，普通克隆不包含包文件。

[离线计划 JSON](106-standard-batch-plan.json) 保留生成时的来源、排序和缺件快照。其 `availableArchiveCount` 只描述当时在仓内找到的文件数。不得把它当作今天的全局库存，也不得写回新观察来消除旧阻断。

下表只列标准队列。每行前一个序号为主包，后一个为符号。前置列只列受控直接主包序号，完整依赖按归档与还原图核对。每件符号另等本行主包通过核验。

| 序号 | ID | 版本 | 主包前置 | 主包 / 符号 GET |
| --- | --- | --- | --- | --- |
| 3–4 | `Du.Abp.AspNetCore.SignalR` | 10.6.0 | 1 | 200 / 200 |
| 5–6 | `Du.Abp.Castle.Log4Net` | 10.6.0 | 1 | 404 / 404 |
| 7–8 | `Du.Abp.EntityFramework.Common` | 10.6.0 | 1 | 404 / 404 |
| 9–10 | `Du.Abp.HangFire.AspNetCore` | 0.2.0 | 1 | 404 / 404 |
| 11–12 | `Du.Abp.MailKit` | 0.2.0 | 1 | 404 / 404 |
| 15–16 | `Du.Abp.RedisCache` | 0.2.0 | 1 | 404 / 404 |
| 17–18 | `Du.Abp.Web.Common` | 10.6.0 | 1 | 404 / 404 |
| 19–20 | `Du.Abp.Zero.Common` | 10.6.0 | 1 | 404 / 404 |
| 21–22 | `Du.AutoMapper.Collection` | 11.0.2 | 复用引擎 | 404 / 404 |
| 23–24 | `Du.Abp.AspNetCore` | 10.6.0 | 1、17 | 404 / 404 |
| 25–26 | `Du.Abp.AutoMapper` | 10.6.0 | 1、复用引擎、21 | 404 / 404 |
| 27–28 | `Du.Abp.EntityFrameworkCore` | 10.6.0 | 7 | 404 / 404 |
| 29–30 | `Du.Abp.Zero.Ldap` | 0.2.0 | 19 | 404 / 404 |
| 31–32 | `Du.Abp.ZeroCore` | 10.6.0 | 19 | 404 / 404 |
| 33–34 | `Du.Abp.Extension` | 0.2.0 | 25、19 | 404 / 404 |
| 35–36 | `Du.Abp.HtmlSanitizer` | 0.2.0 | 1、23 | 404 / 404 |
| 37–38 | `Du.Abp.Serilog` | 0.2.0 | 23 | 404 / 404 |
| 39–40 | `Du.Abp.ZeroCore.EntityFrameworkCore` | 10.6.0 | 27、31 | 404 / 404 |
| 41–42 | `Du.Abp.ZeroCore.OpenIddict` | 0.2.0 | 31 | 404 / 404 |
| 43–44 | `Du.Abp.AspNetCore.OpenIddict` | 0.2.0 | 23、31、41 | 404 / 404 |
| 45–46 | `Du.Abp.SqlSugar` | 0.2.0 | 1、33 | 404 / 404 |
| 47–48 | `Du.Abp.Web.Extension` | 0.2.0 | 23、33 | 404 / 404 |
| 49–50 | `Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore` | 0.2.0 | 19、39、41 | 404 / 404 |
| 51–52 | `Du.Abp.Infrastructure` | 0.2.0 | 23、27、33、45 | 404 / 404 |

例如第 4 件要等第 3 件，这条边约束发行顺序。第 3、4 件的 nuspec 均声明 `Du.Abp [10.6.0]`。按实际归档比较，24 对主符声明一致。验收时还须核框架分组、资产规则及实际还原，禁止把“先发同版主包”当成符号依赖异常。

## 已取得文件的复核边界

以下为下载文件的 SHA-256。已按路径和字节逐成员比对主包，除新增 `.signature.p7s` 外均与对应的未签输入一致。两份符号归档与原定稿逐字节相同。初次观察未重新执行信任链、吊销、公开符号服务调试或真实业务验收。

| 对象 | 主包下载摘要 | 符号下载摘要 |
| --- | --- | --- |
| Du.Abp | `c3bc37010cd45379d2000c2d64b5cf04b63748a5fc65d3859c4f327d17d3ed19` | `347e54ea3c7e09d317361ca473169f51a3c9a47580f42259b40caf91ccf9732e` |
| SignalR | `cdaa999d858ac8395d9f2b5ff2dc77da6234385b25248608cd0a9610c55df0b7` | `e7de83e0445ceac148729ee37c10d1b517754b6c8b3f67e7317e550daaa1151f` |
| OpenTelemetry | `1b04a66fc26cfe6222615dcc52631f230a5949936fce2a6c47d4dc70e0a19902` | 未取得 |

## 从哪里接续

1. 已占用的同版只核对，禁止覆盖或重发。[主包协议](https://learn.microsoft.com/en-us/nuget/api/package-publish-resource)与[符号协议](https://learn.microsoft.com/en-us/nuget/api/symbol-package-publish-resource)不同。同版符号允许多次提交，当前下载不能证明具体请求的归属。404 也不能证明可写。
2. 第 3、4 件的 [SignalR 版本 2 登记](106-stable-publishing.md#signalr-实物验收)与[第 5、6 件关联](106-stable-publishing.md#按原序号逐件关联)均已完成。保留原件，不重复登记或关联。后续按原账首阻核对目标、意向和单件授权。
3. 原 13、14 禁发，不替换原索引及附件。第 13 位[独立修订主包匿名验收与复读](106-open-telemetry-revision-batch.md#独立匿名验收与复读)已通过，尚未封存或关联。连续核至 12 且两账无对应意向后，才可分别核准封存和关联。第 14 位仍须[单独查证](106-next-release-preparation.md#第-14-位的条件分支)。2026-12-27 02:07 UTC，符号归档和三条服务 PDB 路径均返回 404，不能据此推断未发送或可补传。第 14 位未验，禁止越至 15。见[只读核验结果](../../openspec/changes/archive/2026-12-26-verify-106-release-readiness/tasks.md)和[下一步逐件清单](106-next-release-preparation.md)，真实写入按[单件流程](106-stable-publishing.md)另行批准。
4. 后续版本按各自版本表和包范围重复核验。按[双路径设计](dual-release-paths.md)分别处理日常发行、失败查证和单件关闭，标签、Release、默认版本与生产独立决策。
