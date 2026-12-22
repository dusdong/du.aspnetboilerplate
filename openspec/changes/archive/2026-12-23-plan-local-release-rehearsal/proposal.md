# Proposal

## Why

单人维护时，查一次换版影响需要分别核对冻结清单、当前检出、源码报告和发行记录。只看包号容易漏掉精确依赖它的下游，沿用旧报告又可能把未交付的源码当作已验输入。需要一条本机命令在制包前列出差异、阻断和下一步。

## What Changes

- 新增只读入口 `eng/release_plan.py`，离线核对 Mit14 冻结组合、发行仓及七个公开子仓、Angular 适配器生产身份。可按需读入已有的本机源码报告、快照和固定摘要的发行账本。
- 仅在内存中提议一个或多个 NuGet 目标以及独立 npm 目标，列出主符配对、受影响的直接与传递消费者、待补版本、精确边及顺序。分开查看和严格预检，始终保留实际阻断。
- 在 `docs/maintenance/release-plan.md` 提供单人操作顺序、失败处理、证据范围和现有工具入口，从文档目录链接。

## Capabilities

### New Capabilities

- `local-release-rehearsal` 定义本机发行准备、证据复核及换版差异的可观察行为。

### Modified Capabilities

无。沿用[维护基线](../../../specs/maintenance-baseline/spec.md)、[冻结候选](../../../specs/release-candidate-verification/spec.md)、[公开发行](../../../specs/public-package-release/spec.md)和 [npm 自动化](../../../specs/npm-publishing-automation/spec.md)。账本判定和 npm 实包验证各由其原入口负责。

## Impact

仅在发行仓增加 Python 标准库工具、定向测试及指南。读取七个子仓的状态，重点核对经典仓、两个映射仓与 `abp-ng2-module`。以 Mit14 的 26 对新件和一对复用引擎、生产适配器 `@du-abp/abp-ng2-module` 为基准。只推演受控包图，不变更组件、消费工程、默认版本、历史工具、归档、账本、工作流或权限。制包、实际还原与消费、托管运行、发布和默认切换均不在本变更内。
