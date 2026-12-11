# 准备可独立核验的 .NET 10 预发布包

## Why

本地 `11.0.0-preview.1` 的 11 对归档已通过消费与回切验收。逐件检查发现 11 份 DLL 的 CodeView 记录和 11 份 Portable PDB 均含制包机路径，Source Link 仅用本地检出核过。路径修正或生产提交变化后，原件的验收结论无法直接覆盖新字节。

## What Changes

- 修正框架显式制包的路径映射，逐件验证 DLL 与 Portable PDB 的配对、每份源码记录和远端 Source Link 取件。
- 从已确认的干净提交单独生成 11 对 `net10.0` 主包和符号包，保留原批次作为对照，核实包身份、主页、许可、安装说明及兼容契约。
- 用新包验证最小后端、映射业务和 SimpleTaskSystem 的升级与回切。提供能从普通克隆复核的清单、摘要和取件办法，列明尚未验证的范围。

## Capabilities

### New Capabilities

### Modified Capabilities

- `release-candidate-verification` 增加下一主版本的符号路径、源码取件和同批实物交接要求。

## Impact

涉及框架 `nupkg/`、主仓消费工具及指南。沿用五核心与六个配套模块范围、Samples `19de4d9f`、`Du.AutoMapper 14.0.1` 和 `Du.AutoMapper.Collection 11.0.1`。候选以实际测试的 .NET 10 组合为限。最终生产 SHA、树、批次摘要和远端可取性待实测。[本地候选](../2026-12-11-target-next-major-core-net10-only/receipt.md) · [源码交付](../2026-12-11-deliver-next-major-core-source/proposal.md)

本变更止于本地待发交接。公开版本、tag、上传、签后消费、公开符号服务和生产部署另行决定。
