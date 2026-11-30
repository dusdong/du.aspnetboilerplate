# R5 Angular 19 实时通知与断线恢复

## 验收组合

| 输入 | 固定值 |
| --- | --- |
| 主仓及模板 gitlink | 主仓 `9b769e39da8c9c8ae8e1c035d38d7e3b5e2ad246`，免费模板 `870828ac916c8a7e56e320777a904232f9d64aca` |
| 模板源码与公开锁 | Git 树 `f3b8451b1f0084c37543a810c5ac2f2ab420ff07`，Angular `19.2.1`，`abp-ng2-module 12.1.0`，`abp-web-resources 6.1.0`，`@microsoft/signalr 8.0.7` |
| 前端构建 | macOS ARM64，Node.js `22.22.0`，Yarn Classic `1.22.22`，公开锁 production |
| 浏览器 | macOS ARM64 Chrome for Testing `158.0.8127.88`，无头模式，独立上下文及单页 |
| 后端 | 公开 R5 `v10.5.2` 的 Host 与 Migrator，共享运行时 `10.0.15`，同机 SQL Server Developer `16.0.4236.2` 专用容器与库 |
| 实测传输与用户 | WebSocket，Default 租户 ID `1`，有效用户 ID `2` |

前端固定树、完整 production 文件清单及已安装公开包逐次重验。Chrome 实际加载 `abp.signalr-client.js`，并以额外的 HTTP 读取核对 `abp.signalr.js`。两份实收脚本须与 production 和公开包内文件逐字节相同。R5 Host/Migrator 实装与程序集按公开准备报告核对。[固定公开后端准备](r5-template-user-role-update-plan.md#复跑公开模板准备) · [公开前端复跑](r5-angular19-user-dialog-lifecycle.md#复跑重名后取消)

## 现场结果

2026-11-30，固定公开组合通过 REALTIME-01 的三个场景。production 的 1,193 个文件逐项一致，清单摘要为 `29548975f05bc9bb8b68a69b6d46fd39cba33618a183ba1ea0ec27db1afbbacd`。两个脚本均实收 HTTP 200。专用库读数、登录 Session、浏览器连接和 Host 在线登记指向同一 Default 租户账号。

| 相对观测起点 | 正式回执 |
| --- | --- |
| 68 ms | 第一条提示可见。真实 `IRealTimeNotifier` 发送、Host 出站帧、`abp.notifications.received` 和可见提示按正文及通知 ID 对应 |
| 86–339 ms | 回环转发器短断 WebSocket。原 HubConnection 在约 87 ms 触发 `onreconnecting` |
| 771 ms | 原 HubConnection 触发 `onreconnected`。同一 Host 读回新的连接 ID，租户及用户不变。期间整页导航、再次登录及模板首次建连事件均为零 |
| 924 ms | 第二条通过新 WebSocket 送达。到 4,124 ms 的关页前最后采样，每个标记均有一次 Host 发送、一次出站帧、一次页面通知事件及一次可见提示 |
| 4,118–4,159 ms | 关页前只剩新登记。关闭唯一页面后约 30 ms，在同一存活 Host 中读回空登记 |

正式回执为验收机的 `.git/r5-realtime-reconnect/field/actual/report.json`，SHA-256 为 `c284c62c46ef58f35400867f50fe884f2b3bcbb52643274edbb70795d504973a`。同版入口重新启动独立环境并通过，复验回执为 `.git/r5-realtime-reconnect/field/recheck/report.json`，SHA-256 为 `0438d55cf5b295ec7bacdd97aa8e5365f94c64149a2fac493531a60af2e4f2da`。两次现场均退出 `0`。Chrome 已退出，Host 与 Migrator 均退出 `0`，专用 SQL 容器、卷及 Host、前端、转发、SQL 环回端口均已释放。Host 观测钩子构建有一条序列化引用版本的 MSBuild 警告，运行时读回使用已核验的 R5 实装。

首次运行的 Chrome 调试协议文本回执丢失旧版 SignalR 资产的 BOM，现场入口改用页面上的 `ArrayBuffer` 核对原字节。后续报告记录了模板的桌面推送权限拒绝，验收范围为 Chrome 页面内的站内通知和 WebSocket。一次启动阶段等待超时已有失败回执。维护工具定向 9/9，Python 全套 309/309（其中 CONF-01 49/49）。

## 交付与 CI 回执

2026-11-30，主仓 `main` 交付 `b91c7ff`，提交树为复审候选 `389c6ccdd19c3f16dca9891eddcedc753522eba2`，模板 gitlink 为 `870828ac`。五项任务归档，一条需求与三个场景逐字进入稳定规范。归档时全仓严格校验 16/16（15 份稳定规范、1 项活动变更），历史归档 45/45。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/b91c7ffec61119b6ac2de3fb6e0c60e5fe967f36) · [归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-realtime-reconnect/tasks.md)

