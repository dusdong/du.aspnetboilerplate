# 撤回历史框架预发布 `11.0.0-preview.1`

该批十一款框架包实际面向 .NET 10。版本线调整后，10.x 承载 .NET 10，11.x 预留给未来的 .NET 11，短期无 .NET 11 发行计划。常规安装使用 `v10.5.4` 完整框架组合。[`10.6.0-preview.1`](framework-10.6-preview-release.md) 已公开预发布，仅供隔离试用。[稳定安装](r5-public-install.md#webhook-出站保护安装) · [版本选择与迁移](r5-runtime-support-policy.md)

## GitHub 撤回结果

2026-12-11 在 `dusdong/du.aspnetboilerplate` 删除 Release 及其远端 tag。GitHub API 分别按 Release ID `477979244`、tag 名及 Git 引用回读，三项均为 HTTP 404。远端精确引用查询退出 2，稳定 Latest 仍指向 `v10.5.4`。[稳定发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4)

原附注 tag 对象为 `26ff4153e93a532564f7ce5c2f632fc2ad5e79a0`，原目标提交为 `ba05ec3d68cf5bba66db9b72a087303b14271794`。原 Release 附件 ID 为 `865344376`，仓内同字节副本 SHA-256 已复核为 `507d08df075383747594f33f7582ab08aab19f5c86245d96dc94d7c3675dc792`。[发行时回执](next-major-preview-release.md) · [校验附件副本](next-major-preview-public-checks.json) · [精确提交](https://github.com/dusdong/du.aspnetboilerplate/commit/ba05ec3d68cf5bba66db9b72a087303b14271794)

## NuGet 逐包状态

2026-12-11，nuget.org 所有者管理页逐个接受了十一款包的下架和弃用，每次只选中 `11.0.0-preview.1`。弃用原因为 `Other`，说明版本路线调整并链接到已发布的 `v10.5.4` 稳定组合。该组合依赖多个精确版本，弃用表单的单包替代字段留空。[稳定发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [NuGet 下架说明](https://learn.microsoft.com/en-us/nuget/nuget-org/policies/deleting-packages) · [NuGet 弃用说明](https://learn.microsoft.com/en-us/nuget/nuget-org/deprecate-packages)

匿名复验于 14:39:25–14:39:32 UTC 完成。十一条精确版本官网页面都显示已下架、已弃用，全球 V3 registration 的 `catalogEntry.listed` 均为 `false`、`deprecation.reasons` 均为 `["Other"]`，说明与官网一致。初次公开回读时全球索引仍有条目处于同步中，后续逐包复查确认已收敛。[全球索引示例](https://apiprod-mscdn.azureedge.net/v3/registration5-gz-semver2/du.abp/index.json) · [历史批次清单](next-major-preview-inventory.md#逐件清单如何使用)

| 包 ID | 全球列出状态 | 全球弃用状态 | 精确版本取件 |
| --- | --- | --- | --- |
| [Du.Abp](https://www.nuget.org/packages/Du.Abp/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.AspNetCore](https://www.nuget.org/packages/Du.Abp.AspNetCore/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.AspNetCore.SignalR](https://www.nuget.org/packages/Du.Abp.AspNetCore.SignalR/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.AutoMapper](https://www.nuget.org/packages/Du.Abp.AutoMapper/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.Castle.Log4Net](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.EntityFramework.Common](https://www.nuget.org/packages/Du.Abp.EntityFramework.Common/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.EntityFrameworkCore/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.Web.Common](https://www.nuget.org/packages/Du.Abp.Web.Common/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.Zero.Common](https://www.nuget.org/packages/Du.Abp.Zero.Common/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.ZeroCore](https://www.nuget.org/packages/Du.Abp.ZeroCore/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |
| [Du.Abp.ZeroCore.EntityFrameworkCore](https://www.nuget.org/packages/Du.Abp.ZeroCore.EntityFrameworkCore/11.0.0-preview.1) | 已下架 · `false` | 已弃用 · `Other` | HTTP 200 · 签后摘要一致 |

## 精确取件和冷还原

- 匿名通过 nuget.org 的精确版本下载入口取得历史 11 个签后归档。HTTP 均为 200，各包 SHA-256 与原发行校验附件一致。稳定组合的 13 个签后归档也全部可取得，SHA-256 与稳定清单一致。其中 `Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1` 是独立映射包。稳定组合的精确版本官网与全球索引均显示正常列出，且无弃用标记。[历史校验附件](next-major-preview-public-checks.json) · [稳定签后清单](r5-webhook-public-evidence/verified-downloads.json)
- macOS ARM64 上使用 .NET SDK `10.0.405`，从固定 Samples 提交 `19de4d9f0c2caaeb69af31a52fe3633d37750c15` 的两个独立副本还原 `net10.0` Web.Host。各自使用空包缓存、禁用 HTTP 缓存，并只配置 `https://api.nuget.org/v3/index.json`。历史组沿用原批映射中的六处直接精确引用，稳定组沿用源码的稳定引用。两组均退出 0，各解析 94 个包。两组各自的 13 个维护包的缓存签后 SHA-256 与匿名下载一致。本次复验覆盖下载和依赖还原。[历史引用映射](../../openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/candidate-mapping.json) · [历史运行复现](next-major-preview-public.md)
- 历史组首轮访问区域镜像 `nuget.azure.cn`，其中 `Du.Abp.AspNetCore`、`Du.Abp.ZeroCore` 和 `Du.Abp.ZeroCore.EntityFrameworkCore` 的版本索引缺少该精确版本，因 `NU1102` 退出 1。同轮官方全球 FlatContainer 对三件均返回该精确版本。重试使用进程专用环回 TCP 隧道到官方全球 CDN，保留 `api.nuget.org` 域名及 TLS 校验，成功后关闭隧道。
- 数据卷原始证据位于 `/Volumes/程序开发/Framework_abp/.duabp-10.6-withdraw.zOkLfK`。所有者操作与回读见 `owner-actions.jsonl`，匿名官网和全球索引见 `public-metadata-20261211143925130851.json`，下载见 `downloads-20261211143728236759/packages.json`，两组成功的还原命令、日志和逐包摘要见 `restore-preview-20261211143917069019/` 与 `restore-stable-20261211143254796990/`。区域镜像和全球 FlatContainer 对照见 `flatcontainer-route-readback.json`，首轮失败日志见 `restore-preview-20261211143728234296/restore.log`，隧道终态见 `global-route.json`。

已经安装此预发布的应用，先封存两入口的发布物、依赖图与可恢复备份，在隔离环境按实际直接引用固定到稳定组合的逐包版本，核对旧 Host、数据库及升级期间写入。如需在 .NET 10 上试用新预发布，可按[精确版本表](framework-10.6-preview-public.md#选定版本)显式降版并重新验收。[存量接续和受保护回退](r5-public-install.md#存量接续和受保护回退)
