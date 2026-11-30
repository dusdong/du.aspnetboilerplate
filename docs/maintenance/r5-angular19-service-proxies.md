# R5 Angular 19 服务代理重新生成验收

PROXY-01 比较固定免费模板提交中的代理与当轮公开 R5 Web.Host 实际生成的代理。两侧使用相同公开 npm 依赖，在同一专用 SQL Server 测试库上走模板的租户选择、登录和 Users 查询。[兼容矩阵](../compatibility/angular-ecosystem.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-消费者可从公开-r5-host-重新生成并使用服务代理) · [OpenSpec 归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-regenerated-service-proxies/tasks.md)

## 2026-11-29 本地实测

固定模板 `2e953687`、Angular `19.2.1`、公开 `abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0` 在 macOS ARM64 双侧通过。两侧共用已核验的公开 R5 `v10.5.2` Web.Host 和 SQL Server Developer `16.0.4236.2` 专用新库。Migrator 执行 30 项模板迁移，SQL 只读核对 `Default` 的租户 ID 为 `1`、唯一有效管理员 `admin` 的用户 ID 为 `2`，并确认两次筛选的独立预期。[公开 R5 包身份](r5-public-install.md)

Web.Host 返回 OpenAPI `3.0.4`，包含租户选择、认证、Session 和 Users 列表的四条路径及方法。原始 Swagger 的 SHA-256 为 `24421f14db98a0c5d7bfac638e2e09779be64563171f97ef0177931bd41c8e01`。冻结锁安装的 NSwag `14.2.0` 实际使用 .NET 和 ASP.NET Core `8.0.22`。从空缺的目标生成 `126504` 字节，退出 `0`。生成件与 Git 原代理逐字节一致，SHA-256 均为 `fb822ea0ee9cf688b393b983c0a745b9bb5a0d636ae0cdef0ea884d248658fe4`。代理导出、DTO 和签名均一致。

| 独立 Chrome 上下文 | 生产构建 | 实收应用 JS | 零命中 | 搜索 `admin` |
| --- | --- | --- | --- | --- |
| 原代理，端口 `52622` | 164 个输入路径与 Git 树零差异，1193 个产物 | 36 次回执、15 个脚本路径，含进入 Users 时新加载的两个脚本 | HTTP 总数 0，页面零条数据行，分页器 `Total: 0` | HTTP 总数 1，ID `2`，页面唯一 `admin` 行，分页器 `Total: 1` |
| 新代理，端口 `52623` | 164 个输入路径与 Git 树零差异，1193 个产物 | 36 次回执、15 个脚本路径，含进入 Users 时新加载的两个脚本 | HTTP 总数 0，页面零条数据行，分页器 `Total: 0` | HTTP 总数 1，ID `2`，页面唯一 `admin` 行，分页器 `Total: 1` |

Chrome for Testing `158.0.8127.88` 分别从两侧的静态服务实收应用。原始 production 清单相同，构建后的服务清单分别登记本侧环回配置。首跑对照侧已通过，Swagger 校验错误地强制要求可选的 `operationId`，导致候选停在生成前。修正后允许实际文档省略该字段，同时继续核对四条路径及方法。正式复跑和对正式报告的只读复核均退出 `0`。

现场原件在主仓 Git 元数据证据目录 `.git/plan-r5-angular19-regenerated-service-proxies/implementation/formal-02/`，报告 SHA-256 为 `729563916b3fb2df5f1e9460ed19c8b62f41f2a9ded350ba7a59f19f8b18fb53`。两侧私密上下文、Chrome、Web.Host、Migrator 已关闭，专用 SQL 容器已移除，三个服务端口和 SQL 环回端口已释放。本结论覆盖所列公开包组合和 macOS ARM64 Chrome 的租户用户查询。

## 从普通克隆复跑

