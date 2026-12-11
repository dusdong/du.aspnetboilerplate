# 11.0.0-preview.1 冻结批次核对

2026-12-11 13:47–13:54（北京时间）完成任务 1.1。十一份主包、十一份符号包、四类回执及两个沿用映射包均与冻结记录相符。公开索引尚未显示本批版本。当前依赖审计命中冻结包实际要求的运行时依赖，仍需在公开放行前记录处理决定。[OpenSpec 任务](../../openspec/changes/publish-next-major-preview/tasks.md) · [冻结制备回执](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/receipt.md)

## 取件和复算

从保管人取得 `Du.Abp-11.0.0-preview.1-377d7acc.zip`。在包含冻结记录的协调仓克隆根目录执行。命令使用 Python 3.11 或以上，只读 Git 对象和 ZIP，在临时目录自动解包并清理，将确定性的 JSON 写到标准输出。

```sh
pickup=/path/to/Du.Abp-11.0.0-preview.1-377d7acc.zip
python3 -B eng/inventory_next_major_preview.py --zip "$pickup" |
  cmp - docs/maintenance/next-major-preview-inventory.json
```

ZIP SHA-256 为 `9ad1d1c1ea2c5b6df22a9d4bbaa3c965dd0ab3a3414246913f82d465144cd13f`。核对器从协调仓 `0feb0adee7c4b60f27c77f5e103306af1de903e3` 的 Git 对象读取独立清单，其 SHA-256 为 `e380b491f75a3c9c445ba16d2a02c495588bd7263da197b1fd368a577da548fd`。三份 ZIP 内摘要表也与已复算的实物对账。四类回执分别核对最小后端、映射、Samples 及 871 条 Source Link 记录。实际框架生产提交 `377d7accb604d5b740a4bd9389e438a7d3a207dd` 的树为 `10d7ade134382e12d07187c7901708cacdebca46`。协调仓冻结接入提交 `e927ee9511411fc95e780aef9c7958cba392aef2`、开工 HEAD、暂存和本机检出均指向清单所列的同六个 gitlink。生产取件与 C3 使用同一版本，归档和载荷摘要按冻结记录区分。[独立冻结清单](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/manifest.json) · [C3 逐件对照](../../openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/c3-comparison.json)

## 逐件清单如何使用

[`next-major-preview-inventory.json`](next-major-preview-inventory.json) 的 `items` 用 `packageId`、`version`、`kind` 标识每件归档。每行登记精确文件名、相对解包根的路径、归档长度和 SHA-256、nuspec SHA-256、DLL 或 PDB 成员路径和冻结摘要。每行 `dependencies` 逐字保留实际 nuspec 的直接依赖属性。按原件复算得出的摘要用于上传输入及公开内容对照。后续步骤另填服务器签后整件摘要、运行及符号服务观测。

`prerequisites` 列出须先完成公开核验的主包身份，`source` 的 `batch` 表示本批，`reuse` 表示 `independentReuse` 中已经发行的固定版本。主包 `releaseWave` 与 `mainReleaseWaves` 给出批内最早放行层级。以逐件的直接前序为准，同层顺序按所需前序和托管串行入口安排。每件符号的前序为它自己的签后主包。

| 主包层级 | 主包 | 签后前序 |
| --- | --- | --- |
| 1 | `Du.Abp` | 无 |
| 2 | `Du.Abp.AspNetCore.SignalR`、`Du.Abp.Castle.Log4Net`、`Du.Abp.EntityFramework.Common`、`Du.Abp.Web.Common`、`Du.Abp.Zero.Common` | `Du.Abp` |
| 2 | `Du.Abp.AutoMapper` | `Du.Abp`、`Du.AutoMapper [14.0.1]`、`Du.AutoMapper.Collection [11.0.1]` |
| 3 | `Du.Abp.AspNetCore` | `Du.Abp`、`Du.Abp.Web.Common` |
| 3 | `Du.Abp.EntityFrameworkCore` | `Du.Abp.EntityFramework.Common` |
| 3 | `Du.Abp.ZeroCore` | `Du.Abp.Zero.Common` |
| 4 | `Du.Abp.ZeroCore.EntityFrameworkCore` | `Du.Abp.EntityFrameworkCore`、`Du.Abp.ZeroCore` |

