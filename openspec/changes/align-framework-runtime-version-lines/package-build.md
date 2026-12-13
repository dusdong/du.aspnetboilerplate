# 10.6.0-preview.1 制包回执

2026-12-11 在 macOS 27.2.1（26B131）、ARM64、SDK `10.0.405`、.NET 与 ASP.NET Core 共享框架 `10.0.16` 上分别执行本地预验与正式制包。两批各用独立的输出目录，归档与结果见各节。

## 本地预验输入身份

| 输入 | 实际身份 |
| --- | --- |
| 协调仓 | `main`，HEAD `ef66ec799d781da95ec3df5d47bc9f77dadde6a3`。工作树上的新候选映射和本回执尚未纳入 Git。 |
| 框架库源码 | `dev` 与现行 gitlink 均指向 `42f4ecca481971d0d76009064ab235b77ed48ee2`（树 `e1daddb1786d40ed124684405a061b9ae857facf`）。`src/` 和 `test/` 与该提交相同。包 nuspec 及 PDB Source Link 均记录此库源码身份。 |
| 框架制包工具 | 原工作树内新修改的 Python、后置导入及包内说明。产物清单的 `source.mode` 为 `local-preflight`，`source.toolCommit` 为 null，`source.inputs` 逐文件列出实际 SHA-256。22 件实际 nuspec 均含本地预验标记。 |
| 候选映射 | [candidate-mapping.json](candidate-mapping.json)，SHA-256 `8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf`。 |
| 同目标兼容基线 | [core-baseline.json](../archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json)，SHA-256 `712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498`。各基线 API 文件按该索引校验后用于比较。 |

实际变更为框架子仓的 `nupkg/pack-next-major.py`、`nupkg/next-major-candidate.targets`、`nupkg/next_major_symbols.py`、`nupkg/README.next-major-package.md`、`nupkg/README.next-major.md` 与 `doc/next-major-build.md`，以及协调仓本变更内的候选映射及本回执。历史批次按原提交、映射和实物复算。

## 本地预验归档实测

