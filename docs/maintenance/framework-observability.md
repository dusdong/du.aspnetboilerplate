# Zero 请求排查与框架可观测性

先确认启动的是哪一套 Web.Host。[10.6 试用验收组合](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/integration.md)为主仓 `c85a05da`、经典仓 `311742f3` 和私有模板 `70c84baa`。历史基线为主仓 `44ef0ab8`、经典仓 `d557e857` 和模板 `aec35f3b`。Rider 断点沿用主仓 `47f7fd6d`、经典仓 `161aa6d1` 和模板 `1c24e41b` 的证据。当前[初始化](zero-workspace.md#初始化)固定经典仓 `311742f3` 和模板 `9785de6c`，三个私仓与经典仓同级。经典仓的两项工程和模板源码清单必须匹配，详见[候选启动](zero-workspace.md#可观测性本机候选)。

| 运行方式 | 日志与导出 | 取件与核对 |
| --- | --- | --- |
| 原模板 | Castle 单设施 Log4Net | 原源码或原 19 包，不要求遥测 |
| 新模板独立运行 | 默认 Log4Net，无导出。显式回退用 `ZeroLogging=Log4Net` 和 `OpenTelemetry__IsEnabled=false` 后重启 | Source 增加两个工程，Du 用 21 包。仅 Web.Host 引入两模块 |
| 开发 Source、隔离 Source | Serilog 文件和本轮 Dashboard 三信号 | AddProject，核对实际源码、PID 和服务实例 |
| 隔离 Du | 同上 | AddExecutable 显式注入，按私有模板 `packaging/README.md` 核对发布目录和批次指纹 |
| Plastic 兼容副本 | 沿用原调用和配置键，HTTP/Protobuf 分信号路径 | 不叠加 ServiceDefaults。只实测回环接收端与合成配置，身份顺序差异见[兼容回执](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p7a-plastic-双线兼容与切回) |

## 从请求查三种信号

以下以本机候选的隔离 Source 为例。**已有候选工作树不要重跑初始化**，脚本会拒绝模板的本地差异。先按私有模板 `docs/aspire-development.md` 核对 SDK、Docker、镜像、许可和端口，再选择对应入口。

- 协调仓内，确认 `abpzero.template` 为 `9785de6c`、经典子模块为 `311742f3`，`AbpCore` 为 8b8cef1b。进入模板根目录，按下方步骤构建和启动。
- 独立候选副本，先按模板 `docs/observability-source.md` 的“独立取件”和“在隔离副本运行”准备同级源码，完成副本内的构建、检查和启动后直接从第 2 步继续。
- 仅复验原版时，另用主仓 dc74a391 的干净目录按[初始化](zero-workspace.md#初始化)和[原版启动说明](zero-workspace.md#aspire-开发)操作。原版只查控制台和文件，不适用下方三信号验收。

1. 若已通过[候选入口](zero-workspace.md#可观测性本机候选)或 Rider 启动本轮实例，跳过下列命令。否则在模板根目录先执行 Debug 构建，成功后再启动一次。

   ```sh
   dotnet build AbpZeroTemplate.AppHost -c Debug
   ZERO_MODE=Isolated python3 -B AbpZeroTemplate.AppHost/run.py
   ```

   确认数据库准备与迁移成功、SQL 和 Redis 健康。用本轮 Dashboard 查看 web-host 控制台。仅当已通过 Aspire CLI 启动且可明确定位会话时，也可另开终端在模板根目录执行以下命令。

   ```sh
   aspire logs web-host --apphost AbpZeroTemplate.AppHost/AbpZeroTemplate.AppHost.csproj --format Json --non-interactive
   ```

2. 在另一终端进入同一模板根目录，将 `prefix` 设为本轮 SQL 容器名去掉末尾 `-sql` 的部分。隔离实例形如 `zero-run-<随机标识>`，开发实例形如 `zero-dev-<实例名>`。只读取运行标签并核对 PID。

   ```sh
   run_id=$(docker inspect --format '{{index .Config.Labels "zero.run"}}' "${prefix:?请先指定实例前缀}-sql")
   run_dir="$HOME/.zero-aspire/$prefix/${run_id:?缺少本轮运行标识}"
   cat "$run_dir/web.pid"
   ```

3. 确认 PID 与监听进程相符，在运行目录查 `web.log`。旧版 `web-log.config` 采用 WARN 级别，普通请求可能没有记录。候选编排只接受本轮动态回环 gRPC 和认证，不手填 OTLP、Serilog 或独立目标。Rider 覆盖的匹配条件见私有模板 `docs/aspire-development.md`。冲突时检查启动配置，勿绕过校验或分享运行目录、环境和登录链接。
4. 在本轮 Dashboard 选择 `web-host`，对照运行目录名核实实例。等 Metrics 出现 System.Runtime，记录业务基数。仅在专用测试实例执行 `python3 -uB validation/aspire/web.py "$prefix"`。脚本创建合成账号，开发库会保留。匿名查询应为 401。
5. 在结构化日志按 `EventName=HttpRequestCompleted` 和 `StatusClass=2xx` 筛选，Authenticate、GetUsers 各有一次。分别用各自 TraceId 打开 Traces，核对服务端 SpanId 和 SQL 父标识。只看操作类别，不应出现 SQL 正文、口令或请求内容。
6. 等待导出，查看 `abp.http.requests` 累计值和 `abp.http.duration` 直方图 Count。新实例七步各增加 5，随后只请求四次 `/health`，跨过导出周期后两值不变。基础 HTTP 指标仍可变化。三种编排组合各自核验。缺信号时查接收端、实例和标准错误，运行中断连仍可能有文件和成功响应，无法据此判定送达。
7. 停止前记录脱敏结果。正常退出会清理本轮目录和日志。Rider 或异常中断后若有残留，按模板指南核对运行标识、PID 和资源归属再定向清理，保留开发卷、父目录和凭据。需要区分应用与编排故障时复跑[独立源码入口](zero-workspace.md#从源码验证真实宿主)和[锁定 Du 批次](zero-workspace.md#重建并切换至-du-包)。[既有验收与恢复证据](../../openspec/changes/archive/2026-12-12-add-zero-aspire-development/receipt.md)

## 由谁维护

| 新版本唯一源码（经典仓） | 本机候选 | 原版恢复（AbpCore） |
| --- | --- | --- |
| `src/Abp.Serilog` | `Du.Abp.Serilog` | `Abp.Serilog`，源码 8b8cef1b，制包 5ebc8296 |
| `src/Abp.OpenTelemetry` | `Du.Abp.OpenTelemetry` | `Abp.OpenTelemetry`，源码 8b8cef1b，制包 5ebc8296 |

两项新修复均只在经典仓独立实现中维护。宿主选择日志设施并在认证后接入身份，AppHost 只提供本轮连接与认证。两项均保留 DLL 和公共类型名，制包与限制见经典仓 `nupkg/observability.md`。旧观测 Du 用 `0.2.0-preview.obs1`，10.6 隔离 Du 用 `0.2.0-preview.z106.1`，Plastic 原栈用 `0.2.0-preview.obs1orig`。旧实现未获公开接收授权，禁止复制。新版源码已交付，包仅供本机验证。预发布依赖、许可及符号路径仍限制外发。[来源审查](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/source-review.md) · [归属清单](abpcore-zero-nuget-plan.md#34-个-abpcore-工程的归属)

## 回退与证据

10.6 试用按[三组合实测](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/aspire.md)核对本轮 Dashboard 与文件，独立日志回退使用上表开关。应用回切另按[两代 21 包回执](../../openspec/changes/archive/2026-12-13-validate-zero-template-on-framework-10-6/rollback.md)核对旧 Host 原库读回及两个异库恢复点。

旧观测批次不通过时停止切换，恢复原清单、版本、配置和独立缓存。模板按原六层、五扩展、八集成共 19 个本机包重建，核对发布摘要与七步结果。按[候选独立发布与回退](zero-workspace.md#候选独立发布与回退)将两份备份分别恢复到新实例，再核对原业务键、迁移和旧宿主加载。Plastic 按[原栈和 Du 对照](abpcore-zero-nuget-run.md)恢复。保留失败批次的脱敏记录。

[稳定规范](../../openspec/specs/framework-observability/spec.md) · [提案](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/proposal.md) · [来源与设计](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/design.md) · [实施与验收任务](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/tasks.md) · [分阶段实测与例外](../../openspec/changes/archive/2026-12-12-integrate-framework-observability-modules/receipt.md)
