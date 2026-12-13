# P4c Zero 三种 Aspire 模式复验

2026-12-13 上海，沿用 [P4a](zero-integration.md) 主仓 `bd0fea6c`、经典 gitlink 与检出 `d557e857`、私有模板 `aec35f3b`、AbpCore `8b8cef1b`。macOS arm64，SDK 11.0.100，net10.0，Aspire 17.0.0，本机 SQL Server 2022 Developer（amd64）和 Redis 7.4-alpine（arm64）。全新开发实例和两个隔离实例分别使用合成数据。

| 模式 | AppHost PID | Web.Host PID | 回环 API 端口 | 回执 |
|---|---:|---:|---:|---|
| 开发 Source | 35770 | 38187 | 48371 | dev.log |
| 隔离 Source | 43531 | 49402 | 23582 | src.log |
| 隔离 Du | 54863 | 57809 | 26611 | du.log |

- 在私有模板根执行 `dotnet build AbpZeroTemplate.slnx -c Debug -m:1 -nr:false`，退出 0，24 个警告。随后执行 `bash ../runs/zero-aspire/P4c106/start.sh dev src du`，由 `validation/aspire/check.py` 按 http 配置逐轮直启 Debug AppHost。三次首次均退出 0。Du 错摘要、错目录负例各按预期退出 2，三轮均拒绝错误宿主 PID。
- 复用 `ObsP5b/rider-child` 的 21 包发布物，运行前后用 `shasum -a256 -c delivery.sha256` 核对 28 件，模板 `AbpZeroTemplate.AppHost/du.py` 以原 `seal.log` 末行复核目录指纹，均退出 0。双入口 `verify-zero.py --loaded` 退出 0，Web.Host 与 Migrator（PID 57451）实装 33、21 项，还原图分别 221、115 包。该批仅供本机验证，独立于 10.6 十一包。
- 三轮 db-init 和 Migrator 均退出 0，53 项迁移逐条相符。核对 PID、监听、目录、容器标签、端口、数据库 GUID 与 SQL 会话，Redis 库 4 直接读回 123。健康、Swagger、匿名会话、匿名查询、登录、租户会话、授权查询依次为 200、200、200、401、200、200、200，返回用户与本轮 SQL 记录一致。
- 回环 Dashboard 匿名访问跳转登录。通过 `aspire export` 与浏览器核对本轮 web-host，日志和追踪实例均匹配。每轮成功登录与授权查询各有唯一完成事件，TraceId、SpanId 与服务端跨度一致，分别有 14、13 个 SQL 直接子跨度。System.Runtime 可见时无业务序列，七步后请求数和耗时样本均为 5，再单独轮询健康四次仍均为 5。

主仓私有目录 `.private/runs/zero-aspire/P4c106/` 留存脚本、脱敏日志、退出码、实装清单及 `audit`、`end`。目录内 `python3 -B audit.py dev src du` 和 `python3 -B end.py` 均退出 0。逐轮确认 AppHost、Web.Host 退出、端口释放、容器与卷及实例目录移除，开发卷删除前核对所有权。原 10 个运行容器仍在运行。重跑须换新证据目录。

本轮未操作 IDE。模板相对 `1c24e41b` 仅改源码锁和说明，经典仓两模块相对 `161aa6d1` 无差异。Rider 自动调试与断点仅沿用[历史验收](../archive/2026-12-12-integrate-framework-observability-modules/receipt.md#p6-第二次返修后复验)。独立发布和恢复见 [P4b](zero-runtime.md)。
