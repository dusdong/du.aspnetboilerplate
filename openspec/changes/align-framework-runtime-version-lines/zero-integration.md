# P4a 经典仓和 Zero 源码锁接入

2026-12-13 上海，从主仓 `main@a2d5d547` 接入[集成源码](source-integration.md)、[十一包映射与制包](integrated-packages.md)、[消费](integrated-consumption.md)、[公告](integrated-audit.md)及对应版本政策和验证入口。[上一组合](../archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p8b-固定组合与交付)保留。

1. 按 `.gitmodules` 从 GitHub 的 `dusdong/aspnetboilerplate` 独立浅取 `codex/10-6-integrated-preview`，提交 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，树 `a9190553243f3e533fb2c09b1d4420afa3bb986c`。模板清单内 17 项输入逐件与该提交、原提交 `161aa6d1`、工作目录及 SHA-256 相符。
2. GitHub 私有模板 `dusdong/abpzero.template` 从 `1c24e41b` 新建 `codex/10-6-classic-pin`，仅改 classic 与源码指南。推送后独立浅取 `aec35f3bc3afe5421db4868a841b28ebb84a7e3e`，树 `5f322dfc0ac77fef0f1066b08a8d80b31415d7d9`，复核清单一致，仍私有，master 未动。保留 committed 和上游 10.5.1。原 21 包目录中两份 `0.2.0-preview.obs1` 包摘要与清单一致，独立于 10.6 十一包。
3. 主仓只本地接入，保留其余五个 gitlink。[初始化与复验入口](../../../docs/maintenance/zero-workspace.md)。本步不证明独立发布、数据库恢复、Aspire、运行信号、冻结或公开发布。

## 接入提交复验

主仓 `bd0fea6cd4ec4724dc45858b3192003f613a4986`，树 `871821f995f9addfba8fd66a73be7e938eebc110`。用 `git ls-tree` 对照父提交和六处实际检出，只有经典仓从 `161aa6d1` 前进到 `d557e857`。其余为 AutoMapper `c83883c9`、AutoMapper.Collection `d22aaf58`、Angular `24adbe22`、Samples `19de4d9f` 和公开模板 `91dffff6`。

- `python3 -B eng/zero_workspace.py` 复核现有私仓成功。初始化、源码取件、导出和回退测试分别通过 8、15、3、4 项。原 21 包批次的 28 件摘要及目录指纹相符。
- 模板 `scripts/observability_source.py` 按主仓 HEAD 核对 gitlink，在独立空缓存使用本机镜像还原并核对底座。两个工程 Release 构建通过，导出目录缺 Git 信息，有 Source Link 警告。
- `openspec-cn validate --all --strict --no-interactive` 通过 22 项。提交差异检查通过。证据位于主仓 `.git/align-10.6.kO2GBz6O/zero-pin/`。提交前自查的文件体积阈值首次误报两份已有大文档，逐项核实增量后通过，正式验证均退出 0。
