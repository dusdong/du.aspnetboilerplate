## ADDED Requirements

### Requirement: InterceptionDemo 从正式冻结批次验证真实核心兼容

维护者 SHALL 在固定 Samples `3cf1c6be` 上，将 R5 对照的两个原有维护包引用精确指向同一正式冻结批次，并保留原版样例的对照复验。

#### Scenario: 两套固定探针逐一运行十个现有用例

- **WHEN** 在独立空缓存分别还原、构建、运行候选 `net10.0` 和原版 `net8.0`、ABP `9.0.0` 的既有定向探针
- **THEN** 候选在隔离副本精确引用本轮 `Du.Abp.AutoMapper`、`Du.Abp.ZeroCore.EntityFrameworkCore`，实际依赖图及加载的核心摘要匹配冻结实物。原版的声明、来源和加载仍可追溯到其固定原件
- **AND** 每组 INT-01 至 INT-05 的十个既有用例各运行一次并通过，以原始 case、程序集回执、覆盖与汇总、退出码交叉核对。漏项、重复、断言失败或错批使相应组合失败
