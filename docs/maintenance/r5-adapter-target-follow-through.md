# 两版适配器的目标宿主与时间戳复核

2026-12-06，两版适配器的指定 macOS ARM64 入口均完成严格还原失败取证，原专项 4/4 已归档并随主仓交付。两版包侧均为**暂不能判定**。当前版时间戳诊断 4/4 已同步稳定规范并随同一提交交付。三件代表包在同宿主逐件验签，定位到同一张被拒绝的中间证书。[分版回执与维护决定](r5-adapter-strict-restore.md) · [诊断归档任务](../../openspec/changes/archive/2026-12-06-diagnose-r5-adapter-timestamp-chains/tasks.md)

## 前批 Git 交付

上一批从 `0f8cb80b` 出发，26 路径的清单 SHA-256 为 `a950eeed87655e025450748da2891071e3fe5a909b9a5a594da52e1a06cbfacb`。清单对应的观察版 Host 工具与归档、当时的当前版严格还原回执，已随 `a61f50a8154d6e62493a025a580bc8f258d4b545` 推送。实际触发的维护工具 Python 回归（CONF-01 49/49、全套 422/422）和 R5 匿名回归（54/54）均通过。[观察版验收](r5-sample-observed-host.md) · [主仓提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a61f50a8154d6e62493a025a580bc8f258d4b545) · [维护工具 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47636900782) · [匿名回归 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47636900864)

两专项归档及维护记录的 32 个路径随后随 `2b118be6` 快进交付。该次唯一触发的维护工具 CI 检出同一提交，CONF-01 49/49、全套 422/422，首次通过。基于该提交覆盖本地候选后，普通克隆已断网复核四个入口，搬移后报告逐字节一致。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/2b118be64357f2c24b16fbdeaed4b80cd933b819) · [同提交 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47641156856/job/146055633176) · [离线复跑结果](r5-adapter-target-replay.md)

## 当前版两入口的诊断差异

