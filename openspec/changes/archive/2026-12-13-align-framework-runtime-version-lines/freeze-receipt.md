# Framework 10.6 候选冻结与四入口核对

2026-12-11 使用生产分支 `refs/heads/codex/10-6-preview-packaging` 的框架提交 `1d0df7d39cabdf131855e11c8a4301a1eb687016`，源树 `908b10f4e85ee756128dde6fa12b229a1a5e5e3a`。按协调仓 `.gitmodules` 指定的仓库运行精确分支查询，实际返回该完整提交。正式制包器与源码使用同一提交，映射 SHA-256 为 `8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf`。十一款包均为 `10.6.0-preview.1`、`net10.0`。符号独立 HTTPS 回执 871 项通过。正式产物、初败和各阶段证据见[制包回执](package-build.md)。

## 四入口与当日公告

2026-12-11 从 NuGet 全球 CDN 获取索引及索引所列两页，水位 `2026-12-11T05:33:20.636857Z`。按四图分别核对声明、解析、包来源及此前回执中的实载记录。运行于 macOS 27.2.1 ARM64，使用 SDK `10.0.405`。四个进程实际加载的 `Microsoft.NETCore.App` 与 `Microsoft.AspNetCore.App` 均为 `10.0.16`。映射探针的 ASP.NET Core 实载以业务报告中的程序集路径核对。Samples 两图来自用正式包从 `v10.5.4` 接续的同轮运行。SQLite 用于前两个入口，SQL Server 2022 Developer linux/amd64 用于 Samples。

| 入口 | 选定包数 | NewtonsoftJson 声明与解析 | Bcl.Cryptography 声明与解析 | 实际包 ID／上游包 ID 命中 |
| --- | ---: | --- | --- | ---: |
| 最小后端 | 48 | 框架 nuspec `10.0.16`，当轮解析 `10.0.16` | 图中无 | 0 / 0 |
| 映射探针 | 46 | 图中无 | 图中无 | 0 / 3 |
| Samples Web.Host | 94 | 同一框架包传递引入，解析 `10.0.16` | IdentityModel.Tokens 声明 `10.0.2`，入口直接声明 `[10.0.16, )`，当轮解析 `10.0.16`，DLL 仅发布 | 0 / 3 |
| Samples Migrator | 66 | 图中无 | 图中无 | 0 / 3 |

