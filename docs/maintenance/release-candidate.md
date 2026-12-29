# 隔离候选制备与本地验收

[接口 v1](release-contract.md) 的 P2.3 使用[确认过的计划](release-selection.md)。当前只提供经典仓的离线隔离验收，适用范围由策略登记和内置探针共同限定。未签实物供本地复核，清单初值为 `PLANNED`。未核账户签名策略、公开签名、公开源码与服务，不能发送或推进正式进度。既有批次仍走[原流程](dual-release-paths.md)。

## 输入与运行

在发行仓将 `eng` 加入受控模块路径。按计划登记七角色与确认过的 `plan`，工具登记至少包含 [release_local.LOCAL_TOOLS](../../eng/release_local.py) 的全部文件。制备和验证各用一个未创建的绝对目录，父目录已存在，彼此及各只读根互不包含，不走链接。独占运行环境须提供 Python 3.11+、本地 Git、经典仓 `global.json` 指定的精确 SDK、已登记基线和锁定的完整离线源。基线验收摘要及其适用范围由登记方独立查证。

```python
from release_prepare import build
from release_verify import verify

prepared = build(inputs, pins, roots=roots, work=build_dir)
# 独立核对候选原件及摘要。以下 approved_candidate_pin 由调用方从登记取得。
local = verify(inputs | {"candidate": (build_dir / "candidate.json").read_bytes()},
               pins | {"candidate": approved_candidate_pin},
               roots=roots | {"candidate": build_dir}, work=verify_dir, scope="local")
```

版本、工程、依赖、范围和先后从输入及计划取得。按策略登记实际包范围，每个选中或复用的包均须已登记并有受控探针。第一版宿主始终调用 `Du.Abp` 和 `Du.Abp.Castle.Log4Net`，目标为 `net10.0`。仅升级日志时可只登记核心和日志。若另登记 `Du.Abp.AspNetCore.SignalR`，则在它进入消费闭包时启用回环检查。未知身份、遗漏必测范围、空上传、缺工具或来源漂移时停止。新件只能来自已确认的生产树。升级输入后须重新计算并确认计划。已取得候选时直接 `verify`，不再调用 `build`。调用方按计划摘要固定候选目录，工具拒绝覆盖已有目录，不扫描其他运行目录，也不判断远端是否已有同版。

[第二版隔离实测](dual-release-paths.md#p5-隔离实物与中断)通过[独立探针](../../eng/release-probe/Version.cs)增加 `dbcontext-matcher`，仅支持已登记的程序集、命名空间和工程映射。工作单元为必选，日志、SignalR、上下文匹配按本次闭包决定。候选及回退的实际加载和行为均独立复读。

## 证据与复核

- [制备](../../eng/release_prepare.py) 从 gitlink 原始 blob 导出普通文件，按核准映射替换内部工程引用，按顺序还原、编译和一次打包。重用基线许可、图标及署名，分别比对主符 nuspec。制备目录中 `evidence/build.json` 保存来源文件、命令摘要、身份和实际还原图。`candidate.json` 绑定制备证据，新件按本目录的 `feed` 和 `symbols` 取，复用件只认基线目录的原件。
- [本地观察](../../eng/release_verify.py) 只读取固定归档，拒绝签名混入。使用经典仓嵌源检查器和发行仓独立调试检查器，从两份归档重新提取 DLL 与 PDB，核 CodeView、校验和、资源、Source Link 提交、嵌源与 Git 原件。未发起匿名 GET 或在线验签，`scope="public"` 显式阻断。
- [消费探针](../../eng/release-probe/Program.cs) 对候选和回退分别创建独立缓存和进程，按场景入口精确还原，核依赖可达性、包来源和归档、编译和运行资产、输出与默认加载上下文。SDK 若消解 `System.ComponentModel.Annotations` 运行资产冲突，须在 `conflicts.txt` 中逐文件核回，仍核包源、缓存与完整还原图。实测工作单元完成、租户恢复、日志级别过滤、文件内容和空名称拒绝。选中 SignalR 时在动态 `127.0.0.1:0` 上验证握手、收发和断开重连。回退指同一宿主源码切回原包后重新冷验，不涉及生产部署。
- 验收目录中 `inspection/`、`candidate/`、`rollback/` 保留三阶段原件和各自的 `logs/`。联合回执 `evidence/preflight.json` 绑定可交接的 `<batch>-manifest.json` 摘要。调用方另存回执摘要及清单核准，冻结后可给 `release_selection.check_frozen_scope` 复核范围。失败保留现场，日志原件仅供本地核查。工具不签发许可，不写正式账本。

## 本次实测边界

2026-12-26 在发行仓 `a22aee443` 工作树及经典仓 gitlink `a910ecf97` 上，使用同一工具、SDK 10.0.405、macOS ARM64 和签前基线。首次实包验证的两份登记均包含三个包。A 仅将日志升至 `10.6.1`，复用 `10.6.0` 核心，排除 SignalR。B 将核心升至 `10.6.2`，两下游随精确引用联动。每个入选包仅打包一次，主符独立。上述版本仅供隔离验收。三个工程与共享制备文件相对基线没有行为改动，未另跑组件全套。未覆盖其他下游、全线、其他平台、生产宿主或公开取件。可用 `python3 -B -m unittest discover -s eng/tests -p test_release_candidate.py -v` 复跑脱敏边界测试，测试不代替实包消费。

复核发现原制备前检查要求额外登记未入选的 SignalR。修正后分别按核心与日志两包登记、含 SignalR 的三包登记，使用真实生产树、基线与离线锁通过计划复算和制备前检查。本次未重制候选，原实包结果仅对应原登记。
