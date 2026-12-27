# 10.6 材料、公开实物与消费复核

本页按验收批次保留证据，公开可取并不证明已记账。正式进度以[原账只读状态入口](106-next-release-preparation.md)复核结果为准。

**2026-12-27 关联完成时的历史快照**　原账连续核至 6/52。第 3、4 件 SignalR 已逐件登记两条 `existingEvidence`，第 5、6 件 Log4Net 已逐件关联两条 `pairReference`。新进程复核通过，四件均未重发。当时首阻为第 7 件，只可重评，未获操作许可。

## OpenTelemetry 修订主包验收

2026-12-27 以 SDK 10.0.405 和实际修订件运行 [`verify-otel-main`](106-open-telemetry-revision-batch.md#独立匿名验收与复读)，新进程离线复读与初验报告逐字节一致。只验证当前交付。未办理封存、关联或发送。

| 项目 | 核验结果 |
| --- | --- |
| 主包 | Du.Abp.OpenTelemetry 0.2.0 和前置 Du.Abp 10.6.0 精确 Listed、签名、时间戳、所有者、来源及冻结载荷通过。修订主包签前 SHA-256 为 `ea04461f571cf9ff0f8acbd24af004a6066e7768fad803ed2598a580dcc7497c`，签后为 `1b04a66fc26cfe6222615dcc52631f230a5949936fce2a6c47d4dc70e0a19902` |
| 冷消费 | [纯包探针](../../eng/otel-probe/Program.cs)仅直引修订主包及 Hangfire.InMemory 1.0.0，仅配置 nuget.org。空缓存还原 52 包，运行清单 50 包。核编译、输出与默认上下文实际加载。核心 DLL、修订 DLL、Hangfire.Core 1.8.25、测试存储和 OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1 均一致 |
| 实际作业 | Hangfire 作业状态为 `Succeeded`。动态回环收到唯一完成跨度。核插桩作用域与版本、作业 ID、trace ID、span ID 和作业内核心 UTC 时钟调用，参数标记未出现在 OTLP 原文中 |
| 符号 | 公开 DLL 与本地修订 PDB 的 CodeView、校验和、8 个嵌源文档与 Source Link 映射通过。02:07 UTC 同版主包 Listed、HTTP 200，符号归档与三条服务 PDB 路径均 404。不能由此推断未发送，未核远程调试或源码下载 |

原 CLI 仅有一次主包 201、退出 0 和不带符号的原件，未保留独立错误流。官方归属和处理终态未知。该次探针未验证生产宿主、外部存储、真实正式账本或第 14 位。

## SignalR 单库验收

2026-12-27，使用 [`verify-signalr`](106-stable-publishing.md#signalr-实物验收)对 [Du.Abp.AspNetCore.SignalR 10.6.0](https://www.nuget.org/packages/Du.Abp.AspNetCore.SignalR/10.6.0) 完成匿名验收。下面只记录本次公开实物和实际调用。采样时正式账本在第 2 件。

| 证据 | 实测结果 | 范围 |
| --- | --- | --- |
| 主包 | Listed，仓库验签、时间戳、所有者、来源及冻结成员通过。签后 SHA-256 为 `cdaa999d858ac8395d9f2b5ff2dc77da6234385b25248608cd0a9610c55df0b7` | CLI 留存 HTTP 201、退出 0。官方逐请求归属与处理未知 |
| 冷消费 | SDK 10.0.405、`net10.0`、仅 nuget.org。空缓存直引 SignalR 与 Log4Net 10.6.0，传递引入同版核心，共还原 35 包。工作单元、日志、编译和实载通过 | 数量描述本次实际还原。三份受控 DLL 按冻结摘要核实 |
| 回环 | [探针](../../eng/release-probe/Program.cs)先与一个连接握手、执行 Echo 并正常关闭，再新建连接重复，ID 不同 | 未测并发连接、异常断线自动重连或会话恢复 |
| 符号 | 同版主包与同一消费原件复验通过。归档、DLL、CodeView、校验和及服务 PDB 匹配，PDB SHA-256 为 `84e075132b0aaa9e4a8f02e76324a4c2e9dbd20e26eaa76f6f129d0fe6ef5916` | 保留首次 HTTP 403、退出 1 和另次 HTTP 201、退出 0。不推断哪次提交对应现件 |
| Source Link | 映射和嵌源已核。另按 PDB 指向的[生产提交](https://github.com/dusdong/aspnetboilerplate/commit/9ef84628b87b93579accc0766de9cf542bc49cd8)取回源码，首轮匹配 6 份，补取超时项后共 8/8 摘要相符 | 命令自身仍报 `remoteSource=unchecked`。未验 IDE 自动下载或断点 |

离线复读不执行归档内程序。错位、缺首败、替换服务 PDB 均被拒绝。接续演练复用了匿名原件，正式草稿、账户、再次取件与账本均为替身。原账未新增凭据，未重测整线。

## Log4Net 单库验收

**2026-12-26 UTC（东八区 12 月 27 日）**　[Du.Abp.Castle.Log4Net 10.6.0](https://www.nuget.org/packages/Du.Abp.Castle.Log4Net/10.6.0) 的公开主包、符号和单库消费均已核实。仅增量核验第 5、6 件，[正式运行和恢复记录](106-stable-publishing.md)单列。采样时原连续进度为 2/52，首阻 3。

### 安装与冷还原

macOS ARM64、SDK 10.0.405、`net10.0`，只直引本包。首次国内节点索引滞后，报 `NU1102`。待精确版本可见后用新空缓存重新还原，锁定 34 包，含 Du.Abp 10.6.0 和 log4net 3.6.0。仅配置 nuget.org，编译通过并实际加载 `Abp.Castle.Log4Net.dll`。在空目录使用以下命令复核。

```sh
dotnet new console --framework net10.0 --no-restore
dotnet add package Du.Abp.Castle.Log4Net --version '[10.6.0]' --no-restore
export NUGET_PACKAGES="$(mktemp -d)"
dotnet restore --source https://api.nuget.org/v3/index.json --no-http-cache --use-lock-file
```

### 日志和断点

只在测试项目中用以下示例替换 `Program.cs`，从项目根执行 `dotnet build --no-restore` 和 `dotnet run --no-build`。预期只读回当次 INFO 标记，DEBUG 被过滤。

```csharp
using Abp.Castle.Logging.Log4Net;

File.WriteAllText("probe.config", """
    <log4net><appender name="file" type="log4net.Appender.FileAppender">
      <file value="probe.log"/><appendToFile value="false"/>
      <layout type="log4net.Layout.PatternLayout"><conversionPattern value="%level %message%newline"/></layout>
    </appender><root><level value="INFO"/><appender-ref ref="file"/></root></log4net>
    """);
var factory = new Log4NetLoggerFactory("probe.config", false);
var logger = factory.Create("audit");
var marker = Guid.NewGuid().ToString("N");
logger.Info(marker);
logger.Debug("debug");
try
{
    factory.Create(null as string);
    throw new Exception("未拒绝空日志名称");
}
catch (ArgumentNullException e) when (e.ParamName == "name") { }
var line = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "probe.log")).Trim();
if (line != $"INFO {marker}") throw new Exception("日志读回不符");
Console.WriteLine(line);
```

1. 按公开 DLL 的调试标识和校验和向 `https://symbols.nuget.org/download/symbols` 取 PDB。服务暂时返回 404 时，可从[同版符号归档](https://www.nuget.org/api/v2/symbolpackage/du.abp.castle.log4net/10.6.0)提取 `lib/net10.0/Abp.Castle.Log4Net.pdb`。核对下表摘要后，把 PDB 放在测试输出的同名 DLL 旁。服务恢复后单独核验服务返回的字节。
2. 用 [生产源码](https://github.com/dusdong/aspnetboilerplate/blob/9ef84628b87b93579accc0766de9cf542bc49cd8/src/Abp.Castle.Log4Net/Castle/Logging/Log4Net/Log4NetLoggerFactory.cs#L57)在 `Log4NetLoggerFactory.Create(string)` 第 57 行设断点。正常写入后，测试故意传入空名称才会命中。继续运行，捕获预期异常，核日志和退出码。
3. 实测用 netcoredbg 3.2.0-1092，分别加载公开归档和符号服务的 PDB，两次均命中第 57 行并继续至退出 0。三份源文件与嵌入内容一致。未验 IDE 自动取符号、其他平台或生产宿主。

### 实物 SHA-256

公开主包通过 nuget.org 仓库验签。除新增签名外，9 个成员与冻结输入一致。

| 对象 | SHA-256 |
| --- | --- |
| 主包上传 | `a03cd83642ac065ceab016b2f8e888d88019cc59ccd9fcea1e187e9f1331a9b0` |
| 签后主包下载 | `73cf6d249b1002d320c68b6ab90115ac6103365495eb8f1d445c82288634e2c8` |
| 符号归档上传和下载 | `deb110c4801f7e6e6af7603674515a978474f22a4860a4f4771ec3c357c21863` |
| `Abp.Castle.Log4Net.dll` | `f297d6a47b36143e8793686a5de6b0f7c44543efefebe3085fe52b4b55bd0914` |
| 两种来源的 PDB | `6f5482d3f2e49cf378b4af6f359500092460476a84880177091c27f013b77245` |

## 早期三主包和两符号快照

**2026-12-26，已验证部分公开消费，整线仍待验收。** 生产默认保持 `v10.5.4`。先看[逐件队列和下载摘要](106-standard-batch-plan.md)，再按下表选择证据。任何结果都不授予写入权限。

| 复核对象 | 本次通过范围 | 不能据此认定 |
| --- | --- | --- |
| 定稿与[独立修订](106-open-telemetry-revision-batch.md) | 每批 27 个主包、26 个新符号。仅观测主符不同，原序列其余 50 件和复用引擎相同。定稿索引复算逐字节相同 | 重建同版可替换，或本次已重做隔离作者签名 |
| 公开归档 | Du.Abp、SignalR 10.6.0 和 OpenTelemetry 0.2.0 主包通过仓库验签及成员核对。前两件另有公开符号归档 | 观测符号已公开，或任一公开符号服务已实测可调试 |
| 公开联合消费 | 一个纯包入口同时直引以上三件，核 53 个还原包、2 条受控精确边和 6 个实际加载的 DLL | 三组独立安装、27 包公开全量、生产宿主兼容 |
| 本地候选消费 | 两轮独立冷验各 187 包、40 条受控精确边、27 个受控程序集自然实载和 9 个关键第三方 DLL | 新件已签后验收，或外部服务和多进程均通过 |
| 发行接续 | 用真实身份模拟前四件连续已验的假设，5–6 各回放八步。未决、中断、错序和修订均可阻断 | 正式账本已有此前缀，或第 5 件可发送 |

## 在发行仓根复跑

以下命令使用当前核验源码。普通克隆不含交接归档、原始回执和本机测试源。准备完整仓库、七个子模块及所需历史 Git 对象。实测 Python 3.14.7、Git、Ruby，消费及验签使用 macOS 27.2.1 Arm64、SDK 10.0.405、.NET 10.0.16。输入路径用实际绝对路径。所有摘要由独立交接固定，不把待验文件自算值当核准值。原件、私有路径和日志不随文档公开。

### 1. 离线核材料

`FINAL` 为[定稿目录](106-stable-publishing.md#定稿与离线复核)，`VERSIONS` 为同批版本表文件，`REVISION` 为独立观测修订目录。不得使用内置演练批 `--batch revised`。

```sh
export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL="" GIT_TERMINAL_PROMPT=0
python3 -E -S -B eng/release_readiness.py \
  --final "$FINAL" --revision "$REVISION" --versions "$VERSIONS"
```

核 `materialsVerified`、53 行 `items`、40 条 `controlledEdges` 及生产与执行指针。主符各有发行前置和实际 nuspec，制备图与消费者还原分开，复用引擎无本批制备图。独立修订只引用原位置。退出 0 仅表示材料通过，`consumerRestore` 仍为 `unchecked`。错批实测退出 1，查首个 `differences`，不采用部分结果。参数错误退出 2。

### 2. 离线复核公开证据

`EVIDENCE` 指向同一轮包含抓取、验签和配对原件的目录，`EVIDENCE_SHA` 对应其中的 `evidence.json`。该步骤复核已有原件，不联网重验当前信任。

```sh
python3 -E -S -B eng/observe_106.py review --evidence "$EVIDENCE" \
  --sha256 "$EVIDENCE_SHA" --final "$FINAL" --revision "$REVISION"
```

逐包看登记、Listed、主符各自 HTTP 结果及摘要，再核 `main.signature.state`、`symbols.pairing.state` 和 `origin`。退出 0 可同时存在 404、未知项或本地配对。缺下载不代表目标可写。错用抓取摘要复核验签回执会失败。

若需**另起联网观察**，先选父目录已存在、目标尚不存在的 `NEW_EVIDENCE`。第一步匿名 GET 并保存新原件。独立核准 `capture.json` 的 `CAPTURE_SHA` 后才做第二步。第二步会创建检查目录、编译检查器并在线验签。随后用本轮新目录和独立核准的 `evidence.json` 摘要执行上面的 review。中断保留原件，换新目录重来。

```sh
python3 -E -S -B eng/observe_106_fetch.py --output "$NEW_EVIDENCE"
```

```sh
python3 -E -S -B eng/observe_106.py inspect --evidence "$NEW_EVIDENCE" \
  --sha256 "$CAPTURE_SHA" --final "$FINAL" --revision "$REVISION"
```

本轮 02:46:33–02:48:38 UTC 通过发行仓登记的全球 CDN 请求 V3，符号经 V2 端点取件。26 组中另 23 组登记和主包、24 组符号返回 404。随后三主包均通过 NuGet 默认信任及在线吊销模式，核官方签名索引、所有者、仓库和时间戳链、内容摘要与除新增签名外全部成员。未独立抓取 CRL/OCSP 或另解时间戳令牌。三组均核调试标识、校验和、嵌源和 Source Link 映射，观测件配对来源为本地。未实测远程源码下载、符号服务调试、账户策略或在途请求。

### 3. 本地候选冷验与重放

按[纯包消费说明](../../eng/ready-106/README.md)准备修订锁对应的第三方平面源 `EXTERNAL`、三个固定测试驱动 `DRIVERS` 及全新输出路径 `WORK`。本地仅取修订观测主件，其余沿用定稿，含复用引擎 14.0.2。

```sh
python3 -E -S -B eng/consume_106_ready.py run --work "$WORK" \
  --final "$FINAL" --revision "$REVISION" --external "$EXTERNAL" --drivers "$DRIVERS"
```

原件复核保留工作目录原位置，传独立交接的 `report.json` 摘要 `REPORT_SHA`。

```sh
python3 -E -S -B eng/consume_106_ready.py replay --work "$WORK" \
  --revision "$REVISION" --sha256 "$REPORT_SHA"
```

两轮均核还原、编译、实际执行、缓存归档、运行资产、输出和进程实载。实测映射更新与 SQL 投影、清洗、后台作业插桩、日志、SignalR 消息、SQLite 事务及租户过滤。回环 OpenIddict 使用合成身份和临时密钥，PKCE 授权码、兑换与刷新返回 302/200/200。Redis 仅实调适配器，用字典替代 `IDatabase`，未验服务或 TTL。LDAP 只核设置，邮件只核内存转换，SqlSugar 只核映射属性。未验生产数据库、实际业务宿主、双进程及其他平台。

## 公开联合消费的复核边界

本轮另用独立空缓存和仅配置 `https://api.nuget.org/v3/index.json` 的 `net10.0` 消费者，精确直引三件及测试驱动 Hangfire.InMemory 1.0.0。三份缓存主包与独立验签归档逐字节相同。直接探测服务索引曾得到转向 `nuget.azure.cn` 的 302，未跟踪还原器内部每次跳转，不能据配置推断流量仅经全球节点。

复核时对照两个扩展各自到 Du.Abp [10.6.0] 的边。还原图 53 包，运行清单 51 包。差额 System.ComponentModel.Annotations 5.0.0 与 System.Security.Cryptography.Pkcs 10.0.15 由共享框架提供，本进程未加载。三件受控 DLL 与三个作业相关 DLL 均核实际加载路径、上下文和摘要。实测模块启动、注入、工作单元、租户切换、两次 WebSocket 握手与消息往返，主动断开后重连，未测自动故障重试。真实 Hangfire 作业通过回环 OTLP 收到一次跨度，未导出参数标记。

联合消费者仅有本轮实测记录，仓内未提供该样例的一键重跑入口。上面的 `run` 只跑本地组合，`review` 只复核公开实物。后续按[发行准备清单](106-next-release-preparation.md)补缺件和整线消费。无原意向的已公开件见[接续设计](../../openspec/changes/archive/2026-12-26-enable-106-release-continuation/design.md)，原 13–14 禁止发送或替换附件。工具不改变[正式单件放行规则](106-stable-publishing.md)。