单根消费者与常规 SimpleTaskSystem.Web.Host 的适配器固定为 `10.5.4`，目标内核为 `10.5.4`。两份原日志的明细和末尾重印已分别复算。单根每码 14 条都涉及相同的 11 个包版本。Host 五项目明细和末尾重印各为每码 128 条。跨项目按包版本、签名角色、诊断码及对应证书指纹去重后，Host 每码 47 条、涉及 32 个包版本，覆盖单根全部 11 个包版本及其全部诊断，新增 21 个包版本和 33 个角色组合。四个 G2 组合如下；另有 G3 43 个，单根的 14 个角色全部为 G3。下载、缓存留存和失败残图见分版回执。[两轮原生还原](r5-adapter-strict-restore.md#2026-12-06-当前版指定目标回执)

| G2 包版本 | 签名角色 | 原日志 `NU3028`／`NU3037` |
| --- | --- | --- |
| `Castle.Windsor 4.1.0` | 仓库主签名 | Web.Core 3921／3909 |
| `Microsoft.Extensions.DependencyInjection.Abstractions 2.0.0` | 仓库主签名 | Web.Core 3949／3937 |
| `Microsoft.Extensions.Logging.Abstractions 2.0.0` | 仓库主签名 | EntityFrameworkCore 3516／3504 |
| `System.Security.Cryptography.ProtectedData 4.5.0` | 仓库副署 | Web.Core 4002／3990 |

`NU3028` 的 G2 和 G3 指纹为时间戳响应证书，分别为 `cf7ac17ad047ecd5fdc36822031b12d4ef078b6f2b4c5e6ba41f8ff2cf4bad67` 和 `c474ce76007d02394e0da5e4de7c14c680f9e282013cfef653ef5db71fdf61f8`。四个 G2 角色的 `NU3037` 均对应该角色的包签名证书 `0e5f38f57dc1bcc806d8494f4f90fbcedd988b46760709cbeec6f4219aa6157d`，该证书的签名有效期已届满。ProtectedData 的作者主签名另用 G3 时间戳。两件 Abstractions 包保留日志级证据。[NU3028 定义](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3028) · [NU3037 定义](https://learn.microsoft.com/en-us/nuget/reference/errors-and-warnings/nu3037)

## 三件代表包的逐件验签与链节点

| 包版本 | 字节与归档 SHA-256 | 实物内的角色及 UTC |
| --- | --- | --- |
| `Castle.Windsor 4.1.0` | 436,880，`934a245d021d0fcd7656fb237712bd0ed85e1bf969ec4b97f94793af77fbebdd` | G2 仓库主签名，2018-10-16 18:55:25 |
| `System.Security.Cryptography.ProtectedData 4.5.0` | 196,314，`67e5f5676944acb2fb627b768c5b3392eebf220ae780edd5d5b49f6530621487` | G2 仓库副署，2018-10-06 18:07:24。G3 作者主签名，2018-05-15 20:37:19 |
| `Castle.Core.AsyncInterceptor 2.1.0` | 58,273，`02251fdec50044fbaae19ea661f184681115b41e51240a9201ac60e3a46f5bf0` | G3 仓库主签名，2022-03-17 20:15:24 |

两件 G2 包来自同期观察版留存，与该次官方源 HTTP 缓存逐字节相同。G3 取自先前同字节跨平台对照冻结原件，另与观察版留存及其 HTTP 缓存逐字节一致。原正式失败轮三件均无留存归档或整包摘要。包版本、精确签名角色、UTC 时间戳、两种证书指纹与诊断可逐项关联，原失败轮的整包字节身份仍未知。[既有 G3 对照](r5-adapter-follow-up.md#b--macos-同字节验签结果)

同一 macOS ARM64 宿主、SDK `10.0.404`、在线吊销和正常信任下，逐包执行 `dotnet nuget verify --all` 均原生退出 1。CMS 提取和 RFC 3161 绑定复核覆盖表内四个角色。按各自时间戳 UTC 和当前 UTC 分别运行 .NET `X509Chain` 与 macOS `SecTrust`，都在 `Symantec SHA256 TimeStamping CA` 中间节点报拒绝。SHA-256 为 `f3516ddcc8afc808788bd8b0e840bda2b5e23c6244252ca3000bb6c87170402a`。.NET 报 `ExplicitDistrust`，原生结果为 `BlackListedLeaf=0` 和 `-67820`。G2／G3 叶和 VeriSign Universal Root 均无节点错误，该根在同轮 SDK `timestampctl.pem` 中。两种探针采用各自明确的策略，实际逐件验签结果以 NuGet 原生输出为准。[NuGet 平台与信任材料](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)

## Apple Valid 规则与复跑条件

宿主 trustd 生效 Valid 库（generation 8，version 30，发行者组 279）和系统随附库（generation 8，version 18，组 281）的只读查询均命中 VeriSign 根的 SHA-256 `2399561127a57125de8cefea610ddf2fa078b5c8067f4e828290bfb860e84b3c`。两组均为 SHA-256 格式 2、标志 `0x435`，有完整允许表和 `NoCAv2Check`，两张成员表均无内容。中间证书的 SHA-256 和序列号都未匹配。公开源码按发行者和证书查这个允许表，完整表外成员沿 `NoCAv2Check` 路径可得到对应节点的 `BlackListedLeaf`。数据库结果、源码行为与原生错误相合，支持本机 Apple trustd 发行者允许表约束的归因。发布二进制调用栈、该组规则的首次上线日期与制定依据、CA 吊销凭证均未取得。公开 Trust Settings 接口在用户、管理员及系统三域均返回无匹配记录。[格式与表匹配](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/trust/trustd/SecRevocationDb.c#L3719-L3751) · [标志到策略字段](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/trust/trustd/SecRevocationDb.c#L1109-L1127) · [确定性与名单规则](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/trust/trustd/SecRevocationDb.h#L106-L120) · [节点错误及生效分支](https://github.com/apple-oss-distributions/Security/blob/db15acbe6a7f257a859ad9a3bb86097bfe0679d9/trust/trustd/SecRevocationServer.c#L531-L598)

宿主维护者和 NuGet 签名验证维护者可据规则、包和原生输出复核受支持的处置。取得可验证的宿主或 SDK 更新、具有可验证新签名链的实物，或应用维护者确认的依赖边和业务影响后，先以正常严格条件验代表件，再以各自新空缓存复跑受影响入口。当前无可验证的处置变化，本轮完成诊断即收件。常规 Host 若还原成功，再核对四包、同轮 Release、DLL 实载和隔离库 `GetTasks`。历史版单根与 InterceptionProbe 按其本版条件独立复验。[历史版指定目标与承接](r5-adapter-strict-restore.md#2026-12-06-历史版指定目标回执)

原件在维护机 Git 目录 `r5-adapter-chain-followthrough-20261206`。其中 `logs` 保留完整包与角色明细、行号和复算命令，`specimens` 保留三件归档、逐件命令与退出、CMS 和两份链日志、只读 SQL 及对照回执，`review/handoff.md` 提供独立复核和摘要清单。复核于 2026-12-06 使用 Microsoft Learn 核对 NuGet 平台与诊断语义，使用 Apple 公开 Security 源码核对已在本机读取的 Valid 规则。
