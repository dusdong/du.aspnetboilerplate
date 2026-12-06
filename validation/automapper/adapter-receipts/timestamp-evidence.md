# R5 适配器回执的时间戳证据

2026-12-06，macOS ARM64 维护机的两版还原均退出 1。每版有 11 个第三方包版本、14 种包与签名类型组合。每个组合各报一条时间戳链警告 NU3028 和一条签名有效期错误 NU3037。两个代表包在同一天的 UTM Windows ARM64 和 Barn Linux ARM64 上使用相同归档及 SDK 10.0.404 独立验签，结果见下文。当时两次完整目标宿主严格还原待指定，原专项为 **1/4**。[回执身份](../../../docs/maintenance/r5-adapter-strict-restore.md#回执身份) · [原专项任务](../../../openspec/changes/archive/2026-12-06-verify-r5-adapter-strict-restore/tasks.md)

## 维护机原日志

以下行号为原日志物理行号。C 轮对应适配器和内核 10.5.4。D 轮对应适配器 10.5.2、内核 10.5.1。用原始字节复算 SHA-256 并核对 E 批各版脱敏诊断。每条先定位原始明细的源、包版本、诊断码、签名类型及对应证书指纹，再在末尾找到同一诊断的重印。每版共有 28 条明细、28 条重印。

| 适配器 | 轮次与 UTC | 原始日志路径（相对 Git 目录下的 `r5-adapter-strict-20261206/`） | 原始日志 SHA-256 |
| --- | --- | --- | --- |
| 10.5.4 | `maintenance-host-01`，03:04:21.612632 至 03:04:34.024429 | `C/10.5.4/maintenance-host-01/restore.log` | `bbebd1f8797b7ef913d7af69f18de5104fafda41760a5ac7e2f43de8bcc5031e` |
| 10.5.2 | `maintenance-20261206T030431Z`，03:04:32.155794 至 03:04:39.893637 | `D/10.5.2/maintenance-20261206T030431Z/restore.out` | `6991184fd22af7fb59dd48ed269750c2a2a0aee9676bf6206ae3fbd4f1bf5aa0` |

| 第三方包及版本 | 签名类型 | 10.5.4 行号（NU3028 / NU3037） | 10.5.2 行号（NU3028 / NU3037） |
| --- | --- | --- | --- |
| `Castle.Core 4.4.0` | 仓库主签名 | 318 / 306 | 397 / 385 |
| `Castle.Core 5.1.0` | 仓库主签名 | 206 / 194 | 258 / 246 |
| `Castle.Core.AsyncInterceptor 2.1.0` | 仓库主签名 | 346 / 334 | 202 / 190 |
| `Microsoft.Extensions.DependencyModel 6.0.0` | 作者主签名 | 534 / 522 | 479 / 467 |
| `Microsoft.Extensions.DependencyModel 6.0.0` | 仓库副署 | 561 / 549 | 506 / 494 |
| `Nito.AsyncEx.Context 5.1.2` | 仓库主签名 | 427 / 415 | 453 / 441 |
| `Nito.AsyncEx.Coordination 5.1.2` | 仓库主签名 | 290 / 278 | 230 / 218 |
| `Nito.AsyncEx.Tasks 5.1.2` | 仓库主签名 | 508 / 496 | 369 / 357 |
| `Nito.Collections.Deque 1.1.1` | 仓库主签名 | 234 / 222 | 288 / 276 |
| `Nito.Disposables 2.2.1` | 仓库主签名 | 262 / 250 | 425 / 413 |
| `System.ComponentModel.Annotations 5.0.0` | 作者主签名 | 372 / 360 | 314 / 302 |
| `System.ComponentModel.Annotations 5.0.0` | 仓库副署 | 399 / 387 | 341 / 329 |
| `System.Diagnostics.EventLog 6.0.0` | 作者主签名 | 453 / 441 | 532 / 520 |
| `System.Diagnostics.EventLog 6.0.0` | 仓库副署 | 480 / 468 | 559 / 547 |

## 包签名和时间戳证书

| 代表包及签名类型 | 包签名证书 SHA-256 | 包签名证书行号（C / D） | 时间戳证书行号（C / D） | 原日志时间戳（维护机本地时间） |
| --- | --- | --- | --- | --- |
| `Castle.Core.AsyncInterceptor 2.1.0` 仓库主签名 | `5a2901d6ada3d18260b9c6dfe2133c95d74b9eef6ae0e5dc334c8454d1477df4` | 328 / 184 | 340 / 196 | 2022-03-18 04:15:24 |
| `Microsoft.Extensions.DependencyModel 6.0.0` 作者主签名 | `aa12da22a49bce7d5c1ae64cc1f3d892f150da76140f210abd2cbffca2c18a27` | 516 / 461 | 528 / 473 | 2021-10-28 06:57:55 |
| `Microsoft.Extensions.DependencyModel 6.0.0` 仓库副署 | `5a2901d6ada3d18260b9c6dfe2133c95d74b9eef6ae0e5dc334c8454d1477df4` | 543 / 488 | 555 / 500 | 2021-11-08 14:37:49 |

仓库签署证书主体为 `NuGet.org Repository by Microsoft`，作者签署证书主体为 `Microsoft Corporation`，两者由 `DigiCert SHA2 Assured ID Code Signing CA` 颁发。三处时间戳及两版全部 NU3028 均记录时间戳响应证书 `Symantec SHA256 TimeStamping Signer - G3`，SHA-256 为 `c474ce76007d02394e0da5e4de7c14c680f9e282013cfef653ef5db71fdf61f8`，原日志所列颁发者为 `Symantec SHA256 TimeStamping CA`。NU3037 报的是对应包签名的有效期届满，证书栏取自该包签名证书。NU3028 报的是时间戳链生成问题，证书栏取自时间戳响应的叶证书。

原日志记录 `ExplicitDistrust`，随后说明策略返回 `Deny`。该状态的可确认范围为时间戳链生成。日志未给出触发拒绝的具体叶证书、中间证书或根证书，也未给出使拒绝生效的策略规则和来源。签名证书到期日、时间戳证书颁发者和 SDK 信任材料摘要本身无法定位上述拒绝。

两轮维护机实际使用 macOS 27.2.1（26B131）、SDK 10.0.404（`2ab2854867`），还原显式启用 `DOTNET_NUGET_SIGNATURE_VERIFICATION=true`。C 原日志 33–34 行、D 原日志 44–45 行分别记录回退到 SDK 的代码签名和时间戳 bundle，文件均位于 `/usr/local/share/dotnet/sdk/10.0.404/trustedroots/`。两轮预检摘要一致。

| 用途 | 文件 | SHA-256 |
| --- | --- | --- |
| 代码签名 | `codesignctl.pem` | `77f5a5ab1d70964e0efabe14840decbd87a909990c48f55be2dda42702a17018` |
| 时间戳 | `timestampctl.pem` | `42188f73a3ddf2c10a24827def3a2ee004a4672851103c5a8fb3571e7e41760e` |

## UTM Windows 和 Barn Linux 的同字节对照

从 12 月 5 日双版历史业务轮的各自 30 包图及缓存取得代表包。两份历史缓存的签后归档互相匹配，也与 12 月 6 日重新从原日志所列 NuGet.org flat-container URL 下载的字节匹配。两台客体收到的是这些缓存归档的副本，分别在客体内重新核对 SHA-256。`dotnet nuget verify` 输出的内容哈希同时匹配两份历史业务图中对应 `libraries[].sha512`。两份 12 月 6 日失败回执对这两个包留有下载 URL 与诊断、签名及时间戳字段，未保留其签后归档或独立归档摘要。因此证据能直接绑定双平台归档和历史业务轮缓存，通过同一公开源、包版本及证书和时间戳字段对照失败轮。

| 包 | 本次签后归档 SHA-256 | 历史图及验签内容哈希 |
| --- | --- | --- |
| `Castle.Core.AsyncInterceptor 2.1.0` | `02251fdec50044fbaae19ea661f184681115b41e51240a9201ac60e3a46f5bf0` | `1vOovJnbjjoCFbPPNLvLTeiqJwoA+aRXkhXcgCQY0pi1eejGqCegJwl58pIIPH/uKDfUXnPIo7aqSrcXEyEH1Q==` |
| `Microsoft.Extensions.DependencyModel 6.0.0` | `d412f3c992751e7d37253a09788956e091a1761d071eb803d4516f6403748421` | `TD5QHg98m3+QhgEV1YVoNMl5KtBw/4rjfxLHO0e/YV9bPUBDKntApP4xdrVtGgCeQZHVfC2EXIGsdpRNrr87Pg==` |

两平台逐包运行 `dotnet nuget verify --all --verbosity detailed --configfile NuGet.Config <nupkg>`，配置仅登记 NuGet.org 公开源，使用现有默认信任和吊销策略。两边都在隔离目录临时解压官方原生 ARM64 SDK，解包前按 Microsoft 发布元数据核对归档 SHA-512。Microsoft 的平台说明列明 Windows 以系统默认根存储验签。Linux 先查找系统代码签名 bundle，未找到时回退到 SDK bundle，时间戳使用 SDK bundle。Microsoft 将 macOS 包签名验证列为不受支持。[平台和信任来源](https://learn.microsoft.com/en-us/dotnet/core/tools/nuget-signed-package-verification) · [验签命令](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-verify) · [官方 SDK 摘要](https://builds.dotnet.microsoft.com/dotnet/release-metadata/10.0/releases.json)

| 环境 | 验签信任来源 | `Castle.Core.AsyncInterceptor` | `Microsoft.Extensions.DependencyModel` |
| --- | --- | --- | --- |
| UTM Windows 11 Pro `10.0.26300.9974` ARM64，`win-arm64`，2026-12-06 04:04:26–04:05:18 UTC | 详细日志确认 .NET 选用 Windows 默认根存储，用于代码签名和时间戳 | 退出 0，仓库主签名及其时间戳通过 | 退出 0，作者主签名、仓库副署及各自时间戳通过 |
| Barn Ubuntu 24.04.5 LTS ARM64，内核 6.8.0-147-generic，`linux-arm64`，2026-12-06 04:06:45–04:06:53 UTC | 系统代码签名 bundle 路径不存在，详细日志确认使用 SDK 的两份回退 bundle，两者 SHA-256 均与原维护机一致 | 退出 0，仓库主签名及其时间戳通过 | 退出 0，作者主签名、仓库副署及各自时间戳通过 |

两个支持平台的详细输出均显示同一个时间戳叶证书，链向上经过 `Symantec SHA256 TimeStamping CA`（SHA-256 `f3516ddcc8afc808788bd8b0e840bda2b5e23c6244252ca3000bb6c87170402a`），再到 `VeriSign Universal Root Certification Authority`（SHA-256 `2399561127a57125de8cefea610ddf2fa078b5c8067f4e828290bfb860e84b3c`）。两平台的验签输出均未出现 NU3028 或 NU3037。Linux 的相同 bundle 和两个成功读回将差异缩小到平台验证环境或当轮被验证字节等边界，仍无法把 macOS 的 `Deny` 归到这条链上的某个节点。两平台核验范围是两个代表包的签名与时间戳。

## 余下的最小证据

- 若要定位原维护机的 `Deny`，需要该轮同一签名的只读链策略诊断。提交验证器实际构建的链、每个链节点的 SHA-256 和状态、报拒绝的节点及生效策略的名称或 OID 与来源，同时保留签名时间、验证时间、SDK commit、bundle 摘要和正常吊销设置。若宿主无法导出拒绝对应的节点或策略，保留已观察到的链状态和缺项。
- 若要求与 12 月 6 日失败轮作签后归档逐字节等同性判断，需要当轮代表包的原始签后归档或当轮计算的归档 SHA-256。现有历史缓存、公开源和内容哈希能够作为已记录的对照输入。
- 当时安排在指定版本与目标宿主后执行同版严格冷还原，再按结果留存各阶段证据。两版包侧判断为暂不能判定。[后续分版回执](../../../openspec/changes/archive/2026-12-06-verify-r5-adapter-strict-restore/tasks.md)

普通克隆可核查[回执索引](index.json)与[10.5.4 脱敏诊断](diagnostics-10.5.4.sanitized.json)、[10.5.2 脱敏诊断](diagnostics-10.5.2.sanitized.json)。本机复核的逐项原行号、两客体原始输出与退场读回登记在 Git 目录下 `r5-adapter-replay-20261206/B/handoff.md`。
