# 10.6 整线纯包消费

从发行仓根运行。[定稿](../../docs/maintenance/106-final-materials.md)与[独立观测修订](../../docs/maintenance/106-open-telemetry-revision-batch.md)共用 Du.AutoMapper 14.0.2。`run`、`replay` 只验本地候选。`public` 仅用于 [G6](../../docs/maintenance/106-stable-guide.md#g6-整线消费与升级证据)，只读接收公开结果。三者均不签包、推包、写入进度或决定上线。

## 输入和运行

`FINAL` 和 `REVISION` 分别是两份完整交接目录。工具按登记的独立摘要调用原接收器，仅从修订取观测主包。`EXTERNAL` 为修订清单中 `inputs.external` 的平面源。`DRIVERS` 另备工具 [TEST_INPUTS](../consume_106_ready.py) 固定的三个小写文件名的主包，分别为 Hangfire.InMemory 1.0.0、Microsoft.EntityFrameworkCore.Sqlite 与 Microsoft.EntityFrameworkCore.Sqlite.Core 10.0.16。仅探针使用这些测试依赖，原锁不变。

`WORK` 指向全新目录，父目录须存在。每次重跑换新目录，保留首败。运行所需为 Python 3.11 以上、SDK 10.0.405、对应 ASP.NET Core 共享运行时和回环临时端口。已实测 macOS Arm64。

```sh
export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL="" GIT_TERMINAL_PROMPT=0
python3 -E -S -B eng/consume_106_ready.py run --work "$WORK" \
  --final "$FINAL" --revision "$REVISION" --external "$EXTERNAL" --drivers "$DRIVERS"
```

命令输出 `report.json` 的 SHA-256。交接时通过独立渠道固定该摘要。保留工作目录中的原始命令、日志、还原图、可执行入口、进程回执和归档。它们含本机路径，请勿公开提交。可单独交接无本机路径的报告。复验原件用已核的独立摘要 `REPORT_SHA`，保持工作目录的绝对位置不变。

```sh
python3 -E -S -B eng/consume_106_ready.py replay --work "$WORK" \
  --revision "$REVISION" --sha256 "$REPORT_SHA"
LOCAL106_REPORT="$WORK/report.json" LOCAL106_REVISION="$REVISION" LOCAL106_SHA256="$REPORT_SHA" \
  python3 -E -S -B -m unittest eng.tests.test_consume_106_ready
```

调用方可用 `verify_report(path, expected_sha256, rows)` 核对已固定的报告。传入 `Path`、独立固定的摘要以及调用方已核验的修订清单 `packages`。报告校验依赖独立摘要，不证明原件仍在。原件复验须使用 `replay`。禁止根据待验报告自行算出摘要作为批准依据。

## 公开源整线消费

沿用上面的 SDK、运行时、全新 `WORK`、`FINAL` 和 `REVISION`。`VERSIONS` 为本批原冻结版本文件。维护端提供[范围报告](../release_scope.py)原始 JSON `REPORT`，逐项核验实物、同版符号和复用依据，独立固定原始字节摘要 `SCOPE_SHA`。不要用计划、说明草案或隔离回执替代。验证端不传上传凭据。

```sh
python3 -ESB eng/consume_106_ready.py public --work "$WORK" \
  --final "$FINAL" --revision "$REVISION" --versions "$VERSIONS" \
  --report "$REPORT" --sha256 "$SCOPE_SHA"
```

本次正式报告以 `waivedSymbol14` 绑定获准的独立修订符号摘要。保留 53 个冻结位置及第 14 位原始未决行，只豁免该符号，核齐含复用引擎的 27 个签后主包和 25 个符号包。缺行、错绑、冲突或其余未验件均在创建目录及还原前停止。未带豁免的报告仍须核齐 53 件。齐备后仅从 nuget.org 空缓存还原。构建前核 27 个签后下载值、第三方与探针锁以及实际 187 包依赖图。对照原图时仅在内存中换算来源和签前值。报告 `public-consumption-106/v1` 保留真实来源、签后摘要及 `inputs.scopeSha256`。保留命令、日志、缓存、输出、运行回执及 `report.json`，核对下列结果与限制后，用命令输出的报告摘要交接 `consumer`。复验另开空目录，`replay` 只收本地报告。

## 结果解释

- `steps` 分列 SDK、空缓存还原、Release 编译、执行及日志摘要。`graph` 含 187 个实际包及各自归档摘要、来源和依赖。使用独立制包锁、测试依赖及本组合实测图摘要核对。受控精确边 40 条。复用引擎的 Microsoft.Extensions.Options 裁剪另由原工具检查。
- `packages` 对应 27 个受控归档。原件复验逐包核缓存和源归档、编译及运行资产、输出、实载上下文与 SHA-256，拒绝工程替代、重复提供和补载代替自然加载。`probes` 为关键第三方运行 DLL 摘要。程序集自然加载只说明加载方式。
- `behavior` 保留[原探针](../signed-106/Probe.cs)的排序分页、异常、清洗、映射、SQL 投影及单次 Hangfire 跨度与参数隔离。扩展在补载前执行，验证 ABP 启动、注入、工作单元完成、HTTP 工作单元中间件、Serilog 请求完成回调与 Log4Net 文件、两次真实 SignalR 握手和消息往返、Hangfire 适配器调度。重连为断开后新建连接，未测自动重试。
- SQLite 内存库验证提交、软删除过滤和回滚。Zero 两个租户使用同名用户和不同权限记录，核查询隔离。未验证权限管理器或生产数据库。授权码、PKCE、兑换和刷新在回环服务以合成身份和内存临时密钥执行，使用 ABP 声明处理器及独立 OpenIddict EF 存储。ABP OpenIddict 数据模型另验写读。无外部登录。
- Redis 适配器和序列化实际调用，`IDatabase` 由进程内字典替代，仅验证读写和主动移除。LDAP 仅核设置，邮件仅内存转换，SqlSugar 仅验证映射属性。扩展另核舍入、用户设置、日期绑定及日志异常。未验证外部服务、双进程和实际业务宿主。