- 主包和符号包各 11 件。每对 ID 和版本相同。实际 nuspec 均仅有 `net10.0` 依赖组，`lib/net10.0/` DLL 的 `TargetFrameworkAttribute` 为 `.NETCoreApp,Version=v10.0`。核对 Release DLL 与 PDB 字节、原程序集名、普通与制包求值的根命名空间、主包许可证及图标、实际内置 10.6 安装说明。
- 12 条框架内部直接边在两类归档的 nuspec 均声明精确范围 `[10.6.0-preview.1]`，其中有 5 条核心间边。适配器精确引用 `Du.AutoMapper [14.0.1]` 和 `Du.AutoMapper.Collection [11.0.1]`，还原图核对 Collection 到引擎的精确边、签后摘要、来源和 `net8.0` 资产。两份 `Du.Abp.AspNetCore` 归档均声明 NewtonsoftJson `10.0.16` 下限。[逐包依赖基线](dependency-baseline.md#106-制包输入清单)
- 用协调仓 `ApiInventory` 从实际五个主包 DLL 重新抽取，公共与受保护的类型和成员清单逐项与同目标基线一致。五份程序集版本均为 `10.5.1.0`。清单资源名和实际载荷摘要共 39 项一致。

| 核心程序集 | 对外可见类型 | API 条目 | 清单资源 |
| --- | ---: | ---: | ---: |
| `Abp` | 808 | 6455 | 20 |
| `Abp.Web.Common` | 95 | 661 | 19 |
| `Abp.AspNetCore` | 101 | 718 | 0 |
| `Abp.EntityFramework.Common` | 10 | 35 | 0 |
| `Abp.EntityFrameworkCore` | 40 | 347 | 0 |

- 核对十一组 Portable PDB 的 PE CodeView 标识、校验和、PDB 文件名、逻辑路径与包内源码映射。累计 871 条文档均与固定 Git blob 散列一致，逐件检查没有配对或路径问题。
- 使用另一空缓存执行既有映射探针，实包的映射配置、对象更新、集合更新与 SQLite `10.0.15` 查询投影通过。实际加载的适配器、模块及独立引擎相关 DLL 与选定包资产逐一核对。

## 本地预验命令与可复算证据

原始材料位于 `/Volumes/程序开发/Framework_abp/.duabp-10.6-packages.1YCvMa`。下文以 `evidence` 指该专属目录。其 `commands.jsonl` 记录各证据批次命令的完整参数、cwd、退出状态和日志。各制包阶段的 `commands.jsonl` 另逐项目记录 MSBuild 求值、还原、编译、打包、元数据检查及探针执行。

在框架子仓根目录运行下列制包命令时，`coordinator` 为协调仓根目录，`mapping` 为本变更的候选映射，`baseline` 为上表历史归档的核心基线，`candidate_output` 为新的独立输出目录。

```sh
fixed_source=42f4ecca481971d0d76009064ab235b77ed48ee2
for scope in core modules mapping; do
  python3 -B nupkg/pack-next-major.py "$scope" --local-preflight \
    --commit "$fixed_source" --branch refs/heads/dev \
    --mapping "$mapping" --core-baseline "$baseline" --output "$candidate_output" \
    --consumer-repo "$coordinator" || exit
done
```

实际 `core`、`modules`、`mapping` 各退出 0，依次生成 `preflight/feed/`、`preflight/symbols/` 及 `preflight/mapping/business.json`。逐件凭据 `preflight/modules/manifest.json` 的 SHA-256 为 `8f39959ae9860bc95fdeed1fc76501f9e2670a989c500d95abc3ca2b428bdbcd`。从两目录分别运行 `shasum -a 256 -c ../nupkg.sha256` 和 `shasum -a 256 -c ../snupkg.sha256`，均退出 0。API 对比命令 `api-compare` 退出 0，抽取原件见 `api/contracts/`，结果见 `api-compare.log`。符号逐文档本地检查见 `preflight/{core,modules}/staging/*/inspect.json`。独立取件报告及 HTTPS 缓存见 `independent-symbols/`。

| 命令批次 | cwd 与结果 |
| --- | --- |
| `source-restore`、`source-build` | 框架子仓根，使用独立 NuGet 缓存及输出路径执行 `dotnet restore Abp.sln` 和 `dotnet build Abp.sln -c Release`，均退出 0。 |
| `source-regression` | 框架子仓根，首次整解 VSTest 退出 1，1,669 通过、67 失败、7 跳过。67 项均为 Demo 启动找不到插件。其 `Startup.cs` 按默认目录查找插件，初次使用 `ArtifactsPath` 使输出偏离该路径。 |
| `source-export`、`source-unpack`、`source-restore-default`、`source-build-default`、`source-regression-default` | 将框架固定 Git 对象导出到 `evidence/source-export/`，使用默认编译布局复跑，各步退出 0。整解 1,736 通过、0 失败、7 跳过。核心 1,121 通过、2 跳过，ASP.NET Core 171 通过，EF Core 85 通过，Module Zero 168 通过，Demo 68 通过、5 跳过。MailKit 为零用例。原始 TRX 在 `source-test-results-default/`。 |
| `bulk-update` | 框架子仓根，应用组件文档的 Module Zero 批量更新过滤器，4 项通过，退出 0。 |
| `solution-external-restore`、`solution-external-build` | 框架子仓根，`Abp.ZeroCore.IdentityServer4.vNext.EntityFrameworkCore` 单列还原及 Release 构建，均退出 0。Fody 生成的两份配置文件已移入 `evidence/external/generated/`。 |
| `symbol-regression` | 框架子仓根，`python3 -B -m unittest discover -s nupkg/tests -p test_next_major_symbols.py -v`，11 项通过，退出 0。 |
| `independent-symbols` | `evidence/independent-symbols/`，用复制的接收端检查工具重读十一对归档。逐包 `issues` 为空，871 条文档中 35 条已通过 HTTPS 取件验证，0 条不符，836 条待取件。GitHub Raw 出现持续连接超时，定向 IPv6 请求也曾返回 200。中断批量取件后保留可续核报告，实际退出 130。待取件中 18 条有连接中断记录，其余未完成。 |
| `openspec-strict` | 协调仓根，`openspec-cn validate --all --strict --no-interactive`，18/18 通过，退出 0。 |

整解测试的 7 项跳过在源码中有显式原因。核心两项涉及 Castle Windsor Unicode 命名支持与本地化资源用例，Demo 五项涉及 OData 与 System.Text.Json 的组合。Git 源码导出的默认构建无 Git 元数据，出现 Source Link 警告，其结果仅用于布局敏感的功能回归。包的符号身份由独立的实际归档检查证明。

## 正式生产门禁

首次预验期间在原脏工作树以相同 `core` 输入去掉 `--local-preflight`，命令 `production-gate` 退出 1，报 `须在指定完整提交的干净框架检出中运行`。随后取得授权，将六个已审查的制包及文档文件提交为 `1d0df7d39cabdf131855e11c8a4301a1eb687016`（树 `908b10f4e85ee756128dde6fa12b229a1a5e5e3a`），并在原工作树以该提交的干净框架检出运行正式制包。正式批的框架库源码身份和制包工具身份均为此提交。`official-library-diff` 实测与预验 Git 对象在 `src/`、`test/`、`Abp.sln`、`global.json` 及 `Directory.Build.props` 上无变化，退出 0。

框架仓库始终留在原有 `dev` 工作树。仅显式推送 [专用分支](https://github.com/dusdong/aspnetboilerplate/tree/codex/10-6-preview-packaging)，GitHub API 回读该分支指向新提交，远端 `dev` 仍为 `42f4ecca481971d0d76009064ab235b77ed48ee2`。Git HTTPS 直连挂起后中断，复查分支仍未占用，再用 macOS 已配置的本机代理推送，退出 0。完整命令、退出及回读见 `commands.jsonl` 的 `push-dedicated*`、`remote-dedicated*` 与 `remote-dev-*` 记录。

## 正式归档及复算证据

在框架子仓根目录执行同一组 `core → modules → mapping` 制包命令，去掉 `--local-preflight`，传入 `--commit 1d0df7d39cabdf131855e11c8a4301a1eb687016`、`--branch refs/heads/codex/10-6-preview-packaging` 和新的输出目录 `evidence/official/`。继续使用上表的同一候选映射、核心基线和消费项目，各步退出 0。

| 交付输入与实物 | 正式验收 |
| --- | --- |
| `official/modules/manifest.json` | SHA-256 `5b876c1e0182b8c72bed9935a59d61c719b42dcaf2ad3a35a94a7d2686e39fd0`。三个阶段的 `source.json` 一致，`mode=production`，`commit` 与 `toolCommit` 均为本节的生产提交。 |
| `official/feed/` 与 `official/symbols/` | 十一对归档逐件核对，`official-batch-reconcile` 退出 0。22 件 nuspec 均为 10.6.0-preview.1、`net10.0`、新提交和专用分支，主包均含 10.6 说明。12 条框架直连及两条适配器直连精确范围通过，AspNetCore 两件的 NewtonsoftJson 下限均为 `10.0.16`。 |
| `official/nupkg.sha256` 与 `official/snupkg.sha256` | 两份经 `shasum -a 256 -c` 全量复核，均退出 0。两清单本身 SHA-256 分别为 `af50938bbe3d0cc9fd799a4cbcb75dff5de58937e434e91507934a2da8cdb291` 与 `e23ba0fa3a1e96f79c55ba1f0e165b32966ff8b0f1100107cf73980cf0c6248a`。 |
| `official-api-contracts/` 与 `official-api-compare.log` | 从正式主包重新抽取五核心 DLL，API 与程序集身份等同于已锁定的同目标契约，39 项清单资源的名字和载荷摘要均相符，退出 0。 |
| `official/mapping/` | 使用正式实包和独立空缓存，映射配置、对象与集合更新、SQLite 查询投影均通过。适配器、Module Zero 和两个独立映射包的实载字节与实际包资产对账，退出 0。 |
| `official-source-export/` 与 `official-source-test-results/` | 在正式提交的 Git 导出按默认目录复跑整解还原、Release 构建和测试，均退出 0。共 1,736 通过、0 失败、7 跳过。构建沿用先前已还原的公开包缓存，整解源码与测试项目与预验版本相同。 |

正式归档中 871 条 Portable PDB 源码记录按新提交的 Git blob 复算。独立工作目录 `evidence/official-independent-symbols/` 重新打开正式归档及实际 Source Link URL，使用 macOS 现有代理、原始域名和常规 TLS 校验执行 HTTPS 取件。首次正式取件的并发上限为 12，超时上限为 15 秒，退出 0。871 条全部用本次实际 HTTPS 响应验证，0 条不匹配、0 条待取件。报告 `report-first.json` 的 SHA-256 为 `01a3d83253df875d879207c60a395060912ef6cfbc6cd1661f42b643344334ac`。复核命令 `official-symbol-report-reconcile` 对账正式归档、DLL 和 PDB 摘要，以及逐条取件方式和新提交 URL，退出 0。

## 后续范围

协调仓与框架子仓暂存为空，协调仓当前提交及六个 gitlink 未移动。制包、测试和 HTTPS 取件进程均已结束。框架接入协调仓及托管入口属于 2.3。Windows 与 Linux 构建、最小后端及旧目标反例、Samples 安装升级与回切、公开发包及实载回读仍待各自批次验收。
