# 独立预期

两次检查应回读同一快照 `consumer-graph-fixture`。快照含四个公告包 ID、七条去重记录，`/closed-upper` 同一记录在两页重复。下文 URL 路径均对应 `https://advisories.example.invalid`。两套图均从各自清单中的路径读取原件，回读的字节数和 SHA-256 应与相应条目相符。五个引用的实际目标都是 `net10.0`，`rid` 和 `stage` 为 `null`。

## 入口覆盖

数字按命中的区间记录计。每个消费图清单均预期完整且退出 0。

| 入口 | 图类型 | 根项目 | 解析出的包（包 ID 与版本） | 旧图实际 / 上游命中 | 新图实际 / 上游命中 |
| --- | --- | --- | --- | ---: | ---: |
| `consumer` | `final` | `Fixture.Consumer` | `Fixture.Parent 1.0.0`、`Du.Fixture.Mapper 2.0.0`、`Fixture.MultiRange 2.0.0`（旧）或 `3.0.0`（新） | 1 / 1 | 3 / 1 |
| `host` | `final` | `Fixture.Host` | `Fixture.Shared 9.0.0` | 0 / 0 | 0 / 0 |
| `host` | `subgraph` | `Fixture.Core` | `Fixture.Shared 6.0.0` | 1 / 0 | 1 / 0 |
| `job` | `final` | `Fixture.Job` | `Fixture.Shared 9.0.0` | 0 / 0 | 0 / 0 |
| `job` | `subgraph` | `Fixture.Core` | `Fixture.Shared 6.0.0` | 1 / 0 | 1 / 0 |
| 合计 | | | | 3 / 1 | 5 / 1 |

两条子图记录引用相同字节，入口归属各保留一行。最终 `host`、`job` 图各有两条到达 `Fixture.Shared 9.0.0` 的边序列，分别直接从根项目引入、经 `Fixture.Core/1.0.0` 引入。子图内 `Fixture.Core` 直接引入 `Fixture.Shared 6.0.0`。

## 逐项命中

路径中的箭头从该图根项目开始，后续节点均以实际解析身份标识。上游映射命中也沿实际引入路径回溯。

| 清单 | 入口与图 | 匹配身份 | 引入路径 | 公告路径 | 命中区间 | 严重度 |
| --- | --- | --- | --- | --- | --- | ---: |
| 旧、新 | `consumer/final` | 实际 `Du.Fixture.Mapper 2.0.0` | `Fixture.Consumer → Du.Fixture.Mapper/2.0.0` | `/mapper-package` | `[2.0.0]` | 1 |
| 旧、新 | `consumer/final` | 上游 `Fixture.Mapper 1.0.0` | `Fixture.Consumer → Du.Fixture.Mapper/2.0.0` | `/mapper-upstream` | `[1.0.0]` | 3 |
| 新 | `consumer/final` | 实际 `Fixture.MultiRange 3.0.0` | `Fixture.Consumer → Fixture.Parent/1.0.0 → Fixture.MultiRange/3.0.0` | `/multi` | `[3.0.0, 3.5.0)` | 2 |
| 新 | `consumer/final` | 实际 `Fixture.MultiRange 3.0.0` | `Fixture.Consumer → Fixture.Parent/1.0.0 → Fixture.MultiRange/3.0.0` | `/closed-upper` | `(2.0.0, 3.0.0]` | 1 |
| 旧、新 | `host/subgraph` | 实际 `Fixture.Shared 6.0.0` | `Fixture.Core → Fixture.Shared/6.0.0` | `/shared` | `(, 6.0.0]` | 2 |
| 旧、新 | `job/subgraph` | 实际 `Fixture.Shared 6.0.0` | `Fixture.Core → Fixture.Shared/6.0.0` | `/shared` | `(, 6.0.0]` | 2 |

`/multi` 第一段 `[1.0.0, 2.0.0)` 在 `2.0.0` 处为开上端，第二段 `[3.0.0, 3.5.0)` 在 `3.0.0` 处为闭下端。`/closed-upper` 的 `2.0.0` 为开下端，`3.0.0` 为闭上端，两页重复只计一次。`/open-lower` 的 `(3.0.0, 4.0.0]` 在 `3.0.0` 处为开下端。旧图传递包三条公告均零命中；新图传递包只命中表列的两条记录。

上游命中回指实际包 `Du.Fixture.Mapper 2.0.0`、样本源码基点 `9a63af42b710e28dc9cb6194ef138706cad524e0` 和 [source-mappings.json](graphs/source-mappings.json) 的清单 SHA-256。

## 缺件与换图

每一反例都预期非零退出，整批不完整。

| 反例 | 应定位的缺项 | 仍可确认的结果 |
| --- | --- | --- |
| `missing-graph` | `host/final`、`Fixture.Host`、`host/project.assets.json` 文件缺失。 | `host/subgraph` 的原件独立，仍可核对 `Fixture.Shared 6.0.0`。最终图缺件状态与已验证零命中可辨。 |
| `swapped-graph` | `host/final` 的文件字节数、摘要和目标键均与清单相符，实际根项目 `Fixture.Job` 与声明的 `Fixture.Host` 不符。 | `job/final` 仍是原件完整的零命中覆盖行，`host/final` 无有效覆盖。 |
| `missing-source` | `consumer/final`、`Du.Fixture.Mapper 2.0.0`、`source-mappings.json` 文件缺失。上游命中待核实。 | 实际身份保留 `/mapper-package` 在 `[2.0.0]` 的命中，也保留传递包的两条新命中。 |
| `missing-mapping` | `consumer/final`、`Du.Fixture.Mapper 2.0.0` 所需映射项缺失。上游命中待核实。 | 实际身份保留 `/mapper-package` 在 `[2.0.0]` 的命中，也保留传递包的两条新命中。 |
