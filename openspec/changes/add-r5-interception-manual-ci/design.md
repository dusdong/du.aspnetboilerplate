# Design

## Context

Samples 的 `InterceptionDemo/aspnet-core/validation/README.md` 已列出 SDK `10.0.404`、原版与 R5 的公开源复跑、签后清单及可选本地候选用法。主仓的 SimpleTaskSystem 手动作业已有事件 SHA、gitlink、实际 HEAD 的核对方式。复用这些入口和身份规则。

## Goals / Non-Goals

从普通克隆用一次命令取得原版和公开 R5 两份证据，再让 GitHub Actions 运行同一命令。首份回执覆盖实际 Runner 和这两种包组合。工作流仅订阅 `workflow_dispatch`。

## Decisions

1. 从现有 Bash 段提取 Samples 随仓入口，由它按顺序执行 `original` 和 `r5`。README 引用该入口并保留原有本地候选用法。公开模式只用 nuget.org。两侧隔离包缓存、HTTP 缓存、构建输出和回执目录，避免同名 DLL 或上一侧的资产混入。
2. 原版需要 .NET 与 ASP.NET Core 8 共享运行时，R5 需要对应 10 运行时。托管端准备固定 SDK 后核对实际架构和运行时。沿用已冻结的签后材料验证 R5 包及所选资产，分别记录核心 DLL 的实载路径及 SHA-256。保留每侧还原、构建、探针原始日志、逐例标识和退出码。探针承担约定标识校验，总命令传播其退出码并保留诊断，工作流只调用该命令。
3. 先核对 B 的双侧 17/17 回执及接入它的主仓 gitlink。C 可先整理脚本，交付版本须包含 B 已验收的场景。用 `git ls-tree` 从事件提交取 gitlink，并与检出的 Samples HEAD 核对，两对 SHA 相等才运行。首次手动验收记录具体运行链接、提交、两侧十七例和总退出码。后续按受验提交自己的约定标识判定。

## Risks / Trade-offs

仅比较通过总数会漏掉重复顶替。隔离副本保留约定清单，仅跳过一个实际调用，验证总入口检出缺项。日志管道、汇总及清理须保留子进程失败状态。输入准备失败时列出已取得的诊断及未执行阶段。
