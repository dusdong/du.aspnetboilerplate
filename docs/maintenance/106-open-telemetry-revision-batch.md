# 10.6 OpenTelemetry 独立修订批准备记录

本文件对应根工作区 `prepare-106-release-batch-plans` 的 OpenTelemetry 独立修订批。当前交付只保存公开维护材料和只读草案，不代表包已经重新制备、签名、上传或公开。

## 当前结论

- 新批标识为 `106-open-telemetry-revision-20261224`。
- 原定稿母本摘要按发行工具固定为 `40ed1967f141b326525acd1fb1d6284883ba453caafc1e62314219b5f917bc41`。母本目录不在当前发行仓工作树，未重新计算该摘要。
- 现有工具登记的历史观测修订摘要为 `b3f7063cce833d4e7030f5d34d2d0f833c46e85d89a47ab3ec25bbbe029dc105`。该值来自 `eng/rehearse_106_stable_release.py` 和已有维护文档，只作为历史参照，未作为本批新摘要。
- 新批不分配新的数字序号，也不继承、覆盖或改写原序号 13、14 的意向和回执。原序号仅作为只读来源位置参考。
- 当前状态为 `blocked`。`VERSIONS`、`REFERENCE`、`EXTERNAL`、`LOCK` 和母本目录均缺失，且当前经典仓指针 `a910ecf9719ae91bbc538d534ad225432159e0bc` 不等于定稿生产指针 `9ef84628b87b93579accc0766de9cf542bc49cd8`。在恢复相同生产基线前不得调用制备入口。

草案文件如下

- [父清单草案](106-open-telemetry-revision-parent-manifest.draft.json)
- [修订清单草案](106-open-telemetry-revision-manifest.draft.json)
- [独立账本草案](106-open-telemetry-revision-ledger.draft.json)

## 包与依赖登记

修订范围只包含以下两个新批账本键。包文件名和版本沿用稳定包身份，摘要和字节数保留为空，直到取得独立原件并运行 `revise` 后再写入。

| 账本键 | 类型 | 包 ID | 版本 | 文件名 | 原序号只读参考 |
| --- | --- | --- | --- | --- | --- |
| `otel-main` | `nupkg` | `Du.Abp.OpenTelemetry` | `0.2.0` | `Du.Abp.OpenTelemetry.0.2.0.nupkg` | 13 |
| `otel-symbols` | `snupkg` | `Du.Abp.OpenTelemetry` | `0.2.0` | `Du.Abp.OpenTelemetry.0.2.0.snupkg` | 14 |

主包来源登记为 `https://github.com/dusdong/aspnetboilerplate.git` 的生产提交 `9ef84628b87b93579accc0766de9cf542bc49cd8`。直接依赖从 `eng/prepare_106_stable_packages.py` 的 `expected_deps` 和 `eng/mit14-preview/inventory.json` 交叉核对，包含以下固定版本

- `AspectInjector` `2.9.0`
- `Du.Abp` `[10.6.0]`
- `Hangfire.Core` `1.8.25`
- `Microsoft.Bcl.Cryptography` `11.0.1`
- `Microsoft.Data.SqlClient` `8.0.0`
- `OpenTelemetry.Exporter.OpenTelemetryProtocol` `1.22.0`
- `OpenTelemetry.Extensions.Hosting` `1.22.0`
- `OpenTelemetry.Instrumentation.AspNetCore` `1.22.0`
- `OpenTelemetry.Instrumentation.Hangfire` `1.22.0-beta.1`
- `OpenTelemetry.Instrumentation.Http` `1.22.0`
- `OpenTelemetry.Instrumentation.SqlClient` `1.22.0`

其中 `OpenTelemetry.Instrumentation.Hangfire` 的 `1.22.0-beta.1` 是 Mit14 预览依赖声明中的精确版本。该依赖保留原来源和 Apache-2.0 许可说明，不删除、不替换，也不增加专用上传路径。

## 预检与验收边界

取得完整输入后，只能按以下顺序执行

1. 用 `python3 -B eng/prepare_106_stable_packages.py revise` 在新目录复核母本，导出同一生产提交的源码，重新制备 OpenTelemetry 主包和符号包。
2. 用 `python3 -B eng/prepare_106_stable_packages.py verify` 核对新清单、包成员、直接依赖、DLL、PDB、CodeView、Source Link 和独立锁。
3. 用只读索引和独立账本草案核对主包与符号包一一对应。任何摘要变化、主符脱钩、旧批对象误引用、目标已占用、未知响应或证据缺失都保留首败并停止。
4. 另获维护者发行授权后，才可以为同一新批创建单件意向。官方 CLI 仍使用 `dotnet nuget push`，禁止 `--skip-duplicate`、外层自动重试和特殊上传分支。主包和符号包保持独立验收。

未取得上述输入和授权前，账本草案中的 `actionsAllowed` 固定为 `false`，不创建真实意向，不发送请求，不改变正式账本、标签、草稿、Release、默认版本或生产状态。

## 已执行的离线核验

- 已记录发行仓基线 HEAD `a256e47624531161680315588ae0a90da9ee192da4`、分支 `main` 和目标仓工作树状态。
- 已读取稳定索引中的 OpenTelemetry 主包 DLL、PDB、成员摘要和原序号 13、14，并将其作为父清单只读事实写入草案。
- 已从制备工具和 Mit14 预览索引核对依赖闭包，确认 Hangfire 插桩 beta 版本仍为 `1.22.0-beta.1`。
- 已按缺失版本表探测 `revise` 入口。首败为缺失独立版本表，进程退出码为 `1`，没有创建包输出。
- 未运行任何上传、登录、签名、标签、Release 或正式账本写入操作。
