# R0–R5 阶段审查问题清单 · 2026-12-07

按阶段审查时的影响和可启动条件排列。该次审查的四条实现路径未发现要求撤回公开框架的证据。此后 Samples 自维护现场迁移已归档，后续离线回执和 NuGet 公告核验通过，消费图包数修复已随主仓 `e11013d` 交付。[审查范围与结果](r0-r5-retrospective-2026-12-07.md) · [阶段审查原回执](../validation/r0-r5-review-2026-12-07.json)

12 月 7 日人工窗口已随 `8951d0c` 归档，交付回执随 `11bd0ff` 登记。NuGet 当前从 `2026-12-07T06:06:32Z` 的完整采集接续，其他来源沿同次窗口各自的完整位置，CVE-2026-56158 保留原单项检查点。归档窗口的已抽核原件有普通克隆离线复跑入口，其他条件事项从总计划接续。[原件复核指南](r5-window-source-replay.md) · [本轮各来源与接续点](r5-manual-window-2026-12-07.md#来源与接续) · [下一轮 R5 工作计划](du-abp-maintenance-plan.md#下一轮-r5-工作计划)

| 顺位 | 发现与影响 | 处理及验收条件 |
| --- | --- | --- |
| 1 · Samples 现场迁移 5/5 已归档 | 阶段审查时现场任务为 1/5。12 月 7 日稍后完成 Samples 自维护实例的两代两入口、候选同库接续、同租户业务读回和升级前后独立恢复，验收 5/5，随主仓 `de397d3` 归档。[Samples 现场回执](r5-site-runtime-migration.md) | 后续断网复算已核对六进程必需实载、各阶段独立 SQL 库身份、原回执与两种固定源码路径。两份单字段反例均以对应字段诊断退出非零。其他采用方按自身应用与宿主复验。[离线核对结果](r5-site-runtime-migration.md#普通克隆核对) · [复跑步骤](r5-site-runtime-replay.md#离线核验) |
| 2 · 消费图计数修复已交付 | `473deac0` 将清单给定的 `packageCount` 原样写入结果，即使与 `packages` 长度不同，`complete` 仍可能为真。按该字段汇总的下游报告可能误报覆盖面。阶段审查已从实际包明细重数，12 月 6 日原始结果有效。[最小复算](#消费图报告会接受错误的包数) | `e11013d` 校验显式计数，失配返回非零并指出图及两项数值。缺省该字段的已有清单继续可用。后续完整快照已匹配现场 .NET 9 两入口及六个子图，.NET 10 八图与历史对照通过。历史十入口的 1,799 个包引用和原报告逐字节复算通过。[NuGet 公告核对](r5-nuget-consumer-graph-review.md#12-月-7-日现场-samples-公告核对) · [本轮 OpenSpec 任务](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#2-samples-nuget-公告匹配) |
| 3 · 适配器安装，待目标宿主 | 指定 macOS ARM64 的两个适配器版本各有两个入口在严格还原的签名阶段失败，代表包诊断指向时间戳中间证书。Windows、Linux ARM64 参考机成功。四份原始失败本轮离线重放一致。采用相同环境与策略的部署仍缺安装通过证据。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [回放输入](r5-adapter-target-replay.md) | 宿主、SDK、信任链或签名实物出现可核实变化时，用原严格策略和空缓存按受影响版本复验单根及样例，保留签名链和包身份。进入业务映射后再评价该版本是否需要改包。12 月 6 日审查的十个入口为八个无需补丁、两个待定、零个确认需补丁。[分版验收](r5-adapter-strict-restore.md) |
| 4 · Angular 行为，待原件 | 公开依赖重建通过。AUTH-02 的两类共享刷新失败在两侧的跨轮实包回执仍是 0/4，任务 2/4。冻结 ERROR-01 的旧模板表单恢复有已复现偏差，任务 4/5。修复候选另有双侧验收。两者影响采用方对具体浏览器行为的预期。[AUTH-02](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md) | AUTH-02 任一侧取得可信采集运行、脱敏原件和独立摘要即可先验该侧，四组齐备后更新总体结论。ERROR-01 继续把原冻结版本与候选版本分别标注。[候选验收](../../openspec/changes/archive/2026-11-29-fix-r5-angular19-create-user-error-footer/tasks.md) |
| 5 · 原件交接，部分输入需另取 | 普通克隆可重放样例恢复和适配器回执。R1 查询过滤的原始 TRX、DLL 和日志另存在验证机约 52 MiB 的归档，历史公告与消费图完整复算也需要保管人所存材料。本轮在本机取得后者，69 件摘要通过。异机从保管副本恢复前者的能力本轮未验证。[R1 证据范围](r1-efcore-query-filter.md#证据范围) · [消费图原件](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) | 下一次实际交接时，从接收者可取得的副本解包 R1 归档，核对清单中选定的 TRX 与 DLL，再用同批公告材料重算历史报告。把取得途径、摘要与结果补在原证据入口即可。 |
| 6 · 总计划的历史时态，已修订 | 总计划的 R0 工作流观察可被读成现状，例如主仓无 CI、框架使用 .NET 9 RC、PR 漏检构建输入。本轮核对主仓 10 个工作流和框架 Windows 作业的 `**/*.props`、`global.json` 与 SDK 设置，已在对应段落补日期和当前入口。[总计划第九节](du-abp-maintenance-plan.md#9-ci-与发行证据) · [框架工作流](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/.github/workflows/build-and-test.yml) | 读者可从文档首页进入本次阶段回顾，从总计划跳转到下一维护窗口。历史判断仍可沿原提交比对。以后更新相同条目时沿用这两个入口。 |

## 消费图报告会接受错误的包数

在审查终点 `473deac0`，`load_graphs` 复制图清单的字段，再独立解析经长度及 SHA-256 校验的 assets。完整性判定依据快照、解析及映射错误。来自清单的 `packageCount` 没有与解析列表对账。原始 30 个图引用都含此字段。本轮分别在原件及副本上运行同一版 CLI，只在副本把第一张图（`direct-engine / baseline`）的登记值从 4 改成 99。[匹配器](../../eng/match_r5_nuget_consumer_graphs.py) · [结果摘要](../validation/r0-r5-review-2026-12-07.json)

| 输入 | 第一张图登记 / 实算 | 30 张图登记合计 / 实算 | 退出码及结论 |
| --- | --- | --- | --- |
| 12 月 6 日原件 | 4 / 4 | 1,799 / 1,799 | 0，完整，30 张逐一相符。输出 SHA-256 为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150` |
| 只改登记值的临时副本 | 99 / 4 | 1,894 / 1,799 | 0，完整。第一张图也标为已核验 |

普通克隆可用仓内小样本独立复跑。从主仓根目录运行，在临时目录复制样本，原文件保留。`473deac0` 退出 `0`，将该图标为完整。示例显示登记 `99`，并从包明细得出实算 `3`。修复候选退出 `1`，将该图标为不完整，错误信息报告登记 `99`、实算 `3`。[仓内样本](../../eng/tests/fixtures/r5_nuget_consumer_graphs/README.md)

```python
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

with TemporaryDirectory() as temp:
    root = Path(temp) / "fixture"
    shutil.copytree("eng/tests/fixtures/r5_nuget_consumer_graphs", root)
    manifest = root / "graphs/new.json"
    data = json.loads(manifest.read_bytes())
    data["graphs"][0]["packageCount"] = 99
    manifest.write_text(json.dumps(data), encoding="utf-8")
    result = subprocess.run([
        sys.executable, "-I", "-B", "eng/match_r5_nuget_consumer_graphs.py",
        "--snapshot", str(root / "snapshot/manifest.json"), "--graphs", str(manifest),
    ], capture_output=True, encoding="utf-8")
    graph = json.loads(result.stdout)["graphs"][0]
    status = "完整" if graph["complete"] else "不完整"
    print(f"CLI 退出码 {result.returncode}，图状态为{status}")
    if graph["graphVerified"]:
        print(f"登记 {graph['packageCount']}，实算 {len(graph['packages'])}")
    if result.stderr:
        print(result.stderr, end="")
```

修复候选复算了 12 月 6 日的 30 个图引用及 1,799 个包引用，正例报告与历史输出逐字节一致。同样把历史副本的登记值从 `4` 改为 `99`，候选退出 `1`，只将 `direct-engine / baseline` 标为不完整并报告两项数值，其余 29 个图的结果逐项相同。真实部署、两版适配器及前端证据沿现有任务接续。R6 的 Mapperly、日志或拦截器调整，待有具名消费场景、可量化收益和迁移预算时再按独立变更评估。[维护路线](fork-roadmap.md) · [下一维护窗口](du-abp-maintenance-plan.md#下一轮-r5-工作计划)

## 窗口原件复核的两项诊断问题

主仓 `a6d8d50` 的本机工作树在 macOS ARM64、Python 3.12 和 .NET SDK `10.0.404` 下使用真实保管材料，断网运行公开 CLI。原件和工具齐备时退出 `0`，四次复算和逐字节比较均为 `0/0`，Core 的实算 48 个包、76 条边、1 项实际名和 3 项上游名命中均通过。这是本机基线观察。普通克隆的历史验收已随 `21927b7` 交付。原人工窗口的 14 个入口仍为 12 个无需维护包补丁、2 个暂不能判定、0 个确认需补丁，按该回执的来源位置接续。[原件复跑及取件](r5-window-source-replay.md#现场-core-子图与四份-nuget-输出) · [历史决定和位置](r5-manual-window-2026-12-07.md#来源与接续) · [交付回执](../../openspec/changes/archive/2026-12-07-verify-r5-window-source-replay/tasks.md#git-交付与托管验证)

以下两组对照记录主仓 `a6d8d50` 的基线行为。

### 历史图清单的失配指向留存输出

只在外置历史 A 批副本的 `materials/graphs/manifest.json` 末尾追加一个 LF。原件为 34,098 字节，SHA-256 为 `eecca266492044734baa06a1866ac5bbce307faae26d1274194b3014097976c7`。副本解析出的 JSON 相同，SHA-256 变为 `0a65987b949af9045710768d730efb6e64307117da705d6278f70758258efd06`。基线入口只先验读该文件，匹配器把读到的清单摘要写入报告，`old` 因此在后续字节对照失败。[历史原件公开摘要](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) · [复核入口](../../eng/replay_r5_window_samples.py) · [图匹配器](../../eng/match_r5_nuget_consumer_graphs.py)

总体退出 `1`，`old` 报 `stage=comparison`、`commandExit=0`、`cmpExit=1`，引用 `packages/nuget-old.json` 及窗口保管人。其余三组和 Core `1+3` 通过。接手者会向窗口保管人补取完好的留存件，实际需要补取的是历史 A 批清单。 另用原 A 批清单，并仅在窗口副本替换 `packages/nuget-old.json`，基线报告同样指向窗口保管人，明确报 `SHA-256 不符`。此时应补取该窗口留存件。复现时复制 A 批的 `materials/graphs/`，仅对副本清单执行 `printf '\n' >> "$copy/materials/graphs/manifest.json"`，把 `--history-materials` 指向副本根后重跑，其他参数使用同一套原件。[复现步骤和第一包的对照](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/design.md#复现与独立验收)

### 本机缺工具时报告要求向保管人补件

另用原件，分别将 `dotnet` 和 `cmp` 从单次复核进程的 `PATH` 中移出。为每次调用保留另一个工具、Python 及其他可用命令，用同一公开 CLI 和新的空输出目录复跑。两次都退出 `1`，基线报告把本机环境问题归到材料保管人。[隔离 PATH 的复现步骤](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/design.md#复现与独立验收)

| 本机对照 | 基线行为及影响 |
| --- | --- |
| 仅缺 `dotnet` | `diff` 通过，`commandExit=0`、`cmpExit=0`。三组匹配的 Python 子进程各退出 `1`，未运行 `cmp`，分别指向历史或现场 Samples 图清单与保管人。Core 的区间核验待核实，报告指向窗口快照及保管人。应由接手者恢复本机的 SDK 命令。 |
| 仅缺 `cmp` | 四组复算均退出 `0`，四个 `cmpExit` 均为 `null`，四组留存输出均待比对。报告却把四项都指向窗口保管人。Core 可独立通过 `1+3`。应由接手者提供 `cmp` 后重跑字节对照。 |

### 本轮修复验收

两包均通过普通克隆断网独立复核。仅在历史清单末尾加 LF 时，历史匹配和字节比较均未启动，报告指向 A 批清单及保管人。仅替换窗口留存输出时，历史匹配成功，字节比较退出 `1`，报告指向窗口留存件及保管人。仅缺 `dotnet` 或 `cmp` 时，报告指向本次复核执行者。前者仍可完成快照差异，后者仍可复算四份输出并独立核对 Core 的四条公告。[本轮 OpenSpec 归档](../../openspec/changes/archive/2026-12-07-fix-r5-window-replay-diagnostics/tasks.md) · [现场报告及恢复步骤](r5-window-source-replay.md#本机工具缺失)
