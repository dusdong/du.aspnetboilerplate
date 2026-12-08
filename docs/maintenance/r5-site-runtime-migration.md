# R5 存量部署从 .NET 9 迁至 .NET 10 的现场记录

**Samples 自维护部署已于 2026-12-07 完成 .NET 9 到 .NET 10 同库接续、业务读回和前后两份恢复点验证，验收 5/5，OpenSpec 已归档。** 本轮覆盖 SimpleTaskSystem、公开 R5 `v10.5.4` 签后包及所登记的隔离环境。12 月 5 日的固定模板演练另列于本页。其他采用方按自己的发布物、宿主、SQL Server、备份和业务键复验。[归档验收任务](../../openspec/changes/archive/2026-12-07-verify-r5-site-runtime-migration/tasks.md) · [普通克隆复跑](r5-site-runtime-replay.md)

## 实际采用方的准备记录

新部署和常规维护的目标为 .NET 10 LTS。存量应用先封存原 .NET 9 两入口、依赖和可恢复备份，继续使用下文的单侧预检与双图比较。下表的实际版本属于固定 Samples，部署目标按当时受支持的服务补丁登记。[运行时支持与旧版恢复](r5-runtime-support-policy.md#新装迁移和回退)

每次演练按源端 `net9.0`、目标 `net10.0` 分别填写。Web.Host、Migrator 各保留自己的输入。共享材料可引用同一份脱敏回执。

| 对象 | 部署方填写的值和证据 | 当前可用信息 |
| --- | --- | --- |
| 应用与宿主 | 源码或发布物标识、构建参数、SDK、部署方式、OS/RID 与两套共享框架 | Samples 自维护部署使用 macOS 27.2.1 ARM64、SDK `10.0.404` 和框架依赖部署。源端实载 `9.0.10`，目标实载 `10.0.15`。微软于 2026-11-10 结束 .NET 9 支持，2026-12-07 按微软支持策略核对 .NET 10 LTS 最新服务补丁为 `10.0.15`。[微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) |
| 公开包 | 两代两入口还原图、所选维护包、EF Core 和 SQL Server Provider | 四入口从各自空缓存构建并对照 `v10.5.4` 签后组合。源端 EF Core 和 SQL Server Provider 为 `9.0.18`，目标端为 `10.0.15`。[签后包清单](r5-webhook-public-evidence/README.md) |
| 数据与恢复 | 脱敏实例与隔离库标识、备份时间及摘要、实际恢复读回位置 | 本机环回专用 SQL Server Developer `16.0.4236.2`。源部署备份已在候选库恢复，升级前恢复点已在同实例另一个独立库读回。 |
| 业务基线 | 客户端版本、租户、授权查询、业务键及预期记录 | 冻结 Python `3.14.7` HTTP 客户端请求，`Default` 租户 ID `1` 的管理员 ID `2` 获 `Pages.Users`，唯一返回用户 ID `3`。 |

仓内保留脱敏结论和证据索引，连接凭据及备份由部署方保管。

**迁移前包组合预检。** 按待迁移入口留存 `project.assets.json`、根项目和显式 target。若已发布，可同时保留对应的发布目录，或留存 `.deps.json`、发布摘要清单及同轮独立摘要。预检核对 `v10.5.4` 的解析版本与发布资产，现场迁移继续按下方演练步骤取证。[预检规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-采用方可离线预检指定入口的公开-r5-包图) · [归档验收](../../openspec/changes/archive/2026-12-08-verify-r5-consumer-package-preflight/tasks.md)

### 预检一个入口的还原图

准备两代 Web.Host 和 Migrator 时，先按源端 Host、源端 Migrator、目标端 Host、目标端 Migrator 登记四行。每行填部署方预期的根项目、程序集名和完整 target，分别保管该行的交接材料与独立构建记录。已经取得的一行可以先按本节复核。收到两代材料后，可用四入口示例一并核对。[四入口接收示例](#两代四入口接收复核)

对源端和目标端需要核对的入口分别运行。使用参与该次构建或发布的入口项目自己的 `obj/project.assets.json`。如果构建更改了中间输出目录，可在采用方源码目录用同次构建的属性查询 `dotnet msbuild <入口.csproj> -getProperty:ProjectAssetsFile`。保留这次还原实际生成的文件。多目标或指定 RID 时，按该次构建的 TFM 和 RID 选完整目标键，例如 `net10.0/osx-arm64`。

切换到维护仓的普通克隆根目录，确认 PATH 中有 Python 3.12 或更新版本。以下 Bash／zsh 命令按实际路径设置 `assets`。Windows 可使用 `Get-Command python` 和 `python --version` 检查，再用对应的 Python 命令运行脚本。

```sh
command -v python3
python3 --version
assets=/path/to/your/obj/project.assets.json
python3 -B - "$assets" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8-sig") as stream:
    assets = json.load(stream)
print(assets["project"]["restore"]["projectName"])
print(*assets["targets"], sep="\n")
PY
```

将上一步的根名称和本次目标键填入 `project`、`target`。最小输入是一份可读取的 assets 文件和这两个值。仓内签后两表自动用固定 SHA-256 校验。已有独立登记的外置材料可用 `--assets-sha256` 核对摘要，签后表等字节的外置副本可分别通过 `--verified-downloads`、`--package-evidence` 提供。

```sh
project=YourProject.Web.Host
target=net10.0
python3 -B eng/verify_r5_consumer_package_preflight.py graph \
  --assets "$assets" --project "$project" --target "$target"
```

| 报告字段 | 核对内容 |
| --- | --- |
| `project`、`target`、`assets` | 本次入口、所选完整目标键、输入文件及实算摘要。 |
| `release` | `v10.5.4` 的对照提交、两表摘要及 13 个基准包的签后下载摘要。 |
| `packages`、`projects` | 选中目标的可达包及项目。维护包行给出实际版本、对照版本和根路径。 |
| `referenceEdges`、`maintenanceEdges` | 根引用、维护包的引入路径及相关维护依赖约束。通往维护包的每条可达边保留原声明、实际解析版本和约束判定。维护包之间的依赖另列签后预期约束。 |
| `diagnostics`、`errors`、`graphStatus`、`complete` | NuGet 原诊断、输入和对照问题、图结论及两表与所选图的整体结论。 |

退出 `0` 表示该入口实际消费的维护包子集符合公开组合。退出 `1` 表示存在失配、证据待核、无适用维护包或识别为独立引擎 `14.0.2` 发行。遇到浮动版本等无法由此图核实的维护包约束，对应边记录 `unverified`。退出 `2` 表示调用参数有误。

NuGet 的 `targetGraphs` 记录框架别名或框架全名，有 RID 时附加 `/RID`。预检保留原始诊断，以 `targetApplicability` 标出当前图、其他目标、全局或待核。明确只属于其他 TFM 或 RID 的警告保留在报告中，且当前图的路径留空。未限定目标的警告按全局处理。还原错误始终阻断预检。[NuGet 目标图名称](https://source.dot.net/NuGet.Commands/RestoreCommand/IRestoreTargetGraph.cs.html)

遇到旧 `Abp.*`、`AutoMapper`、`AutoMapper.Collection` 或 `Du.*` 维护版本混用，沿报告的 `path` 回查入口和引用项目的 `.csproj`、`Directory.Packages.props` 及相关构建属性。对照 `NU1605`、`NU1608`、`NU1107` 的原消息，检查根直接引用是否盖过传递约束。适配器和 Collection 的引擎精确边 `[14.0.1]` 与独立 `14.0.2` 应分别按各自组合处理。修正引用后用实际构建取得新的 assets，再以同一个入口和目标复核。[公开安装及还原冲突](r5-public-install.md#webhook-出站保护安装) · [独立引擎发行](r5-mapper-4604-release-notes.md#collection-和经典-abp-适配器)

该报告覆盖还原图中的版本与依赖关系。已发布的入口可继续核对选中的维护运行 DLL。[发布预检](#预检同一入口的发布资产)

### 预检同一入口的发布资产

沿用上一步的 `assets`、`project` 和 `target`。选取同一入口、同一 TFM／RID 的普通框架依赖发布输出。在目录模式中提供实际发布目录，里面应有入口程序集的 `.deps.json`、入口 DLL 和选中运行 DLL。脚本以只读方式逐件计算摘要。目录可在普通克隆外，无需提供留存清单、历史回执或 nupkg。

```sh
publish_dir=/path/to/your/publish
python3 -B eng/verify_r5_consumer_package_preflight.py publish \
  --assets "$assets" --project "$project" --target "$target" --publish-dir "$publish_dir"
```

入口程序集名若与 `project.restore.projectName` 不同，追加 `--assembly YourAssembly`，填不带扩展名的实际 `AssemblyName`。`--project` 仍使用 assets 中的根项目名。指定 RID 时，`--target` 使用完整键。裁剪、自包含、单文件或无法唯一定位 DLL 的输出需要另行核实。

#### 构建侧采集与交接

用同轮还原产生的 `assets` 和已完成且静止的 `publish_dir`。在含 `capture` 命令的维护仓根目录运行下列命令，沿用上面的 `project` 和 `target`。`assembly` 设为实际 `AssemblyName`，默认取根项目名。交接目录 `handoff` 应位于发布目录之外、父目录已存在且自身尚未创建。`build_records` 是单独保管的构建记录目录，须提前创建。

```sh
handoff=/path/to/new/handoff
build_records=/path/to/existing/build-records
assembly="$project" # 自定义 AssemblyName 时替换为实际值
(
  record_dir=$(mktemp -d "$build_records/capture.XXXXXX") || exit
  pending="$record_dir/.pending.json"
  build_record="$record_dir/capture.json"
  if python3 -B eng/verify_r5_consumer_package_preflight.py capture \
    --assets "$assets" --project "$project" --target "$target" \
    --assembly "$assembly" --publish-dir "$publish_dir" --output "$handoff" > "$pending"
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

采集先核对包图和实际发布目录。成功时，交接目录恰有三件文件。`project.assets.json` 和 `<assembly>.deps.json` 是逐字节副本。`publish-sha256.json` 是新生成的 JSON 对象，按以 `/` 分隔的发布相对路径登记入口 deps、入口 DLL 和每个已核维护运行 DLL 的实算 SHA-256。标准输出固定为 UTF-8 JSON，上述命令将其另存为 `capture.json`。记录包含三件交接文件各自的 SHA-256 以及 `project`、`target` 和 `assembly`，保留项目名和程序集名中的 Unicode 字符。把命令打印的记录路径随构建号或源码提交登记在可信的构建记录系统里，并通过三件材料之外的途径交给接收方。

每次调用分配新的记录路径。参数错误退出 `2`，包图、发布核对或文件操作失败退出 `1`。标准输出写出失败时，脚本报告诊断并撤回本轮新建的交接目录。以退出 `0` 确认本轮记录可用。失败时先查看标准错误，再用已核实的输入和新的交接目录重试。已有交接目录和构建记录可继续保管。[采集规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-构建方可从一个通过预检的入口生成最小留存材料) · [归档验收回执](../../openspec/changes/archive/2026-12-08-capture-r5-consumer-preflight-evidence/tasks.md#归档前构建记录复验)

#### 接收侧留存复核

从普通克隆根目录运行。已有 `project.assets.json`、入口 `.deps.json`、`publish-sha256.json`，且已从同轮可信构建记录独立取得三个预期 SHA-256 时，直接运行下面的 `publish` 命令。三个预期值可来自任意可信的记录格式。收件后对待核文件计算的摘要可供比对实算值。

`project` 使用 assets 中的根项目名，`target` 使用该次还原的完整目标键（例如 `net10.0/osx-arm64`）。自定义 `AssemblyName` 时将 `assembly` 设为实际程序集名，不带扩展名。该值同时决定 deps 文件名和 `--assembly` 参数。

```sh
retained=/path/to/received/handoff
project=YourProject.Web.Host
target=net10.0
assembly="$project" # 自定义 AssemblyName 时替换为实际值
assets_sha=YOUR_ASSETS_SHA256
deps_sha=YOUR_DEPS_SHA256
manifest_sha=YOUR_MANIFEST_SHA256
python3 -B eng/verify_r5_consumer_package_preflight.py publish \
  --assets "$retained/project.assets.json" --project "$project" --target "$target" \
  --assembly "$assembly" --assets-sha256 "$assets_sha" \
  --deps "$retained/$assembly.deps.json" --deps-sha256 "$deps_sha" \
  --publish-manifest "$retained/publish-sha256.json" --manifest-sha256 "$manifest_sha"
```

若同时核对实际发布目录，在直接命令末尾追加 `--publish-dir "/path/to/your/publish"`。两项各用自己的 deps 文件。

已从构建方另行取得 `capture.json` 时，也可用下面的命令读取记录。`build_record` 指向独立取得的记录，`retained` 指向接收的三件文件。命令读取六项值，自动使用实际程序集名，输出核对报告并传回 CLI 的退出码。

```sh
retained=/path/to/received/handoff
build_record=/path/to/independently-obtained/capture.json
python3 -B - "$retained" "$build_record" <<'PY'
import json
from pathlib import Path
import subprocess
import sys

retained, record_path = map(Path, sys.argv[1:])
with record_path.open(encoding="utf-8") as stream:
    record = json.load(stream)
assembly = record["assembly"]
result = subprocess.run([
    sys.executable, "-B", "eng/verify_r5_consumer_package_preflight.py", "publish",
    "--assets", str(retained / "project.assets.json"),
    "--project", record["project"], "--target", record["target"], "--assembly", assembly,
    "--assets-sha256", record["assetsSha256"],
    "--deps", str(retained / f"{assembly}.deps.json"), "--deps-sha256", record["depsSha256"],
    "--publish-manifest", str(retained / "publish-sha256.json"),
    "--manifest-sha256", record["manifestSha256"],
])
sys.exit(result.returncode)
PY
```

若用 `capture.json` 示例同时核对实际发布目录，在 `subprocess.run` 的 CLI 参数列表里追加 `"--publish-dir", "/path/to/your/publish"`。只有三件留存材料时，目录来源显示 `not-provided`。报告给出以下结果。

| 报告字段 | 核对内容 |
| --- | --- |
| `graphStatus`、`graphComplete`、`assets` | 本次包图判定、两表与图的整体结果及本次读取的 assets 摘要。 |
| `publishSources.directory` | `published-file-readback` 覆盖本次直接重读的发布文件及其 SHA-256。 |
| `publishSources.manifest` | `retained-publish-digest-reconciliation` 覆盖同轮三项独立摘要和清单内登记的发布摘要。 |
| `deps`、`binding`、`entry` | 一种来源自己的 deps 文件及摘要、预期和实际的目标与入口，以及入口 DLL 路径及摘要。 |
| `projectDependencyEdges` | deps 入口及引用项目声明的维护包解析版本、assets 预期版本和 deps 目标节点。 |
| `packages[].members[]`、`verifiedMemberCount` | 选中包 ID／版本、包内成员、发布相对路径、实际及签后预期摘要、成员判定和通过数量。重名时 `publishPathConflicts` 列出声明该路径的节点和成员。 |
| `maintenanceDependencyEdges` | 维护包在 deps 中的已解析依赖版本、assets 的解析节点和签后依赖约束。 |
| `packages[].runtimeExclusion`、`runtimeDeclarationErrors` | 入口直接排除的依据，或选定目标中的传递依赖路径、编译成员和运行占位。`paths` 给出已核的传递路径，`projectPaths` 给出最后一跳来自项目的路径。无效 DLL 声明见 `runtimeDeclarationErrors`。 |
| `status`、`errors`、`pending`、`complete` | 各来源的 `not-provided`（未提供）、`verified`（通过）、`mismatch`（不符）或 `unverified`（待核）及各层诊断，整体 `complete` 在所请求来源均通过时为真。 |

根项目用 `ExcludeAssets="runtime"` 或等效 `IncludeAssets` 后，如果该包在选定目标确实没有选中运行 DLL，会记录 `runtime-excluded`。经包或项目传递引入的编译专用包，按入口 assets 的实际依赖路径、签后可对应的编译成员和运行占位判定，并与 deps 对账。报告记录所选目标的实际结果。同一包若在该目标仍选中了运行 DLL，则逐件核对。退出 `0` 表示包图已通过且每个所请求的发布来源至少有一个可核的选中维护 DLL，并通过相应核对。退出 `1` 时可继续查看其他已核来源、包和成员，按各层 `errors` 或摘要失配定位。退出 `2` 表示参数用法有误。

用同轮采集记录确认材料来源。内容一致的两次构建可产生相同的摘要和投影。进程实载、数据库、业务、安全和部署支持继续按现场演练取证。[现场演练回执](#实际采用方的演练回执)

#### 两代四入口接收复核

在普通克隆根目录运行。先依据部署清单预设四行的代际、角色、根项目、程序集和完整 target。示例中的位置名由接收方分配，指定 RID 时把相应行的 target 改成完整键，例如 `net10.0/osx-arm64`。运行前在当前 shell 设置三个路径变量。

- `received` 指向收件根目录，各行的三件文件放在各自的位置目录内，例如 `$received/net9.0-Web.Host/`。
- `build_records` 指向通过可信构建记录系统或另行可信渠道取得的记录根目录，把各记录放在预先分配的位置，例如 `$build_records/net9.0-Web.Host/capture.json`。
- `reports` 指向新报告目录，父目录须已存在。复跑时换一个新目录，便于保留每轮结果。

```sh
PYTHONIOENCODING=utf-8:strict python3 -B - \
  "${received:?设置收件目录}" "${build_records:?设置独立记录目录}" "${reports:?设置新报告目录}" <<'PY'
import json
from pathlib import Path
import re
import subprocess
import sys


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 属性重复 {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"无效 JSON 常量 {value!r}")


received, build_records, reports = map(Path, sys.argv[1:])
rows = (
    ("net9.0-Web.Host", "SimpleTaskSystem.Web.Host", "SimpleTaskSystem.Web.Host", "net9.0"),
    ("net9.0-Migrator", "SimpleTaskSystem.Migrator", "SimpleTaskSystem.Migrator", "net9.0"),
    ("net10.0-Web.Host", "SimpleTaskSystem.Web.Host", "SimpleTaskSystem.Web.Host", "net10.0"),
    ("net10.0-Migrator", "SimpleTaskSystem.Migrator", "SimpleTaskSystem.Migrator", "net10.0"),
)
identity_fields = ("project", "assembly", "target")
digest_fields = ("assetsSha256", "depsSha256", "manifestSha256")
reports.mkdir()
batch_exit = 0
for slot, project, assembly, target in rows:
    expected = dict(zip(identity_fields, (project, assembly, target)))
    record_path = build_records / slot / "capture.json"
    materials = received / slot
    report = reports / f"{slot}.json"
    diagnostics = reports / f"{slot}.stderr"
    cli_exit = None
    try:
        stage = "build-record"
        record = json.loads(
            record_path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_object, parse_constant=reject_constant,
        )
        if not isinstance(record, dict):
            raise ValueError("构建记录须为 JSON 对象")
        actual = {key: record.get(key) for key in identity_fields}
        if actual != expected:
            raise ValueError(f"构建记录归属不符，预期 {expected!r}，实际 {actual!r}")
        for key in digest_fields:
            value = record.get(key)
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
                raise ValueError(f"构建记录的 {key} 须为 64 位十六进制 SHA-256")

        stage = "publish"
        with report.open("wb") as stdout, diagnostics.open("wb") as stderr:
            result = subprocess.run([
                sys.executable, "-B", "eng/verify_r5_consumer_package_preflight.py", "publish",
                "--assets", str(materials / "project.assets.json"),
                "--project", project, "--target", target, "--assembly", assembly,
                "--assets-sha256", record["assetsSha256"],
                "--deps", str(materials / f"{assembly}.deps.json"), "--deps-sha256", record["depsSha256"],
                "--publish-manifest", str(materials / "publish-sha256.json"),
                "--manifest-sha256", record["manifestSha256"],
            ], stdout=stdout, stderr=stderr)
        cli_exit = row_exit = result.returncode
        message = f"报告 {report}，标准错误 {diagnostics}"
    except (OSError, ValueError, RecursionError) as error:
        row_exit = 1
        message = f"{record_path}：{error}" if stage == "build-record" else str(error)
    print(json.dumps({"row": slot, "stage": stage, "exit": row_exit,
                      "cliExit": cli_exit, "detail": message}, ensure_ascii=False))
    if row_exit:
        batch_exit = 1
print(json.dumps({"batchExit": batch_exit}))
sys.exit(batch_exit)
PY
```

标准输出为 UTF-8 JSONL，依次记录每行位置、处理层和退出码，最后一行记录整批退出码。`publish` 子进程的报告和标准错误也用 UTF-8。构建记录须为严格的 JSON 对象，出现重复属性时报告属性名。记录缺失、格式不符或身份不匹配时，该行退出 `1`，`cliExit` 为 `null`，继续复核其余位置。进入 `publish` 后，`cliExit` 是原命令退出码。按该行报告的 `assets.errors`、`publishSources.manifest` 的材料及成员诊断和标准错误定位缺件或不符。四行均退出 `0` 时整批才退出 `0`，任何一行失败时整批退出 `1`。根据失败行补回该位置的同轮材料及可信记录，再用新的报告目录复跑。只有一个入口时可直接用上面的单入口命令。[接收侧留存复核](#接收侧留存复核)

固定 SimpleTaskSystem 两代的四个入口在断网普通克隆中全部通过。每行目录来源均为 `not-provided`，留存报告的 46 个维护成员逐件匹配构建侧实读。整套错放、清单变更和采集缺件均已复验，恢复后四行再次通过。[四入口回执与逐件读数](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md) · [编码与重复字段复验](../../openspec/changes/archive/2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#接收示例修订后复验)

#### 准备同一入口的两代还原图

要确定迁移时哪些依赖值得复验，可先选 Web.Host 或 Migrator，按下表准备同一根项目的两侧输入。只有一侧到件时，可先用 `graph` 核对该侧。[单入口命令](#预检一个入口的还原图)

| 输入 | .NET 9 源端 | .NET 10 目标端 |
| --- | --- | --- |
| 根项目与完整 target | 从部署清单确定根项目，登记 `net9.0` 或 `net9.0/<RID>` | 同一根项目，登记 `net10.0` 或相同 RID 的完整键 |
| 构建材料 | 该入口最终 `project.assets.json` 及独立记录的 `assetsSha256` | 目标构建的同名材料及其独立摘要 |

#### 比较同一入口的两代还原图

在含比较工具的主仓普通克隆根目录运行。`project` 填接收方预先从部署清单登记的预期根项目名。工具用它核对两份图各自的 `project.restore.projectName`。`from_assets` 和 `to_assets` 分别指向两代最终资产文件，两个摘要变量取各自独立的构建记录。`from_target` 和 `to_target` 填完整 target 键。带 RID 时，两侧填同一个 RID，例如 `net9.0/osx-arm64` 与 `net10.0/osx-arm64`。`report` 填本次新报告的路径。运行另一角色时，换用该角色登记的预期根项目名和两侧材料，再另存一份报告。

```sh
python3 -I -B eng/compare_r5_consumer_restore_graphs.py \
  --project "$project" \
  --from-assets "$from_assets" --from-target "$from_target" --from-assets-sha256 "$from_sha256" \
  --to-assets "$to_assets" --to-target "$to_target" --to-assets-sha256 "$to_sha256" \
  > "$report"
```

命令退出 `0` 表示两侧包图通过且 UTF-8 JSON 报告已写出。`counts` 给出两侧包数及新增、移除、版本变化、版本相同的数量。`rows` 每个包 ID 一行，存在一侧保留原始 ID、版本及引入路径，缺席侧为 `null`。项目节点可出现在路径中。版本相同的包仍可有不同的引入路径，合法的版本拼写、预发布标签大小写和构建元数据也可能不同。

包图或配对校验失败时退出 `1`。从 `from`、`to` 的 `assets.errors`、`errors`、`diagnostics` 及顶层 `errors` 定位失败，按侧检查签后表、包或引入约束诊断。任一侧含无效的 NuGet 解析版本时，也会报告对应包、原始版本及引入路径。失败报告省略 `rows` 和 `counts`。补回同轮原件和独立摘要后，用新的报告路径复跑。报告写入或刷新失败同样退出 `1`，原因见标准错误，重新指定可写的报告路径后再运行。参数用法有误时退出 `2`。

固定 Samples 的两角色均通过。两组都有 `Microsoft.Data.SqlClient 5.1.6 → 6.1.7`，Host 另有 `Microsoft.AspNetCore.Authentication.JwtBearer 9.0.10 → 10.0.15`。采用方按自己的图安排数据库连接和认证等定向复验。发布 DLL 字节、进程实载及现场数据库和业务行为各有独立验收入口。[断网对账回执](../../openspec/changes/archive/2026-12-08-compare-r5-consumer-restore-graphs/receipt.md) · [四入口发布交接](#两代四入口接收复核) · [现场演练回执](#实际采用方的演练回执)

#### 从包差异选择数据库与认证复验

12 月 8 日已优先完成 .NET 10 双入口复验，作为数据库连接和认证查询的常规基线。.NET 9 源端已为同轮迁移交接取证一次，两代原件均已断网对账。后续改动涉及旧材料读取、迁移、回退或具名旧应用时，再按影响复验对应材料或入口。[同角色的包图差异](../../openspec/changes/archive/2026-12-08-compare-r5-consumer-restore-graphs/receipt.md#两组实测) · [回归怎样选入口](r5-runtime-support-policy.md#回归怎样选入口)

| 操作 | 哪些入口需要做 | 应留存什么 |
| --- | --- | --- |
| SQL Server 连接 | 两代 Migrator 和 Web.Host | 核对进程实际加载的 SqlClient 文件与所选包成员。Migrator 留下迁移 SQL 的连接与同库历史。Host 用标记关联业务查询和实际连接，用独立 SQL 核对库、租户和业务行。 |
| Bearer 认证与授权查询 | 两代 Web.Host | 将进程加载的 JwtBearer 对上本代发布物。对同一受保护查询，用独立的无凭据请求记录 401，用有效会话记录 200 和唯一业务键，留存脱敏结果。 |

12 月 8 日，两代各用专属隔离库完成定向运行复验。四项 SqlClient 和两项 JwtBearer 均对上精确包成员、发布文件及进程实载。每代 Migrator 的独立 SQL 读回 29 条有序迁移记录。每代 Host 对同一受保护查询均返回匿名 401、Bearer 200，授权的唯一业务行与同库独立 SQL 一致。采用方可用自己的项目、宿主、数据库和受保护接口套用上表。[12 月 8 日逐入口回执](../../openspec/changes/archive/2026-12-08-verify-r5-samples-sqlclient-jwtbearer/receipt.md#四入口实载与业务) · [.NET 10 现场复跑命令](../../eng/r5-samples-runtime/README.md) · [.NET 9 封存与重跑](../../eng/r5-samples-runtime/README.md#一次性封存-net-9-源端) · [两代断网核对命令](../../eng/r5-samples-runtime/README.md#普通克隆离线核对)

12 月 7 日的演练验证了另一批发布物在同一库的迁移接续，以及前后两个恢复点的独立恢复和业务读回。[12 月 7 日同库接续与恢复回执](#samples-目标接续与恢复回执)

## 实际采用方的演练回执

| 阶段 | 现场应能核对的结果 | 本次状态 |
| --- | --- | --- |
| 源端基线 | 升级前备份在隔离环境恢复可读。记录源端两入口实际加载的 `Microsoft.NETCore.App`、`Microsoft.AspNetCore.App`，以及隔离库的迁移历史、同租户查询和业务键 | 通过，见 [Samples 源端回执](#samples-自维护部署源端回执) |
| 目标 Migrator | 目标进程连接同一隔离库。登记两套实载共享框架、EF Core 与 Provider，核对迁移前后 ID 和预期差异 | 通过，候选库身份、迁移、结构和业务基线一致。 |
| 目标 Web.Host | 新会话在同一租户按同一业务键读回，各自关联请求、实际进程、两套实载共享框架及独立 SQL 行 | 通过，原用户 ID `3`、新增用户 ID `4` 均和独立 SQL 对账。 |
| 恢复与结论 | 升级后恢复点可在独立库读回。对照两个恢复点说明各自可保留的写入；逐项登记通过、偏差或待补证据 | 通过，两份介质在独立库恢复并用相应 Host 读回。分别登记了复验登录与审计。 |

包引用、同库接续和受保护回退使用对应的 R5 指引。R4 模板的历史报告提供读数与取证方法示例，实际部署的支持范围按本次回执登记。[R5 存量接续与回退](r5-public-install.md#存量接续和受保护回退) · [双入口历史读数](r5-runtime-migration-review.md#公开发行和历史证据)

## Samples 自维护部署源端回执

2026-12-07 01:29:44–01:30:09 UTC，部署标识 `du-r5-samples-356e565075`。Samples 以提交 `ca9eb2e994be69e8c059b85204e5412cf28227be` 加本轮源端构建改动为输入，固定源码快照 SHA-256 为 `0950f0af4fc3eb48fc2cc01ce07bb5675f38e4e8071539682f3778c54d731d00`。以 `R5Sample=true` 和 `R5SampleNet9=true` 生成源端。

| 候选库上的源端入口 | PID / 退出码 | 实载 .NET / ASP.NET Core | 实载 EF Core / Provider / SqlClient | 入口 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| Migrator | 36906 / 0 | `9.0.10` / `9.0.10` | `9.0.18` / `9.0.18` / `5.1.6` | `fb207f9ae119a2e9c112c3847c9fc7835e2331d95cc5bf69e6e3eb3edbeefbd3` |
| Web.Host | 37009 / 0 | `9.0.10` / `9.0.10` | `9.0.18` / `9.0.18` / `5.1.6` | `d47e479b69620f27c344544578a48d19ead929d1c77b6088118d4cbaeb2accca` |

- 源部署通过 `POST /api/services/app/User/Create` 在 `Default` 租户创建合成用户 ID `3`，业务键 `r5site356e565075`。候选 Host 使用独立 Bearer 会话确认租户 ID `1`、管理员 ID `2` 和 `Pages.Users`。同一客户端以业务键、`SkipCount=0`、`MaxResultCount=10` 调用 `GET /api/services/app/User/GetAll`，HTTP 200 唯一返回用户 ID `3`，与独立 SQL 一致。
- Migrator 有三条迁移命令连接回执，Host 的同一请求有计数和取数两条命令连接回执。实际 SQL 均指向候选库 ID `6`、GUID `EB1B19CE-1ECC-487B-97FC-58956E27B586`。候选库保留 29 条 `9.0.18` 迁移记录，包括 `20261203100303_R5SqlServerModelAlignment`。候选库在运行源端 Migrator 前后的迁移历史及业务记录一致。
- 源部署备份和升级前恢复点均使用 `COPY_ONLY, CHECKSUM` 并实际验证及恢复。源部署备份 SHA-256 为 `59da243d11f40052e0e904c932310387d0b8690daf692c1549d74698b3bb5bbc`，恢复到候选库后保留成功登录行 `1`。升级前恢复点 SHA-256 为 `04dff8acc655f542fb4301d4f55048ff7d5c922ccb7301dfefbb380b2f5eeb3b`，在独立库 ID `7` 恢复并读回相同的 29 条迁移、同一用户及成功登录行 `1、2`。本轮源端进程已退出，候选库保留供目标端接续。

复跑时先按 Samples 的 R5 公开包入口构建双方各自的 Web.Host 和 Migrator。用独占 SQL Server 实例，在恢复前后分别登记数据库 ID、GUID、备份集和实际介质摘要。将 HTTP 请求标识关联到 Host PID、同一 EF 命令的实际连接和独立 SQL 的业务记录。

## Samples 目标接续与恢复回执

2026-12-07 01:36:48–01:39:02 UTC，目标两入口沿用源端的 `v10.5.4` 签后包组，以 `R5Sample=true` 构建 `net10.0`。四入口从相互隔离的空缓存通过仅配置 nuget.org 的还原、Release 构建和框架依赖发布。官方源地址在验证机经区域重定向到 Azure 中国镜像，13 个不同维护包逐件重新验签。四份包图、版本、依赖边、所选资产及摘要可离线核对。[脱敏回执](r5-site-runtime-evidence/receipt.json) · [签后消费清单](r5-webhook-public-evidence/verified-downloads.json)

| 目标入口 | PID / 退出码 | 实载 .NET / ASP.NET Core | 实载 EF Core / Provider / SqlClient | 入口 DLL SHA-256 |
| --- | --- | --- | --- | --- |
| Migrator | 50194 / 0 | `10.0.15` / `10.0.15` | `10.0.15` / `10.0.15` / `6.1.7` | `9f4a898c1f184651800a295b0deb8c7c691c1a21231f8a3de970e55ad5fda894` |
| Web.Host | 52326 / 0 | `10.0.15` / `10.0.15` | `10.0.15` / `10.0.15` / `6.1.7` | `e6f83f7e615bdd767bf70960112d4d65941abc6e8aea8b9e785b5c5f50d6dcec` |

目标 Migrator 的三条实际迁移 SQL 命令均指向候选库 ID `6` 和同一 GUID。前后 29 条迁移 ID 和原有 `9.0.18` 历史记录逐条一致，345 列、37 键、159 索引、27 外键及业务基线一致。目标 Host 的授权请求以计数和取数两条实际连接关联到该库，HTTP 200 和独立 SQL 均唯一读回源用户 `3`。同一会话通过 User 服务新增键 `r5upgrade356e565075`、用户 ID `4`，随后用同租户查询和独立 SQL 读回。目标操作新增用户、对应账户、登录行 `3` 及审计行 `9–13`。

| 恢复点 | 介质身份及实际恢复 | 复验前保留 | 复验自身写入 |
| --- | --- | --- | --- |
| 升级前 | 备份集 `E931E3F1-2AE7-43B2-B9EC-C6DCE4FD2B46`，SHA-256 `04dff8acc655f542fb4301d4f55048ff7d5c922ccb7301dfefbb380b2f5eeb3b`。原恢复控制库 ID `7` 保留，同介质另恢复到复验库 ID `9`。 | 用户与账户 `3`、登录行 `1、2`、审计行 `1–8`。.NET 9 Host 读回初始用户，按新增键查询返回零条。 | 库 `9` 登录行 `3`，UTC 时间 `01:38:56.0846820`，审计 `9–12`。 |
| 升级后 | 备份集 `C5070DE0-8FE5-42A8-BC69-13DA1A665EB5`，SHA-256 `4f24e9184dcc7f88fb107db9d314f77b27a70719341d1876d98340be6c03db36`，从留存字节恢复到新库 ID `8`。 | 用户与账户 `3、4`、登录行 `1、2、3`、审计行 `1–13`。.NET 10 Host 按各自键读回两个用户。 | 库 `8` 登录行 `4`，UTC 时间 `01:38:50.3305570`，审计 `14–17`。 |

两份介质均使用 `COPY_ONLY, CHECKSUM`，恢复时核对留存字节和备份集，并独立 SQL 读回完整的 29 条记录。候选目标登录行 `3` 的 UTC 时间为 `01:38:19.8283310`，与升级前复验库中同 ID 的登录各有库身份和时间。完整介质和凭据由验证机保管。生产切流、跨实例恢复、其他 RID 或应用负载需对应验证。

## 普通克隆核对

在网络禁用的普通克隆中，默认核验、发布的 Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`、现场基点 `ca9eb2e994be69e8c059b85204e5412cf28227be` 加归档补丁三次分别退出 0。两条源码路径各核对同一 252 份文件，`sourceFileIndexSha256` 均为 `16758fdfec77e35067227f8828ed4e6047e77653348de0b71c192af04c852645`。原回执与构建补丁逐字节等于主仓 `de397d3` 中的归档。[发布的 Samples 提交](https://github.com/dusdong/aspnetboilerplate-samples/commit/19de4d9f0c2caaeb69af31a52fe3633d37750c15) · [原回执](r5-site-runtime-evidence/receipt.json) · [构建输入补丁](r5-site-runtime-evidence/samples-build-input.patch) · [校验清单](r5-site-runtime-evidence/SHA256SUMS)

```bash
(cd docs/maintenance/r5-site-runtime-evidence && shasum -a 256 -c SHA256SUMS)
python3 -E -S -B docs/maintenance/r5-site-runtime-evidence/verify.py
```

| 普通克隆核对项 | 复算结果 |
| --- | --- |
| 四入口及原件 | 四份现场 `project.assets.json`、发布摘要清单、`.deps.json`、运行配置及入口 DLL 的摘要与原回执一致。四入口按各自包缓存、原图和发布文件取证。[脱敏补充清单](r5-site-runtime-evidence/receipt-supplement.json) |
| 六进程实载 | 候选库四次进程和两次恢复 Host 各通过 EF Core、SQL Server Provider、SqlClient 三项核对。源端 SqlClient `5.1.6` 实载 `runtimes/unix/lib/net6.0/Microsoft.Data.SqlClient.dll`，成员 SHA-256 为 `22721854b6b91e848b994de842cfeecb3017827ec7c0867dd0633f7ec515a8c8`。目标端 SqlClient `6.1.7` 实载 `runtimes/unix/lib/net9.0/Microsoft.Data.SqlClient.dll`，成员 SHA-256 为 `456036d24e04f605be8a969034a7bba670e76d93fd0ca949aa540b6d7c9932c3`。两份摘要均从各自归档包的精确成员计算。 |
| 独立 SQL、HTTP 和恢复 | 候选库四次连接指向库 ID `6`，升级前复验 Host 指向库 ID `9`，升级后复验 Host 指向库 ID `8`。升级前控制库 ID `7` 另有源端和恢复阶段的独立读数，与复验库 ID `9` 分别对账到同一升级前介质。两代授权与业务读回、29 条迁移、保留写入及两次复验自身写入均通过。 |
| 两份单点反例 | 各从原回执生成独立副本，经语义核验分别退出 1。逐项诊断为 `processes.target-host.provider 缺少实载 Microsoft.EntityFrameworkCore.SqlServer/10.0.15` 和 `target-migrator sql.targetMigrator.identity.databaseGuid 与已对账身份不符`。[定向回归](../../eng/tests/test_verify_r5_site_runtime.py) |

复审后断网以同一候选复跑，默认核验与两条源码路径各退出 0。两条源码各核对相同的 252 份文件和上述索引摘要，原回执、归档补丁与脱敏补充清单逐字节对照通过。三个独立单点反例各退出 1，新增的整段缺失反例报告 `processes.target-host.provider 缺失或不是实载对象`，原两条诊断复验相同。[复跑入口](r5-site-runtime-replay.md#离线核验) · [定向回归](../../eng/tests/test_verify_r5_site_runtime.py) · [专项归档](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#4-复审后续) · [稳定规范](../../openspec/specs/maintenance-release-review/spec.md#requirement-现场迁移回执可离线对账实载组件与各库身份)

补充清单的路径相对于验收机 Git 目录下的 `r5-samples-site-20261207/`。入口原件来自 `p1/round-1/<TFM>-<入口>/`，以 `p1/candidates.json` 和 `p1/handoff.md` 定位。进程实载、独立 SQL 和恢复原件来自 `p2/run-2/`、`p3/migration/`、`p3/target/` 及 `p3/recovery/`。仓内携带相对路径、独立摘要及脱敏读数，可按签后包、所选运行资产、发布文件和实际连接复算判据。原始目录由验证机保管。[断网核验与后续现场复跑](r5-site-runtime-replay.md#离线核验)

首轮离线 EF 检查改用已有 Design 引用的 Web.Host 后通过。固定构建脚本补上了新模式的环境隔离。首次源端认证因随机口令超过 API 长度限制返回 HTTP 400，缩短随机口令后复验通过。各项偏差均登记在脱敏回执，诊断原件保留在验证机。

## 固定模板隔离演练

**2026-12-05 03:09:25–03:10:16 UTC 通过。** 使用 `module-zero-core-template` 提交 `2e9536872673a7ff1986a19e798c51684d16afe5`，Git 树 `b6a9e7386e3073e820eed83fe418d6c6096468bc`。两代均从独立模板导出和仅配置 nuget.org 的冷缓存构建 Release。七处直接维护包引用精确固定为 `[10.5.4]`，两代均采用同一签后组合。目标端把六个入口及依赖项目改为 `net10.0`，同步固定直接引用的 EF Core 和 JwtBearer `10.0.15`。[固定模板](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5) · [公开发行](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4) · [固定引用与签后对账](r5-public-install.md#webhook-出站保护安装)

四入口统一使用 SDK `10.0.404`、macOS 27.2 ARM64（`osx-arm64`）和框架依赖部署。两套共享框架在各进程分别核对启动选择和实载程序集。EF Core、SQL Server Provider 和 SqlClient 的实载摘要各自与入口包图及 Release 文件对账。13 个维护包重新验签，四入口共核对 46 个包图、缓存归档和 DLL 实例。两代 Host 各实载 12 个维护 DLL，Migrator 各实载 7 个。

| TFM / 入口 | 原图包数 / 维护包数 | PID | 实载 .NET / ASP.NET Core | 实载 EF Core / SQL Server Provider |
| --- | --- | --- | --- | --- |
| `net9.0` Migrator | 81 / 10 | 22235 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` |
| `net9.0` Web.Host | 116 / 13 | 22321 | `9.0.10 / 9.0.10` | `9.0.18 / 9.0.5` |
| `net10.0` Migrator | 66 / 10 | 22818 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` |
| `net10.0` Web.Host | 94 / 13 | 22938 | `10.0.15 / 10.0.15` | `10.0.15 / 10.0.15` |

- **源端基线。** 本轮专用 SQL Server Developer `16.0.4236.2` 容器仅绑定环回地址。源端 Migrator 建立净库，源端 Host 在 `Default` 租户（ID `1`）通过用户创建入口写入合成业务键 `r5bfixture1c9eef767c`（ID `3`）。源端备份在本轮隔离候选库 `r5b_1c9eef767c_candidate` 恢复。源端两入口在该库退出 0，独立 SQL 读回业务身份和迁移清单。
- **同库接续。** 两个 Migrator 各有三条迁移 SQL 连接回执。目标 Migrator 退出 0，前后数据库 ID 均为 `6`，数据库 GUID 一致。30 条迁移 ID 和 EF 历史 `ProductVersion` 逐条相同，列、键、索引、外键目录摘要一致。
- **授权读回。** 沿用同一冻结 Angular 19 production 产物，仅重写两个环回地址所在配置。Chrome `158.0.8127.108` 两次分别新建浏览器会话，`Default` 管理员 ID `2` 均获 `Pages.Users`。两个 `GET /api/services/app/User/GetAll` 请求均为 HTTP 200，页面、响应和独立 SQL 各只命中业务 ID `3`。请求标识 `r5b-1c9eef767c-net9.0` 和 `r5b-1c9eef767c-net10.0` 分别关联其 Host PID、计数与取数 SQL 命令及同一候选库。
- **恢复边界。** 三份 `COPY_ONLY` 完整备份均通过 `RESTORE VERIFYONLY WITH CHECKSUM`，从实际留存字节恢复并查回迁移清单与同一业务记录。升级前备份在独立库 ID `7` 恢复，保留成功登录行 `1, 2`。升级后备份在独立库 ID `8` 恢复，保留 `1, 2, 3`。本轮目标 Host 的登录写入为行 `3`，选择升级前恢复点会舍弃该行。

本机复核材料位于 `.git/r5-window-1205-session/B/`。按 TFM 查看 `net9.0/evidence/`、`net10.0/evidence/` 的原始包图、入口构建和运行配置，并用 `verified-package-assets.json` 核对全部原图摘要。运行记录在 `runtime-1c9eef767c/`，其中 `report.json` SHA-256 为 `91dea91b62880e9325150afda6c8cc224bdc2ec837d225e869174d83d9722423`，同目录保留实际加载、数据库连接、请求、迁移目录、SQL 和三份合成备份。容器及环回进程已收卷。复跑步骤及失败轮排查见同级 `handoff.md`。实际采用方继续按本页准备记录补齐输入。[消费者复跑指引](r5-public-install.md#存量接续和受保护回退) · [固定模板历史复跑](r4-release-candidate.md#公开源模板消费)
