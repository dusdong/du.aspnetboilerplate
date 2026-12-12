# Design

## Context

动机见[提案](proposal.md)，验收边界见[运行规范增量](specs/zero-template-runtime/spec.md)。以下取自 2026-12-12 主工作树与[上次交付记录](../archive/2026-12-12-integrate-private-zero-workspace/receipt.md)。这些提交用于对照，未包含 Aspire。

| 输入 | 规划起点 | 约束 |
| --- | --- | --- |
| 主仓 `main` | `507eb096d898f2063a1fa0bc5e3f49915837cb05` | 从主工作树开发。`eng/zero_workspace.py` 校验独立仓的来源、提交和干净状态 |
| 模板 | `71281965f96d672dac6639798b116f14ef1c448d` | 经典 ABP 10.5.1，Web.Host 与 Migrator 目标为 `net10.0` |
| AbpCore 源码 | `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` | 同级目录，引用 AutoMapper、Extension、Web.Extension、SqlSugar、Infrastructure 五项和相应构建属性 |
| 经典框架 | `17724930b205d27ae6ef86a69da29a01635f2ceb` | 按主仓 gitlink 与模板 `eng/zero-workspace.json` 复核。制包从清单另取 `pack` 和 `integrations` 输入，排除进行中的 10.6 改动 |

当前模板目录选中 SDK `11.0.100`，本机 Aspire CLI 为 `17.0.0`。历史验证使用模板 SDK `10.0.103` 和经典扩展 SDK `10.0.405`。CLI 版本、缓存包和已安装插件只能说明本机有这些工具。P0 在独立临时目录验证实际组合，记录所用 SDK 与目标框架。

## Goals / Non-Goals

- **目标**是让日常调试直接使用当前源码和 PDB，自动验收则能从固定输入证明运行的是指定进程。编排与被编排的程序可以分别验证和回退。
- **边界**是本地开发。保留 Castle、Log4Net 和原有健康检查，先用 Dashboard 看资源、退出码和脱敏输出。首轮不要求 ServiceDefaults、OpenTelemetry 改造或全链路追踪，不改变现有业务 API 和认证协议。

## Decisions

### 1. 启动工程随模板维护

