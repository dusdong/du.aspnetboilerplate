# .NET 10 Samples 双入口复验

在主仓根目录运行以下命令。准备 Python 3.11 或以上、.NET SDK `10.0.404`、.NET 和 ASP.NET Core `10.0.15`、可运行 Linux/amd64 容器的 Docker，以及本地固定的 SQL Server 2022 Developer 镜像。Docker 需要能绑定系统临时目录中的本轮私有凭据文件。命令为专用容器接受镜像的 Developer 版许可。历史验收补丁与生产部署采用的服务补丁分别按实际环境登记。[支持政策](../../docs/maintenance/r5-runtime-support-policy.md) · [取件回执与独立摘要](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要)

```sh
python3 -B eng/r5-samples-runtime/replay-net10.py --index "$pickup_index" --evidence "$evidence_dir"
```

1. 从保管方取得预检的 `C/取件索引.json` 和两份 `net10.0` 材料。让 `originals` 中的 `net10.0-Migrator` 和 `net10.0-Web.Host` 各自指向本机可读的 `project`、`assets`、`publish`（完整发布目录）、`publishFullReadback`（发布目录相对路径与 SHA-256 的清单）、`handoff`（含 assets 和 deps 交接原件）、`buildRecord` 及 `packages`。包目录按 NuGet 全局包缓存布局提供，Migrator 需要 SqlClient `6.1.7`，Host 另需要 JwtBearer `10.0.15`。在普通克隆调整索引路径即可。接手人按归档回执的独立摘要识别输入。[固定输入的摘要和 29 条 MigrationId](net10-input.json)
2. 将 `pickup_index` 设为取件索引路径，将 `evidence_dir` 设为本轮尚不存在的输出目录。命令检查两份发布副本后，新建专属 SQL 实例和空库，按 `Migrator -q`、Web.Host 的顺序运行。服务和 SQL 只绑定环回地址。在 `Default` 租户会话创建合成用户，对同一 Host 的 `User/GetAll` 使用相同租户、分页和关键词，各发一个预登记标记，分别要求匿名 401 和 Bearer 200。独立 SQL 按该键和会话核对数据库、租户及用户。
3. 验收成功时命令退出 `0`。检查 `replay.exit`、两入口的 `result.json`、`registration.json` 和 `resources.json`。保留两入口的 `input/`、`providers.json`、`loaded.json` 和 `sql.jsonl`，以及 `commands.jsonl`、`migration-history.stdout`、`host-readback.stdout` 和 Host 的 `*.body`。匿名原始响应体允许为零字节。过程失败时查看 `replay.stderr` 和对应步骤退出码，使用新的证据目录复跑。临时工作副本与凭据随命令回收。

迁移历史按固定 Samples 的 29 条有序 `MigrationId` 核对，逐行保存 SQL 实际读回的非空 `ProductVersion`。两个入口的共享框架补丁由各自进程实载单独核对。

## 按受影响入口复跑

`--entry migrator` 只取 `net10.0-Migrator`，在新建的专属空库执行迁移并独立读回历史。为后续 Host 复验准备隔离库时，可同时加 `--export-host-fixture`，在验完迁移、还未运行业务时为固定合成种子库保存校验备份。分别保管 `host-fixture/fixture.json`、同目录的 `database.bak` 以及导出命令报告的 `fixture.json` SHA-256。按本地合成测试备份保管这两份文件。

```sh
python3 -B eng/r5-samples-runtime/replay-net10.py \
  --entry migrator --index "$migrator_pickup_index" --evidence "$migrator_evidence" \
  --export-host-fixture
```

`--entry host` 只取 `net10.0-Web.Host`，使用准备件和单独取得的 SHA-256。在本轮新建、可核归属的专属 SQL 实例恢复备份，核对备份校验、沿袭 GUID、固定迁移历史和合成种子行，再启动 Host 并执行配对查询。命令自身完成恢复和专属资源回收。连接限本轮创建的环回实例。采用方应从上述导出步骤或保管方取得已验的合成备份。

