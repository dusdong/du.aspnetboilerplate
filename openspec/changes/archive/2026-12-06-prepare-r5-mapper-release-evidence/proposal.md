# Proposal

## Why

独立引擎的冻结双包已经交接，签后包、公开 PDB 和公开三段消费回执要等发行时才能取得。提前准备面向使用方的说明和校验附件，可以让维护者在公开前逐项确认哪些结论已有原件、哪些仍待读回。

## What Changes

- 主仓准备直接引用者使用的发行说明底稿与校验附件底稿，把本地冻结输入、公开来源和对应的发行任务连起来。
- 用本批真实冻结件和已公开的旧版对照，在离线条件下检验待填字段及错用摘要的判断。正式填入签后结果和对外发布由现有发行变更负责。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `public-package-release` 增加独立引擎公开材料在准备阶段的证据来源与验收口径。

## Impact

材料覆盖 AutoMapper 子仓生产的 `Du.AutoMapper 14.0.2` 主包与符号包、主仓发行记录及普通克隆中的直接消费者。Collection 和两版适配器仍取各自公开依赖图中的 `14.0.1`。签后结果以届时取得的匿名读回为准。[发行交接](../../../../docs/maintenance/r5-mapper-4604-public-handoff.md) · [正式发行任务](../2026-12-06-publish-r5-standalone-mapper-release/tasks.md)
