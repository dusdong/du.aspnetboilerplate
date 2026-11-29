# R5 Angular 19 用户弹窗验收

UI-01 在全公开及本地双包两套冻结前端中，通过真实 Users 页面创建本侧专用普通用户，先取消删除，再确认删除。两侧各用一个全新 Chrome 上下文，共用公开 R5 Web.Host 和标准 Migrator 准备的专用 SQL Server 新库。[兼容矩阵](../compatibility/angular-ecosystem.md#72-首轮验收用例)

## 2026-11-29 本地实测

正式运行 `1177fda999129e3c` 双侧通过，入口退出 `0`。固定模板 `2e953687`、Angular `19.2.1`、`abp-ng2-module 12.1.0` 与 `abp-web-resources 6.1.0` 的两套 production 各核验 1193 个文件。双包侧两份 tarball 均匹配封存原件，两侧各有 36 次实际脚本回执与本侧清单匹配。实跑使用 macOS ARM64、Chrome for Testing `158.0.8127.88`、Python `3.14.7`、Playwright `1.59.0`、pymssql `2.3.13`、公开 R5 `v10.5.2` 和 SQL Server Developer `16.0.4236.2`。专用库执行 30 项标准迁移，两个 Chrome 上下文标识不同，各自的登录 Session 均对应 SQL 中的 `Default` 租户 ID `1` 和 `admin` 用户 ID `2`。[固定输入身份](r5-angular19-anonymous-bootstrap.md#固定输入与共享环境)

| Chrome 上下文 | 本侧新用户 ID | 创建与删除实发次数 | 列表响应、可见行数和分页器总数 | SQL 终态 |
| --- | --- | --- | --- | --- |
| 全公开冻结前端 | 3 | 1 次 POST，Yes 前 0 次 DELETE，Yes 后 1 次 DELETE | 0、1、1、0 | ID 3 同行软删除 |
| 本地双包冻结前端 | 4 | 1 次 POST，Yes 前 0 次 DELETE，Yes 后 1 次 DELETE | 0、1、1、0 | ID 4 同行软删除 |

两侧均核对空表单的保存禁用和取消可用、填妥后的两个按钮可用，以及原创建请求待完成时两个按钮均禁用。各侧的创建及删除均获得 HTTP 200 成功业务回执，创建后看到 `Saved successfully`。两次确认框均显示 `Are you sure?`、包含本侧全名的警告及可操作的 `Cancel` 和 `Yes`。取消到再次开框没有删除成功通知，重新筛选与 SQL 均保留原用户。确认后看到 `Successfully deleted`，列表自动刷新，两侧 SQL 原行的 `IsDeleted` 均为 1，管理员仍有效。

现场原件位于验收机主仓的 `.git/plan-r5-angular19-user-dialog-lifecycle/implementation/formal-07/`，`report.json` 的 SHA-256 为 `cac9bbc8c3e20765d3b18e67192fc3b1438f7a57ba7b7115d066666e651f3fa6`。早期 `formal-02` 公开侧打开弹窗后读到空表单的 Save 和 Cancel 均可用，当次没有登记弹窗或表单已就绪的证据。后续旧入口曾等待按钮变为预期状态。第七轮在弹窗显示、打开动画结束和六个 Angular 必填控件完成注册后，仅用同一次 DOM 读取取样，记录空表单和已处理的有效输入，以及待完成阶段暂停的实际创建请求 ID。两侧的已就绪空表单均为 Save 禁用、Cancel 可用。

两侧 Chrome 上下文、Chrome、静态服务、Host 和 Migrator 已关闭，专用 SQL 容器及卷已移除，四个端口已释放，临时服务目录已清理。此前运行的原件也已保留。实测范围为所列固定组合及本轮的 Users 普通用户路径。

## 从普通克隆复跑

从主仓根目录初始化模板子模块。准备公开及本地双包冻结 production、两份封存 tarball、同次构建读回记录、公开 R5 Web.Host 和 Migrator，以及独立登记的准备报告 SHA-256。使用 macOS ARM64、可导入 `playwright` 和 `pymssql` 的 Python、已校验的 Chrome for Testing `158.0.8127.88` 和登记的 SQL Server Docker 镜像。[输入及环境准备](r5-angular19-anonymous-bootstrap.md#从普通克隆复跑) · [Chrome for Testing](r5-angular19-anonymous-bootstrap.md#复跑-conf-01) · [本地双包复验](r5-angular19-package-pair.md#从普通克隆复跑)

下例的三个端口须为空闲环回端口，输出子目录须尚不存在。

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-ui01.XXXXXXXX")"
python -B eng/r5_angular_user_dialog_lifecycle.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --chrome "$CHROME" --host-port 52721 --public-port 52722 --pair-port 52723 \
  --output "$WORK/formal"
```

入口从固定模板读取新库的登录种子，创建表单使用随机口令。它在 SQL 预读两侧的用户名和邮箱，核对实际 Host 连接和登录 Session，再运行各侧页面。Chrome 从实际发起事件计数，允许的创建请求在读取两按钮禁用后原样放行。确认删除仅允许本侧已与 SQL 核对的新用户 ID。报告记录请求 ID、响应状态、新出现的可见通知和各阶段 SQL 读回，口令、认证内容及 Cookie 值不留存。检查 `report.json` 的逐侧状态、当前阶段、比较结果和资源终态。

## GitHub 实施回执

实现提交 `2759e6e56efd5aa1584454b71eb5d81180e55e4b` 推送到 GitHub `main`。三个作业都按该提交检出并通过。[实施提交](https://github.com/dusdong/du.aspnetboilerplate/commit/2759e6e56efd5aa1584454b71eb5d81180e55e4b)

| 工作流 | 实际检查 | 回执 |
| --- | --- | --- |
| 维护工具 Python 回归 | Python `3.12.10`，CONF-01 49/49，全套 254/254，含 UI-01 28 项，退出 `0` | [运行 46247406786](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46247406786) |
| R5 匿名回归 | Python `3.12.10`，BOOT-01 17 项，TENANT-01 22 项，LANG-01 15 项，共 54/54，退出 `0` | [运行 46247406720](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46247406720) |
| R0 基线复验 | Python 定向 17/17，R0 完整复验通过并上传 `verify-r0-1`（ID `15303989654`） | [运行 46247406749](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46247406749) |

UI-01 双侧 Chrome、公开 R5 Host 和 SQL Server 专用库的观察来自本地正式运行。归档保留五项已完成任务，并把一条要求及五个场景同步到稳定规范。[归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-user-dialog-lifecycle/tasks.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照验收创建用户与确认删除的页面反馈)

## 回归

Python `3.12.14` 通过 UI-01 定向 28 项、PROXY-01 定向 25 项、R5 匿名回归 54 项、CONF-01 定向 49 项及主仓全套 254 项。独立 Chrome 夹具模拟空表单已就绪时 Save 可用、随后才禁用。新取样立即失败并保存首次状态，旧等待方式则会通过。其余定向反例覆盖已存在的目标、时序不符、待完成取样绑定错请求、一败一成的重复写请求、错误用户 ID 或 SQL 租户、旧提示、旧列表请求、旧分页器、缺少实际业务回执和共享 Chrome 上下文。

主仓 Python 3.12 回归使用标准库。从主仓根目录执行以下命令，现场独占环境仅用于上一节的双侧实跑。

```sh
python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_user_dialog_lifecycle.py -v
python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_service_proxies.py -v
python3 -E -S -B eng/tests/run_verify_r5_anonymous_tests.py
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
openspec-cn validate --all --strict --no-interactive
```
