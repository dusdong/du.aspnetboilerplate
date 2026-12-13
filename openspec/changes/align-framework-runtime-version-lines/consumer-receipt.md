# 10.6.0-preview.1 正式实包消费回执

2026-12-11 在 macOS 27.2.1（26B131）ARM64 上，以 SDK `10.0.405`、.NET 和 ASP.NET Core `10.0.16` 验收正式批。最小后端和映射探针使用各自的空 NuGet 缓存，公开 .NET 9 对照和候选不兼容反例也分别使用空缓存。验收使用 SQLite Provider `10.0.15`（候选）和 `9.0.18`（公开对照，仅还原）。候选宿主实载原生 SQLite `3.53.3`。原始日志、还原图、SQLite 库、产物和缓存保存在本机数据卷。

## 输入和取件

- 协调仓命令工作目录为 `/Volumes/程序开发/Framework_abp/du.aspnetboilerplate`，HEAD 为 `ef66ec799d781da95ec3df5d47bc9f77dadde6a3`。本次运行用工作树中的核验器，报告逐文件记录脚本及消费者输入摘要。框架生产提交是 `1d0df7d39cabdf131855e11c8a4301a1eb687016`，树为 `908b10f4e85ee756128dde6fa12b229a1a5e5e3a`。[正式制包回执](package-build.md#正式归档及复算证据)
- 正式实物根目录是 `/Volumes/程序开发/Framework_abp/.duabp-10.6-packages.1YCvMa/official`。对账 `modules/manifest.json`（`5b876c1e0182b8c72bed9935a59d61c719b42dcaf2ad3a35a94a7d2686e39fd0`）、`nupkg.sha256`（`af50938bbe3d0cc9fd799a4cbcb75dff5de58937e434e91507934a2da8cdb291`）和 `snupkg.sha256`（`e23ba0fa3a1e96f79c55ba1f0e165b32966ff8b0f1100107cf73980cf0c6248a`），重算十一对归档并核对清单中的生产模式、映射、SDK 和核心基线。候选框架依赖取自此批次的文件源，公开依赖通过 nuget.org 还原。
- 映射探针沿用制包阶段以同一正式实物运行的回执。重算五份探针文件和固定模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 的五份 Git blob，与用于构建的复制件全部相符。重算本批依赖归档、公开沿用归档、所选 DLL、构建输出和回执里的实载摘要。

## 最小后端与版本边界

主仓执行下列命令，首次完整核验即退出 0，十四阶段全部通过。每次运行在证据根目录下创建新目录。

```sh
python3 -B eng/verify_next_major_consumer.py \
  --dotnet /usr/local/share/dotnet/dotnet \
  --production-candidate "$official" --evidence-root "$consumer_evidence"
```

| 验证 | 实际结果 |
| --- | --- |
| `net10.0` 冷还原、构建 | 还原退出 0，解析 48 包。五个框架包的同目标 nuspec 和实际图均含五条 `[10.6.0-preview.1]` 精确边。默认 NewtonsoftJson 从框架入口解析为 `10.0.16`。Release 构建退出 0，0 警告、0 错误。 |
| HTTP 与 SQLite | PID `96795` 监听回环端口 `49462`。POST 返回 201，SQLite 活动事务和同一 ABP 工作单元的 `Completed` 事件相符。GET 返回 200，使用另一请求、DI 作用域、工作单元和 DbContext。独立只读 SQL `SELECT Id, Value FROM Records` 查得唯一记录 `8df27508-4dd1-45f5-b9c6-927f43e5fd1b / r2-sqlite`，与两次响应一致。 |
| 实载与关停 | 五份框架 DLL 的程序集身份和摘要与批准归档、还原资产和 Release 输出逐件一致。进程实载路径指向 `Microsoft.NETCore.App` 和 `Microsoft.AspNetCore.App` `10.0.16`，以及 macOS ARM64 的原生 SQLite。宿主关停退出 0，复查该 PID 已退出且回环端口无监听者。 |
| 公开 `net9.0` | 同一项目精确引用 `Du.Abp.AspNetCore [10.5.4]` 和 `Du.Abp.EntityFrameworkCore [10.5.1]`，冷还原退出 0。解析 66 包，五份公开框架主包及 `net9.0` DLL 的签后原件摘要与登记证据一致。 |
| 候选 `net9.0` | 同一项目从另一空缓存精确引用同批两个入口，缓存中两包均与成功用例的归档同字节。还原退出 1，两个包均报 `NU1202`，日志只出现这类 NuGet 错误。 |
| 缺边反例 | 隔离副本移除 `Du.Abp.AspNetCore → Du.Abp`。还原退出 0，五包仍可达，nuspec 核验与包图入口均拒绝该输入，退出 1 并定位缺边。 |
| 历史版本混入 | `--check-candidate-graph ... --candidate-version 10.6.0-preview.1` 对真实包图退出 0。对替换为 `Du.Abp/11.0.0-preview.1` 的图副本退出 1，并明确列出混入的包。 |

还原日志出现 SDK 的 workload 核验提示。包还原退出码和实际资产均符合上表，SDK 保持 `10.0.405`。首次用系统 `sqlite3 -readonly` 按绝对路径读取 `.schema` 退出 1，提示 `unable to open database file (14)`。随后用 Python `sqlite3` 的只读 URI 和系统 `sqlite3 -readonly` 在消费目录内复查均退出 0，读到相同记录。再次用绝对路径读模式定义也退出 0，首次失败原因未确定。

## 映射探针

正式批的映射还原、Release 构建和运行依次退出 0。ABP 初始化 `AutoMapperObjectMapper` 并载入固定模板 Profile。对象更新保留目标、角色列表及成员引用，集合匹配保留已有项并正确更新、新增和删除，SQLite 执行查询投影并返回预期值。探针 PID `74545` 结束后已退出。

| 进程实载 DLL | 包版本与选择资产 | DLL SHA-256 |
| --- | --- | --- |
| `Abp.dll` | `Du.Abp 10.6.0-preview.1` · `net10.0` | `f1a737d6e75dd28719b5e0c4392721138f87c1d9b07c48f2e705a3e7b33a30ca` |
| `Abp.AutoMapper.dll` | `Du.Abp.AutoMapper 10.6.0-preview.1` · `net10.0` | `01b3b3d8d2db870f15ba6f69aeba873c0dd3fd355a8935dc8bf7e5af34d3241e` |
| `Abp.Zero.Common.dll` | `Du.Abp.Zero.Common 10.6.0-preview.1` · `net10.0` | `db325b779d314846b642c38b63fc21b85f77e9972baae14eca753b6a2d46ecc5` |
| `Abp.ZeroCore.dll` | `Du.Abp.ZeroCore 10.6.0-preview.1` · `net10.0` | `aa5392b2a3c870ccd375f614cce008f58b046de9c7ef86ce555cdf629cfe7ac9` |
| `AutoMapper.dll` | `Du.AutoMapper 14.0.1` · `net8.0` | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` |
| `AutoMapper.Collection.dll` | `Du.AutoMapper.Collection 11.0.1` · `net8.0` | `0d942343005bb358f381fb9d09543a04d66affd7a90029cb4a8ef33ad457ca2e` |

重跑时把正式实物复制到新的 `mapping_output`，保留原输出。使用正式提交的干净框架检出，`coordinator` 指向含映射探针和固定模板 Git 对象的主仓目录。

```sh
mkdir -p "$mapping_output/modules"
cp -R "$official/feed" "$official/symbols" "$mapping_output/"
cp "$official/modules/manifest.json" "$mapping_output/modules/manifest.json"
cd "$coordinator/aspnetboilerplate"
python3 -B nupkg/pack-next-major.py mapping \
  --commit 1d0df7d39cabdf131855e11c8a4301a1eb687016 \
  --branch refs/heads/codex/10-6-preview-packaging \
  --mapping "$official/modules/candidate-mapping.json" \
  --core-baseline "$official/modules/core-baseline.json" \
  --output "$mapping_output" --consumer-repo "$coordinator"
```

## 原始证据与范围

最小后端证据根 `/Volumes/程序开发/Framework_abp/.duabp-10.6-consumer.XcmODI` 下的 `next-major-cp43ag9_/` 为本轮目录。`report.json` 记有实际 argv、cwd、环境覆盖、各阶段和命令退出码（`5177e139f06592ee69e448aa0960738fbf8ef755caabf368ca792b21ccd1c653`）。`candidate-consumer-input.json` 可按五包追溯归档和 DLL 摘要，`net10.0-http.json` 记录 HTTP、工作单元和实载（`fd96d18dbc6a06824fe59f0d3ce47ae080158d0d8c526b00f28b338a6026cede`）。证据根下的 `reconcile.py` 重算映射原件、用只读 SQL 查库并复查进程和监听，退出 0。结果见 `reconciled.json`（`4c8a33d436a29539fd3f276d63ca6642ca9b8910acfe4c964c12aa65a9c51a24`）。

正式制包根的 `mapping/` 保留 SDK、还原、构建和探针运行的实际命令、cwd 及退出，见 `commands.jsonl`。原业务回执 `business.json`（`3a494536ad04a0ed9bddf1bd90bd37f9b1918cf53e8d03958e7dce759c754d6e`）、输入 `probe-inputs.json`（`da8e0a1da428d33602ebd864cce686291421bcb50710c1351470bd94fcdaaa4c`）、包来源 `consumed.json` 和实际 `project.assets.json` 的摘要一并写入对账结果。

在主仓根目录定向运行 `python3 -B -m unittest discover -s eng/tests -p 'test_verify_next_major_consumer.py' -v` 及同命令的 `test_next_major_public.py`。两组分别 13 项、5 项通过，均退出 0。正式目录准入、旧版本混入和历史 API 基线约束均有回归断言。

本轮结论覆盖 macOS ARM64 的最小后端、映射探针和公开 .NET 9 还原对照。其他平台和 Provider、Samples 安装升级以及实际公开发行分别按对应任务验收。候选包、样本数据库、日志与缓存保留供复算。
