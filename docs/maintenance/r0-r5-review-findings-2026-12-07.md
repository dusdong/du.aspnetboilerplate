# R0–R5 阶段审查问题清单 · 2026-12-07

按影响及可启动条件排列。采用方现场验证优先级最高。维护方现在可以处理消费图包数问题。适配器和 Angular 的后续工作各有明确的取证条件。本次审查的四条实现路径未发现要求撤回公开框架的证据。[审查范围与结果](r0-r5-retrospective-2026-12-07.md) · [本轮回执](../validation/r0-r5-review-2026-12-07.json)

| 顺位 | 发现与影响 | 处理及验收条件 |
| --- | --- | --- |
| 1 · 采用方迁移，待现场 | 模板和 SimpleTaskSystem 已说明如何迁移和恢复。实际应用的两代 Host/Migrator、部署配置、可恢复备份及同租户业务键仍缺。对这个应用作上线或回退决定时，尚无源端对照，活动任务为 1/5。[现场准备记录](r5-site-runtime-migration.md#实际采用方的准备记录) | 采用方资料齐备时从任务 1.2 开始。在隔离库恢复升级前备份，核实源端两进程和 SQL。由目标 Migrator 同库升级，再以目标 Host 新会话读回同一业务键。独立恢复升级后恢复点，写清两个恢复点各保留哪些写入。将偏差和可复跑材料交回现有任务。[验收任务](../../openspec/changes/verify-r5-site-runtime-migration/tasks.md) |
| 2 · 消费图报告，已复现 | 匹配器将清单给定的 `packageCount` 原样写入结果，即使与 `packages` 长度不同，`complete` 仍可能为真。按该字段汇总的下游报告可能误报覆盖面。本轮已从实际包明细重数，12 月 6 日原始结果有效。[最小复算](#消费图报告会接受错误的包数) | 本轮已在工具指南注明取数方式。建议下次修改匹配器时校验显式计数，失配返回非零并指出图及两项数值。缺省该字段的已有清单继续可用。以仓内正反例和历史报告逐字节回归验收。[工具实现](../../eng/match_r5_nuget_consumer_graphs.py) · [维护指南](r5-nuget-consumer-graph-review.md#运行命令) |
| 3 · 适配器安装，待目标宿主 | 指定 macOS ARM64 的两个适配器版本各有两个入口在严格还原的签名阶段失败，代表包诊断指向时间戳中间证书。Windows、Linux ARM64 参考机成功。四份原始失败本轮离线重放一致。采用相同环境与策略的部署仍缺安装通过证据。[分版决定](r5-adapter-strict-restore.md#指定目标的分版维护决定) · [回放输入](r5-adapter-target-replay.md) | 宿主、SDK、信任链或签名实物出现可核实变化时，用原严格策略和空缓存按受影响版本复验单根及样例，保留签名链和包身份。进入业务映射后再评价该版本是否需要改包。当前十个入口为八个无需补丁、两个待定、零个确认需补丁。[分版验收](r5-adapter-strict-restore.md) |
| 4 · Angular 行为，待原件 | 公开依赖重建通过。AUTH-02 的两类共享刷新失败在两侧的跨轮实包回执仍是 0/4，任务 2/4。冻结 ERROR-01 的旧模板表单恢复有已复现偏差，任务 4/5。修复候选另有双侧验收。两者影响采用方对具体浏览器行为的预期。[AUTH-02](../../openspec/changes/validate-r5-angular19-auth-refresh/tasks.md) · [ERROR-01](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md) | AUTH-02 任一侧取得可信采集运行、脱敏原件和独立摘要即可先验该侧，四组齐备后更新总体结论。ERROR-01 继续把原冻结版本与候选版本分别标注。[候选验收](../../openspec/changes/archive/2026-11-29-fix-r5-angular19-create-user-error-footer/tasks.md) |
| 5 · 原件交接，部分输入需另取 | 普通克隆可重放样例恢复和适配器回执。R1 查询过滤的原始 TRX、DLL 和日志另存在验证机约 52 MiB 的归档，历史公告与消费图完整复算也需要保管人所存材料。本轮在本机取得后者，69 件摘要通过。异机从保管副本恢复前者的能力本轮未验证。[R1 证据范围](r1-efcore-query-filter.md#证据范围) · [消费图原件](r5-nuget-consumer-graph-review.md#原件独立摘要与历史结果) | 下一次实际交接时，从接收者可取得的副本解包 R1 归档，核对清单中选定的 TRX 与 DLL，再用同批公告材料重算历史报告。把取得途径、摘要与结果补在原证据入口即可。 |
| 6 · 总计划的历史时态，已修订 | 总计划的 R0 工作流观察可被读成现状，例如主仓无 CI、框架使用 .NET 9 RC、PR 漏检构建输入。本轮核对主仓 10 个工作流和框架 Windows 作业的 `**/*.props`、`global.json` 与 SDK 设置，已在对应段落补日期和当前入口。[总计划第九节](du-abp-maintenance-plan.md#9-ci-与发行证据) · [框架工作流](https://github.com/dusdong/aspnetboilerplate/blob/4ee958b9747dbff17030aa470a15750d5b513d2c/.github/workflows/build-and-test.yml) | 读者可从文档首页进入本次阶段回顾，从总计划跳转到下一维护窗口。历史判断仍可沿原提交比对。以后更新相同条目时沿用这两个入口。 |

## 消费图报告会接受错误的包数

`load_graphs` 复制图清单的字段，再独立解析经长度及 SHA-256 校验的 assets。完整性判定依据快照、解析及映射错误。来自清单的 `packageCount` 没有与解析列表对账。原始 30 个图引用都含此字段。本轮分别在原件及副本上运行同一版 CLI，只在副本把第一张图（`direct-engine / baseline`）的登记值从 4 改成 99。[匹配器](../../eng/match_r5_nuget_consumer_graphs.py) · [结果摘要](../validation/r0-r5-review-2026-12-07.json)

| 输入 | 第一张图登记 / 实算 | 30 张图登记合计 / 实算 | 退出码及结论 |
| --- | --- | --- | --- |
| 12 月 6 日原件 | 4 / 4 | 1,799 / 1,799 | 0，完整，30 张逐一相符。输出 SHA-256 为 `a0ffd85356033f5867d14f07691edaea937fc409f6b27239bb1569734e4d1150` |
| 只改登记值的临时副本 | 99 / 4 | 1,894 / 1,799 | 0，完整。第一张图也标为已核验 |

普通克隆可用仓内小样本独立复现。从主仓根目录运行，在临时目录复制样本，原文件保留。同一图会报告 `complete=True`、`packageCount=99`、`len(packages)=3`。样本只有三个解析包，历史第一张图有四个。[仓内样本](../../eng/tests/fixtures/r5_nuget_consumer_graphs/README.md)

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
    output = subprocess.check_output([
        sys.executable, "-I", "-B", "eng/match_r5_nuget_consumer_graphs.py",
        "--snapshot", str(root / "snapshot/manifest.json"), "--graphs", str(manifest),
    ])
    graph = json.loads(output)["graphs"][0]
    print(graph["complete"], graph["packageCount"], len(graph["packages"]))
```

本轮交付为阶段审查、文档修订和验证回执。上述工具修复仍待实施。真实部署、两版适配器及前端证据沿现有任务接续。R6 的 Mapperly、日志或拦截器调整，待有具名消费场景、可量化收益和迁移预算时再按独立变更评估。[维护路线](fork-roadmap.md) · [下一维护窗口](du-abp-maintenance-plan.md#下一轮-r5-工作计划)
