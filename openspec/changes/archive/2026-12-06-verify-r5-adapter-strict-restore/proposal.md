# Proposal

## Why

12 月 6 日的十入口复审有两项暂不能判定。两版 `Du.Abp.AutoMapper` 的公开旧闭包有业务回执，但其在 macOS 上启用自动验签的冷还原都曾因第三方包时间戳链退出 1。需要在可识别的目标宿主取得本版回执，判断由宿主、依赖维护者还是适配器维护者承接。

## What Changes

- 为两版分别准备可由普通克隆重建的单根包输入、严格冷还原方法及成功与失败两条取证路径。
- 分别出具目标宿主结论。区分求解时尝试下载的包与成功还原图中的包，以及启用严格验签的结果与历史业务回执。
- 将新证据按版本追加到维护记录，保留 12 月 6 日首次审查的判定和时间。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `maintenance-release-review` 补充在指定宿主上，按独立适配器版本重审严格还原缺口的验收条件。

## Impact

范围覆盖经典框架的两个公开适配器，分别配套 `Du.Abp 10.5.4` 和 `10.5.1`，共同依赖 `Du.AutoMapper.Collection 11.0.1` 与 `Du.AutoMapper 14.0.1`。已发布的独立引擎 `14.0.2`、固定应用、现场迁移及原复审 Git 交付继续按各自记录跟踪。[逐入口决定](../../../../docs/maintenance/r5-public-patch-review.md#十个入口的维护包判定) · [历史还原记录](../../../../docs/maintenance/r5-mapper-4604-release-scope.md#两版适配器的严格还原)
