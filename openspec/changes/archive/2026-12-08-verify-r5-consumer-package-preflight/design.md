# R5 采用方包组合迁移前预检设计

## Context

`v10.5.4` 的固定指南列出了实际组合和还原冲突。现有图遍历可以从任意 `PackageReference` 根项目恢复依赖路径；现有发布检查来自固定模板、现场回执和样例，各自依赖已有候选环境。采用方需要在手头只有自己的构建材料时完成对应层的比较。[提案](proposal.md) · [公开安装及 NU1605、NU1608、NU1107](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装)

## Goals / Non-Goals

- 一份使用 Python 标准库和仓内已有读取逻辑的薄 CLI。A 可独立交接，B 沿用 A 的报告。普通克隆无需初始化子仓，调用方提供自己可读的路径。校验过程只读，不执行还原、构建、联网下载、验签、历史漏洞审计或发布。
- A 核对包图，B 核对所选运行资产的发布摘要。将进程实载、迁移、业务、安全与部署支持交给对应取证入口。B 首批接受 SDK 普通框架依赖发布布局，包含无 RID 的 target 及可直接由目标和清单确定成员与发布路径的 RID 布局。裁剪、自包含、单文件或无法唯一定位的非标准布局保留待核。[现场演练](../../../../docs/maintenance/r5-site-runtime-migration.md#实际采用方的演练回执)

## Decisions

### A · 显式入口与最终包图

1. 固定 `v10.5.4` 的证据，默认取仓内两表，允许调用方指向等字节的外置副本。先分别核对 `verified-downloads.json` 的 `ed808d98bde4e4933b361932e486ce1ceeb1f5d31cf082b40abe84ad194c6911` 和 `package-evidence.json` 的 `c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68`。再核对标签及提交 `777277030de32d2de02d9d71642cc1b8c957fc31`、源、批次与清单关联、13 个 ID 的逐包版本及签后下载摘要。可信摘要来自固定发行记录；不能从待核文件自身取得。包 ID 按 NuGet 不区分大小写的身份比较，报告保留原解析值。[两份签后表及独立摘要](../../../../docs/maintenance/r5-webhook-public-evidence/README.md)
2. 严格选择调用方声明的根 `projectName` 和 target 键，例如 `net9.0` 或 `net10.0/osx-arm64`。从 target 取 TFM 以核对 `project.frameworks` 和 `project.restore.frameworks`。通过 [`package_paths`](../../../../eng/match_r5_nuget_consumer_graphs.py) 核对 `PackageReference`、根项目路径自洽、包与项目节点类型、直接 `PackageReference` 和 `ProjectReference`、实际依赖边和可达性。复用它的包路径遍历，只在需要时提取只读逻辑以保留现有公告调用行为。路径包含根和至少一条可复算的引入路径。直接根与维护组件间的关键依赖边单独标出，避免最短路径把冲突的适配器边藏掉。可选的 `--assets-sha256` 用于已有独立锚点的传递件。
3. 比较全部可达且属冻结表的包。八个 `10.5.4`、三个 `10.5.1`、`Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1` 各用自己的版本。以所选兼容依赖组的 `internalDependencies` 对照维护包间的边和约束，保留 `10.5.1` 最低版本与 `[10.5.1]` 精确版本的区别。未知组或无法核实的边逐项报告。普通第三方版本及其依赖用于追踪路径和解释诊断。按已知身份识别旧 `Abp`／`Abp.*` 框架对应包及 `AutoMapper`／`AutoMapper.Collection`，同前缀的自有包按普通第三方处理。无适用包、独立引擎 `14.0.2`、旧版本或混用分别给出结论。旧适配器 `10.5.2` 有其旧版核心精确边。适配器 `10.5.4` 和 Collection `11.0.1` 对引擎均锁定 `[14.0.1]`，报告应解释解析到 `14.0.2` 时的冲突路径。[独立引擎与旧精确依赖](../../../../docs/maintenance/r5-mapper-4604-release-notes.md#collection-和经典-abp-适配器)
4. `logs` 中的还原错误使报告无法通过。保留原 `NU1605`、`NU1608`、`NU1107` 等代码和说明；即使 NuGet 将冲突降为警告，仍按选定维护包的实际版本与精确边判定。允许读取受影响目标仍能独立证实的诊断，无法展开的路径标为待核。A 根据 assets 得出版本和依赖结论。表内签后归档摘要只说明对照基准，A 没有读调用方缓存里的包，也无法单靠 assets 证明包字节或还原来源。

### B · 同一入口的发布依赖和文件摘要

1. 复用 A 的输入和出参。用 `.deps.json` 的 `runtimeTarget.name`、相应 `targets`、`libraries`、入口 `project` 节点与入口程序集输出名绑定项目和 TFM／RID。默认程序集名由根项目取得；自定义 `AssemblyName` 由调用者显式传入，并核对入口项目节点和入口 DLL。对所选维护包比较 assets 与 deps 的 ID、版本及 `runtime` / `runtimeTargets` 里的实际 DLL 成员。区分 target 已明确选择的 RID 资产与 deps 中仅声明的备选 RID。发布定位沿 SDK 的通用 DLL 扁平输出或 deps 记录能在该发布形态中唯一确定的相对路径。排除 `_._`、编译专用成员和其他未选成员，检查目录内路径及重名歧义。缺少必要信息时标为待核，不凭 DLL 同名或程序集版本补猜。
2. **重新读取发布目录。** 从目录读取对应 `.deps.json` 和运行 DLL。逐件散列，按 `package-evidence.json` 的同包、同版本、同成员 `signedMembers` 比较。报告注明实际读取的发布相对路径和计算值，输出本次对照的 assets、deps 摘要。相同入口、target 和维护包投影只证明提供材料间的对应关系，两份内容相同的构建材料无法凭这些字段重建各自的采集过程。
3. **核对留存清单。** 接受调用者交付的 `publish-sha256.json`（发布相对路径到 SHA-256 的对象）、配套 `.deps.json` 以及同轮独立登记的 assets、deps、发布清单 SHA-256。这三项可从任何可信构建记录取得。先核对各自字节身份，再将选中运行成员的 `signedMembers` 摘要对照清单路径。报告标明锚点与留存来源，按清单对账范围给出结论。普通发布目录模式独立运行，只需要 A 的材料和实际发布目录。
4. 两种证据可以同次输入。各自从匹配的 deps 及已核的包图计算，记录 `未提供`、`通过`、`不符` 或 `待核`。有独立预期的单件可以在另一件失败后继续核对。若 `deps` 入口或目标失配，该来源不能确认对应的发布结果，仍保留 A 和另一有效来源。报告给出发生失败的层、原件路径或字段、根项目和 target、包 ID／版本／成员及摘要的实际与预期值。报告对比逐件摘要，无需登记或输出消费者的凭据、绝对历史目录或其余应用配置。

### 复用范围

| 现有入口 | 可用口径及依赖边界 |
| --- | --- |
| `eng/match_r5_nuget_consumer_graphs.py` | `package_paths` 提取最终图和路径。公告匹配命令、图批次清单、NuGet 版本 SDK 助手及定死的历史工作目录不属于此预检的输入。[图遍历](../../../../eng/match_r5_nuget_consumer_graphs.py) |
| `eng/r5_public_switch_assets.py` | `PublishedInputs.qualify` 展示独立摘要与签后记录对账方式；`entry_graph` 绑定固定 R4／R5 `net10.0` 模板、空缓存、包归档和固定包数。仅复用适用的摘要、数据读取或资产规则。[模板对照](../../../../eng/r5_public_switch_assets.py) |
| 现场 `receipt-supplement.json`／`verify.py` | 从四组冻结原件取得发布身份和预期摘要；`verify_builds`、`component_rows` 对账固定构建及组件，完整 `verify.py` 还核对进程、数据库和恢复。只取该批验收需要的三个原件路径与锚点。[补充索引](../../../../docs/maintenance/r5-site-runtime-evidence/receipt-supplement.json) · [现场核验器](../../../../docs/maintenance/r5-site-runtime-evidence/verify.py) |
| `MultipleDbContextEfCoreDemo` | `verify_packages.py` 的 `read_public_manifest`、`prepare_public` 和 `inspect_entry` 展示两表、deps、成员与输出的对账。上下文固定双库样例、Provider、包缓存、发行证据和构建环境，复用适用逻辑时保留样例行为。[双库核验器](../../../../aspnetboilerplate-samples/MultipleDbContextEfCoreDemo/aspnet-core/validation/verify_packages.py) |
| `InterceptionDemo` | `verify_identity` 对照签后成员、发布与进程实载。它以固定 `InterceptionProbe`、原版 `net8.0`／R5 `net10.0`、实包缓存和探针为前提，可参考摘要判据与反例，无需运行样例探针。[拦截核验器](../../../../aspnetboilerplate-samples/InterceptionDemo/aspnet-core/validation/verify_interception.py) |

### CLI 与最小材料

拟在仓根用 `python3 -B eng/verify_r5_consumer_package_preflight.py` 执行，输出结构化报告。下例中的路径由采用方选定。`--deps` 为留存模式的输入，目录模式从目录中定位依赖文件。`--assembly` 可覆盖入口程序集名，`--verified-downloads` 和 `--package-evidence` 可指向独立校验的表副本。

```sh
python3 -B eng/verify_r5_consumer_package_preflight.py graph \
  --assets "$assets" --project "$project" --target "$target"
python3 -B eng/verify_r5_consumer_package_preflight.py publish \
  --assets "$assets" --project "$project" --target "$target" --publish-dir "$publish_dir"
python3 -B eng/verify_r5_consumer_package_preflight.py publish \
  --assets "$assets" --project "$project" --target "$target" \
  --assets-sha256 "$assets_sha" --deps "$deps" --deps-sha256 "$deps_sha" \
  --publish-manifest "$manifest" --manifest-sha256 "$manifest_sha"
```

| 退出值 | 判据 |
| --- | --- |
| `0` | `graph` 的所选入口确有适用维护包，目标及所选维护闭包通过。`publish` 还要求至少一个可核的选中维护运行成员，且所请求的各发布来源全部通过。仅凭已提供的一种发布来源即可通过该模式。 |
| `1` | 所请求的核对不完整、存在不符或不适用。已独立核实的版本、路径、依赖和发布成员仍写入报告。 |
| `2` | 命令参数用法不正确，如无子命令或 `publish` 完全没有选择发布来源。 |

### 验收材料与交接

- **Samples 历史四入口。** 使用仓内 `receipt.json` 和 `receipt-supplement.json` 的 `builds` 定位每组 assets、deps 和发布摘要清单，各有独立 SHA-256。现场保管人以 `r5-samples-site-20261207/` 为根，按 `p1/round-1/<TFM>-<入口>/` 移交每次选择的三份原件。已登记的 .NET 9／10 Web.Host 各 13 项，Migrator 各 10 项，合计 46 次维护成员对照。待核维护运行 DLL 未留存，采用留存清单模式。[现场证据及保管边界](../../../../docs/maintenance/r5-site-runtime-migration.md#普通克隆核对)
- **第二个项目名与单根。** A 批保管人的 `materials/graphs/manifest.json` SHA-256 为 `eecca266492044734baa06a1866ac5bbce307faae26d1274194b3014097976c7`，用它定位四个固定模板入口和 `assets/direct-upgrade/Consumer.project.assets.json`。按原清单核选用资产文件的摘要。可从同批 `collection` 或 `adapter-current` 取得小闭包正例。只需移交选定图文件与对应锚点。[既有 A 批公开凭据](../../../../docs/maintenance/r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果)
- **直接读目录。** 用保管人 `p1/signed` 的 13 份签后公开 nupkg 中，与所选真实 assets／deps 完全吻合的运行成员，在临时目录组装有明确标签的受控发布证据。先按冻结表验包摘要与成员摘要。入口若用受控占位，只用于路径及入口身份材料；若所选模式需要有效入口 DLL，则用同一候选的受控构建产物。此组用来证明实际读取维护 DLL、单点变更和恢复后的结果，不能充作历史部署实物。正式 CLI 对调用方实际发布目录不要求 nupkg 或历史回执。

## Risks / Trade-offs

- 摘要被改和业务字段不一致各走不同验证层。真实原件保持只读；字节反例用副本。验证语义错配时使用确实已独立摘要的异入口材料或明确标记的受控副本，确保测试到达目标／入口／成员核对层。
- `net9.0` 和 `net10.0` 输入支撑按各自目标核对，现场回执仅覆盖原 macOS ARM64 框架依赖布局。报告的维护成员计数来自实际输入，历史计数用于证明样例覆盖。[增量规范](specs/maintenance-release-review/spec.md) · [分包任务](tasks.md)