在主仓根目录初始化模板子模块。按公开模板准备流程获取 Web.Host、Migrator 和独立登记的准备报告 SHA-256。准备本机 Docker 和固定 SQL Server 镜像，以及可导入 `playwright`、`pymssql` 的 Python 环境。Chrome 使用 CONF-01 已校验的 macOS ARM64 Chrome for Testing `158.0.8127.88`。[公开模板准备](r5-template-user-role-update-plan.md#复跑公开模板准备) · [Chrome for Testing 准备](r5-angular19-anonymous-bootstrap.md#复跑-conf-01) · [SQL Server 镜像](r5-template-user-role-update.md#复跑与回读)

将 `NODE` 指向 macOS ARM64 Node.js `22.22.0`，`YARN` 指向 Yarn Classic `1.22.22` 的 `yarn.js`，`NSWAG_DOTNET` 指向装有 .NET 和 ASP.NET Core `8.0.22` 共享运行时的隔离宿主。后端继续使用准备报告中的 .NET SDK `10.0.404` 及其 `10.0.15` 共享运行时。NSwag `14.2.0` 的 npm launcher 在这个环境选用包内 `Net80` CLI，入口直接用所选 .NET 宿主运行同一个 CLI，并登记运行时跟踪。[公开前端工具链](r5-public-angular-rebuild.md#准备和离线核验) · [.NET 8 官方发行记录](https://builds.dotnet.microsoft.com/dotnet/release-metadata/8.0/releases.json)

从同一个 shell 指定三个空闲环回端口及尚不存在的输出目录。

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-proxy01.XXXXXXXX")"
python -B eng/r5_angular_service_proxies.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --chrome "$CHROME" --node "$NODE" --yarn "$YARN" --nswag-dotnet "$NSWAG_DOTNET" \
  --host-port 52621 --control-port 52622 --generated-port 52623 \
  --output "$WORK/formal"
```

入口从固定 Git 对象分别导出两份构建源码。每份冻结安装使用独立的 `node_modules`，共用本轮 Yarn 下载缓存。构建前逐路径比较完整源码和构建配置。运行时从网络回执实读应用脚本，每一项都与本侧 production 清单核对服务来源、路径及实收摘要。Users 分页器的读数直接来自可见页面。以 `report.json` 的退出码、阶段和清理读回判断当轮结果。

## GitHub 实施回执

实现提交 `792e24cea21787264dd59fe9d218232a11fc9988` 推送至 `main` 后，以下三个作业均按该 SHA 检出并通过。

| 工作流 | 实际检查 | 回执 |
| --- | --- | --- |
| 维护工具 Python 回归 | Python `3.12.10`，CONF-01 定向 49/49 和全套 226/226，退出 `0` | [运行 46235430000](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46235430000) |
| R5 匿名回归 | Python `3.12.10`，BOOT-01 17 项、TENANT-01 22 项、LANG-01 15 项，共 54/54，退出 `0` | [运行 46235429963](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46235429963) |
| R0 基线复验 | Python 定向 17/17、完整 R0 复验与证据上传均成功，产物 `verify-r0-1`（ID `15300410160`） | [运行 46235430002](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46235430002) |

本页的两侧 Chrome 和专用 SQL Server 结果来自本地正式验收。

## 归档提交复核

2026-11-29，归档提交 `996a6806308c7a40d0d291ab898358916633d39a` 已进入 GitHub `main`。归档增量中的一项要求、五个场景与稳定规范逐字一致，五项任务全部完成。归档作业 `verify-maintenance-python` 的推送 SHA 与实际检出一致，Python `3.12.10` 实际执行 CONF-01 **49/49**、全套 **226/226**，均零失败、错误和跳过，作业退出 `0`。以同一提交的干净浅克隆在本地复跑，PROXY-01 定向 **25/25**、CONF-01 **49/49**、全套 **226/226**；两个定向范围均包含在全套内。[归档 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46235899301) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46235899301/job/141261755339) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-regenerated-service-proxies/tasks.md)

`formal-01` 退出 `1`，对照侧通过，候选侧停在 Swagger 校验。`formal-02` 是双侧通过的正式报告；本次对原件重新执行只读复核，退出 `0`。两次运行的资源回执均确认无遗留专用卷；复审时两个专用容器及临时工作目录均已移除，所列服务和 SQL 端口均无监听。

## 回归命令

本轮在 Python 3.12 通过 PROXY-01 定向 25 项、R5 匿名回归 54 项、维护工具入口的 CONF-01 定向 49 项及全套 226 项。定向用例覆盖错误 Swagger、无新产物、构建输入偏离、入口正确但 Users 按需脚本来源或内容错配、错误用户 ID、陈旧页面行和 HTTP 与数据行正确时的分页器错误。

从主仓根目录使用 Python 3.12 运行。

```sh
python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_service_proxies.py -v
python3 -E -S -B eng/tests/run_verify_r5_anonymous_tests.py
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
openspec-cn validate --all --strict --no-interactive
```
