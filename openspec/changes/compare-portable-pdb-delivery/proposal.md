# 核验新批主包携带 Portable PDB 的适用范围

## Why

[三包实验](../../../docs/maintenance/release-symbols.md)只证明本地归档、还原与栈帧表现。主包携带 PDB 可能减少独立上传，但也增加普通还原体积，默认构建未把 PDB 复制到应用输出。包内有文件并不能保证维护者能在真实消费者中命中断点。

## What Changes

- 承接[双路径 P2.4](../define-dual-release-paths/tasks.md#p2-日常路径隔离验收)的实验和选择条件。一次实验供候选验收和发行流程共同引用。
- 优先验证新批主包携带 Portable PDB 和 Source Link。用同源的独立符号方案对照，在实际调试器中核验来源、断点、缓存与服务依赖，给出适用范围、成本及未验证项。
- 仅追加隔离比较的验收要求。现有候选、公开主符、旧批冻结清单和实际消费者约定均不变。采用新布局前须另行对齐正式契约。

## Capabilities

### Modified Capabilities

- `release-candidate-verification` 增加对照候选的可重复调试与选择证据，沿用[主符兼容要求](../../specs/release-candidate-verification/spec.md)。

## Impact

发行仓维护实验和结果。首组为经典仓的核心、SignalR、Log4Net 与纯包 .NET 10 消费者。后续范围由实测决定。七个子模块、程序集名、包 ID、版本、精确依赖、签名规则及现行工作流不变。不向公开源发送，不替换冻结件，不签署历史归档。
