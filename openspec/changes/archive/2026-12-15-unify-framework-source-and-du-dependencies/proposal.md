# Proposal

## Why

模板调试与包消费会从不同仓库取得同名扩展。现有两款适配器又都生成 `Abp.AutoMapper.dll`，单看文件名无法判断用户更新走了哪套实现。需要让下一个 10.6 维护组合从一份可核实的生产源码构建，保留旧组合的独立恢复能力。

## What Changes

- 先固定[来源、版本与交接条件](../../../../docs/maintenance/unified-framework-source.md)。按模块判定可实施范围，保留 10.5.x 及所有已发、已封存组合。
- **BREAKING** 新线不再接收 Plastic 适配器或旧扩展检出。五项可选扩展在经典仓统一生产，映射以 16.2.0 与 13.0.0 为兼容基线，保留一个公开适配器及原程序集与 API 契约。使用方须整批迁移。
- 新线受控依赖逐边使用同源工程或精确 Du 包。先在本地隔离副本验证公开输入和实包，再验证授权环境运行和恢复。另获交付授权后复验登记来源，最后切换开发入口。

## Capabilities

### New Capabilities

无。沿用现有来源核查、制包与消费验收。

### Modified Capabilities

- `abpcore-module-ownership` — 区分新旧工作区，明确五项归属与同源证据。
- `automapper-package-consumption` — 核定新映射来源及已知修复，验证唯一适配器。
- `zero-binary-consumption` — 隔离旧组合，按实际消费图检查精确依赖及可选安装。
- `zero-template-runtime` — 区分冷启动输入，核对两种模式的实际装载与回退。
- `maintenance-release-review` — 区分本地候选预验和交付后按新旧组合复验。

## Impact

涉及 aspnetboilerplate、AutoMapper、AutoMapper.Collection 的源码及主包和符号包，module-zero-core-template、aspnetboilerplate-samples 的消费验证，以及发行仓的组合校验与文档。abp-ng2-module 保留现有归属。授权模板、两个客户端和 Utilities 仅在此约定交接结果。私有改动与实测另行承接。

本地实施已获授权，基础子集、映射三包、集成与观测及四扩展已分项实测。映射引擎限 RPL 1.5 本地研发，禁止外发。维护方已确认 Abp.Extension 整批源码可移交，已保留 CommonHelper 等文件的来源说明。已授权 Git 交付。映射两仓仅交付十份自写工具文件，导出源码、补丁、制品、付费和发行不在本次范围。
