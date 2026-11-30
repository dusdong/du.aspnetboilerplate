# AUTH-01 Angular 19 正常请求的认证头

2026-11-30，在 macOS ARM64 上用公开锁、封存双包分别通过 Angular HttpClient 验收普通 GET。两侧显式传入的 Bearer 均被保留。需要补入默认认证头时，拦截器使用存储 Bearer。调用方传入 `TestAuth fixture-custom` 且存储含令牌时，两边均以存储 Bearer 替换原值。这次替换是保留业务主动设置的认证头这一兼容目标的偏差。固定公开模板中，`Default` 用户登录后的本轮 Users 筛选实发非空 Bearer，HTTP 200 响应、页面唯一行及同库 SQL 命中一致。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-消费者可核对正常请求的认证头来源) · [归档设计](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-request-authorization/design.md) · [兼容清单](../compatibility/angular-ecosystem.md#72-首轮验收用例)

四项验收任务均已归档。一条需求及其四个场景已同步到稳定规范。[归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-request-authorization/tasks.md)

## 实包夹具结果

两侧实际运行 Angular `19.2.1` 和 Chrome for Testing `158.0.8127.88`。包版本同为 `abp-ng2-module 12.1.0`、`abp-web-resources 6.1.0`。公开侧按锁内 SRI 核对两份 npm tarball 和实装文件，双包侧按登记的冻结锁、两份封存 tarball 的 SHA-256 和逐文件内容核对。两侧实际打入夹具的适配器 FESM 摘要相同，均为 `ba8cbe2796be3dd058029d8c70041881054d5b3551db68698ed254b9fc1662ec`。浏览器实收各自的夹具 bundle 和资源包 `abp.js`。报告分别保存实物来源、归档完整性、实装摘要、构建统计和浏览器实收摘要。[固定双包归档](r5-angular19-package-pair.md#固定输入)

`S` 为合成值 `fixture-storage`，`C` 为另一合成值 `fixture-caller`。每格都通过实装的令牌接口准备并清空存储，通过 DI 获取真实 Angular HttpClient，再由内存 `HttpBackend` 记录接收的全部头值并返回 HTTP 200 及带该请求标识的业务体。

| 调用方认证头 | 存储 | 预期头值及数量 | 公开锁实测 | 封存双包实测 |
| --- | --- | --- | --- | --- |
| 省略 | 空 | 缺失（0） | 缺失（0） | 缺失（0） |
| 省略 | S | `Bearer S`（1） | `Bearer S`（1） | `Bearer S`（1） |
| `Bearer C` | 空 | `Bearer C`（1） | `Bearer C`（1） | `Bearer C`（1） |
| `Bearer C` | S | `Bearer C`（1） | `Bearer C`（1） | `Bearer C`（1） |
| `TestAuth fixture-custom` | 空 | `TestAuth fixture-custom`（1） | `TestAuth fixture-custom`（1） | `TestAuth fixture-custom`（1） |
| `TestAuth fixture-custom` | S | `Bearer S`（1） | `Bearer S`（1） | `Bearer S`（1） |

每侧六格均通过。每格恰有一次 GET，调用方恰收到一次完整的预期回执。移除拦截器后，两侧对照均保留 S、成功 GET 和业务回执，判定仅检出应由拦截器补入的默认 Bearer 缺失。Python 定向回归用构造观测验证缺失、重复、错误完整值、请求次数和业务回执异常的拒绝路径。

本轮证据在验收机 `.git/r5-request-authorization/package/`。正式 `formal/report.json` 的 SHA-256 为 `669942bd161565a502a93ee6a8dccfa722251b972fa00ce21853a2aa264af4de`，命令退出 `0`。报告包含双侧 14 条原始夹具观测与判定，各侧构建原日志及统计同目录留存。Chrome 和两个环回端口均已释放，临时服务目录已清除。

## 公开模板真实 Users 筛选

现场使用 macOS ARM64 和 Chrome for Testing `158.0.8127.88`。模板提交为 `870828ac916c8a7e56e320777a904232f9d64aca`，树为 `f3b8451b1f0084c37543a810c5ac2f2ab420ff07`。复用的公开 production 清单覆盖 1193 个文件，摘要为 `29548975f05bc9bb8b68a69b6d46fd39cba33618a183ba1ea0ec27db1afbbacd`，服务副本只覆盖前后端环回地址。公开前端准备报告摘要为 `141394a1e33fe331720a8c12f7dd097f7670beda7b66e6b0d669a695d1f002fe`，R5 Host/Migrator 准备报告摘要为 `c6c629df263afe0d8454aeea514b2b9c2688ab208d02ddfcc2d41576c0d0fe4b`。本轮核对实际启动的程序集、Chrome 实收的前端入口及运行前后封存实物。[公开前端准备](r5-angular19-user-dialog-lifecycle.md#复跑重名后取消) · [公开后端准备](r5-template-user-role-update-plan.md#复跑公开模板准备)

| 正式运行 `3db63cc800a5d585` | 实际读数 |
| --- | --- |
| 专用 SQL 预读 | `Default` 租户 ID `1`，有 `Pages.Users` 授权的 `admin` ID `2`，筛选词 `durolecheck` 唯一命中用户 ID `3` |
| 浏览器登录后 Session | 请求 `60711.231`，HTTP 200，租户 ID `1`，用户 `admin` ID `2`。同库新增唯一一条匹配的浏览器成功登录记录 |
| Users 初始列表 | 请求 `60711.245`，空 `Keyword`，HTTP 200，主动操作前已加载完成 |
| 用户主动筛选 | 请求 `60711.247`，`GET /api/services/app/User/GetAll`，`Keyword=durolecheck`，Chrome 同一请求 ID 的实发观测为 `Bearer`、`nonemptyBearer=true` |
| 同一筛选的响应和页面 | HTTP 200、业务成功、`totalCount=1`、单项 `durolecheck` ID `3`。同一登录文档 `/app/users` 显示唯一可见行 `durolecheck`，专用库读数前后一致 |

正式回执为验收机 `.git/r5-request-authorization/field/formal/report.json`，SHA-256 为 `d1efd1f49f8f070c342d2f5e7cc7c8d3d50e6b2393b9d6c70552fc943d91fb24`。首次独立实跑也通过。浏览器头观测留存认证方案和布尔值，保留请求、响应、页面和 SQL 的关联字段。Chrome 已退出，Host/Migrator 均退出 `0`，独占 SQL 容器已移除，本轮无独占卷，Host、前端、SQL 端口均释放。

## 交付与 CI 回执

2026-11-30，主仓 `main` 的归档提交 `bc8c098` 与复审候选的提交树均为 `ebf89681ea0a0f805a77fac07197e40ff22615a4`，模板 gitlink 为 `870828ac`。四项任务均已归档，一条需求及四个场景与稳定规范逐字一致。归档时严格校验 16/16（15 份稳定规范及原冻结 ERROR-01），历史归档 46/46。[交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/bc8c098d99b56e249fdd704704ca04829e4efc2d) · [归档任务](../../openspec/changes/archive/2026-11-30-validate-r5-angular19-request-authorization/tasks.md)

三项 Actions 均在首次运行实际检出 `bc8c098`。双侧认证头及 Users 的 Chrome、Host、SQL 结果来自上文的实施阶段报告，交付版判定器对正式报告重放通过。

| 作业 | 实际执行 |
| --- | --- |
| [维护工具 Python](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121610/job/141684775660) | 全套 328/328，含 AUTH-01 19 项、CONF-01 49 项，零失败、零错误、零跳过 |
| [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121605/job/141684775632) | 54/54，零跳过 |
| [R0 基线复验](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46370121588/job/141684775956) | Python 17/17。三套 .NET 共 1,313 项通过、零失败，另有 2 项历史跳过 |

## 复跑实包夹具

在主仓根目录操作。按 [ERROR-01 公开锁准备](r5-angular19-user-dialog-lifecycle.md#复跑-error-01)安装公开锁，准备锁内两份公开 npm 归档。可以使用从模板 `870828ac` 导出的公开冻结实装。若需重建，参考 [公开前端准备](r5-angular19-user-dialog-lifecycle.md#复跑重名后取消)中的 `prepare` 子命令。将 `PUBLIC_INSTALL` 指向 Angular 根目录，`PUBLIC_ARCHIVES` 指向对应归档目录。按[双包准备](r5-angular19-package-pair.md#从普通克隆复跑)用两份封存原件生成并冻结实装，将 `PAIR_INSTALL` 指向双包 `pair-frozen/source/angular`，`PAIR_ARCHIVES` 指向同轮 `inputs`。封存侧需要原件的 SHA-256 匹配登记值。

将 `NODE22` 指向 macOS ARM64 Node.js `22.22.0` 的绝对路径，`CHROME` 指向已登记 Chrome for Testing `158.0.8127.88` 可执行文件。Python 环境需有 Playwright，本轮使用 Python `3.14.7` 和 Playwright `1.59.0`。夹具只需环回服务。[固定浏览器准备](r5-angular19-anonymous-bootstrap.md#复跑-conf-01)

```bash
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-auth01.XXXXXXXX")
python -B eng/r5_angular_request_authorization.py \
  --node "$NODE22" --chrome "$CHROME" \
  --public-install "$PUBLIC_INSTALL" --public-archives "$PUBLIC_ARCHIVES" \
  --pair-install "$PAIR_INSTALL" --pair-archives "$PAIR_ARCHIVES" \
  --output "$WORK/package"

python3 -E -S -B -m unittest discover -s eng/tests -p test_r5_angular_request_authorization.py -v
```

夹具入口会在新输出目录中留存 `report.json`、构建日志和 stats。检查两侧的 `cases`、`nonBearerCompatibility` 和总报告的 `cleanup`。Python 定向回归可独立运行。[实包入口](../../eng/r5_angular_request_authorization.py) · [浏览器夹具](../../eng/r5_angular_request_authorization.ts) · [定向回归](../../eng/tests/test_r5_angular_request_authorization.py)

## 复跑公开模板现场

从主仓根目录执行。按编辑现场和公开后端准备说明取得固定 Chrome、前端 production 和公开 R5 Host/Migrator。将 `PREPARED` 指向公开后端准备目录，`FRONTEND_REPORT` 指向前端准备报告的绝对路径，`BACKEND_SHA` 和 `FRONTEND_SHA` 分别使用上文登记的后端与前端报告摘要。Python 环境需有 Playwright 和 pymssql，Docker 需使用本机 Unix socket 和已准备的固定 SQL Server 镜像。下例使用两个空闲的环回端口。输出目录由现场入口新建。[编辑现场依赖](r5-angular19-user-dialog-lifecycle.md#复跑编辑用户现场) · [模板 production 准备](r5-angular19-user-dialog-lifecycle.md#复跑重名后取消) · [公开后端准备](r5-template-user-role-update-plan.md#复跑公开模板准备)

```bash
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-auth01-field.XXXXXXXX")
python -B eng/r5_angular_request_authorization_field.py \
  --prepared "$PREPARED" --report-sha256 "$BACKEND_SHA" \
  --candidate-report "$FRONTEND_REPORT" --candidate-report-sha256 "$FRONTEND_SHA" \
  --chrome "$CHROME" --host-port 52983 --frontend-port 52984 \
  --output "$WORK/field"

python3 -E -S -B -m unittest discover -s eng/tests -p 'test_r5_angular_request_authorization*.py' -v
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
openspec-cn validate --all --strict --no-interactive
openspec-cn validate --archived --strict --no-interactive
```

现场入口复用专用库的既有合成用户准备。浏览器正常选择租户、登录并进入 Users 页面，初始列表完成后按 Enter 提交一次筛选。查看 `report.json` 的 `sides.r5.field`，核对 `sqlBefore`、`session`、`action`、`requests`、`page` 和 `sqlAfter`。本轮定向回归 19/19、主仓维护工具全套 328/328（含 CONF-01 49/49）。[现场入口](../../eng/r5_angular_request_authorization_field.py) · [现场判据回归](../../eng/tests/test_r5_angular_request_authorization_field.py)