- CVE-2026-133292（NewtonsoftJson）和 CVE-2026-128145（Bcl.Cryptography）已有适用的源包区间。上述实际选择超出受影响版本上限。对照差异见[依赖基线](dependency-baseline.md)。[NewtonsoftJson 公告](https://github.com/dotnet/aspnetcore/security/advisories/GHSA-ffhp-5cmr-mj35) · [Bcl.Cryptography 公告](https://github.com/dotnet/runtime/security/advisories/GHSA-jhxf-6qff-p2jg)
- 三个入口对原名 `AutoMapper 14.0.0` 命中 `GHSA-rvv3-g6hj-g44x`、`GHSA-6vhm-j9h7-f9gh`、`GHSA-gpwp-5797-mjff`。实际选择、实载或发布的是已有回补的 `Du.AutoMapper 14.0.1`，四图当轮同一 DLL 的 SHA-256 在 `advisories/review.json` 单独登记，逐字节对应此前的防护验证。既有证据对实际 CLR 低栈触发仍为未观测。[同字节防护回执](../../../../docs/maintenance/r5-public-patch-review.md#逐项处置与四入口公告匹配)
- 从 .NET Runtime 与 ASP.NET Core 发布方取得全部公开公告页，筛出两个 `osx-arm64` 运行时产品的 191 条区间，实载 `10.0.16` 在每条范围之外。Windows、Linux 运行时产品及 SDK 单独适用，当前结论基于这四个实测进程。[.NET Runtime 公告](https://github.com/dotnet/runtime/security/advisories) · [ASP.NET Core 公告](https://github.com/dotnet/aspnetcore/security/advisories) · [NuGet VulnerabilityInfo](https://learn.microsoft.com/en-us/nuget/api/vulnerability-info) · [全球索引](https://apiprod-mscdn.azureedge.net/v3/vulnerabilities/index.json)

该核对同时保有[最小后端、映射与旧目标对照](consumer-receipt.md)、[Samples 新装、同库升级及原库和备份回切](samples-receipt.md)的独立原件。当前范围是上述 macOS ARM64 消费和 SQL Server 组合。公开的 10.6 签后回读、其他宿主或实际部署继续按各自环境验收。

## 历史批次的独立复算

按 `f4a9235` 的已提交工具和清单，对原 ZIP `Du.Abp-11.0.0-preview.1-42f4ecca.zip` 运行 `inventory_next_major_preview.py`。内部冻结主仓为 `0d2c39ca28f4000bce499c43e49d9421f1f9e3e9`，框架提交为 `42f4ecca481971d0d76009064ab235b77ed48ee2`。命令退出 0，重新生成的逐件清单与 `f4a9235:docs/maintenance/next-major-preview-inventory.json` 逐字节一致。以当前兼容入口再次复算，结果一致。[历史逐件清单](../../../../docs/maintenance/next-major-preview-inventory.md) · [GitHub 与 NuGet 的实际撤回状态](../../../../docs/maintenance/framework-preview-withdrawal.md)

## 验收取件

数据卷原件与独立复算脚本位于 `/Volumes/程序开发/Framework_abp/.duabp-10.6-freeze.dqi5bo`。从协调仓根执行以下命令。脚本使用同卷正式制包、最小后端和 Samples 目录的原件。

```sh
evidence='/Volumes/程序开发/Framework_abp/.duabp-10.6-freeze.dqi5bo'
python3 -B "$evidence/match-graphs.py"
python3 -B eng/match_r5_nuget_consumer_graphs.py \
  --snapshot "$evidence/advisories/snapshot.json" --graphs "$evidence/advisories/graphs.json"
PYTHONPATH=eng python3 -B "$evidence/review.py"
PYTHONPATH=eng python3 -B "$evidence/rehearse-consumption.py"
python3 -B eng/verify_next_major_consumer.py \
  --evidence-root "$evidence/consumer-repeat" \
  --production-candidate ../.duabp-10.6-packages.1YCvMa/official
```

同卷 `advisories/` 保存原始响应、四图清单、匹配结果与实载对账。生产实物预验记录于 `rehearse-consumption-final.log`。加入历史包及同号预验产物两例均从最小后端正常入口退出 1，诊断分别为包目录成员多出和候选摘要不同。托管执行及本轮协调仓接入结果随最终清单登记。

## 生产取件与 Git 接入状态

生产取件 ZIP `Du.Abp-10.6.0-preview.1-1d0df7d3-intake.zip` 有 1,440,487 字节，独立 SHA-256 为 `317cd51f72c79393a1c3724c508733e1617c257c989b010ed359ccdd3aa95183`。另行保存的 `intake.json` 为 36,533 字节，SHA-256 为 `fc0f776864ab0e395409c4ba9f13f47922498a40a0de84e4e1d6cc9878287487`。逐件表中列出包、符号、nuspec 依赖、交付前序和五类回执。该取件包标为 `pending-git-integration`。

主仓仍为 `ef66ec799d781da95ec3df5d47bc9f77dadde6a3`，该树和暂存区的框架 gitlink 均指向旧提交 `42f4ecca481971d0d76009064ab235b77ed48ee2`。新候选托管入口在读取缺失的正式逐件清单时退出 1，诊断见 `hosted-pending.log`。2.3 和 3.3 等待主仓接入提交、绑定该提交的冻结 ZIP 和 10.6 正式托管断网演练完成。历史托管断网演练 12/12，维护 Python CONF-01 49/49、主套件 663/663，OpenSpec 严格校验 18/18，`git diff --check` 退出 0。最小后端正式候选冷还原、构建、HTTP、实载和两个反例的重跑退出 0，应用进程 PID `24040` 已退出。维护全套首轮发现运行时版本局部变量覆盖候选版本和历史批诊断断言未同步，修正后通过。完整命令、实物和退出状态索引在同卷 `INDEX.md`。

取得获准的主仓接入提交后，从协调仓根执行本地封装。该实际提交须同时包含正式框架 gitlink 与本变更的候选映射。封装程序从 Git 对象读回这两项，核对框架树与制包输入，写入 `$evidence/final/`。目标目录须全新。

```sh
git ls-tree "$main_commit" -- aspnetboilerplate aspnetboilerplate-samples
PYTHONPATH=eng python3 -B "$evidence/seal.py" "$main_commit"
```

将 `$evidence/final/pins/` 内四个核验文件放到 `docs/maintenance/framework-10.6-preview/` 后，可在同一工作树以实际正式 ZIP 重新核对交接。由 `independent-checksums.json` 取清单和 ZIP 的独立摘要，分别传入 `manifest_sha256` 和 `zip_sha256`。

```sh
python3 -B eng/verify_preview_handoff.py --repo "$PWD" \
  --version 10.6.0-preview.1 --bundle "$evidence/final/bundle" \
  --manifest-sha256 "$manifest_sha256"
python3 -B eng/inventory_next_major_preview.py --repo "$PWD" \
  --version 10.6.0-preview.1 \
  --zip "$evidence/final/Du.Abp-10.6.0-preview.1-1d0df7d3.zip" \
  --manifest docs/maintenance/framework-10.6-preview/manifest.json \
  --manifest-sha256 "$manifest_sha256" --zip-sha256 "$zip_sha256"
```

托管验收使用系统出站隔离、实际正式字节及写入响应模拟。两份沿用包取已核对的真实签后归档；同号反例取前期预验的 `Du.Abp.10.6.0-preview.1.nupkg`。演练将工作流命令、附件成员、批准摘要与发布前序送过相同 CLI。

```sh
old=.git/preview-revision-session/c
/usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' \
  python3 -B eng/tests/rehearse_next_major_hosted.py --release-version 10.6.0-preview.1 \
  --bundle "$evidence/final/bundle" \
  --c3 ../.duabp-10.6-packages.1YCvMa/preflight/feed/Du.Abp.10.6.0-preview.1.nupkg \
  --reuse "$old/reuse/du.automapper.14.0.1.nupkg" "$old/reuse/du.automapper.collection.11.0.1.nupkg" \
  --evidence "$evidence/hosted-10.6-final" -v
```
