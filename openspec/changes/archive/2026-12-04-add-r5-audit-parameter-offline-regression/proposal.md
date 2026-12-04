# Proposal

## Why

旧库审计参数已有两条 SQL 实测记录。普通 Samples 克隆还需要一种只用 Python 就能查明核验器是否识别缺行、等长错文及错误归属的方式。

## What Changes

- 为实际参数核验器增加四个可离线运行的具名回归用例。
- 用合成探针及 SQL 文本构造完整对照，每个反例只改变一个条件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `maintenance-baseline` 增加在普通 Samples 克隆中离线复验旧库审计参数判定的要求。

## Impact

起点为 `221f375` / `948320f5`，适用于 `MultipleDbContextEfCoreDemo/aspnet-core/validation` 和对应指南。现有 `net10.0` / 公开 R5 SQL 回执作为行为依据，离线回归只依赖跟踪文件及 Python 标准库。