三项 GitHub Actions 均实际检出 `b91c7ff`，首次运行通过。

| 作业 | 实际执行 |
| --- | --- |
| [维护工具 Python](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46359304199/job/141650601177) | 全套 309/309，包含 CONF-01 49/49 和 REALTIME-01 9/9，零跳过 |
| [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46359304308/job/141650601238) | 54/54，零跳过 |
| [R0 完整回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46359304149/job/141650601249) | Python 17/17；三套 .NET 合计 1,313 通过、零失败、两项历史跳过 |

Chrome、Host 和 SQL 结果来自上文的正式运行与独立复验。两份报告各列出的九项源码摘要均与交付提交中的文件一致，使用交付版判定器重放均通过。

## 复跑

从主仓 Git 工作树根目录运行。按[编辑现场准备](r5-angular19-user-dialog-lifecycle.md#复跑编辑用户现场)准备固定的 Chrome、Node、Yarn、Playwright、pymssql、两份公开 npm 归档和 R5 后端。先按[模板 production 准备步骤](r5-angular19-user-dialog-lifecycle.md#复跑重名后取消)生成同一模板树的前端构建和报告。已有准备目录时可复用其完整产物与独立登记的摘要。以下变量分别指向前端报告、其 SHA-256、R5 后端准备目录、其报告的 SHA-256、Chrome 可执行文件及已存在的独立工作目录。本机 Docker 需要已准备的固定 SQL Server 镜像以及两个空闲环回端口。

```bash
python -B eng/r5_angular_realtime_reconnect.py \
  --prepared "$PREPARED" --report-sha256 "$BACKEND_SHA" \
  --candidate-report "$FRONTEND_REPORT" --candidate-report-sha256 "$FRONTEND_SHA" \
  --chrome "$CHROME" --host-port 52981 --frontend-port 52982 \
  --output "$WORK/realtime-01"
```

现场运行会新建输出目录。成功时退出 `0`。查看 `report.json` 的 `sides.r5.realtime`，按 `initial`、`firstDelivery`、`outage`、`rejoined`、`secondDelivery`、`closing`、`final`、`released` 核对证据。回环转发器另取一个临时端口，只切断该页的现有 WebSocket，并短暂阻挡该路径的升级请求。原页面的 HubConnection 始终由固定模板控制。专用 Host 使用私有本地指令目录，在真实在线管理器中读回登记并调用已配置的 SignalR 通知器。报告按批次哈希连接 ID，保留可比对的发送 ID、正文标记、Session 身份和时序。

```bash
python3 -E -S -B -m unittest discover -s eng/tests -p 'test_r5_angular_realtime_reconnect.py' -v
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
openspec-cn validate --all --strict --no-interactive
```

模拟回执覆盖租户及用户不符、页面或 HubConnection 更换、自动重连时序不符、漏送、第二条提示首次可见后的迟到重复，以及关页前后登记残留。实际链路以本轮报告为准。[归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-realtime-reconnect/tasks.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-公开依赖模板能在实时连接恢复后继续接收租户用户通知)
