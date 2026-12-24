# 历史符号包异常登记

核查日期为 2026-12-24。本登记依据开发工作区的只读 NuGet Registration 与符号端点核查结果生成。登记动作没有上传、删除、恢复或修改任何 NuGet 包。

## 登记结论

- 当前范围包含 25 个 `Du.Abp*` 包 ID，共 69 个已登记主包版本。
- 62 个历史版本的符号端点当前返回 HTTP 200，作为正向对照。
- 6 个 Listed 主包的 `10.5.4` 符号端点当前返回 HTTP 404，进入异常登记。
- `Du.Abp 11.0.0-preview.1` 的主包已 Unlisted，符号端点也返回 HTTP 404，单独登记，不并入 Listed 的 `10.5.4` 异常组。
- 公开数据不足以区分“从未上传”和“后来删除”。当前状态统一记为“符号端点未提供，历史原因未定”。

## Listed 主包的 10.5.4 异常

| 包 ID | 主包状态 | 主包发布时间（UTC） | Registration | 符号端点 | 当前结果 |
| --- | --- | --- | --- | --- | --- |
| `Du.Abp.AspNetCore.SignalR` | Listed | 2026-12-03T02:05:11.12+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.aspnetcore.signalr/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.aspnetcore.signalr/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.AspNetCore.SignalR/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.AspNetCore.SignalR/10.5.4?packageVersion=10.5.4) | HTTP 404 |
| `Du.Abp.AutoMapper` | Listed | 2026-12-03T02:11:21.34+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.automapper/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.automapper/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.AutoMapper/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.AutoMapper/10.5.4?packageVersion=10.5.4) | HTTP 404 |
| `Du.Abp.Castle.Log4Net` | Listed | 2026-12-03T02:14:29.977+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.castle.log4net/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.castle.log4net/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.Castle.Log4Net/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.Castle.Log4Net/10.5.4?packageVersion=10.5.4) | HTTP 404 |
| `Du.Abp.Zero.Common` | Listed | 2026-12-03T02:18:42.073+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zero.common/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zero.common/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.Zero.Common/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.Zero.Common/10.5.4?packageVersion=10.5.4) | HTTP 404 |
| `Du.Abp.ZeroCore` | Listed | 2026-12-03T02:32:44.18+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zerocore/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zerocore/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.ZeroCore/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.ZeroCore/10.5.4?packageVersion=10.5.4) | HTTP 404 |
| `Du.Abp.ZeroCore.EntityFrameworkCore` | Listed | 2026-12-03T02:58:00.877+00:00 | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zerocore.entityframeworkcore/10.5.4.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp.zerocore.entityframeworkcore/10.5.4.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp.ZeroCore.EntityFrameworkCore/10.5.4?packageVersion=10.5.4](https://www.nuget.org/api/v2/symbolpackage/Du.Abp.ZeroCore.EntityFrameworkCore/10.5.4?packageVersion=10.5.4) | HTTP 404 |

## 独立的 Unlisted 预览记录

| 包 ID | 主包状态 | Registration | 符号端点 | 当前结果 |
| --- | --- | --- | --- | --- |
| `Du.Abp` `11.0.0-preview.1` | Unlisted | [https://api.nuget.org/v3/registration5-gz-semver2/du.abp/11.0.0-preview.1.json](https://api.nuget.org/v3/registration5-gz-semver2/du.abp/11.0.0-preview.1.json) | [https://www.nuget.org/api/v2/symbolpackage/Du.Abp/11.0.0-preview.1?packageVersion=11.0.0-preview.1](https://www.nuget.org/api/v2/symbolpackage/Du.Abp/11.0.0-preview.1?packageVersion=11.0.0-preview.1) | HTTP 404 |

## 证据与限制

- Registration 和主包发布时间、Listed 状态以及符号端点状态来自同一轮只读核查。
- 62 个 HTTP 200 历史版本用于证明当前符号服务仍可提供其他历史包，不能证明上述 6 个版本曾经成功上传。
- 当前没有取得 NuGet 服务端删除记录，也没有取得这 6 个版本的历史上传成功回执。
- 在补充证据前，不自动补传、不恢复历史符号、不修改正式账本、标签、草稿或默认版本。

关闭条件是取得 NuGet 服务端记录或旧上传成功回执，能够区分从未上传与后来删除，或由维护者另行接受证据不足并批准独立恢复计划。

## 只读证据位置

完整原件保存在开发工作区私有目录：

`/Volumes/程序开发/Framework_abp/du.aspnetboilerplate.workspace/.local-runs/symbol-history-audit-20261224/`

关键文件摘要如下。

- `historical-symbol-status.json` SHA-256 `fa77c842abea0f21c59e06e6dc31f9086dcec3d899214f6a0eb032054d85beaa`
- `historical-symbol-summary.json` SHA-256 `47b61599d3120e6d8fdaaf3429b2cb07209cad7cfc83851b52b18922801407fe`
- `history-audit.md` SHA-256 `cecc08fb30be786703860c610c5040db4b2a5d9cdcbae2804839bb3d8ca7cb02`
