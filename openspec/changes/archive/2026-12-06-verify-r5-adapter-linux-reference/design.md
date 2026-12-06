# Design

## Context

Windows 双版已用主仓 `03b934b9876041d6ba1632913461c5f93fce4fd3` 的输入取得完整回执。前轮 Barn 临时 Ubuntu ARM64 客体只对两个包逐件验签，当轮日志显示代码签名和时间戳都回退到 SDK 的信任文件，客体随后已撤除。此次沿用临时客体的做法。[Windows 回执与输入摘要](../../../../docs/maintenance/r5-adapter-windows-reference.md) · [Barn 前轮证据](../../../../validation/automapper/adapter-receipts/timestamp-evidence.md)

## Goals / Non-Goals

本次让使用方能够逐版对照同一消费者在 Linux 和 Windows 上的严格还原与既有映射行为。采用方现场复验、下游升级引擎和长期 CI 接入各有独立的启动条件。

## Decisions

1. 在本次专用的 Barn Ubuntu ARM64 客体上登记镜像、架构、UTC、SDK `10.0.404`、共享运行时 `10.0.15`。以 Windows 同一提交重建五件输入，在客体中逐件核对字节。两版使用独立目录和空缓存，公开源、信任、吊销及告警设置保持可核验。记录日志实际选用的系统或 SDK 信任文件和可读摘要。
2. 每版只直接引用自己的 `Du.Abp.AutoMapper`。两版的内核分别为 `10.5.4`、`10.5.1`，共用 Collection `11.0.1` 和引擎 `14.0.1`。每条原生命令结束时立即记录退出码，保留其 UTC、输入和诊断。下载成功、包装脚本退出或生成 `probe.json` 各自只能证明对应步骤。
3. 先用本轮最终图和四件签后归档判断 Linux 自身的结果，再按同版本同 TFM 比较两平台的包、边和选中资产；目录、文件名大小写或 RID 资产按各端实际路径解释。操作系统信任来源单列。键 10、30、20 的更新、插入、移除及对象身份按[原探针](../../../../validation/automapper-minimal/Program.cs)核对。

## Risks / Trade-offs

两次在线还原之间，传递依赖可能发生变化。保留当轮图并说明变化的包和依赖边，Windows 的 30 包、40 条边仅作对照。网络、SDK 或客体准备失败时登记阻塞；已实际进入包验证或运行阶段的失败则保留该轮数据。可先交付已有的一版。完成后先导出证据，再撤除本次创建的客体、缓存及控制状态。
