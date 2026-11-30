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

## 归档复核

2026-11-29 回读 GitHub，`main` 与本地 `HEAD` 均指向归档提交 `bbd5cb2`，父提交为 `2759e6e`。归档作业在该提交上执行 CONF-01 49/49、维护工具全套 254/254，其中含 UI-01 28 项，零失败、零错误、零跳过。在归档提交的临时干净克隆中，Python `3.12.14` 独立复跑 UI-01 28/28、CONF-01 49/49 和全套 254/254。归档增量中的一项要求和五个场景与稳定规范逐字一致，五项任务均已完成。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/bbd5cb2d1bb48a45b6d72218c277be7ac0d19644) · [归档 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46247694899)

现场复核沿用第七轮正式实跑。报告与上文登记的 SHA-256 相符，两个验收入口文件也匹配该轮摘要。Chrome 反例在空表单就绪时首次读到 Save 可用，当场判失败；随后按钮禁用时，旧等待方式会通过。七轮清理记录均登记了专用容器、卷和端口的释放结果。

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

## ERROR-01 重名后的表单恢复

两份 Angular `19.2.1` 冻结前端各用一个独立的 macOS ARM64 Chrome for Testing `158.0.8127.88` 上下文，共用公开 `v10.5.2` Web.Host 及本轮专用 SQL Server 新库。实际会话均为该库的 `Default` 管理员。四个本轮目标在 SQL 预读中均不存在，用户名与邮箱分别互异。前端、公开 Host、封存归档和运行期脚本的摘要随报告保存。[固定输入](r5-angular19-anonymous-bootstrap.md#固定输入与共享环境) · [ERROR-01 规范](../../openspec/changes/validate-r5-angular19-user-error-recovery/specs/template-maintenance-package-consumption/spec.md)

| 验收点 | 全公开冻结前端 | 本地双包冻结前端 |
| --- | --- | --- |
| 创建请求与错误提示 | 三次真实保存及 Create POST，依次 HTTP 200、500、200。500 回包为 ABP 重名业务失败，实际可见标题与锁定英语字典及本侧对照用户名一致。 | 同左 |
| 关闭错误后的首次独立就绪采样 | 原文档、原节点及全部输入保留。表单可见、动画结束且有效，Save 和 Cancel 仍禁用，静置 750 ms 后仍禁用。 | 同左 |
| 仅改用户名后的继续操作 | 两按钮变为可用。重试载荷只改 `userName`，出现新的保存成功提示。新列表响应 ID、可见用户名、全名、邮箱及分页器 `Total: 1` 与 SQL 一致。 | 同左 |
| 该租户的完整用户 ID 集合 | 对照成功后和重名后都是 `[2, 3]`，改名成功变为 `[2, 3, 4]`。 | 对照成功后和重名后都是 `[2, 3, 4, 5]`，改名成功变为 `[2, 3, 4, 5, 6]`。 |
| 独立受控 Angular 夹具 | JSON 和 Blob 各收到一次错误、零成功，同保留真实 HTTP 500、Content-Type 和 ABP 业务内容。JSON 对象无提示，真实 Blob 恰一次可见提示。 | 同左 |

两侧处理冲突期间均无保存成功通知、重载或重定向。重试后原对照行和种子管理员仍有效。**真实页面的 ERROR-01 验收未通过。** 仅改用户名后保存证明用户能绕过暂时禁用状态，关闭错误后的首次就绪采样仍触发失败。原冻结模板 `2e953687` 使用 zoneless 变更检测，创建错误回调直接修改 `saving`，页脚以该字段作为禁用条件。结合输入事件后的读回，现有证据指向错误回调后的视图更新。此轮在固定原件上定位行为。[旧模板应用注册](https://github.com/dusdong/module-zero-core-template/blob/2e9536872673a7ff1986a19e798c51684d16afe5/angular/src/main.ts#L49-L51) · [旧模板创建弹窗错误回调](https://github.com/dusdong/module-zero-core-template/blob/2e9536872673a7ff1986a19e798c51684d16afe5/angular/src/app/users/create-user/create-user-dialog.component.ts#L100-L109) · [旧模板页脚绑定](https://github.com/dusdong/module-zero-core-template/blob/2e9536872673a7ff1986a19e798c51684d16afe5/angular/src/app/users/create-user/create-user-dialog.component.html#L171-L174)

受控夹具从各侧实际冻结实装构建，加载对应资源包的 `abp.js` 和实际适配器 FESM。两条请求由同一个注入的 Angular `HttpClient` 发出，调用方均未设置 `X-Requested-With`。受控 backend 分别观察到 `XMLHttpRequest`。撤掉拦截器注册时，两条请求均缺少该头，Blob 同时失去提示，两侧对照均复现。公开归档按原锁 SRI 核对，双包归档分别匹配封存摘要。结果覆盖该固定组合下的非认证重名回包。

正式运行 `formal-06`（`9db931ec7ecf2565`）及独立复跑 `fixture-replay-01` 保存在验收机 `.git/plan-r5-angular19-user-error-recovery/implementation/`。两份 `report.json` 的 SHA-256 分别为 `9545cf8688f39eef2778e45b1dd24bccf5dc83e6ab771e55e8b60a1e09385f64`、`cfe61e4a3bfbd354d826c1ee6ae7f3e79f0b49f7979a311990c6c9041825ee5f`，进程退出码分别为 `1` 和 `0`。正式运行的 Host、Migrator、Chrome、两个前端及两个夹具服务均已退出。专用 SQL 容器已移除，卷和六个环回端口的释放均已读回。独立复跑的 Chrome 与两个夹具端口均已释放。

### 复跑 ERROR-01

沿用上文 UI-01 准备的 Host、公开冻结前端、双包冻结实装及浏览器。另用固定模板 `2e9536872673a7ff1986a19e798c51684d16afe5` 的 Angular 导出，在独立目录用 Node.js `22.22.0` 与 Yarn Classic `1.22.22` 安装原锁，使用 `yarn --no-default-rc install --frozen-lockfile --non-interactive --cache-folder <本轮空目录>`。将 `PUBLIC_INSTALL` 指向此处的 Angular 根目录。取锁文件中两条 `resolved` 的公开 npm tarball 原件，放入 `PUBLIC_ARCHIVES`，入口会按锁内 SRI 和实装文件校验。将 `NODE22` 指向该 Node.js 可执行文件。[公开前端准备](r5-public-angular-rebuild.md#准备和离线核验) · [双包准备](r5-angular19-package-pair.md#从普通克隆复跑)

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-error01.XXXXXXXX")"
python -B eng/r5_angular_user_error_recovery.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --node "$NODE22" --public-install "$PUBLIC_INSTALL" --public-archives "$PUBLIC_ARCHIVES" \
  --chrome "$CHROME" --host-port 52821 --public-port 52822 --pair-port 52823 \
  --output "$WORK/formal"
```

入口使用本轮独占库，只放行三次预期的本轮普通用户 Create 请求。冻结 production 原件在前后各核对一次。服务副本使用既有环回 URL 配置方式。运行证据只留比较结果及必要业务字段，创建口令在内存比对。查看报告各侧的 `pageFailurePhase`、原表单与页脚记录、实发请求、SQL 及夹具结果。当前固定组合因页脚偏差退出 `1`。

仅复跑两侧受控夹具时，使用已独立记录并核对的正式报告 SHA-256。该命令读取各侧真实响应的脱敏投影并重新构建两个实包夹具。

```sh
python -B eng/r5_angular_user_error_recovery.py replay-fixture \
  --report "$WORK/formal/report.json" --report-sha256 "$FORMAL_SHA256" \
  --node "$NODE22" --public-install "$PUBLIC_INSTALL" --public-archives "$PUBLIC_ARCHIVES" \
  --pair-build "$PAIR_ANGULAR" --pair-inputs "$PAIR_INPUTS" --chrome "$CHROME" \
  --output "$WORK/fixture-replay"
```

定向 Python 回归从主仓根目录执行 `python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_user_error_recovery.py -v`。正式浏览器入口和定向回归分别验证现场行为与证据判定。

## ERROR-01 模板修复候选

模板修复提交 `c09eac5b86c7a7a75d9e731575161e2371c078bf` 已推送到模板子仓 `master`，其 Git 树为正式验收的 `fd0ee609164da2e797dd2fb6bba0bdf0b2b39c03`。相对原 `2e953687` 只改创建弹窗的一个 TypeScript 文件。[模板修复提交](https://github.com/dusdong/module-zero-core-template/commit/c09eac5b86c7a7a75d9e731575161e2371c078bf)请求失败时，组件在清除 `saving` 后用已有的 `ChangeDetectorRef.detectChanges()` 更新原表单。两侧用此树重新冻结安装并构建 production。每侧完整核对 164 个 Angular 构建输入文件及 1193 个 production 文件，核对该侧锁、两个实装 npm 包、同次 stats 及 Chrome 实收的修复组件懒加载脚本。[修复设计](../../openspec/changes/archive/2026-11-29-fix-r5-angular19-create-user-error-footer/design.md)

新候选的两份前端在 macOS ARM64 Chrome 共用公开 R5 Host 和专用 SQL 新库，两侧 ERROR-01 页面和夹具均通过。关闭重名错误后，首次独立就绪采样即见 Save 和 Cancel 可用，发生于更改用户名之前。原文档、原表单节点与全部输入保留。三次真实 Create POST 依次为 200、500、200；冲突后全量 SQL 用户 ID 未变，重试只改 `userName` 且恰增加成功回执的新 ID。新列表请求、可见行和分页器 `Total: 1` 与该 ID 一致。两侧普通 JSON 与 Blob 的实包受控对照通过，移除拦截器的对照检出缺请求头及 Blob 缺提示。原冻结组合继续引用 [ERROR-01 原输入实测](#error-01-重名后的表单恢复)。

首次候选执行已在两侧观察到按钮恢复。双包侧的全部输入比较失败，旧观察入口在用户角色异步加载完成前可能取得不完整的表单快照。复跑先按实际的同侧 GetRoles 回执核对角色控件已渲染，再持有原表单及输入快照。原模板候选及两套 production 产物保持同一次构建的身份。

候选准备报告 `prepare-01/report.json` 的 SHA-256 为 `1a6905566118f22cddefa3aac788ea92f48d90c639a30708959cd6296fb0c5d0`。最终 `formal-03`（`9112a0f242b698a7`）报告的 SHA-256 为 `58702109e712f13db9ee06955ddbd98c7bd65655cb9dee8fc8294414ff6033fb`。两份报告、各侧构建回执及首次失败保存在验收机 `.git/plan-r5-angular19-user-error-recovery/template-fix/`。Host、Migrator、Chrome、各前端服务、夹具和专用 SQL 均已释放。

Python 3.12 的 ERROR-01 定向回归 28 项、维护工具全套 282 项通过。模板单文件 ESLint 关闭 Prettier 规则后通过。原配置的格式化插件等待未返回，冻结安装未提供独立 Prettier。原树与修复树的 Karma 均在初始化时因 `karma.conf.js` 的 CommonJS 导出与 `type: module` 冲突，未进入用例。[后续 Karma 组件回归](#模板-karma-组件回归)

在主仓归档后的干净克隆中，用 Python `3.12.14` 执行以下命令可复验完整的 ERROR-01 定向回归。`test_r5_angular_user_error_recovery.py` 执行 23 项，`test_r5_angular_user_error_candidate.py` 另执行 5 项，两份共 28 项。

```sh
python3 -E -S -B -m unittest discover -s eng/tests -p 'test_r5_angular_user_error*.py' -v
```

### GitHub 交付回执

主仓实施提交 `f89c7fa6b3b3a9af28a628ae16c3afc0f96a38aa` 已推送到 `main`。该提交的模板 gitlink 为 `c09eac5b86c7a7a75d9e731575161e2371c078bf`，远端提交的树与正式验收树一致。模板仓库在该 SHA 无匹配的 push 工作流运行。[主仓实施提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f89c7fa6b3b3a9af28a628ae16c3afc0f96a38aa) · [修复归档](../../openspec/changes/archive/2026-11-29-fix-r5-angular19-create-user-error-footer/tasks.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-创建用户页脚修复的通过结论须归属实测模板候选)

| 主仓工作流 | 实际检查 | 回执 |
| --- | --- | --- |
| 维护工具 Python 回归 | CONF-01 49/49，主仓全套 282/282，零失败、零错误、零跳过 | [实施运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46255761721) |
| R5 匿名回归 | BOOT-01 17/17，TENANT-01 22/22，LANG-01 15/15，共 54/54 | [实施运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46255761792) |
| R0 基线复验 | Python 定向 17/17，完整 R0 复验通过，上传证据 ID `15308400254` | [实施运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46255761702) |

主仓归档提交 `7c51bed130e71f73953d24873b9f9d191a78678d` 的维护工具 Python 回归通过。CONF-01 定向 49/49 项均计入全套 282/282 项，零失败、零错误、零跳过。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/7c51bed130e71f73953d24873b9f9d191a78678d) · [归档 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46256140630)

2026-11-29 回读收尾提交 `a4a6e92`，GitHub `main` 与本地提交一致，gitlink 和模板远端 `master` 均为 `c09eac5`。此次只修改维护路线和本指南。收尾作业实际检出 `a4a6e92`，CONF-01 49/49 已包含在全套 282/282 中，零失败、零错误、零跳过。该提交的干净克隆独立复跑得到相同计数。Chrome 与 SQL 的结论沿用分别核对摘要的旧模板 `formal-06` 与修复模板 `formal-03`。[收尾提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a4a6e92b32a847f6e05ec329e9f4363ced5bc668) · [收尾 CI 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46262341229/job/141344625259)

原冻结 ERROR-01 仍保留为 4/5 的活动变更，已完成的模板修复及新候选验收共五项，单独归档。

### 复跑修复候选

从本节登记的模板修复提交取得 Git 树与对应源码，并核对源码摘要。使用原 ERROR-01 的 Node、Yarn Classic、公开 R5 Host、macOS ARM64 Chrome、公开 tarball 和双包封存输入。命令中的 `PAIR_ANGULAR` 为已登记双包冻结 Angular 目录，准备入口从中读取双包生效的 `package.json` 与 `yarn.lock`。指定每次执行的空输出目录和可独占的环回端口。[上文环境与归档准备](#复跑-error-01)

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-error01-fix.XXXXXXXX")"
python -B eng/r5_angular_user_error_candidate.py prepare \
  --tree "$CANDIDATE_TREE" --node "$NODE22" --yarn "$YARN_CLASSIC_JS" \
  --public-archives "$PUBLIC_ARCHIVES" --pair-baseline "$PAIR_ANGULAR" \
  --pair-archives "$PAIR_INPUTS" --output "$WORK/prepared"
```

独立登记并核对准备报告的 SHA-256，再运行两侧正式验收。

```sh
python -B eng/r5_angular_user_error_candidate.py run \
  --candidate-report "$WORK/prepared/report.json" \
  --candidate-report-sha256 "$CANDIDATE_REPORT_SHA256" \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" --node "$NODE22" \
  --chrome "$CHROME" --host-port 52831 --public-port 52832 --pair-port 52833 \
  --output "$WORK/formal"
```

原冻结入口仍使用原固定清单及封存约束。新建的公开产物即使提供原公开清单，也会被原入口拒绝。新建的双包产物同样会被原双包入口拒绝。模板候选入口要求匹配独立登记的准备报告摘要。

## 模板 Karma 组件回归

2026-11-29，在模板 `c09eac5b86c7a7a75d9e731575161e2371c078bf` 复现了 `ReferenceError: module is not defined in ES module scope`，标准测试命令退出 `127`，用例尚未启动。完成测试配置和引导修复后，两侧使用同一模板提交 `13687f3b4198fcf83d47181413795fe5aacc188a`，Git 树为 `8074b4a0b242625e50b8791f15534ad43473b3ff`，其中 165 个 Angular 源码文件按字节登记。环境为 macOS `27.2.1`（`26B131`）ARM64、Node.js `22.22.0`、Yarn Classic `1.22.22`、Angular core 和 CLI `19.2.1`、Chrome for Testing `158.0.8127.88`。Chrome 可执行文件 SHA-256 为 `61c256bd09e73a6a17198764d8c1965b58bc8de140c264f4175e798a087f2d97`。

两组独立使用空缓存及冻结锁安装。全公开侧按锁从 npm Registry 安装，两个实装包均与锁定归档文件匹配。封存双包侧用冻结 manifest 和锁中的两条 `file:` 引用，适配器源自 `a8ca4b37800565357f201e83d19333a9a7008887`，资源来自经典框架 `7933e71f5646d2447af3502ecbea9a3f1aba8184` 与包装提交 `fb79b7d44bc9dfce0ae600c8170961f182b05e76`。本轮重新核对完整实装和分别登记的原归档。[双包来源和复跑](r5-angular19-package-pair.md#固定输入)

| 实物 SHA-256 | 全公开 | 封存双包 |
| --- | --- | --- |
| `yarn.lock` | `3e55c44022c5c15bf2c474eb483f8161945151261f06d00218fffbdb86c0d14f` | `7de1c23211a5e91ff9c337102feba00905192fe74735a1150ddbaf62418fd096` |
| `abp-ng2-module 12.1.0` 归档 | `f41d5dcfaa09101c8b616f38726a4b11a844d9990f03994e3bd75c9a3c159684` | `b8939f43e0c05afafcbfb8371c99646006565dc4a613698fd39b6c6b4aa3a2bd` |
| `abp-web-resources 6.1.0` 归档 | `febc9b3cbc1809c7bc12235fff92b31157521ca8177289c3864e6db17bc39400` | `93c66026539a1c22740b893f4ff8b6213b80e5a9ccbee247c79f651e2648a126` |

| 一次完整运行 | `AppComponent should create the app` | `CreateUserDialogComponent restores the original form footer after an asynchronous create error` | 执行 / 失败 / 跳过 | 退出码 |
| --- | --- | --- | --- | ---: |
| 全公开 | 通过 | 通过 | 2 / 0 / 0 | 0 |
| 封存双包 | 通过 | 通过 | 2 / 0 / 0 | 0 |
| 全公开隔离副本撤回刷新 | 通过 | 失败，异步错误后 Save 和 Cancel 仍禁用 | 2 / 1 / 0 | 1 |
| 同一副本原样恢复 | 通过 | 通过 | 2 / 0 / 0 | 0 |

反例仅删除 `create` 失败回调中的 `this.cd.detectChanges();`。失败日志指向错误返回后原表单内两个按钮的 DOM 断言。原表单及输入检查通过。恢复该行后源码清单与正例相同，实装依赖摘要在正例、撤回与恢复中一致。

复跑时，从上述模板提交分别导出 `angular/`，令 `CHROME` 指向已核验的 Chrome 可执行文件的绝对路径。全公开侧使用模板的 manifest 和锁，封存双包侧按双包指南放置归档并使用封存的 manifest 和锁。在每侧新导出的 Angular 根目录执行以下命令，将 `KARMA_CACHE` 指向本侧临时工作目录中尚未创建的缓存目录。两侧各用一个目录，可随当轮工作目录一并清理。

```sh
yarn --no-default-rc install --frozen-lockfile --non-interactive --cache-folder "${KARMA_CACHE:?请指定本侧新缓存目录}"
CHROME_BIN="$CHROME" yarn --no-default-rc test --watch=false --browsers=ChromeHeadless
```

验收机的证据目录为 `.git/plan-r5-angular19-template-karma-regression/implementation/`。`baseline-config-failure.log` 保存原始失败，`public-final`、`pair-final`、`public-refresh-removed` 和 `public-refresh-restored` 的命令回执分别绑定原始日志、源码清单和实装。日志中的 `JASMINE_SPEC` 和 `KARMA_RUN` 可逐项回读结果。组件测试使用受控异步响应。HTTP、重名提示和 SQL 写入沿用上文两轮 ERROR-01 现场记录。[恢复入口的增量规范](../../openspec/changes/archive/2026-11-29-restore-r5-angular19-template-karma-regression/specs/template-maintenance-package-consumption/spec.md)

模板提交已推送到 GitHub `master`，主仓实施与归档提交的 gitlink 均指向 `13687f3`。交付时 GitHub 对该模板 SHA 返回零次 Actions 运行和零项检查。表中的组件结果来自本地 ChromeHeadless。[模板提交](https://github.com/dusdong/module-zero-core-template/commit/13687f3b4198fcf83d47181413795fe5aacc188a) · [模板测试说明](https://github.com/dusdong/module-zero-core-template/blob/13687f3b4198fcf83d47181413795fe5aacc188a/angular/README.md#running-unit-tests)

2026-11-30 用 GitHub 作业日志复核了主仓的两次交付。两次作业均通过维护工具 Python 全套 **282/282**，其中含 CONF-01 **49/49**，零失败、零错误、零跳过。[归档任务](../../openspec/changes/archive/2026-11-29-restore-r5-angular19-template-karma-regression/tasks.md)

| 主仓提交 | 实际检出 SHA | 回执 |
| --- | --- | --- |
| 实施 | `7d1c0549b078d88ff000902efcd7f6cd70d429bc` | [实施 CI 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46279208038/job/141397314355) |
| 归档 | `9ea4d1a95bfe70f51cb7fb89f870a770d4a69bd8` | [归档 CI 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46279482486/job/141398166354) |

## 模板 Karma CI 和改名重试

2026-11-30，在模板 `13687f3b4198fcf83d47181413795fe5aacc188a` 之上构建的本地候选中，使用 macOS `27.2.1`（`26B131`）ARM64、Node.js `22.22.0`、Yarn Classic `1.22.22` 与 Chrome for Testing `158.0.8127.88` 实跑。公开 `yarn.lock` 在空缓存冻结安装前后的 SHA-256 均为 `3e55c44022c5c15bf2c474eb483f8161945151261f06d00218fffbdb86c0d14f`。实装 Angular core 和 CLI 均为 `19.2.1`，`abp-ng2-module` 为 `12.1.0`，`abp-web-resources` 为 `6.1.0`。[验收设计](../../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/design.md)

新增用例在首次受控创建失败后读回原表单和输入，只更改用户名并再次点击保存。两次请求快照的其他字段和角色相同，第二次成功响应后，`SavedSuccessfully` 通知、弹窗关闭请求和 `onSave` 各一次。旧页脚用例继续在用户再次编辑前检查两个按钮。

| 本地完整套件 | 应用创建 | 错误后页脚恢复 | 改名重试 | 执行 / 失败 / 跳过 | test / 判定退出码 |
| --- | --- | --- | --- | --- | --- |
| 公开锁候选 | 通过 | 通过 | 通过 | 3 / 0 / 0 | 0 / 0 |
| 同一隔离副本仅撤回刷新行 | 通过 | 仅 Save、Cancel 两条 DOM 断言失败 | 通过 | 3 / 1 / 0 | 1 / 1 |
| 原样恢复刷新行 | 通过 | 通过 | 通过 | 3 / 0 / 0 | 0 / 0 |

三轮均无浏览器报错或断连。判定脚本的 15 项定向测试覆盖三例通过、新增第四例，以及缺失、重复、失败、跳过、断连、缺汇总和退出非零。验收机的 `.git/r5-template-karma-ci/local/` 保存冻结安装日志、三轮原始 Karma 日志、判定退出码和候选文件摘要。

### GitHub 模板 CI 回执

2026-11-30（北京时间），模板 PR #1 的首轮只撤回创建失败回调中的 `this.cd.detectChanges();`。错误返回后，原表单中的 `Save in the original form after create failed` 与 `Cancel in the original form after create failed` 两条 DOM 断言读到按钮仍禁用。同一 PR 下一轮只恢复该行。两次实际检出的合并树仅在 `angular/src/app/users/create-user/create-user-dialog.component.ts` 相差这一行，工作流、测试、依赖声明和锁均相同。[模板 PR #1](https://github.com/dusdong/module-zero-core-template/pull/1)

| 模板作业 | PR head | 实际检出 SHA | 应用创建 | 错误后页脚恢复 | 改名重试 | 执行 / 通过 / 失败 / 跳过 | test / 作业退出码 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [PR #1 撤回刷新行](https://github.com/dusdong/module-zero-core-template/actions/runs/46323521476/job/141536917478) | `7292bd723ef71f0ba18dbc38070018cd1665e152` | `a5c7fa9157ad6c8e20db463a163f6c2c079d8510` | 通过 | 两条 DOM 断言失败 | 通过 | 3 / 2 / 1 / 0 | 1 / 1 |
| [PR #1 恢复刷新行](https://github.com/dusdong/module-zero-core-template/actions/runs/46323849416/job/141537969164) | `8f142d3c5bdd13e24a2fc32f07598ca6cbbd40ab` | `b7896da2eeccc005b059daff20884563191d0353` | 通过 | 通过 | 通过 | 3 / 3 / 0 / 0 | 0 / 0 |
| [master 合入后推送](https://github.com/dusdong/module-zero-core-template/actions/runs/46324151094/job/141538926740) | — | `048cb5401a409979f5ac2fca532a486a61b66ec8` | 通过 | 通过 | 通过 | 3 / 3 / 0 / 0 | 0 / 0 |

三个作业都使用 `macos-26` ARM64 runner，日志记录 macOS `26.7.2`（`25G332`）、Node.js `22.22.0`、Yarn Classic `1.22.22` 和 Chrome for Testing `158.0.8127.88`，浏览器 ZIP SHA-256 为 `6caf16b007aafaf6d4a4db252262be8ebbf0d91a2af005257e388996dbe463d6`。各作业从当次检出的公开锁空缓存冻结安装，安装前后锁的 SHA-256 均为 `3e55c44022c5c15bf2c474eb483f8161945151261f06d00218fffbdb86c0d14f`。实装 Angular core 和 CLI 均为 `19.2.1`，`abp-ng2-module` 为 `12.1.0`，`abp-web-resources` 为 `6.1.0`。各次 Jasmine 明细和 Karma 汇总相符，三项各执行一次，浏览器均无报错或断连。验收机的 `.git/r5-template-karma-ci/remote/` 保存三轮原始作业日志、组件日志和回执。

主仓 `12fc963` 的 gitlink 指向从 [`.gitmodules`](../../.gitmodules) 登记远端取得的模板 `master` 提交 `048cb5401a409979f5ac2fca532a486a61b66ec8`。该提交与 PR 恢复作业的树均为 `4b3d45f76ac4e5ae4ce84c122ab3ddac97702ac2`，1,347 个文件与本地通过候选对应。主仓推送触发的[维护工具 Python 回归](r5-angular19-anonymous-bootstrap.md#主仓维护工具-python-回归)核验 CONF-01 与维护工具。模板组件结果均由本节和前述本机记录提供。[模板提交](https://github.com/dusdong/module-zero-core-template/commit/048cb5401a409979f5ac2fca532a486a61b66ec8) · [模板本地复跑入口](https://github.com/dusdong/module-zero-core-template/blob/048cb5401a409979f5ac2fca532a486a61b66ec8/angular/README.md#running-unit-tests)

### 主仓接入与复核

2026-11-30 回读 GitHub，PR #1 已合入模板 `master`。比较两次 PR **实际检出的合并提交**，`a5c7fa91 → b7896da2` 仅增加创建失败回调的 `this.cd.detectChanges();`。恢复作业与合入后 `048cb540` 的完整树相同。三份原始日志各有三条 Jasmine 明细与一份汇总，只有撤回刷新行时的页脚用例失败。[模板 PR #1](https://github.com/dusdong/module-zero-core-template/pull/1) · [三份模板作业](#github-模板-ci-回执)

主仓 `main` 的 `12fc963` 由 `git ls-tree` 读回的模板 gitlink 为 `048cb5401a409979f5ac2fca532a486a61b66ec8`。维护工具 CI 实际检出 `12fc96309706bab2de00cc57aaf219a944596a4a`，全套 282/282，含 CONF-01 49/49，零失败、零错误、零跳过。首次在缺少 Git 元数据的源码导出目录运行失败；应在主仓 Git 工作树根目录运行。复核时，在该提交的独立干净克隆中复跑得到了相同计数，模板判定器也在 Node.js `22.22.0` 上复跑通过 15/15。[主仓提交](https://github.com/dusdong/du.aspnetboilerplate/commit/12fc96309706bab2de00cc57aaf219a944596a4a) · [主仓 CI 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46325307560/job/141542605658)

交付时六项任务已完成，`12fc963` 的 OpenSpec 严格校验为 17/17。2026-11-30 已同步维护基线和模板消费规范，并归档 6/6 项任务。[Karma CI 任务归档](../../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/tasks.md)

封存双包沿用 `13687f3` 的[实测与独立复跑步骤](#模板-karma-组件回归)。公开锁组件使用受控响应。HTTP、重名提示和 SQL 写入的证据仍由[原冻结现场报告](#error-01-重名后的表单恢复)和[修复候选现场报告](#error-01-模板修复候选)提供。原冻结 ERROR-01 保留为活动变更，任务为 4/5。[原冻结任务](../../openspec/changes/validate-r5-angular19-user-error-recovery/tasks.md)

## 编辑用户重名后的页面恢复

2026-11-30 在 macOS 27.2.1 ARM64、Chrome for Testing `158.0.8127.88` 和公开 R5 `v10.5.2` Web.Host、Migrator 上验收。前端来自模板 Git 树 `c5ff9d0b00eebaeb090c548d147a204fa83ae8ba`，以 Node.js `22.22.0`、Yarn Classic `1.22.22` 按公开锁安装 Angular `19.2.1`、`abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`。本次 production 有 1,193 个文件。构建统计将编辑组件对应到 `chunk-M4ES3WWD.js`，Chrome 实收 HTTP 200，脚本 SHA-256 `c4f7853fd0e46e6ca64116fb073a472c901aa415aaca10db573921b1e6ace550` 与清单一致。[本轮验收任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-error-recovery/tasks.md)

### 组件基线与修复

| 本机公开锁 Karma 输入 | 实际通过 / 执行 | 失败 / 跳过 | 测试 / 判定退出码 |
| --- | --- | --- | --- |
| 模板 `048cb5401a409979f5ac2fca532a486a61b66ec8` | 3 / 3 | 0 / 0 | 0 / 0 |
| 保留原生产源码，仅增加编辑用例 | 3 / 4 | 1 / 0 | 1 / 1 |
| 同一编辑用例，更新错误回调增加一行视图刷新 | 4 / 4 | 0 / 0 | 0 / 0 |

三轮均无浏览器报错或断连。第一次编辑用例在异步拒绝后只失败于原表单的 Save、Cancel 两条断言，两个按钮仍为禁用。原节点与字段保留，仅 B 勾选。回调已清除 `saving`，但在 zoneless 下页脚还停留在提交状态。修复沿用创建弹窗的实现，清除 `saving` 后立即调用 `this.cd.detectChanges()`。

两次 `update` 的实参快照都指向 ID `42`，仅含 `ROLE_B`，只有 `userName` 不同。手动重试前只有一次调用。第二次响应待完成时，两次调用均已记录，成功通知、关闭和 `onSave` 均为零。成功后这三项各一次，调用总数仍为两次。判定器定向回归 16/16，覆盖缺少编辑用例和允许额外用例。原始 Karma 逐例回执、汇总与退出码留于验收机 `.git/r5-edit-user-recovery/component/`。

### 真实页面与独立 SQL

以 `Default` 租户管理员登录。目标 ID 为 `3`，对照 ID 为 `4`。两次实际 PUT 都携带 ID `3` 和唯一规范化角色名 `DU-ROLE-B`，完整载荷只有用户名不同。

| 实测阶段 | 页面与 HTTP | 独立 SQL |
| --- | --- | --- |
| 打开原用户 | 使用 `durolecheck@example.invalid` 筛出唯一行，详情加载后仅 A 勾选 | 目标名 `durolecheck`，仅 A |
| 重名提交 | PUT 待完成时 Save、Cancel 均禁用。HTTP 500 返回英语重名错误。关闭错误提示后，在首次就绪时一次读到原节点、输入和勾选均保留，Save、Cancel 均可用且仅 B 勾选 | 目标仍为原名且仅 A，对照用户原值保留 |
| 原弹窗改名保存 | PUT HTTP 200，出现一次保存成功提示。保存自动触发带原邮箱的 `User/GetAll`，唯一结果是 ID `3` 和新名 `durecoveryrenamed`。从该行重开触发新的 `User/Get`，仍为 ID `3`、新名、仅 B | 同一有效行改为新名、仅 B。对照用户保持原值。查询包含软删除用户，租户用户 ID 和删除标记均保持原值 |

正式入口退出 `0`。证据位于验收机的 `.git/r5-edit-user-recovery/field/`。`formal/report.json` 保存两次 PUT 和业务命令的同库观测、原表单首次采样、成功后列表与重开详情、登录 Session 和独立 SQL。`formal/sql-commands.json` 与 `formal/r5/user-requests.jsonl` 保存独立 SQL 实际调用和请求关联记录。`preparation/` 保存模板树、Angular 源码导出、构建输出清单、统计与日志，实收脚本在 `formal/r5/`。Chrome、Host、Migrator、静态服务及专用 SQL 容器均已停止，监听已释放，本轮 SQL 容器没有卷。首轮诊断在英语检查处退出。第二轮明确英语后，在等待提交渲染前采到了按钮仍可用，挂起请求未放行。后续轮次在放行请求前等两个渲染帧，以独立于按钮状态的时序采样。错误提示关闭后的首份就绪样本仍按表单可见、动画完成及 Angular 表单就绪读取。

正式报告 SHA-256 为 `fd0644c46bf65d46fb45b5c377c3351bbd1903057e7d7db8120046d7a65b3931`，对应 SQL Server Developer `16.0.4236.2` 的本轮独占库。交付版验收入口移除了固定差异文件名的准入条件，继续核对完整模板树和生产实物。原 runner 与交付版对同一候选返回完全相同的树对象、公开锁实装、生产目录清单和编辑脚本摘要，正式页面和 SQL 报告直接沿用。复核在 `field/review-tree-admission/` 和 `delivery/` 留存。编辑实测覆盖这组公开依赖、浏览器、R5 Host 和 SQL Server。封存双包及旧冻结 ERROR-01 的证据沿用各自验收记录。[旧冻结实测](#error-01-重名后的表单恢复) · [创建修复候选](#error-01-模板修复候选)

### 模板 Git 交付与验收

编辑恢复在 PR #1 的[公开锁三例基线](#模板-karma-ci-和改名重试)上新增第四项必跑用例，沿用同一个模板 CI 入口和公开锁。

模板 PR #2 的来源提交为 `3a6b29eb5b40fbb783e2b551e47ef84eb29b8cd0`。PR 作业实际检出的合并引用是 `79668a84a1438f18d79e53428832cb75905834d5`。合入 `master` 后从 `.gitmodules` 登记的仓库取回 `b8deeca456cfa34ca3c99885b85738d825c72923`。这些提交的树均为上述实测树，主仓 `8d52043` 的 gitlink 指向 `master` 合入提交。[模板 PR #2](https://github.com/dusdong/module-zero-core-template/pull/2) · [模板合入提交](https://github.com/dusdong/module-zero-core-template/commit/b8deeca456cfa34ca3c99885b85738d825c72923)

| 公开锁作业 | 实际检出 | 回执 |
| --- | --- | --- |
| PR #2 | `79668a84a1438f18d79e53428832cb75905834d5` | [Karma 作业](https://github.com/dusdong/module-zero-core-template/actions/runs/46332545086/job/141565443828) |
| `master` 推送 | `b8deeca456cfa34ca3c99885b85738d825c72923` | [Karma 作业](https://github.com/dusdong/module-zero-core-template/actions/runs/46332864132/job/141566466073) |

两次作业在 `macos-26` ARM64 上运行，实际系统版本为 `26.7.2`。均从空缓存冻结安装公开依赖，安装前后的锁文件 SHA-256 同为 `3e55c44022c5c15bf2c474eb483f8161945151261f06d00218fffbdb86c0d14f`。判定器各通过 16 项。应用创建、创建错误后页脚、创建改名重试及编辑重名恢复四例各执行一次，均通过。两次完整套件及判定均退出 `0`，零失败、零跳过、零浏览器错误或断连。验收机 `.git/r5-edit-user-recovery/delivery/` 留有两次作业日志、Karma 原始日志和实际退出码。

主仓在 Git 工作树使用 Python `3.12.14` 复验，编辑恢复与相关创建恢复、角色编辑定向 39/39。维护工具入口中 CONF-01 49/49、全套 290/290。全套日志逐项列出新增编辑恢复的 8 个用例。两项维护回归均零失败、零错误、零跳过，退出 `0`。主仓可用 `git ls-tree HEAD -- module-zero-core-template` 查本次检出所登记的完整模板提交。[维护工具复跑入口](r5-angular19-anonymous-bootstrap.md#主仓维护工具-python-回归)

主仓 GitHub 作业均实际检出 `8d52043198b90d92639c39469477f67e67989eec`。维护工具通过 CONF-01 49/49、全套 290/290，R5 匿名检查通过 54/54。R0 的 Python 自检通过 17/17，固定基线的三个 .NET 套件合计 1313 通过、0 失败、2 项历史基线跳过，复验退出 `0`。[主仓交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/8d52043198b90d92639c39469477f67e67989eec) · [维护工具作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46333320208/job/141567882620) · [R5 匿名作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46333320144/job/141567882652) · [R0 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46333320210/job/141567882686)

2026-11-30，编辑恢复 5/5 项任务已归档。稳定规范同步了组件和现场验收要求，维护基线登记了公开锁 CI 的第四项必跑用例。[编辑恢复任务归档](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-error-recovery/tasks.md) · [编辑恢复稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-公开依赖模板可在编辑用户重名失败后恢复并更新原账号) · [CI 稳定规范](../../openspec/specs/maintenance-baseline/spec.md#scenario-编辑用户回归纳入公开锁组件-ci)

### 两项归档的收尾回执

2026-11-30，主仓 `f32e961` 的提交树与复审候选树 `f2edd1a854863ad772f48f815d4896dbabd82731` 一致，模板 gitlink 为 `b8deeca`。模板 Karma CI 的 6 项任务与编辑重名恢复的 5 项任务均已归档。两个增量中的 3 项要求、12 个场景可在稳定规范中逐字核对；维护基线另登记了编辑恢复加入公开锁 CI 的场景。当时 OpenSpec 严格校验通过 16/16（15 份稳定规范、1 项活动变更），历史归档通过 43/43。[主仓归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/f32e9613efae25ff44def5e552448e3f8677379e) · [Karma CI 归档](../../openspec/changes/archive/2026-11-30-add-r5-template-karma-ci/tasks.md) · [编辑恢复归档](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-error-recovery/tasks.md)

归档 CI 实际检出 `f32e961`，维护工具 Python 全套 290/290 通过，其中包含 CONF-01 49/49，失败、错误和跳过均为零。模板四项组件用例及真实页面与 SQL 的结论来自上文实施阶段的作业和正式报告。报告中重名被拒后 Cancel 可用，操作者随后改名保存，再从列表重开；直接点击 Cancel 的路径列入下一轮。[归档 CI 作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46336981234/job/141579465131) · [下一轮工作计划](du-abp-maintenance-plan.md#下一轮-r5-工作计划)

### 复跑编辑用户现场

从主仓根目录执行。将 `CHROME` 指向 macOS ARM64 的 Chrome for Testing `158.0.8127.88`，`NODE` 与 `YARN_JS` 分别指向 Node.js `22.22.0` 和 Yarn Classic `1.22.22` 的可执行文件及 `yarn.js`。Python 环境需有 Playwright 和 pymssql，实际用 `1.59.0` 和 `2.3.13`。使用本地 Docker 和两个空闲环回端口。`PREPARED` 是已核对摘要的公开后端准备目录，`BACKEND_SHA` 为该目录通过报告的独立登记摘要。缺少目录时按公开准备步骤重建。[公开后端准备](r5-template-user-role-update-plan.md#复跑公开模板准备) · [Chrome for Testing 准备](r5-angular19-anonymous-bootstrap.md#复跑-conf-01)

```bash
docker pull --platform linux/amd64 \
  mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c

WORK=$(mktemp -d)
mkdir "$WORK/npm"
curl -fL https://registry.npmjs.org/abp-ng2-module/-/abp-ng2-module-12.1.0.tgz \
  -o "$WORK/npm/abp-ng2-module-12.1.0.tgz"
curl -fL https://registry.npmjs.org/abp-web-resources/-/abp-web-resources-6.1.0.tgz \
  -o "$WORK/npm/abp-web-resources-6.1.0.tgz"

# 从本轮交付的模板提交解析模板树。
TEMPLATE_COMMIT=b8deeca456cfa34ca3c99885b85738d825c72923
TREE=$(git -C module-zero-core-template rev-parse "$TEMPLATE_COMMIT^{tree}")
python -B eng/r5_angular_edit_user_error.py prepare \
  --tree "$TREE" --node "$NODE" --yarn "$YARN_JS" --archives "$WORK/npm" \
  --output "$WORK/frontend"
FRONTEND_SHA=$(shasum -a 256 "$WORK/frontend/report.json" | cut -d ' ' -f 1)

python -B eng/r5_angular_edit_user_error.py run \
  --prepared "$PREPARED" --report-sha256 "$BACKEND_SHA" \
  --candidate-report "$WORK/frontend/report.json" --candidate-report-sha256 "$FRONTEND_SHA" \
  --chrome "$CHROME" --host-port 52981 --frontend-port 52982 --output "$WORK/formal"
```

组件回归按[模板公开锁测试入口](../../module-zero-core-template/angular/README.md#running-unit-tests)复跑。现场入口按模板 Git 树导出构建输入，冻结安装后逐文件核对两份公开 npm 实物。现场使用候选模板的 production 页面、真实 HTTP 响应和独立 SQL 读回。组件用例中受控响应、历史冻结创建路径与本轮编辑实测各自对应其原始回执。

## 编辑用户重名后取消并重开

2026-11-30 在 macOS 27.2.1 ARM64、Chrome for Testing `158.0.8127.88`、公开 R5 `v10.5.2` Web.Host 和 Migrator、SQL Server Developer `16.0.4236.2` 上完成初次现场运行与新库复验，取消入口均退出 `0`。production 与公开锁组件输入来自同一模板 Git 树 `f3b8451b1f0084c37543a810c5ac2f2ab420ff07`。公开锁实装 Angular `19.2.1`、`abp-ng2-module 12.1.0` 和 `abp-web-resources 6.1.0`。产物清单包含 1,193 个文件，Chrome 实收编辑组件所在的 `chunk-M4ES3WWD.js` 返回 HTTP 200，SHA-256 `c4f7853fd0e46e6ca64116fb073a472c901aa415aaca10db573921b1e6ace550` 与清单一致。[归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-cancel-after-error/tasks.md) · [取消与重开稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-编辑用户重名失败后可取消修改并重开原账号)

| 实测阶段 | 页面与 HTTP | 独立 SQL |
| --- | --- | --- |
| 打开原用户 | `ducanceltarget@example.invalid` 筛出唯一行，打开 ID `3`，表单仅 A 勾选 | 目标 ID `3` 为 `ducanceltarget`、仅 A。对照 ID `4` 为 `ducancelcontrol`，无直接角色 |
| 重名被拒 | 本次唯一 `User/Update` PUT 提交 ID `3`、重名 `ducancelcontrol` 和仅 `DU-ROLE-B`，HTTP 500 返回同一重名提示。关闭提示后首次就绪时，原表单仍连接，保留重名且仅 B 勾选，页脚 Cancel 可用 | 取消前读回，目标和对照与初始快照一致 |
| 取消并重开 | 保持当前输入及角色页签，直接点击一次页脚 Cancel，原表单退出。列表保留原邮箱筛选，唯一可见行仍显示 ID `3` 对应的原用户名和邮箱，从当前行触发新的 `User/Get?Id=3`。响应和新表单均为原名，角色目录中 Admin 与 B 未勾选，仅 A 勾选 | 重开后读回，目标和对照与前两次一致 |

从首次打开到重开完成只出现上述一次 PUT，保存成功提示和意外写入均为零。修订后正式报告 SHA-256 为 `c4bb5dceb82888198fec5f69ab47fe70b4c3f27b2c140094bf0762e93e56b2fc`，验收机 `.git/r5-edit-user-cancel/field/confirmed/` 留存报告、浏览器实收脚本、Host 请求关联日志和独立 SQL 命令。此前正式运行的原始回执留在同级 `formal/`。Chrome、Host、Migrator、静态服务及本轮 SQL 容器均已停止，相应监听端口已释放，该容器没有卷。

定向判定允许表格重绘或同一邮箱下返回同一账号的只读刷新，并检出筛选词、列表响应或当前可见行错误。额外 PUT、复用首次详情、重开仍勾选 B，以及详情和表单均为原值但最终 SQL 角色变成 B 的反例也会判失败。成功重试沿用默认入口及原账号夹具，在本次 production 上另用独立库复验，两笔 PUT 依次返回 500 和 200，产生一次保存成功提示，最终为更正后的新名、仅 B。取消现场结论限于本节记录的公开组合。历史创建场景和封存双包分别查阅各自的实跑记录。[重试现场](#编辑用户重名后的页面恢复) · [旧冻结实测](#error-01-重名后的表单恢复)


### 组件回归与 Git 交付

本机在 `b8deeca` 的生产组件上新增取消用例，首次公开锁 ChromeHeadless 即通过 5/5。完整候选再次通过 5/5，判定器通过 20/20。取消用例确认原表单保留重名和仅 B，点击前后更新调用各为一次，被拒实参为同一原 ID、重名与仅 B。一次实际页脚点击使 `hide` 计数从零到一，成功通知和保存事件均为零。模板的四处修改均为组件测试、判定器及复跑说明。

| 模板检查 | 实际检出 SHA | 公开锁 ChromeHeadless | 判定器测试 |
| --- | --- | --- | --- |
| [PR #3 作业](https://github.com/dusdong/module-zero-core-template/actions/runs/46349107233/job/141618251842) | `59228c27a599347002694e35c16484f194d17760` | 5/5，退出 `0` | 20/20 |
| [`master` 作业](https://github.com/dusdong/module-zero-core-template/actions/runs/46349426683/job/141619273526) | `870828ac916c8a7e56e320777a904232f9d64aca` | 5/5，退出 `0` | 20/20 |

两次作业均逐项核对五个 Jasmine 全名，零失败、零跳过，无浏览器报错或断连。PR 来源提交为 `5eab404bdc12ebf09ff3775c6844c7f0504b1221`。PR 实际检出和合入 `master` 的 Git 树均为 `f3b8451b1f0084c37543a810c5ac2f2ab420ff07`，主仓 gitlink 固定合入提交。原始作业与 Karma 回执见验收机 `.git/r5-edit-user-cancel/delivery/`。[模板 PR](https://github.com/dusdong/module-zero-core-template/pull/3) · [模板提交](https://github.com/dusdong/module-zero-core-template/commit/870828ac916c8a7e56e320777a904232f9d64aca) · [组件复跑](https://github.com/dusdong/module-zero-core-template/blob/870828ac916c8a7e56e320777a904232f9d64aca/angular/README.md#running-unit-tests) · [公开锁 CI 稳定规范](../../openspec/specs/maintenance-baseline/spec.md#scenario-取消用例纳入公开锁组件-ci)

主仓用 Python `3.12.14` 复跑相关回归 49/49，包含本入口的 18 项。维护工具入口通过 CONF-01 49/49 与全套 300/300，零失败、零错误、零跳过。运行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 可复验维护工具全套。

### 主仓实施与归档

2026-11-30，主仓功能交付提交 `ed895470ba2b4e03b6294c943c2ef03941a6dbe2` 的首轮 `verify-maintenance-python` 实际执行 300 项，十项模拟用例因测试夹具在未初始化框架子模块的浅检出中读取英文词典而出错，子仓 `git show` 退出 `128`，作业退出 `1`。后续提交仅给模拟夹具提供固定英文模板，正式验收继续读取框架固定词典。[功能交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/ed895470ba2b4e03b6294c943c2ef03941a6dbe2) · [首轮维护工具作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46350007947/job/141621117404)

以下推送作业实际检出实施阶段的最终提交 `6b7f04ee47f44c7d249445667359321dd634c9d7`，该提交的模板 gitlink 为 `870828ac916c8a7e56e320777a904232f9d64aca`。[最终实施提交](https://github.com/dusdong/du.aspnetboilerplate/commit/6b7f04ee47f44c7d249445667359321dd634c9d7)

| 主仓检查 | 实际结果 | 退出 |
| --- | --- | --- |
| [`verify-maintenance-python`](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46350408703/job/141622397418) | CONF-01 49/49、全套 300/300，十项修复的模拟用例均通过 | `0` |
| [`verify-r5-anonymous`](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46350408815/job/141622398168) | BOOT-01 17/17、TENANT-01 22/22、LANG-01 15/15，合计 54/54 | `0` |
| [`verify-r0`](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46350408763/job/141622397886) | Python 定向 17/17。固定 R0 的三套 .NET 回归通过 1313 项，零失败，两项历史跳过 | `0` |

2026-11-30，主仓归档提交 `9b769e3` 的树与复审候选 `37e2a26f35d0e3a03a48473bd44114738c93c090` 一致，模板 gitlink 为 `870828ac`。五项任务均已归档，消费与 CI 两段增量要求分别与稳定规范逐字一致。当时严格校验 16/16（15 份稳定规范及原冻结 ERROR-01），历史归档 44/44。GitHub 归档作业实际检出 `9b769e3`，维护工具全套 300/300，包含 CONF-01 49/49，零失败、零错误、零跳过。[归档提交](https://github.com/dusdong/du.aspnetboilerplate/commit/9b769e39da8c9c8ae8e1c035d38d7e3b5e2ad246) · [归档 CI](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46352658428/job/141629481022) · [归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-edit-user-cancel-after-error/tasks.md)

组件、页面与 SQL 的结论来自实施阶段。清理临时目录后，按保留清单逐份复核 production 的 1,193 个文件，清单汇总 SHA-256 为 `29548975f05bc9bb8b68a69b6d46fd39cba33618a183ba1ea0ec27db1afbbacd`。取消路径的正式报告与本节登记的摘要一致。

### 复跑重名后取消

按[复跑编辑用户现场](#复跑编辑用户现场)准备 Chrome、Node、Yarn、Python、公开后端和两份公开 npm 归档。从包含已验收模板对象的克隆执行以下命令。先执行 `git submodule update --init -- module-zero-core-template`，由主仓 gitlink 取得模板 `master` 的已验收提交 `870828ac916c8a7e56e320777a904232f9d64aca`。先从该树构建 production，再以 `--after-error cancel` 运行取消路径，现场输出目录须独立于前端及后端准备目录。

```bash
CANCEL_TREE=f3b8451b1f0084c37543a810c5ac2f2ab420ff07
python -B eng/r5_angular_edit_user_error.py prepare \
  --tree "$CANCEL_TREE" --node "$NODE" --yarn "$YARN_JS" --archives "$WORK/npm" \
  --output "$WORK/frontend-cancel"
FRONTEND_SHA=$(shasum -a 256 "$WORK/frontend-cancel/report.json" | cut -d ' ' -f 1)

python -B eng/r5_angular_edit_user_error.py run \
  --after-error cancel --prepared "$PREPARED" --report-sha256 "$BACKEND_SHA" \
  --candidate-report "$WORK/frontend-cancel/report.json" --candidate-report-sha256 "$FRONTEND_SHA" \
  --chrome "$CHROME" --host-port 52981 --frontend-port 52982 --output "$WORK/cancel"
```
