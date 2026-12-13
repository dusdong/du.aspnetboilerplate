# P2 集成提交正式制包与独立复验

2026-12-13（上海），主仓 `main@a2d5d547`，现行经典 gitlink 为 `161aa6d1`。沿用[同号占用结论](occupancy.md)及[源码验收](source-integration.md)。本批版本为 `10.6.0-preview.1`，供本地跨仓复验。历史[制包回执](package-build.md)及原件保留。

[制包分支清理后的取件与核验](zero-integration.md#41-后的源码取件)。

## 输入和执行

经典仓在原工作树 detached HEAD 运行。源码、工具和 `refs/heads/codex/10-6-integrated-preview` 均指向 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，树为 `a9190553243f3e533fb2c09b1d4420afa3bb986c`。本机为 macOS 27.2.1 ARM64，SDK 10.0.405，.NET 和 ASP.NET Core 10.0.16，Python 3.14.7。初始可用约 10 GiB，NuGet 索引与固定提交的 Raw 源码探测均成功。

本机证据根目录为主仓 `.git/align-10.6.kO2GBz6O/packages/`，下文记作 `P`。使用全新目录及分阶段缓存。旧批只读参考复核脚本和配置。制包前以 `run.py` 保存两份文档和二进制差异至 `backup16453/`，临时移存原件，按 Git blob 原字节恢复干净检出。脚本用 `finally` 检查临时文件身份和字节后归还原件，发现并发修改即保留现场。

以下为 `python3 -B "$P/run.py" core modules mapping` 在经典仓根目录执行的命令。使用本机既有 HTTPS 代理。完整参数、退出与日志见 `commands.jsonl`、`backup16453/*.log` 及 `official/{core,modules,mapping}/commands.jsonl`。

```sh
R=$(git rev-parse --show-superproject-working-tree)
P="$R/.git/align-10.6.kO2GBz6O/packages"
for scope in core modules mapping; do
  python3 -B nupkg/pack-next-major.py "$scope" \
    --commit d557e85701b4570b96ac25cd262fb4a79ea5beb9 \
    --branch refs/heads/codex/10-6-integrated-preview \
    --mapping "$R/openspec/changes/align-framework-runtime-version-lines/candidate-mapping.json" \
    --core-baseline "$R/openspec/changes/archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json" \
    --output "$P/official" --consumer-repo "$R" || exit
done
```

[候选映射](candidate-mapping.json) 的 SHA-256 为 `8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf`。其中 `baseFrameworkCommit` 保留历史基线，本批生产身份见 `source.json`。[五核心契约](../archive/2026-12-11-target-next-major-core-net10-only/core-baseline.json) 的 SHA-256 为 `712342f36f0176fb1cb9e446d659e0273ee5968fa45dabe89fd734333ea45498`。

## 复核结果

复核入口见 `P/recheck.sh`，各次工作目录、参数及退出见 `checks.log`，输出见同名日志。`bash recheck.sh build` 重建主仓 ApiInventory，`bash recheck.sh api` 从五份正式主包提取 DLL 并比对，均退出 0。程序集身份与同目标基线一致，版本均为 `10.5.1.0`。可见类型 1,054 个、API 8,216 项及资源名与载荷摘要 39 项一致，见 `official-api-contracts/` 和 `api-compare.log`。

`core`、`modules`、`mapping` 均首次退出 0。`bash recheck.sh batch` 核实三阶段生产身份一致、十一对归档及全部 871 条 PDB 源码记录与 Git blob 对账通过。两类归档的 nuspec 均仅含 net10.0 组，仓库、完整提交和分支一致。12 条框架直接依赖均固定为 `[10.6.0-preview.1]`，适配器精确引用 `Du.AutoMapper [14.0.1]` 和 `Du.AutoMapper.Collection [11.0.1]`。两份 AspNetCore 归档的 NewtonsoftJson 下限均为 `10.0.16`。还原有 NU1504 和 NU1510 警告，详见各阶段日志。

- 制包器核对主包安装说明、许可证、图标、程序集名、根命名空间、Release DLL/PDB、目标框架与符号配对。`python3 -B local.py` 退出 0，十一份程序集版本均为 `10.5.1.0`。22 件归档解压后的成员未检出本机用户路径、卷路径、本次证据目录及代理地址的 UTF-8 或 UTF-16LE 明文，见 `local.log`。
- 以 `official/feed/` 和 `official/symbols/` 为本批唯一候选归档。主包清单由制包器生成，符号清单由 `follow.sh` 从模块清单提取。分别在两目录执行 `shasum -a 256 -c ../nupkg.sha256` 和 `shasum -a 256 -c ../snupkg.sha256`，均退出 0。
- 映射探针从独立空缓存还原，使用模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 与 SQLite 10.0.15。配置、对象更新、集合更新及查询投影通过，适配器、Zero.Common、独立引擎和 Collection 实载与包资产摘要一致。保留 `official/mapping/` 下的 `probe-inputs.json`、`consumer/obj/project.assets.json`、`NuGet.Config`、`packages/`、`consumer/bin/`、`consumed.json` 与 `business.json`，供四入口合验使用。映射进程 PID 24323，osx-arm64，.NET 与 ASP.NET Core 均为 10.0.16。

| 文件 | SHA-256 |
| --- | --- |
| `official/modules/manifest.json` | `bd20ca868d69609fde23256828e05609da9a07cc824168b74b01f2b8c8108cf2` |
| `official/nupkg.sha256` | `ebcc094c19589fab908d9169f86f443d768e06bffcbd5c5703a62d1a83801be0` |
| `official/snupkg.sha256` | `2dfd9641a8faac0b69bec2212711701b708728e8a119af7b625dd9039b1eba04` |
| `official-independent-symbols/report-first.json` | `2ce70dd7b71515e094bc271ce09f9d1fb461fb8cb52aafb59d351b90f63ae95c` |

## 独立 HTTPS 取件

从该提交复制核验器、辅助模块、检查器源码和 global.json 至 `official-independent-symbols/`，使用新的 `work/`。从 P 运行 `bash follow.sh`，在阶段成功后触发 API 比对、清单提取、`bash recheck.sh symbols first` 和 `bash recheck.sh report`。核验器从归档解析实际 URL，按原域名和常规 TLS 访问 GitHub Raw。首次 871 条均由本次 HTTPS 响应验证，失败 0、待取 0，无缓存复用。报告复核逐项比对十一组归档、DLL 和 PDB 摘要、URL 提交前缀及取件方式，均退出 0。本批正式制包与复验无初败或重试。

```sh
cd "$P/official-independent-symbols"
python3 -B verify-next-major-symbols.py \
  --commit d557e85701b4570b96ac25cd262fb4a79ea5beb9 \
  --feed "$P/official/feed" --symbols "$P/official/symbols" \
  --work "$PWD/work" --output "$PWD/report-first.json" --jobs 12 --timeout 15
```

## 终态与边界

两份原件 `README.md` 与 `doc/WebSite/Introduction.md` 已归还，经典仓仅余这两处用户差异。`git diff --binary` 的 SHA-256 制包前后同为 `17fae8912026c21fd67d3c582652ba56aa0e890f1880041770daa8503b0458c6`。两仓暂存为空，HEAD 与主仓 gitlink 未动。未执行提交、推送、合并或发布。主仓接入、Zero 工作区验证、新批最小后端与 Samples、四图公告审计、冻结及公开取件均不在本回执验收范围。
