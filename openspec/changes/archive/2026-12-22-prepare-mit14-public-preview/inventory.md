# Mit14 公开预览本地冻结清单

2026-12-22。复用已签引擎，另制 26 对主包和符号，共 52 个新文件。对应版本已在 nuget.org 公开，见[签后验收](evidence.md#公开验收)。四扩展首制的 `0.2.0-preview.1` 缺少 Source Link，已拒收并一起换号。八件集成和两件观测仍为 `0.2.0-preview.1`。

## 取件与前置顺序

按成品 nuspec 复核 40 条受控直接依赖。前置序号指本表精确版本，例如第 3 行要求 `Du.AutoMapper [14.0.2]`。同层互不依赖。正式上传时逐件等直接前置通过公开验签，符号另等对应主包。依赖发生变化时重算下游。

| 序号 | 层 | 包 ID | 冻结版本 | 直接前置序号 | 来源与处置 |
| --- | --- | --- | --- | --- | --- |
| 1 | 0 | `Du.AutoMapper` | `14.0.2` | — | 引擎复用 |
| 2 | 1 | `Du.Abp` | `10.6.0-preview.2` | — | 经典新制 |
| 3 | 1 | `Du.AutoMapper.Collection` | `11.0.2-preview.1` | 1 | 集合新制 |
| 4 | 2 | `Du.Abp.AspNetCore.SignalR` | `10.6.0-preview.2` | 2 | 经典新制 |
| 5 | 2 | `Du.Abp.AutoMapper` | `10.6.0-preview.2` | 2、1、3 | 经典新制 |
| 6 | 2 | `Du.Abp.Castle.Log4Net` | `10.6.0-preview.2` | 2 | 经典新制 |
| 7 | 2 | `Du.Abp.EntityFramework.Common` | `10.6.0-preview.2` | 2 | 经典新制 |
| 8 | 2 | `Du.Abp.HangFire.AspNetCore` | `0.2.0-preview.1` | 2 | 集成新制 |
| 9 | 2 | `Du.Abp.MailKit` | `0.2.0-preview.1` | 2 | 集成新制 |
| 10 | 2 | `Du.Abp.OpenTelemetry` | `0.2.0-preview.1` | 2 | 观测新制 |
| 11 | 2 | `Du.Abp.RedisCache` | `0.2.0-preview.1` | 2 | 集成新制 |
| 12 | 2 | `Du.Abp.Web.Common` | `10.6.0-preview.2` | 2 | 经典新制 |
| 13 | 2 | `Du.Abp.Zero.Common` | `10.6.0-preview.2` | 2 | 经典新制 |
| 14 | 3 | `Du.Abp.AspNetCore` | `10.6.0-preview.2` | 2、12 | 经典新制 |
| 15 | 3 | `Du.Abp.EntityFrameworkCore` | `10.6.0-preview.2` | 7 | 经典新制 |
| 16 | 3 | `Du.Abp.Extension` | `0.2.0-preview.2` | 5、13 | 扩展新制 |
| 17 | 3 | `Du.Abp.Zero.Ldap` | `0.2.0-preview.1` | 13 | 集成新制 |
| 18 | 3 | `Du.Abp.ZeroCore` | `10.6.0-preview.2` | 13 | 经典新制 |
| 19 | 4 | `Du.Abp.HtmlSanitizer` | `0.2.0-preview.1` | 2、14 | 集成新制 |
| 20 | 4 | `Du.Abp.Serilog` | `0.2.0-preview.1` | 14 | 观测新制 |
| 21 | 4 | `Du.Abp.SqlSugar` | `0.2.0-preview.2` | 2、16 | 扩展新制 |
| 22 | 4 | `Du.Abp.Web.Extension` | `0.2.0-preview.2` | 14、16 | 扩展新制 |
| 23 | 4 | `Du.Abp.ZeroCore.EntityFrameworkCore` | `10.6.0-preview.2` | 15、18 | 经典新制 |
| 24 | 4 | `Du.Abp.ZeroCore.OpenIddict` | `0.2.0-preview.1` | 18 | 集成新制 |
| 25 | 5 | `Du.Abp.AspNetCore.OpenIddict` | `0.2.0-preview.1` | 14、18、24 | 集成新制 |
| 26 | 5 | `Du.Abp.Infrastructure` | `0.2.0-preview.2` | 14、15、16、21 | 扩展新制 |
| 27 | 5 | `Du.Abp.ZeroCore.OpenIddict.EntityFrameworkCore` | `0.2.0-preview.1` | 13、23、24 | 集成新制 |

## 生产来源、许可与通知

| 表中组别 | 生产仓库与提交 | 核对结果 |
| --- | --- | --- |
| 引擎 | AutoMapper `c83883c944a898cbaca4a86f1da5a9312dbadddf` | 复用签后主包、原符号和公开 PDB 证据，保留 MIT、原作者和图标，不进上传队列 |
| 集合 | AutoMapper.Collection `2348eabcbb04040d4dbcf760072c96f71c458ea7` | 保留 Tyler Carlson 的 MIT 全文和原强名。集合与引擎均提供 net8.0 资产 |
| 经典、集成、观测 | aspnetboilerplate `ddc17c19d2aa18c43e8cfedc8a6dbed2ad0a93f4` | 21 对 net10.0。适配器使用唯一 Abp.AutoMapper 工程。经典和集成保留 Volosoft MIT 及适用的 Fody、ConfigureAwait.Fody 通知 |
| 四扩展 | aspnetboilerplate `88f14c4f86dc326eb7b19cef32e0821c925ec9e5` | 4 对 net10.0。保留原 Volosoft MIT 与各包 NOTICE.md，Infrastructure 另附 `licenses/ModuleZeroTemplate.LICENSE` |

- [四扩展生产提交](https://github.com/dusdong/aspnetboilerplate/commit/88f14c4f86dc326eb7b19cef32e0821c925ec9e5)只在上述经典提交上独立重写 `src/Abp.Extension/Helpers/CommonHelper.cs` 和 `src/Abp.Extension/ComponentModel/GenericListTypeConverter.cs`，并调整 `test/Unified.Extensions.Consumer/Program.cs`。三份原文均匿名读回并核对摘要。其余未变源码按已验公开树及 Git blob 对照。制备工具、叠加配置、README 和通知作为独立输入登记。
- 两项观测的自研部分、共享 `OtlpSettings.cs` 及四扩展有权许可的部分采用 MIT。保留既有署名，无署名处用 dusdong。观测包列明 AspectInjector 织入要求，保留适用的 Apache-2.0 全文。第三方依赖仍按各自许可处理。
- 自动设置的七个配置文件所用示例已取得 MIT 发行权确认，保留 Never.Net 署名。后台任务注释引用的 94pm 原页返回 404，保留出处，无法独立核查原文或据此推断授权。Web.Extension 的控制器与路由约定已对照参考说明。SqlSugar 当前生产树未见 Blog.Core 引用或部署示例。

## 发行仓基线与公开前置

以下是本地冻结时读取的发行仓 `b00e82dfc1fd7372bf41df88771f141e5aebeb4a` 七个 gitlink。冻结时经典仓指针在四扩展提交的父提交，引擎生产提交也与指针不同。[最终协调提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a8c8a99753772d579d267a7e923fc0f5f7578817)仅将经典仓前进至 `88f14c4f86dc326eb7b19cef32e0821c925ec9e5`，其他六针照表保留。公开前已重读七项，核对生产来源、清单、附注标签目标和工作流 SHA。

| 子仓 | 对照提交 |
| --- | --- |
| AutoMapper | `a8884f38ee2550b2f7d58cff6d108b6fa538c61b` |
| AutoMapper.Collection | `2348eabcbb04040d4dbcf760072c96f71c458ea7` |
| abp-ng2-module | `e2cb3347d19f91b7adee6e844a3bc824fa3fe521` |
| abp-web-resources | `991de35cc794041c3e8913f5c3f7bdc5a414ab17` |
| aspnetboilerplate | `ddc17c19d2aa18c43e8cfedc8a6dbed2ad0a93f4` |
| aspnetboilerplate-samples | `9ef7bdb5f1fe5bfb0fc3a5e560da594aa5172558` |
| module-zero-core-template | `91dffff659ce485207874b7f74af7e726d79d412` |

2026-12-22 制备阶段匿名查询时，复用件、集合与经典十一件的包页显示 dusdong，其余十四个 ID 的包页与版本索引返回 404，26 个新版本均未见占用。维护方确认账号控制权、十二个已有 ID 的更新权限、十四个新 ID 的申请权限及无其他在途提交或预留。该阶段未登录或预留名称。随后按规范化版本核排序和占用，复查旧意向、草稿、owner、scope、前缀及首发资格。实际权限限制与处置见[逐件发行](evidence.md#逐件发行)。