```sh
python3 -B eng/r5-samples-runtime/replay-net10.py \
  --entry host --index "$host_pickup_index" --evidence "$host_evidence" \
  --host-fixture "$fixture_dir/fixture.json" --host-fixture-sha256 "$fixture_sha256"
```

单入口的 `environment.json`、`resources.json` 登记所选入口与准备方式，`verifiedEntries` 列出通过的入口。恢复准备的 `fixture-restored.json` 记录来源和读回结果。整批离线核对使用下文的两代完整证据。Host 在 TERM 后 25 秒仍未退出时，命令对自己启动的进程发 KILL，再等待退出。超时导致验收失败，`commands.jsonl`、`resources.json` 分别登记退出码与资源终态。

## 一次性封存 .NET 9 源端

2026-12-08 已对固定 Samples 的两个旧入口取证。先从保管方取两代脱敏回执，按下节离线核对。改动涉及旧材料读取时，复跑对应输入的预检或离线复核。迁移、回退或具名旧应用的进程行为受影响时，再取两份完整旧发布目录、对应原包、项目和原始交接材料，在隔离实例复跑受影响路径。该轮封存入口按 Migrator、Web.Host 的顺序复现固定场景。[旧版复验条件](../../docs/maintenance/r5-runtime-support-policy.md#回归怎样选入口) · [取件位置和源端重跑](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md#保管方取件)

在同一目录放置保管方提供的 `replay-net9.py`、`net9-input.json`。另取保管的 B 历史脚本 `replay-net10.py`，其 SHA-256 为 `aaae55bcced1fc323d8b674244df2f503da87341d43fd71a1bdac89f3efa1379`。在独立的普通验证目录按 `tool-sources.sha256` 的相对路径放置 B 历史脚本、观察器和发布预检，并保留主仓文档中的预检输入表。用该清单逐项验证文件身份。将取件索引的绝对路径替换为收到的本机路径。准备 macOS ARM64、Python 3.11 或以上、SDK `9.0.306` 及本地 targeting pack、.NET 和 ASP.NET Core `9.0.10`，以及回执所列 Docker 镜像。在验证目录执行命令，输出目录应为新路径。

```sh
python3 -B "$archive/replay-net9.py" --index "$pickup_index" --evidence "$evidence_dir"
```

## 普通克隆离线核对

从保管方分别取得 A、B 的完整脱敏证据目录和分别保管的两个 SHA-256 清单。核对清单本身和离线工具的摘要，再在普通克隆断网运行以下命令。运行只需 Python 3.11 或以上和标准库，所需材料见脱敏回执。[脱敏回执、摘要与复算结果](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md)

```sh
python3 -B eng/r5-samples-runtime/verify-evidence.py \
  --net9 "$a_evidence" "$a_digest" \
  --net10 "$b_evidence" "$b_digest" > result.json
```

通过时退出 `0`。核对包括两代原件各 85 件、四项 SqlClient、两项 JwtBearer、两个 Migrator 的连接及 29 条迁移历史、两份 Host 的匿名及授权查询和独立 SQL 读回。

证据或归属不符时退出 `1`，报告列出错配入口、原因及其他可独立核对的分项。Host 请求头或 URL 字段不符时，报告列出 `commands.jsonl` 的请求步骤和行号。迁移记录损坏时，报告列出 `Migrator/sql.jsonl` 的行号及不符项，重复命令一并标出首次出现的行，空文件按文件报告。按对应入口补回原件后，以同一份独立摘要复跑。

主仓提交 `e40ecc690130c22fb36ad3655e940f2560d9de9d` 收录了本次修订版核对器、固定输入和定向用例。使用早期基线 `8dcf0518` 的普通克隆时，从保管方取得修订版离线核对器和输入，并按独立摘要验读。[修订版取件与回归](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md#host-请求与迁移行号诊断)
