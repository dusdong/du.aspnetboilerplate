# AutoMapper #4604 公开实包复验

消费者保留上游的 `MapFrom(src => src.MyValue.ExtractInt())`、成员 `MapAtRuntime()`、返回 `int` 的 `ExtractInt()` 和 `int?` 目标成员。预期输入 `"1"` 得到 `1`，输入 `null` 得到 `null`。两例使用同一份成员配置，成功创建的配置及 Mapper 会复用。若创建配置失败，另一例仍独立尝试相同的配置，并记录实际失败阶段。[上游用例](https://github.com/LuckyPennySoftware/AutoMapper/blob/d9c1fbb26af062520f06d5072b692e0497db6e06/src/UnitTests/Bug/MapAtRuntime/MapAtRuntimeWithExtensionMethodAndNullable.cs)

## 复跑

在包含本目录的普通克隆中，从仓根执行。需要 Python 3、.NET SDK `10.0.404`、`Microsoft.NETCore.App 10.0.15`、系统证书信任和 nuget.org 访问。每次运行会在新目录复制项目、创建独立的 NuGet 包与 HTTP 缓存，使用唯一来源 `https://api.nuget.org/v3/index.json`。

```bash
r5_mapper_evidence="$(mktemp -d "${TMPDIR:-/tmp}/r5-mapper.XXXXXX")/evidence"
python3 -B eng/r5-mapper-nullable-runtime/verify.py --repeat "$r5_mapper_evidence"
```

双轮命令仅在 `first` 和 `repeat` 的原始退出码、签后包和唯一实载 DLL 身份，以及逐例的阶段、目的实例、值和异常类型均符合下文冻结预期时退出 `0`。任一轮缺证或不符时退出 `2` 并指出轮次和差异。总状态保存在 `compare.exit`。

用同一脚本离线核对已有两轮回执及原始退出码。

```bash
python3 -B eng/r5-mapper-nullable-runtime/verify.py --compare "$r5_mapper_evidence"
```

比较按回执记录的实载路径核对原始采集根目录和 `first`、`repeat` 各自的目录。保留两轮目录和顶层退出状态文件即可整体搬移已有证据，回执内的原始路径照录。进程 ID 和原图摘要可随运行变化。

省略 `--repeat` 可执行单轮，输出目录须尚不存在。单轮退出 `0` 表示两例均符合业务预期，`1` 表示已核对签后身份并保留完整的业务偏差回执，`2` 表示用法、执行或证据错误。每轮保存命令、输出、错误、退出码和 UTC 时间，原始还原图位于 `consumer/obj/project.assets.json`。有效的 `receipt.json` 包含两例的输入、预期、阶段、实际值或异常，以及包图、运行时和实载程序集。用 `HasResult` 区分取得空值与没有目的实例。[签后清单](../../docs/maintenance/r5-webhook-public-evidence/README.md)

## 2026-12-05 签后实包回执

两次独立运行分别于 03:19:32 和 03:20:02 UTC 完成。两次均为 macOS `27.2.1` ARM64、`osx-arm64`，SDK `10.0.404`，`net10.0` Release，进程实载 `Microsoft.NETCore.App 10.0.15`。

| 输入 | 上游预期 | 两次实测 |
| --- | ---: | --- |
| `"1"` | `1` | 配置构造抛出 `System.ArgumentException`，无目标值 |
| `null` | `null` | 配置构造抛出同一类型的异常，无目标值 |

两例的堆栈均经过 `ExpressionBuilder.ContextMap` 和 `TypeMap.Seal`。异常指向 `MapInternal` 的 `arg0`，其参数类型为 `int`，传入的表达式类型为 `int?`。两例均未进入 `CreateMapper` 或 `Map`。两次还原、验签、编译均退出 `0`，两次业务运行均退出 `1`。

| 实物 | 两次对账结果 |
| --- | --- |
| 签后 `Du.AutoMapper 14.0.1` 归档 SHA-256 | `e93025f85ccbf1c68738fd2a14a741ec62b482ea8f9a825b019b7b13d1345bd4`，十个归档成员及仓库签名与清单一致 |
| 编译和运行所选 `lib/net8.0/AutoMapper.dll`、Release 输出、进程实载 SHA-256 | `1d752c32c70cff281afc3bee951abdf763b0910ba74be6a4772854149fe75bd0` |
| 进程实载身份 | `Default` 上下文一份，`AutoMapper, Version=14.0.0.0, Culture=neutral, PublicKeyToken=be96cd2c38ef1005`，MVID `7d2c06ed-166c-410e-9f1d-382f6a68c612` |

`net10.0` 图的唯一直接包为 `Du.AutoMapper [14.0.1]`，传递包为 `Microsoft.Extensions.Options`、`Microsoft.Extensions.DependencyInjection.Abstractions`、`Microsoft.Extensions.Primitives`，均解析为 `8.0.0`。两次原始还原图 SHA-256 分别为 `bcf231ab9bb0ba9a2bbc0e499857f3c3dcd4cdb1b3b9be36ecd8d3783d830486` 和 `ee84cc0d9fec86ef2f398bda2d5e2a7a076f2d338e55bfe63bbf7a67c0a05bf2`。[适用范围与处置](../../docs/maintenance/r5-public-patch-review.md#automapper-4604-签后实包复核)

## 2026-12-05 普通克隆复核

在主仓 `112db068` 的普通克隆上使用本目录的复核版本，从仓根执行上述命令。所选临时目录的上级 `Directory.Build.props` 将 `AssemblyName` 设置为 `WorkspaceConsumer`。原项目在该目录求值为 `WorkspaceConsumer`。修正后的项目在 SDK 导入前禁用上级构建属性、构建目标及集中包属性的自动导入，两轮均从空缓存还原并启动 `Consumer.dll`。两轮分别于 `05:04:27Z`、`05:04:33Z` 在同一 macOS ARM64、SDK `10.0.404` 和运行时 `10.0.15` 完成。两份回执的签后包、唯一实载 DLL 及两例均匹配历史数据，单轮均退出 `1`，双轮退出 `0`。

| 反例 | 退出码及定位 |
| --- | --- |
| 缺少单轮输出参数、签后清单为 JSON `null` 或结构无效 | 单轮 `2`，定位参数或清单字段 |
| 一轮缺少回执，另一轮有效 | 双轮 `2`，定位缺失轮次及文件 |
| 一轮匹配旧版，另一轮模拟业务成功或结果结构无效 | 双轮 `2`，定位偏离阶段或缺失回执 |
| 两轮同样在 `Map` 阶段失败 | 双轮 `2`，分别指出两轮与 `MapperConfiguration` 预期的差异 |
| 签后包或 DLL 摘要不符、实载 MVID 不符或加载两份引擎 | 双轮 `2`，定位轮次和身份字段 |
| 空值误报为零、目的实例字段缺失、异常类型错误或退出状态与回执不符 | 双轮 `2`，定位轮次和逐例字段或状态文件 |

反例使用临时清单、回执副本或替换探针输出。签后包、真实回执及上节历史证据按原输入保留。

## 2026-12-05 双轮回执来源复核

在 `112db068` 的普通克隆上使用本目录的校验加固版本，从仓根依次执行上面的 `--repeat` 和 `--compare`。首轮与复跑分别于 `06:02:35Z`、`06:02:41Z` 完成，环境为 macOS `27.2.1` ARM64、SDK `10.0.404`、`net10.0` Release 和运行时 `10.0.15`。两轮各有独立空缓存，均通过签后包与实载身份核对。两个输入仍在 `MapperConfiguration` 抛出 `System.ArgumentException`，无目的实例。两个单轮均退出 `1`，`--repeat` 和独立 `--compare` 均退出 `0`。新回执位于 `$r5_mapper_evidence/first/receipt.json` 和 `$r5_mapper_evidence/repeat/receipt.json`。

将真实首轮的回执和退出码复制到复跑位置时，加固前的 `--compare` 退出 `0`。加固后使用同一副本，退出 `2` 并指出 `repeat` 的实载路径实际来自 `first`。

用两个原始输出目录不同的真实双轮批次运行 [定向回归脚本](test_receipt_origin.py)。令 `r5_mapper_archived` 指向保留的旧批次，`r5_mapper_evidence` 指向本次双轮输出。手边只有本次批次时，可以另选新目录执行 `--repeat` 取得第二批。

```bash
python3 -B eng/r5-mapper-nullable-runtime/test_receipt_origin.py \
  "$r5_mapper_archived" "$r5_mapper_evidence"
```

| 回执来源用例 | 实测退出码及定位 |
| --- | --- |
| 整体搬移两份真实旧回执所在的批次 | `0`，两轮均通过 |
| 首轮复制到复跑 | `2`，`repeat` 实际来自 `first` |
| 复跑复制到首轮 | `2`，`first` 实际来自 `repeat` |
| 两轮互换 | `2`，两轮分别报错 |
| 拼接两个原始输出根中的首轮与复跑回执 | `2`，`repeat` 报告两个原始输出根不同 |

本次也复核了上节反例。缺参和无效清单按单轮错误退出 `2`，缺失回执、两轮一成一败、两轮同样偏离冻结预期、包或 DLL 身份错误、结果字段和退出状态失配均按双轮错误退出 `2`。

验收任务与回执复核已本地归档。[公开复跑归档](../../openspec/changes/archive/2026-12-05-verify-r5-mapper-nullable-runtime-mapping/tasks.md)
