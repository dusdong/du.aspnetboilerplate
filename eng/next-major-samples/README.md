# SimpleTaskSystem 本地维护批预验

从发行仓根运行。旧 `baseline`、`upgrade`、`install` 和 `install-public` 仍使用各自的冻结输入。维护批用独立的清单和摘要，不能传入原批参数。

```sh
python3 -B eng/next-major-samples/replay.py servicing \
  --run "$EMPTY_PARENT/new-run" --servicing "$LOCAL_INPUT" --servicing-sha256 "$APPROVED_SHA256"
python3 -B -m unittest discover -s eng/next-major-samples -p 'test*.py'
```

需要已初始化的 Samples 子仓、本机 .NET SDK 10.0.404 与 10.0.405、两套 10.0.15 和 10.0.16 共享框架及已缓存的指定 SQL Server 镜像。运行前使用独占的用户、临时文件和 NuGet 目录，限制权限和编译并行度。清单格式见 [Samples 共用验证说明](../../aspnetboilerplate-samples/samples_validation/README.md)。仅本地维护入口使用 Samples 仓根的 `samples_validation`，无需检出双库样例目录。归档、备份、运行记录和本机路径只留在私有目录。

`build/old` 用固定 Samples 原提交和按签后清单验过的旧包重建对照。旧版另用 `transition/work` 下的启动配置同时固定两个 .15 共享框架，避免仅指定第一个框架时另一个自动选择 .16。候选在普通文件导出中叠加经批准的改动，再按角色替换原精确引用，只有 Host 增加 Microsoft.Bcl.Cryptography 10.0.16 下限。两端分别冷还原和发布。每次启动前比对全量发布文件，运行后按观察器记录核对包资产、进程、共享框架和实际路径。仅发布未加载的资产在回执中单列。

`fresh/install` 核对空库迁移和授权任务。另一实例的 `transition/baseline` 写入 K1 并备份，`restored` 从备份恢复至不同库并用旧 Host 读 K1。`upgrade` 在原库迁移、匿名验证、授权读 K1 和写入重读 K2。`rollback` 用同一份封存的旧版发布重新登录原库读取两键，检查任务、用户、表结构和原迁移版本。结束时检查专属容器、卷、网络和入口退出。失败后使用新的运行目录，不能继续使用残留数据库。

升级审计的历史回放默认检查 EF Core 10.0.15，当前采集显式指定 10.0.16。交付回归中的 10.0.16 样本只用合成副本。

此入口回放固定的 `19de4d9f` 与受控差异。交付时另从 `9ef7bdb5f` 核对了源码、引用、拓扑和导出，见[样例记录](../../docs/validation/dotnet10-nuget-servicing.md#samples)。不得改写原清单或把原实测改记为新提交重新运行。后续更换制备提交、签后包或公开发行回执时另行冻结并重验。