按 [Aspire 现有应用接入指南](https://aspire.dev/get-started/add-aspire-existing-app/) 在模板内增加 `AbpZeroTemplate.AppHost/` 和根目录 `AbpZeroTemplate.slnx`。解决方案只纳入启动工程、双入口及其实际后端依赖。开发环境用 `AddProject` 启动两个原生 .NET 进程，保留本机调试符号。新项目显式排除打包。把启动工程放在公开主仓会让私有路径进入公共构建图，另建仓则需再维护一套版本映射。

P0 优先验证 Aspire 17 系列与 `net10.0`，一起还原 AppHost SDK、Hosting、SQL Server 和 Redis 集成，实测 DCP 调度、容器健康与 Rider 项目发现。先检查已有版本属性和最终依赖图。只有出现可复现的不兼容才评估完整的 `13.6.5` 组合，包括匹配的 CLI 和插件。记录失败与选型，禁止随意混搭主版本或改全局 SDK。两套均不通过则停止引入依赖，保留现行脚本。

### 2. 分开选择资源寿命和运行输入

| 场景 | 输入 | 资源及终止语义 |
| --- | --- | --- |
| 默认 Development | Source | 每个开发实例一份可识别的本机 SQL 数据卷，独立 Redis，稳定的 API 回环地址。停止进程后保留开发数据和对应凭据 |
| Isolated | Source | 每轮独立运行标识、动态回环端口、临时库、缓存、合成账号、密钥和日志目录。验证完定向清理 |
| Isolated | Du | 只接收同批已核验的两个发布目录，使用独立实例并重复相同验证。无发布物即失败 |

以上是拟支持的三种组合。开发库不承接 Du 验收。启动前校验选择，未知值和未支持组合明确拒绝。隔离模式必须显式选取并可从回执识别，不能仅从 CLI `--isolated` 推断卷、库和密钥已隔离。主机层端口按实例分配，固定开发端口只保留给 API，P0 在本机实测后登记。所有暴露的端点限制到回环，Dashboard 保留鉴权。

### 3. 把准备、迁移和就绪分开

```text
sql 健康 → db-init 成功退出 → migrator 成功退出 ─┐
redis 健康 ───────────────────────────────────┴→ web-host → /health → 可验收
```

SQL Server Developer 和 Redis 在本机 Docker 运行。按许可与历史输入核对镜像、摘要和架构。常驻资源等待健康检查。一次性资源按 [WaitForCompletion](https://aspire.dev/hub/glossary/waitforcompletion/) 等待退出码 0，不能用固定延时或进程启动代替。Redis 最迟在首个使用者之前就绪。失败、取消、超时和依赖未就绪分别记录，不放行下游。每次启动重新建立本轮依赖关系，避免复用上次迁移结果。

| 目标状态 | 准备与执行 | 停止条件 |
| --- | --- | --- |
| 无库 | `db-init` 核验受管容器、实例和预期库名，只创建专属空库及受限登录。复核库身份、空状态和权限后，向原 Migrator 传递一次性首装选择 `-s` | 任何预存库均不得据此首装。`-s` 只跳过交互确认，不能承担隔离校验 |
| 已完成首装 | 验证实例与卷的归属、库身份、可读取的租户结构和既有初装成功记录。原 Migrator 使用 `--verify-isolated` | 设置 `MIGRATOR_ISOLATED_DATA_SOURCE`、`MIGRATOR_ISOLATED_HOST_DATABASE` 和 `MIGRATOR_ISOLATED_TENANT_DATABASES`。默认只允许共享宿主库，发现未核准独立库即在迁移前失败 |
| 首装中断或归属不明 | 保留现状与阶段信息，检查备份、迁移清单、种子和租户状态后恢复，或单独确认重置 | 不重试普通迁移，不自动抹除或接管旧库。预检失败须证明零业务写入，执行中失败则如实记录部分写入 |

首装选择由准备步骤按本轮实例和库身份产生，在 Migrator 开始前再次核对。通过受限的每轮状态文件或等效的进程间传递完成，不能在构造资源图时猜测数据库是否存在。首次迁移成功并核对种子后登记完成状态。应用表、EF 迁移与业务种子始终归原 Migrator。单独的验证夹具负责合成用户与业务标记，遵循同一目标检查。

### 4. 对最终生效配置做检查

`AbpZeroTemplate.Core/Configuration/AppConfigurations.cs` 先读环境变量再按需加载用户机密。Web.Host 的开发模式与 `AbpZeroTemplateMigratorModule` 都可能读到同一份旧机密，后者显式传入 `addUserSecrets: true`。直接注入同名环境变量可能连错库，单改环境名也不能覆盖两个入口。

仅由 AppHost 显式启用独立配置路径，限定可读取的配置来源，隔离旧的用户机密、外部连接和启动参数。在 ABP 初始化、健康探测或后台任务首次访问前，用本轮可信资源信息核对解析后的实际地址、库名和缓存库号。连接身份在受管实例内再核验。敏感项缺失或出现冲突时中止。关闭编排时保持原优先级和 CLI 退出语义。

| 输入 | 映射与核对 |
| --- | --- |
| SQL | `ConnectionStrings__Default` 显式映射到两入口。建库管理身份只在 SQL 与准备步骤使用，迁移账号无 `sysadmin`、`CONTROL SERVER`、`ALTER ANY DATABASE`，应用只取运行所需权限 |
| Redis | `Abp__RedisCache__ConnectionString` 与 `Abp__RedisCache__DatabaseId` 分开传入。Hangfire 会拼接 `defaultDatabase`，连接串不得重复指定 |
| 站点 | 检查工作目录、内容根、`ASPNETCORE_URLS`、`KestrelServer__IsEnabled`，按需显式设置 `ABP_CONTENT_ROOT`。统一 `App__ServerRootAddress`、`App__ClientRootAddress`、`App__SwaggerEndPoint` 和 `App__CorsOrigins` 与实际对外 URL。显式选用开发启动配置，排除 Mobile、IIS、Docker 的旧地址 |
| 认证与探测 | 对齐现有 `validation/runtime/verify.py` 的 JWT 开关、签名、Issuer、Audience、`ZERO_TOKEN_PASSPHRASE`、OpenId 选项及 `HealthChecks__HealthChecksEnabled`。每个进程仅获取必需项，验证缺项时不会使用默认值继续运行 |

开发凭据保存在开发实例专属的本机受保护存储中，生命周期与卷相配。隔离凭据仅用于当轮。参数按敏感值传递，检查面板、日志、异常、进程参数及脱敏回执，禁止把整份环境、令牌或带访问凭证的链接写入记录。

### 5. 两条证据链分别验收

- **交互调试**按 [Rider Aspire Host 配置](https://www.jetbrains.com/help/rider/NET_Aspire_run_configuration.html) 验证一次 Debug。用本轮 Swagger 或 HTTP 客户端触发 `TokenAuthController.Authenticate` 和 `UserAppService.GetUsers`。核对 Web.Host PID、源码版本、符号和继续后的响应。手工附加只作诊断，单独标明结果。
- **自动验证**在 `validation/aspire/` 测试实际资源图及其暴露的进程。`validation/runtime/verify.py` 自行创建容器并启动后端，所以仅复用其请求、身份与 SQL 断言，独立脚本继续单独复跑。先核对本轮资源 ID、进程和地址，再执行七次 HTTP 断言。`CacheHealthCheck` 每次产生新键，探针可提前写入。比较目标缓存中探测前后的新增键并直接读值，不要求整个库只有一个键。
- **包消费**按模板 `packaging/README.md` 和 `scripts/zero_feed.py` 准备独立新批次。沿用八个集成包、五个扩展及六个 `Du.Abp.ZeroTemplate.*` 包，保留 `Du.Abp.Plastic.AutoMapper` 与 `Abp.AutoMapper.dll` 的对应关系。Host 通过 Web.Core 引入六层，Migrator 从 EntityFrameworkCore 仅取所需层。用独立消费目录冷还原发布，编排从发布目录运行两个真实入口。不得因 AppHost 的项目引用把源码带入消费图。对比还原图、包摘要、发布 DLL 和实际装载记录，保留原厂授权。

## Risks / Trade-offs

- **平台差异** → 先验证 ARM64 主机执行现有 amd64 SQL Server 镜像、开发证书和回环代理。未测环境不扩展支持声明。
- **同一开发实例重复启动** → 在启动前拒绝资源归属冲突。隔离运行使用独立名称与动态端口。正常停止、失败、取消均定向回收，强制中断后核对残留再清理。
- **备份与调试数据** → 原始证据、备份及凭据分开存放。限制本机访问，按需保留恢复输入到复验完成。对外仅给脱敏摘要与未执行项。

## Migration Plan

按[实施清单](tasks.md)先完成私仓源码调试，再验证隔离与 Du，最后更新主仓固定值。保留 `0.2.0-preview.delivery1` 与原始记录。新一轮源码备份恢复到第三个独立库，用源码宿主核对业务键，候选库保留至比对完成。不能用切换应用版本代替数据恢复。

任一阶段不通过时，停止本轮 AppHost，保留开发卷、失败信息和必要备份。按[工作区指南](../../../docs/maintenance/zero-workspace.md)在干净、独立的验收目录用旧固定组合复跑。集成后若需回退，恢复主仓上次可取的模板锁定值并同步指南，保留原私仓提交。开发库重置需另行明确指定受管实例，列明影响并确认后执行，禁止全局清理。
