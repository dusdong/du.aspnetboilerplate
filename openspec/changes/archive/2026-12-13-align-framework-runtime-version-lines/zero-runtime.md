# P4b 独立宿主与源码备份恢复

2026-12-13 上海，沿用 [P4a 接入组合](zero-integration.md)。主仓 `bd0fea6c` 的经典 gitlink 和检出均为 `d557e857`，模板 `aec35f3b`，AbpCore `8b8cef1b`。macOS arm64，SDK 10.0.103，.NET 与 ASP.NET Core 10.0.16。仅在本机使用合成数据。

## 输入和执行

主仓下私有目录 `.private/runs/P4b106/` 保存脚本和原始回执。以下脚本记录当次命令，重跑须另选空目录。模板入口见[独立验证指南](../../../../docs/maintenance/zero-workspace.md#候选独立发布与回退)。

- `bash "$W/start"`（W 为上述目录的绝对路径）核对 ObsP5b/rider-child 原 28 件 SHA-256 和绝对目录指纹。在模板仓运行 `python3 -B validation/runtime/build-source.py "$W/runtime" --template "$(git rev-parse HEAD)" --source "$mirror"`，mirror 为 `.private/runs/zero-aspire/ObsP5b/mirror`。使用独立空缓存从当前提交导出并发布。Web.Host 16 工程、198 包，Migrator 8 工程、108 包。项目和包内容摘要与 ObsP8b 一致。保留编译器和工作负载警告，构建退出 0。
- `bash "$W/retry"` 使用原批次 `scripts/verify-zero.py` 对 `rider-child/runs/batch` 执行 `--output`、`--feed`、`--version 0.2.0-preview.obs1` 和独立 `--receipt` 核验。Du 复用原 21 包、还原图和双入口发布物，未重新制包或编译 Du，未混入 10.6 十一包。Host 221 包、Migrator 115 包，同名冲突均为零。`new-packages.json` 与原回执逐字节一致，host、migrator、hook 复制到本批 du 下再用 `diff -qr` 核对。
- 初次 `prepare` 使用当前模板的默认 nuget.org 来源，拒绝原本机镜像。核实验证器一致、`zero_feed.py` 只差 OFFICIAL 后按原镜像复验通过。附加检查 `package-check.py` 误把还原图 SHA-512 当作整份归档摘要，断言失败。`check-archives.py` 分别核对 NuGet contentHash、来源与镜像归档完整字节后通过。保留 `prep.log`、`retry.log`、`package-check.log`、`archives.log`。
- `bash "$W/run"` 按 source、du、recovery 顺序调用 `validation/runtime/verify.py "$W/runtime" <模式> --hook "$W/du/hook/ZeroLoadedAssemblies.dll"`。私有 `invoke.py` 在内存中为后两轮的隔离环境显式设置 `ZeroLogging=Log4Net`、`OpenTelemetry__IsEnabled=false`，首轮保持默认。保留原脚本的本机 Docker、回环端口、独立 HOME 和出站沙箱限制。

## 本机结果

- SQL Server 2022 Developer 16.0.4236.2（linux/amd64）与 Redis 7.4 Alpine（arm64），每轮重新分配回环端口。Source 和 Du 首装与重复迁移退出 0，缺参数、错实例、错库和未批准租户均退出 1。首装和复验 PID 分别为 7544、7901 和 9986、10415，各装载 21 项。两库压缩备份均通过 CHECKSUM 和 RESTORE VERIFYONLY。
- 三轮 Web.Host PID 为 8040、10580、14459。健康三项通过，Redis 库 4 读回 123，Swagger 275 路径。七步依次为 200、200、200、401、200、200、200，登录、会话和按用户名查询的唯一命中均与 SQL 一致。第三实例从 `runtime/source.bak` 实际恢复，核对 53 条迁移、租户 1、两个种子管理员、用户 3 和原合成用户名。仅在恢复副本重映射登录和轮换测试口令。Du 备份未另行恢复。
- 三次 Host 各装载 34 项，按 PID、路径及 SHA-256 对应各自发布目录，含两个可观测性模块和 Log4Net。三轮 Log4Net 文件分别增加 1259、1259、1259 字节。依据独立环境、宿主 Startup 配置分支和出站隔离确认未启用导出，未做网络抓包。未在此步验证 Aspire、Dashboard、旧版回退或部署。
- 在私有目录执行 `python3 -B audit.py` 和 `shasum -a256 -c backup.sha256` 通过。保留 `runtime/build.json`、三轮 JSON 与装载 JSONL、两个 bak、入口日志、`logging`、`audit.log` 和 `before`、`after`。本批进程已退出，脚本按 ID 移除 6 个专用容器及匿名卷，前后容器 ID 清单相同，仍有 10 个运行中。