两个沿用包从 NuGet 全球 CDN 和区域 CDN 分别匿名读取，整件 SHA-256 与冻结映射一致，`dotnet nuget verify --all` 通过。仓库签名的证书 SHA-256 指纹为 `1F4B311D9ACC115C8DC8018B5A49E00FCE6DA8E2855F9F014CA6F34570BC482D`。从签后包读取的生产提交分别为 `54f6277af80783e5d07e896f75df0dcc0c4b4502` 和 `306b49d7a59b7335a61d8116e1ab2f623a04740e`，两份 `lib/net8.0` 的 DLL 摘要与冻结实载记录相同。协调仓映射 gitlink 记录源码组合，沿用包的生产身份从各自实包登记。`Du.AutoMapper` 另有第三方依赖 `Microsoft.Extensions.Options 8.0.0`，归档映射的依赖字段登记维护包边。引擎公开索引同时有 `14.0.2`，本批 nuspec 固定 `[14.0.1]`。[引擎公开版本](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) · [集合公开版本](https://www.nuget.org/packages/Du.AutoMapper.Collection/11.0.1)

## 公开版本和托管发行观测

13:47–13:50，匿名用 NuGet 官方全球 CDN 的 V3 flat-container、`api.nuget.org` 经 HTTP 302 转到区域 CDN 的 V3 flat-container，以及 `www.nuget.org` V2 `FindPackagesById` 核对。三处十一份版本清单均 HTTP 200，版本集合一致。十一份 V2 精确 `11.0.0-preview.1` 查询均 404，`Du.Abp 10.5.4` 同端点对照返回 200。结果与设计中的 13:33 观察一致。

| 包 | 当时可见版本 |
| --- | --- |
| `Du.Abp`、`Du.Abp.AspNetCore.SignalR`、`Du.Abp.Castle.Log4Net`、`Du.Abp.Zero.Common`、`Du.Abp.ZeroCore`、`Du.Abp.ZeroCore.EntityFrameworkCore` | `10.5.1`、`10.5.4` |
| `Du.Abp.AspNetCore`、`Du.Abp.AutoMapper` | `10.5.1`、`10.5.2`、`10.5.4` |
| `Du.Abp.EntityFramework.Common`、`Du.Abp.EntityFrameworkCore`、`Du.Abp.Web.Common` | `10.5.1` |

13:47–13:51，对 `dusdong/du.aspnetboilerplate` 做以下只读核对。

| 检查 | 结果 |
| --- | --- |
| Git 远端 | `main` 指向开工 HEAD。精确匹配 `refs/tags/v11.0.0-preview.1` 及解引用的查询无记录，`git ls-remote --exit-code` 退出 2，本地同名 ref 查询同样为空。 |
| Actions | 10 个登记工作流，四个发行入口属于 R5。目标工作流的 runs 端点返回 404，按目标 tag 过滤为 0 条。开工 SHA 有两个成功的普通验证运行，`verify-r5-anonymous.yml` 的 [48701519277](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48701519277) 和 `verify-maintenance-python.yml` 的 [48701519169](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48701519169)，均为首次尝试。 |
| Release 和草稿 | 按目标 tag 查询返回 404。用 GitHub 报告有 push 权限的 `dusdong` 读取已分页列表，五个可见 Release 均无草稿。本轮列表新增可见的稳定 `v10.5.5`（ID `470744021`），Latest 端点仍返回 `v10.5.4`（ID `467126422`），十一份 NuGet 索引均无 `10.5.5`。 |
| GitHub 权限与环境 | 认证的仓库 GET 显示当前账号有 admin/push，Actions 已启用，默认工作流令牌权限为 read。可见环境仅 `nuget-r5`，部署策略仅列 `main` 分支。该结果覆盖读取时的 GitHub 账号与仓库配置。 |
| NuGet 账号 | 匿名核对只覆盖公开读权限。十一包写权限、受信任发布账号和策略对拟建工作流与环境的绑定、已提交但未公开的上传状态，都待在对应账号中核实。截至本次查询尚无该工作流的实际权限或仅登录结果。 |

版本、tag、运行、草稿的空结果限于本次查询条件和时间。公开操作前按发行设计重读。[GitHub Release 列表权限](https://docs.github.com/en/rest/releases/releases#list-releases) · [NuGet Trusted Publishing](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing) · [变更设计](../../openspec/changes/publish-next-major-preview/design.md)

## 相关依赖审计

Windows 运行 `48696492933/1` 的构建仍有 239 条历史警告。其还原日志的 125 条 `NU1901–NU1903` 按包、版本及公告去重为 22 项。重新读取 NuGet 全球 CDN 的 VulnerabilityInfo 索引和两页，索引水位为 `2026-12-11T05:33:20.636857Z`，基础页覆盖 675 个包 ID，更新页为空对象。区域索引水位停在 2023，审计采用全球页。用仓内 `NuGet.Versioning` 入口将实际四份冻结 `project.assets.json` 的包身份及解析版本和公告区间匹配。下表的运行资产指还原图所选 DLL，覆盖范围见实测回执。[Windows 证据](../../openspec/changes/archive/2026-12-11-deliver-next-major-core-source/receipt.md#windows-x64) · [NuGet 公告格式](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) · [区间匹配实现](../../eng/match_r5_nuget_consumer_graphs.py)

| 冻结入口 | 解析包数 | 当前公告命中 |
| --- | ---: | --- |
| 最小后端 | 48 | `Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15`，选中运行资产 |
| 映射探针 | 46 | 0 |
| Samples Web.Host | 94 | `Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15` 与 `Microsoft.Bcl.Cryptography 10.0.2`，均选中运行资产 |
| Samples Migrator | 66 | 0 |

- **框架包的发行差异。** 冻结 `Du.Abp.AspNetCore` nuspec 直接要求 `Microsoft.AspNetCore.Mvc.NewtonsoftJson 10.0.15`，实测两图解析到该下限。公告命中 `[10.0.0, 10.0.15]`，修复版为 `10.0.16`。这是同生产树 Windows 审计已有告警，也是本批公开安装的待处置项。放行前应由维护者确定经验证的处置。若改冻结内容，须核准新批次并重跑受影响的验收。[GHSA-ffhp-5cmr-mj35](https://github.com/advisories/GHSA-ffhp-5cmr-mj35)
- **消费组合的差异。** Samples Web.Host 由 `Microsoft.IdentityModel.Tokens` 引入 `Microsoft.Bcl.Cryptography 10.0.2`。当前公告同样覆盖到 `10.0.15`，修复版为 `10.0.16`。四图的 NuGet 包节点不含 `System.Text.Json`，共享运行时仍须单独判断。冻结消费基线的 .NET `10.0.15` 落入两则共享运行时公告，修复版均为 `10.0.16`。公开消费需记录目标实际解析包和实载共享运行时，处置证据当前待补。[GHSA-jhxf-6qff-p2jg](https://github.com/advisories/GHSA-jhxf-6qff-p2jg) · [GHSA-mr7c-36pq-2g89](https://github.com/advisories/GHSA-mr7c-36pq-2g89)
- **历史噪声和已审处置。** Windows 告警中的 `Microsoft.Build.Tasks.Git 8.0.0` 属于构建侧，未出现在四份消费图。其他 Windows 告警的 `NuGet.Packaging`、`NuGet.Protocol`、`SharpCompress`、`Snappier`、`Pkcs` 的被告警版本和 `Xml` 的被告警版本均未在四图命中。上游 `AutoMapper 14.0.0` 仍命中三则公告，实际两份映射包与已有回补证据中的签后实物一致，按同 DLL 保留既有结论及实际低栈未观测的边界。[既有同 DLL 审查](r5-public-patch-review.md#逐项处置与四入口公告匹配)

## 依赖修订安排

上表保留框架 `377d7acc` 的取证结果。下一批提高框架声明的 NewtonsoftJson 下限，在实际引入 Bcl.Cryptography 的 Samples Host 修复消费选择，并在已修复的共享框架上重跑四入口。拟采用 SDK `10.0.405` 与共享框架 `10.0.16`，具体版本、命中清单和实载结果随新批交付。[修订设计与官方公告](../../openspec/changes/remediate-next-major-preview-dependencies/design.md) · [实施清单](../../openspec/changes/remediate-next-major-preview-dependencies/tasks.md)

## 回归记录

macOS ARM64、Python 3.14.7。本轮在原工作树读实际冻结 ZIP，清单生成及逐字节比对通过。将临时副本中的 `Du.Abp` 换成实际同版本 C3 主包，既有核对器退出 1 并定位文件，补回冻结主包后退出 0。新增 5 项清单测试和原 24 项交接测试均通过，OpenSpec 全仓严格校验通过 18/18。操作及证据保存在本机 `.git/preview-prep-session/p1/`，包括有时间及退出码的命令记录、GitHub 和 NuGet 读取、审计匹配及验签输出。托管工作流准备、公开包和符号验收、账号验证按各任务后续执行。
