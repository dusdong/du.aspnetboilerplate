# P5 Aspire 实例与独立日志回退

2026-12-13 上海，macOS 27.2.1 ARM64。本机试用主仓 b1a9e5f8、经典 gitlink 与工作树 311742f3、模板 af4764b9、AbpCore 8b8cef1b。经典仓已有两处文档差异。本轮新增验证脚本和说明，未改业务入口。SDK 11.0.100、net10.0、Aspire 17.0.0。Debug 解决方案构建 27 个警告、0 错误，含 ASPIRE012、CS0618。SQL Server 2022 Developer amd64 与 Redis 7.4-alpine arm64 镜像 ID 前缀为 0ec7739e1c5e、8b81dd37ff02。

## 启动与重启

| 模式 | AppHost PID | Web.Host 监听 PID | API 端口 | Migrator 资源 PID |
| --- | --- | --- | --- | --- |
| 开发 Source 初装 | 49129 | 52096 | 48371 | 51730 |
| 开发 Source 重启 | 55738 | 58096 | 48371 | 57667 |
| 隔离 Source 初装 | 62312 | 66886 | 30823 | 66167 |
| 隔离 Source 再启 | 72526 | 79338 | 21916 | 77774 |
| 隔离 Du 初装 | 83801 | 86353 | 31163 | 85780 |
| 隔离 Du 再启 | 89044 | 91861 | 16450 | 91495 |

Source 双入口 assets 均为 Abp 10.5.1，采用 AddProject 和经典源码两观测工程。表中 Source 迁移列为 Dashboard Project 启动进程，未单独捕获其短时子进程。Web.Host 列以本轮 web.pid、监听、工作目录、SQL 会话和已装载观测模块交叉核实。隔离 Source 再启时还查到 dotnet 79126 启动实际宿主 79338，加载 .NET 与 ASP.NET Core 10.0.16。

开发使用独占随机实例。原卷、凭据、数据库 GUID、合成用户和口令均复用，重启 Install=false，原用户重新登录和查询通过。隔离两模式均为两次独立首装，核对新前缀、数据库 GUID 与不同合成用户。正常停止后逐轮核对 PID、端口、容器、临时卷和运行目录已释放。开发卷仅在保留测试后按本轮实例名和所有权校验定向回收。

## 三信号与边界

- 按 http 配置直接运行 Debug AppHost。db-init 和 Migrator 均退出 0，53 项迁移逐条对照。租户、用户、管理员、角色、用户角色分别为 1、3、2、3、3。健康、Swagger、匿名会话、匿名查询、登录、租户会话和授权查询依次为 200、200、200、401、200、200、200，核对 SQL 用户与 Redis 库 4 实际写入。
- 匿名 Dashboard 返回 302 登录跳转。通过本机 Chrome 和 Playwright 登录，在 web-host 的 Metrics 先核对 System.Runtime 与业务空序列，再查请求数和耗时 Show count 的 Table。逐轮七步后均为 5、5，另发四次健康请求均为 200，跨导出周期仍为 5、5。读取本轮 Dashboard 实收的 OTLP 数据，按服务实例、维度与最新采样复核。文件与 Dashboard 的成功 Authenticate、GetUsers 各有唯一完成日志，TraceId 和 SpanId 与对应服务端跨度相同，分别有 14 和 13 条直接 SQL 子跨度。
- 首次小验中 Aspire CLI 无法定位直启实例，otel 无数据，export 退出 0 但没有有效导出。未据此判通过。改从专属 HOME 下本轮 Dashboard SQLite 只读提取信号字段，另以认证浏览器核对。未保存登录链接或全量导出。模板新增 validation/aspire/signals.py。另以实际投影的内存副本验证错实例、错跨度、SQL 父链断开及两项多计均被拒绝，这五项为模拟。
- 实际 Web.Host 以合成计划拒绝错轮次、错实例、无认证、非回环、错服务、独立配置等。错宿主 PID 被拒。AppHost 真实模型拒绝错摘要、错目录，副本覆盖缺件、旧包混入、错源、错图、软链接和重复装载来源等 11 项。

## 选批与调试范围

- 隔离 Du 显式绑定 [P2](template-packages.md) 的 0.2.0-preview.z106.1、原目录及指纹 `835a287489cd65a1c8806925e1333e7388f14d69c52761c6e688f70608c7cc33`，在批次外另设空回执目录。两轮均对照还原图、发布摘要和逐 PID 装载清单，Web.Host、Migrator 分别核 221、115 个还原包和 35、22 个发布程序集，实际命中 33、21 个受检项。两组进程均从本批原路径装载 Du.Abp/10.6.0-preview.1 对应的 Abp.dll。程序集版本仍为 10.5.1.0，包身份按冻结图和实际字节摘要核对。历史旧包结果不计入本次。
- 开发 Source 调试路径未变。相对模板 1c24e41b，解决方案、http 配置、AppHost.cs、RiderTelemetry.cs、认证和查询代码无差异，DuBatch 的变化限于 Du。经典仓两观测工程相对 161aa6d1 无差异。合成 Rider 覆盖和拒绝测试通过。本轮未操作 IDE，断点仅沿用[历史 Rider 2026.3.1 证据](../archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p6-第二次返修后复验)，未扩展到其他 IDE 或平台。

## 独立回退与复算

全部 AppHost 停止后，以 SDK 10.0.103 和 [P3](install.md) 的独立运行入口在新实例复跑 P2 双入口的逐件校验副本。使用 `ZeroLogging=Log4Net`、`OpenTelemetry__IsEnabled=false`，进程无 Aspire 或 OTEL 导出环境，macOS 沙箱只放行本轮 SQL 与 Redis 回环端口。Migrator 96279、96921 首装与重验均退出 0，53 项迁移通过。Web.Host 97614 使用 .NET 与 ASP.NET Core 10.0.16，七步响应与上表各轮一致。只新增原路径的 Host、Migrator 日志，非空，移至本机独立证据目录后副本逐件摘要与原件相同。容器按本轮 ID 回收。

复算先核对 [P2 原件](template-packages.md)，按私有模板 docs/aspire-development.md 的七步与三信号步骤对照。私有 P5 证据中 dev、src、du、ids-all、finish 记录六轮，negative、telemetry、negativesignals 记录拒绝项，fallback 记录独立运行，beforepin、afterpin 核对所选路径指纹。实际执行顺序与命令入口见本机 steps.md。未运行 Windows、Linux 原生、Rider 或线上验收。
