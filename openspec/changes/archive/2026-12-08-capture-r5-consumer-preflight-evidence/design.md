# 从一次发布到离线交接

## Context

现有 CLI 的目录报告已经返回 `assets.sha256`、`publishSources.directory.deps.sha256`、入口 DLL 实算摘要和每个已核成员的 `publishPath`、`sha256`。留存模式已经接受三件文件及独立摘要；采用方指南直接从这些输入开始。[现有实现](../../../../eng/verify_r5_consumer_package_preflight.py) · [留存命令](../../../../docs/maintenance/r5-site-runtime-migration.md#预检同一入口的发布资产)

## Goals / Non-Goals

本批把采集放在发布结束、构建产物仍可读取的时刻。支持范围沿用现有 .NET 9／10 普通框架依赖目录。现行 `graph`、`publish` 参数、报告和退出语义继续供已有调用方使用。接手方获得的是这一次采集的发布字节对照；进程实载、业务库、恢复点和部署判断各有现场取证入口。

## Decisions

### A · 从目录实读结果产生三件材料

主仓同一个 CLI 提供显式写出的 `capture` 子命令。`--output` 指向发布目录之外、父目录已存在的新交接目录。入口程序集名与根项目名不同时，追加 `--assembly "$assembly"`。仍可指定固定表路径及已独立登记的 assets 摘要。

将 `build_records` 设为已存在的构建记录保管目录，放在三件材料之外。每次调用为记录分配新目录，重试时不会截断先前的成功记录。采集成功后，随构建号或提交登记输出的记录路径。

```sh
(
  record_dir=$(mktemp -d "$build_records/capture.XXXXXX") || exit
  pending="$record_dir/.pending.json"
  build_record="$record_dir/capture.json"
  if python3 -B eng/verify_r5_consumer_package_preflight.py capture \
    --assets "$assets" --project "$project" --target "$target" \
    --publish-dir "$publish_dir" --output "$handoff" > "$pending"
  then
    mv "$pending" "$build_record" && printf '%s\n' "$build_record"
  else
    capture_result=$?
    rm -f "$pending"
    rmdir "$record_dir"
    exit "$capture_result"
  fi
)
```

复用 `inspect_inputs` 与目录来源的判定。成功以本次完整的目录核对为前提，直接消费选中包的成员行。现有实现已处理自定义程序集名、相对路径、大小写重名和编译专用包，采集器无需另行遍历整个发布目录。文件约定如下。

| 输出 | 内容及来源 |
| --- | --- |
| `project.assets.json`、`<assembly>.deps.json` | 保存核对过的两份原始字节。复制后分别与本次读取的 SHA-256 比对。 |
| `publish-sha256.json` | 复用现行 JSON 对象格式。用 deps 文件名、入口 DLL 的 `publishPath`、每个已核维护运行 DLL 的 `publishPath` 登记实算 SHA-256。键按发布相对路径稳定排序。 |
| 构建记录 `$build_record` | 成功标准输出固定为 UTF-8 JSON，含 `project`、`target`、`assembly`、`assetsSha256`、`depsSha256`、`manifestSha256`。调用方将其与构建号或提交一起独立留存，记录位置在三件材料之外。 |

成功退出 0，核对或文件操作失败退出 1，命令用法有误退出 2。核对失败时将现有目录预检诊断写入标准错误，采集文件操作失败时报告目标及错误。材料先在本次调用专用的同级临时目录写齐，再独占创建交接目录，依次放入三件材料。写入材料或标准输出记录失败时清理本次调用已放入的文件和新目录。目标已存在时报告路径并保留其中的文件。三件材料完整就位、记录写出完成后才返回成功，移交时以退出 0 和这份记录确认采集完成。

### B · 独立建立 SDK 发布对照

B 可在 A 编码前开始。用 SDK `10.0.404` 发布一个具名的 `net10.0` 框架依赖 Web.Host，直接引用 `Du.AutoMapper.Collection 11.0.1`，让其解析到 `Du.AutoMapper 14.0.1`。使用原始公开 nupkg；两个维护包先分别按冻结表核对归档摘要。第三方依赖按该次真实还原准备。2026-12-08 规划时已核到本机保管的两份原包、本地 SDK，以及前批缓存中的三份 Microsoft.Extensions 8.0.0 依赖包。保管入口分别为 Git 目录下的 `r5-samples-site-20261207/p1/signed/` 与 `r5-postrelease-20261206/A/public-replay/rollback/cache/packages/`。验收时移交所需原件、记录实际文件与摘要；面向采用方的命令只用其自选路径。[冻结表及包身份](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)

B 用独立包源与缓存完成还原和发布，记录 SDK、项目输入、发布命令及退出值。用现有 `publish --publish-dir` 做基线，再单独对发布目录中的入口 deps、入口 DLL、`AutoMapper.Collection.dll`、`AutoMapper.dll` 散列。两个维护 DLL 还应对上同包同成员的 `signedMembers`。将这四个相对路径及摘要留作对照；目录里存在的 runtimeconfig、其他第三方 DLL 等可验证采集范围。这是 SDK 发布样例，验收结论限这次输入。

### C · 接手方在另一个位置复算

同一实现候选上，A 用 B 的发布目录采集，逐项对照 B 的独立读数，验证两个原始 JSON 副本逐字节一致。在新路径的普通克隆中，从构建方另存的记录取得三个摘要，仅用三件材料执行原有 `publish --deps … --publish-manifest …` 命令。检查留存来源通过两项、目录来源为 `not-provided`。再从副本单改清单字节，以原锚点复跑应退出 1；恢复原件后重跑应退出 0。[完整接收命令](../../../../docs/maintenance/r5-site-runtime-migration.md#预检同一入口的发布资产)

采集失败的反例使用缺少一件维护 DLL 的发布副本；已有交接目录留一个可核的文件，验证再次写入时保留该文件。既有受控材料可补测编译专用成员、多目标选择及自定义程序集名。C 负责最终指南和交接回执，A、B 各自在自己的用例或外置目录作业。

## Risks / Trade-offs

- 构建方若在发布仍进行时采集，两次读取可能来自不同状态。指南以已结束且静止的发布目录为输入，副本必须匹配本轮实读摘要；本批不尝试还原文件系统的写入历史。
- 接手方需要从同轮构建记录取得可信预期值。随三件文件一起收到的一组自报摘要只能用作传输对账，不能单独证明来源。assets、deps 可包含本地路径或私有依赖名，原字节按采用方既有保管方式移交，仓内回执记录脱敏结果。
