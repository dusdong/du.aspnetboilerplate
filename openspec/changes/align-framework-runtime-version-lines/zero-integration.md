# P4a 经典仓和 Zero 源码锁接入

2026-12-13 上海，从主仓 `main@a2d5d547` 接入[集成源码](source-integration.md)、[十一包映射与制包](integrated-packages.md)、[消费](integrated-consumption.md)、[公告](integrated-audit.md)及对应版本政策和验证入口。[上一组合](../archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p8b-固定组合与交付)保留。

1. 按 `.gitmodules` 从 GitHub 的 `dusdong/aspnetboilerplate` 独立浅取 `codex/10-6-integrated-preview`，提交 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，树 `a9190553243f3e533fb2c09b1d4420afa3bb986c`。模板清单内 17 项输入逐件与该提交、原提交 `161aa6d1`、工作目录及 SHA-256 相符。
2. GitHub 私有模板 `dusdong/abpzero.template` 从 `1c24e41b` 新建 `codex/10-6-classic-pin`，仅改 classic 与源码指南。推送后独立浅取 `aec35f3bc3afe5421db4868a841b28ebb84a7e3e`，树 `5f322dfc0ac77fef0f1066b08a8d80b31415d7d9`，复核清单一致，仍私有，master 未动。保留 committed 和上游 10.5.1。原 21 包目录中两份 `0.2.0-preview.obs1` 包摘要与清单一致，独立于 10.6 十一包。
3. 主仓只本地接入，保留其余五个 gitlink。[初始化与复验入口](../../../docs/maintenance/zero-workspace.md)。本步不证明独立发布、数据库恢复、Aspire、运行信号、冻结或公开发布。
