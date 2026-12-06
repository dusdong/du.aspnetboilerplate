# 12 月 6 日适配器回执交接后的维护安排

离线交接已本地归档（4/4）。十入口复审记录为 8 个无需补丁、2 个暂不能判定。后两项是 `Du.Abp.AutoMapper 10.5.4` 和 `10.5.2`。两版均依赖引擎 `14.0.1`，直接引擎 `14.0.2` 已随 `v10.5.5` 单独发行。[逐入口决定](r5-public-patch-review.md#十个入口的维护包判定) · [离线交接](r5-adapter-receipt-handoff.md)

## 工作进度与启动条件

| 工作与负责人 | 当前状态 | 后续条件与凭据 |
| --- | --- | --- |
| A · 维护工具工程师，接入 Python 全套 | 本地定向 4/4。GitHub Actions 在推送末端实际执行四个新增用例，均通过。两处的 CONF-01 均为 49/49、FULL 均为 422/422，退出 0。 | 回归变更 4/4，归档已随主仓 `7ab55710` 推送；该提交的维护工具 Python 回归通过。[归档与本地、托管实测](../../openspec/changes/archive/2026-12-06-cover-r5-adapter-receipt-replay/tasks.md) · [归档提交的 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47617795763/job/145981799262) |
| B · macOS 宿主负责人，补同字节对照 | 两个代表包的 macOS 验签均退出 1。独立链诊断定位到 `Symantec SHA256 TimeStamping CA` 中间证书。 | 下文列出逐包退出码、链状态、已确定的策略和待补来源。[同字节对照输入](../../validation/automapper/adapter-receipts/timestamp-evidence.md#utm-windows-和-barn-linux-的同字节对照) |
| C · 交付负责人，交付四批成果 | 四批独立提交经一次快进推送交付 GitHub `main`，末端为 `03b934b9876041d6ba1632913461c5f93fce4fd3`。 | 已回读远端末端及实际触发的三个作业，均成功。[GitHub 提交比较](https://github.com/dusdong/du.aspnetboilerplate/compare/f2b016207aa3fe8238bbdae72909de39fce4e919...03b934b9876041d6ba1632913461c5f93fce4fd3) |
| D · 采用方与宿主负责人，逐版执行目标严验 | 专项 **2/4**。当前版 `10.5.4` 已在指定 macOS ARM64 常规样例 Host 与同机单根记录严格还原失败，均退出 1。版本 `10.5.2` 待指定目标宿主。 | 请按历史版收件字段补齐资料并执行 2.2。两版回执齐全后复判包侧。[当前版回执](r5-adapter-strict-restore.md)[分版执行条件](#采用方到件后按版本执行) |
| 参考机 · 分版严格消费 | Windows 11 ARM64 和 Barn Ubuntu ARM64 均通过两版冷还原、四包验签、Release 构建和最小映射。两份参考验收各 4/4。 | Windows 归档随 `b44dd6a7` 交付，Linux 归档随 `0f8cb80b` 交付，两次推送均已回读同提交 CI。采用方仍按上行逐版收件。[Windows 归档](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-windows-reference/tasks.md) · [Linux 交付与 CI](r5-adapter-linux-reference.md#归档交付) |

交付顺序为十入口复审（`6abd7d0`，17 路径）、适配器专项（`73c860a`，8 路径）、离线交接（`3b1feec`，16 路径）和维护工具回归（`03b934b`，8 路径），共 48 个不同路径。前三批按原冻结资料逐路径核对，第四批包含新增回归测试和本页的实施记录。[前三批候选和核对依据](r5-adapter-receipt-handoff.md#各批候选范围)

2026-12-06 05:37:55 UTC，GitHub `main` 回读为上述末端，和本地分支无提交差异。三个作业均以该 SHA 为验收输入。[维护工具 Python 回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47613766448/job/145969130357) · [R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47613766449/job/145969130306) · [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47613766410/job/145969130281)

## B · macOS 同字节验签结果

2026-12-06 05:01:45–05:01:46 UTC，现有维护机 macOS 27.2.1（26B131）、Darwin 27.2.0 ARM64，使用 SDK `10.0.404`（`2ab2854867`，实际运行时 `10.0.15`）。两件签后归档分别通过前轮 SHA-256 登记核对。复用原单源 `NuGet.Config`，启用签名验证，沿用宿主默认吊销策略与信任设置。逐件执行 `dotnet nuget verify --all --verbosity detailed --configfile NuGet.Config <nupkg>`。详细日志确认回退使用 `/usr/local/share/dotnet/sdk/10.0.404/trustedroots/` 的两份 bundle，`codesignctl.pem` 和 `timestampctl.pem` 的 SHA-256 均与原维护机及 Barn Linux 的登记一致。[归档、配置与信任材料的原登记](../../validation/automapper/adapter-receipts/timestamp-evidence.md)

| 代表包 | macOS 实测结果 | 包内时间戳 UTC |
| --- | --- | --- |
| `Castle.Core.AsyncInterceptor 2.1.0` | 退出 `1`。仓库主签名报 `NU3037`，其时间戳报 `NU3028 ExplicitDistrust/Deny`。 | 2022-03-17 20:15:24 |
| `Microsoft.Extensions.DependencyModel 6.0.0` | 退出 `1`。作者主签名和仓库副署各报 `NU3037`，各自的时间戳均报 `NU3028 ExplicitDistrust/Deny`。作者主签名另报 `NU3018 RevocationStatusUnknown`。 | 作者主签名 2021-10-27 22:57:55，仓库副署 2021-11-08 06:37:49 |

本轮 NuGet 详细输出列出三处时间戳的相同证书链。独立的 .NET `X509Chain` 和 macOS `Security.framework` 只读诊断从两件归档提取三个 RFC 3161 时间戳，使用原 SDK 时间戳 bundle 及在线吊销，分别按各自时间戳日期和本次诊断时间逐节点评估。两套诊断均把拒绝定位到中间证书。

| 时间戳链节点 | SHA-256 | 独立诊断的节点状态 |
| --- | --- | --- |
| `Symantec SHA256 TimeStamping Signer - G3` | `c474ce76007d02394e0da5e4de7c14c680f9e282013cfef653ef5db71fdf61f8` | 无节点错误 |
| `Symantec SHA256 TimeStamping CA` | `f3516ddcc8afc808788bd8b0e840bda2b5e23c6244252ca3000bb6c87170402a` | `ExplicitDistrust`。原生逐节点结果为 `BlackListedLeaf`，原生错误 `-67820` 明确标记此证书被阻止。 |
| `VeriSign Universal Root Certification Authority` | `2399561127a57125de8cefea610ddf2fa078b5c8067f4e828290bfb860e84b3c` | 无节点错误 |

原生评估使用 Basic X.509（`1.2.840.113635.100.1.2`）及 Revocation（`1.2.840.113635.100.1.21`）策略。对三个证书查询用户、管理员及系统域信任设置，均返回 `-25300`（无匹配记录）。可归因到 macOS 原生链评估阻止该中间证书。公开接口未给出具体规则记录、资产版本或配置下发来源。[.NET 10.0.15 对原生链状态的映射](https://github.com/dotnet/runtime/blob/v10.0.15/src/native/libs/System.Security.Cryptography.Native.Apple/pal_x509chain.c) · [NuGet 的 macOS 平台支持说明](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification)

完整命令、退出码、原始日志和诊断源码留在维护机 Git 目录 `r5-adapter-coverage-20261206/B/handoff.md`。Windows 和 Barn 的两件同字节验签此前均退出 `0`。12 月 6 日原失败轮仍缺这两件归档的当轮摘要。这次对照只覆盖两个代表包。当时目标宿主专项为 **1/4**，后续目标宿主回执在 D 项登记。

## 采用方到件后按版本执行

历史版采用方待提供 **适配器版本、用途、负责人、脱敏宿主标识或资料路径**。宿主负责人使用本版冻结输入、独立空缓存、唯一源 nuget.org 和启用验签的配置执行严格还原。两版可以由不同负责人在不同时间交付。[收集字段与操作步骤](r5-adapter-strict-restore.md) · [现有任务](../../openspec/changes/verify-r5-adapter-strict-restore/tasks.md)

| 到件版本 | 启动任务 | 绑定的内核 |
| --- | --- | --- |
| `10.5.4` | 2.1 已取得指定宿主与独立单根的严格还原失败回执 | `Du.Abp 10.5.4` |
| `10.5.2` | 2.2 | `Du.Abp 10.5.1` |

严格还原成功后，用该轮最终图核对四个维护包，接续 Release 构建、实载 DLL 和业务探针。失败时保留原退出码、阶段、逐包诊断及该轮实际留下的包或摘要。每版按实际证据回填判断和承接方。专项目前 **2/4**，两版包侧均暂不能判定。

## 其他启动条件

- 实际应用迁移 **1/5**。应用提交或发布物、两代 Host/Migrator 资料、隔离库、可恢复备份、同租户业务键到齐后，部署负责人从 1.2 建立源端基线。[现场记录](r5-site-runtime-migration.md)
- 新维护窗口或实质事件到来时，按各来源最后完整位置续查。Issues 和仓库级评论分别从 `2026-12-06T01:40:13Z` 重叠起查。现代 .NET 公告范围补齐后再与部署资产匹配。[逐来源检查点](r5-post-release-review-2026-12-06.md#逐来源覆盖与下轮检查点)
- AUTH-02 任一侧取得可信运行、完整脱敏原件与独立摘要后先核该侧。跨实例恢复 D、冻结 ERROR-01 以及下游联动的启动条件沿用[发行后复审](r5-post-release-review-2026-12-06.md#有触发条件的工作)。
