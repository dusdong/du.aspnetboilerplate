# Zero Aspire 本机开发验收 · 2026-12-12

## 交付输入

- 主仓集成基线 `507eb096d898f2063a1fa0bc5e3f49915837cb05`。主仓 main 已交付 `5a2126783e161cd17d369da991189bf14666a4ab`，本次归档不改变其模板锁定值。
- 私有模板 master 已推送并从 GitHub 独立检出 `a1f3c66b1b34df31990db76598ec45ae56ed977a`，树 `7c7706d63a030b80af99be7d2cbdccd8faa8bced` 与最终 Du 编排复审输入一致。[主仓入口](../../../../eng/zero_workspace.py)锁定该提交。模板 `eng/zero-workspace.json` 指定以下组合。

| 输入 | 提交 |
| --- | --- |
| 经典框架 gitlink | `17724930b205d27ae6ef86a69da29a01635f2ceb` |
| 八个集成基线 | `4ee958b9747dbff17030aa470a15750d5b513d2c` |
| AbpCore 源码 | `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` |
| AbpCore 制包 | `5ebc829677101c51bbac55f7b17aa5a957d00017` |

提交前，在独立主仓检出应用本次锁定更新，连续两次执行 `python3 -B eng/zero_workspace.py`，均取得相同模板与 AbpCore，未取 Utilities。另从相同主仓基线使用空用户目录、禁用凭据助手及系统和全局 Git 配置执行 `git submodule update --init --recursive --depth 1`。六个公开仓均与候选 `git ls-tree` 一致，无私仓检出，公开构建配置无新增 Aspire 依赖。

交付后，回读两仓远端分支，提交与上文一致。从空用户目录匿名浅克隆主仓 main 并递归取回六个公开子模块，主仓提交和树、六个 gitlink 与实际检出、模板锁定值均与交付输入一致。严格校验通过 21 项。匿名检出未取私仓，复跑后端仍须获得模板和 AbpCore 读取权限。

## 运行与调试

按[工作区指南](../../../../docs/maintenance/zero-workspace.md)复跑。实测 macOS ARM64、本机 Docker、SQL Server 2022 Developer（amd64）和 Redis 7.4 Alpine（arm64）。编排使用 SDK 11.0.100、目标 net10.0、Aspire 17.0.0。独立发布使用 SDK 10.0.103，经典扩展制包使用 10.0.405。

- 独立初始化后执行 `dotnet build AbpZeroTemplate.slnx -c Debug -m:1 -nr:false`，27 个警告、零错误，含 ASPIRE012 和 CS0618 弃用提示。通过模板 `validation/aspire/lifecycle.py` 的运行与清理函数单独启动 Isolated/Source 并执行 `web.verify`。Dashboard 匿名请求转登录，宿主三项健康，Swagger 275 条路径，SQL 53 条迁移，Redis 读回与写入一致。七步依次为健康、Swagger、匿名会话、匿名查询、登录、授权会话、授权查询，状态码为 200、200、200、401、200、200、200。核对 SQL 租户和用户，拒绝错宿主、错租户和不完整登录。退出后检查进程、端口、容器、临时卷与运行目录释放。
- 在此前的隔离源码验收中，浏览器已核对 Dashboard 资源详情的健康状态和宿主 PID。跳转日志视图失败后，改用 `aspire logs web-host` 核对控制台日志，PID 和端口与实际监听进程一致。
- 模板提交前使用 Rider 2026.3.1 和 Aspire 插件 2.10.2，临时指定专用实例名。一次 Debug 自动调试子项目，同一 Web.Host 先后命中 `TokenAuthController.Authenticate` 和 `UserAppService.GetUsers`，源码、已加载程序集与 PDB 一致，继续后七步通过。停止并清理专用实例，恢复启动配置后核对提交树。
- 分阶段验证新库安装、已有库预检与迁移失败阻断。开发重启保留业务标记，隔离运行与定向重置其他测试实例期间开发库仍可查询。强制中断后按运行标识核对清理。原超时用例在 10 秒内未观察到两个容器，将测试时限调至 24 秒后定向复跑超时和取消场景，均确认资源释放。产品启动时限未变，调整后未从头重跑整套生命周期测试。详见[实施清单](tasks.md)和模板 `docs/aspire-development.md`。

## Du 与回退

1. 独立制包和源码对照使用模板树 `fb5480e452a2075cebbbde3ef00c30b60959c431`。八个集成复用已核对摘要的 `0.1.0-preview.2`，五个扩展和六层模板使用 `0.2.0-preview.aspire1`。Web.Host 与 Migrator 分别冷发布，还原图为 199 和 115 包，无源码回指或 Aspire 依赖。最终树相对该树仅变更编排、验证脚本与文档，未改变业务或制包输入。
2. 最终复审执行模板 `validation/aspire/du_negative.py` 和 `validation/aspire/du.py`。缺包、缺入口、错批、软链接和重复 DLL 均被拒绝。隔离 Du 双入口七步通过，53 条迁移逐项匹配，宿主和迁移器分别核对 32 和 21 项实际装载。集成阶段复核原批次摘要与回执，未重复制包。
3. 独立 `validation/runtime/build-source.py` 和 `verify.py` 的 source、du、recovery 均通过七步。源码备份恢复到第三个独立库，业务键和迁移一致。各轮容器依次释放，保留 Du 备份与回执核对恢复前后摘要，未同时保留三个在线库。
4. 如需回退，在独立干净目录使用上述主仓基线及[历史组合](../2026-12-12-integrate-private-zero-workspace/receipt.md)的模板 `71281965f96d672dac6639798b116f14ef1c448d` 和 `0.2.0-preview.delivery1`，按原指南复验。切换提交不会恢复数据库，需另库恢复并比对后再决定切换。

未复跑旧组合或选装 Utilities，未验证 Windows、Linux 原生、HTTPS 信任、远程 Docker 或生产部署，未发布包。原始运行材料和备份仅保留在私有目录。
