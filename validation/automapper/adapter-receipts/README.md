# R5 适配器离线回执输入

本目录提供首次维护机回执，以及两版各两个指定 macOS 宿主入口的回执。普通克隆可在仓库根目录用 Python 标准库离线运行两种模式。[分版结果与独立复核](../../../docs/maintenance/r5-adapter-target-replay.md)

```bash
python3 -I -B eng/replay_r5_adapter_receipts.py
python3 -I -B eng/replay_r5_adapter_receipts.py --target-host
```

`--target-host` 使用 [目标宿主索引](target-host/index.json)，按适配器、配套内核和入口读取四份摘录。报告列出冻结源码、实际宿主、原件摘要、失败残图、原始和重印计数、去重后的签名角色与差集。四轮原还原均退出 `1`，后续逐件验签、Release、实载及业务均未运行。四份回执核对通过时，离线命令退出 `0`。缺件、材料摘要不符和未知参数会返回非零。

## 首次维护机回执

无参数使用首次维护机材料，回执中的“目标宿主待指定”是该轮采集状态。

[index.json](index.json) 按适配器版本登记两类交接文件及其 SHA-256，文件路径相对于本目录。脱敏诊断是 [维护记录中已登记的 JSON](../../../docs/maintenance/r5-adapter-strict-restore.md#回执身份) 的逐字节副本。轮次输入从原始还原回执、配置、命令记录和还原图提取，供复核程序逐版重算判定。

| 适配器及固定内核 | 维护机严格还原 | 历史业务 |
| --- | --- | --- |
| `10.5.4` → `Du.Abp [10.5.4]` | `10.5.4/maintenance-host-01`，2026-12-06 UTC，退出 `1`，失败残图 14 包。[脱敏诊断](diagnostics-10.5.4.sanitized.json) | `adapter-current`，2026-12-05 UTC，成功还原图 30 包。[轮次输入](inputs-10.5.4.json) |
| `10.5.2` → `Du.Abp [10.5.1]` | `10.5.2/maintenance-20261206T030431Z`，2026-12-06 UTC，退出 `1`，失败残图 1 包。[脱敏诊断](diagnostics-10.5.2.sanitized.json) | `adapter-historical`，2026-12-05 UTC，成功还原图 30 包。[轮次输入](inputs-10.5.2.json) |

`observed` 保留维护机别名、角色、实际还原命令、UTC、包签名验证阶段、失败缓存标记和 SDK 信任材料摘要。两轮启用自动验签，失败后均未运行构建和映射业务，退出码以 `null` 表示。目标宿主待指定，`targetHost` 为 `null`。

`historical` 保留此前另两轮的还原、Release 构建和映射业务信息。三阶段退出码均为 `0`，实际还原命令启用了独立空缓存并设置 `DOTNET_NUGET_SIGNATURE_VERIFICATION=false`。还原标准输出、标准错误、各阶段退出文件和 UTC 文件分别登记摘要。

## 来源与复核范围

- 每轮的 `graph` 来自对应 `project.assets.json` 的 `targets["net10.0"]`。保留全部原始包 ID／版本和每个包声明的 `dependencies` 字段。空对象表示原图中该包没有依赖声明。由此可复核适配器到内核的精确约束、集合到引擎的依赖，以及两版各自的失败残图与历史业务图成员。
- 各输入的 `sources`、`stages` 和 `config.consumerInputs` 记录字段来源和 SHA-256。仍保存在维护机的原件以当时的 Git 元数据目录为相对路径基准。当前版严格轮在 `r5-adapter-strict-20261206/C`，历史版严格轮在 `r5-adapter-strict-20261206/D`，历史两轮业务在 `r5-4604-local-candidate/C/final`。预期根包和维护包身份来自 B 批的 `expected.json`。原始日志摘要也可与 [分版回执登记](../../../docs/maintenance/r5-adapter-strict-restore.md#回执身份) 对账。
- 本目录提供脱敏诊断副本及提取字段。原始含路径日志、完整还原图、缓存和签后归档留在维护机。普通克隆可用相对路径验读交接文件和重算相关检查。需要复算原件摘要或追查未摘录的原始字段时，可凭来源条目向维护方索取相应原件。
