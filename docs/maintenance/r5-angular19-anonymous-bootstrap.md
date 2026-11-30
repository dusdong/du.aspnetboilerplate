# R5 Angular 19 匿名首次启动

2026-11-28，在 macOS ARM64 上用双包 production 和全公开冻结前端分别从根路径启动固定 Angular `19.2.1` 模板。两侧共用同一公开 R5 `v10.5.2` Web.Host 和一个专用 SQL Server 新库，各自使用新的 Chrome 上下文。双侧独立通过，跨侧比较一致，总入口退出 `0`。这次实测覆盖 BOOT-01 匿名首次访问及 CONF-01 的部分初始化字段，停在可见的空登录表单。验收要求已同步至稳定规范，四项任务已归档。[验收设计](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-bootstrap/design.md) · [稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名首次启动) · [归档任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-bootstrap/tasks.md)

## 固定输入与共享环境

- 固定模板提交为 `2e9536872673a7ff1986a19e798c51684d16afe5`。双包的两份封存 tarball 与全量实装逐文件吻合。复算的适配器及资源包 SHA-256 分别为 `b8939f43e0c05afafcbfb8371c99646006565dc4a613698fd39b6c6b4aa3a2bd` 和 `93c66026539a1c22740b893f4ff8b6213b80e5a9ccbee247c79f651e2648a126`，登记的 SRI 和冻结锁均吻合。双包的同次构建统计 SHA-256 为 `4ce5ece50131399eb9b187707361d8878bf58da2def6b60f628a204a8110bda6`。适配器 FESM 为实收 `chunk-N46DCMOX.js` 贡献 8985 字节。已核对同次读取的九个全局脚本、实际资源包字节及全局脚本输出。复用登记的 Node `22.22.0`、Yarn `1.22.22` 构建实物。[双包来源与构建回执](r5-angular19-package-pair.md#冻结锁与同次来源)
- 双包和公开冻结前端分别核验 1193 个生产文件。双包原始整表摘要为 `b728ead007ff14397d4fe31bfbd160790ab5d7e8d33a22047bef0830c3af6955`，公开冻结整表摘要为 `59203802dd274be9c00c041d1529238d72bd7ddc914a8f84224fbd84923bce37`。静态服务副本各自只改应用配置中的两个 URL，原件在运行前后核验一致。V7 离线入口接收登记公开冻结件，拒绝借用公开清单的双包副本，退出码依次为 `0`、`1`。[公开冻结件及核验](r5-public-angular-rebuild.md#准备和离线核验) · [V7 输入与角色编辑](r5-angular-user-role-edit.md#复跑与证据)
- 先按报告 SHA-256 `c6c629df263afe0d8454aeea514b2b9c2688ab208d02ddfcc2d41576c0d0fe4b` 核对 R5 的两个 Release 入口、文件和还原证据。正式运行 SDK 为 `10.0.404`，两个 .NET 进程实际共享运行时均为 `10.0.15`。Host 回执保留程序集的实际加载路径、摘要和映射组件身份。Migrator 的实际连接指向 Developer `16.0.4236.2` 实例 `r5-role-7641c8871b2266b2`，库 `r5_role_7641c8871b2266b2_r5`，数据库 ID `5`、GUID `C8965783-57ED-43BB-9B4C-38B2EC979F49`。从零业务表完成 30 个 EF Core `10.0.15` 标准迁移并读回必要种子。两侧实际服务均由 PID `32939` 的 Host 提供，库身份在两侧启动前及完成后相同。[R5 公开准备](r5-template-user-role-update-plan.md#复跑公开模板准备)

## 浏览器实测

| 观测 | 全公开冻结前端 | 双包候选 |
| --- | --- | --- |
| 新 Chrome `158.0.8127.37` 上下文 | `127.0.0.1:52462`，初始 Cookie 0 | `127.0.0.1:52463`，初始 Cookie 0 |
| 首个主文档 | 根路径直接 HTTP 200，实收 index 匹配；同一文档到 `/account/login` | 根路径直接 HTTP 200，实收 index 匹配；同一文档到 `/account/login` |
| 静态脚本 | 12 个实收 JS 均匹配，包括 `main-PZGEMKYC.js`、`scripts-4V6IZ3AB.js` | 12 个实收 JS 均匹配，包括同名入口、全局脚本及候选适配器 chunk |
| 初始化 | 应用配置 → `GetAll` → `GetCurrentLoginInformations`，各一次 HTTP 200 | 同顺序，各一次 HTTP 200 |
| Host 和 CORS | `127.0.0.1:52461`，两次 OPTIONS 204，两个 GET 均允许公开前端来源 | 同一 Host，两次 OPTIONS 204，两个 GET 均允许双包前端来源 |
| 匿名与界面 | 宿主侧，无用户或租户；空表单，三项本地化值对应 | 宿主侧，无用户或租户；空表单，三项本地化值对应 |

两个实收 index 的 SHA-256 都是 `eb6d4967b6520d53928c759b849e553f77d9073d459973f23983aa0fd5bdb065`，双包候选 chunk 的实收摘要为 `1c93d0ac4d0337ff2cccb659140cb73e762c662ee90c9f3f1baa8e7e61363fa0`。观测窗口在登录表单可见、主文档和所需脚本及初始化回执到齐后截取。两侧截取时各有三个字体请求仍在进行。两端均无未捕获页面异常、认证提交、租户可用性查询、角色操作或 SignalR 协商与连接。

两侧实际业务成功响应均保留显式 `null` 的用户与租户，`GetAll` 的当前语言是 `en`，时钟为 `unspecifiedClockProvider`。本地化值 `Log in`、`User name or email` 和 `Password` 对应标题、提交按钮及占位文本。Session 应用版本均为 `9.3.0`，`releaseDate` 均为 `2026-11-27T17:15:15.9744467+08:00`，`features` 均为 `{}`。应用配置的 `localeMappings` 跨侧相同，URL 按各侧服务和同一 Host 核对。

## 从普通克隆复跑

从主仓根目录使用 macOS ARM64、Python 3、`playwright`、`pymssql`、本机 Chrome、已登记的 .NET 安装及本机 Docker。实测为 Python `3.14.7`、Playwright `1.59.0` 和 pymssql `2.3.13`。按冻结指南准备 `PUBLIC_SOURCE`，按双包指南复跑并登记 `PAIR_ANGULAR`、`PAIR_INPUTS` 和 `PAIR_READS`，三者分别为 `pair-frozen/source/angular`、两份归档所在的 `inputs` 和本次 `pair-frozen/global-reads.jsonl`。使用双包指南引用的新版观测代码直接产生读取记录。从公开准备步骤取得 `PREPARED` 和独立登记的 `REPORT_SHA256`。将 `CHROME` 指向本机 Chrome 可执行文件，三个示例端口须为空闲环回端口。[公开前端准备](r5-public-angular-rebuild.md#准备和离线核验) · [双包重建](r5-angular19-package-pair.md#从普通克隆复跑) · [后端准备](r5-template-user-role-update-plan.md#复跑公开模板准备)

```sh
docker pull --platform linux/amd64 \
  mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-anonymous.XXXXXXXX")"
python -B eng/r5_angular_anonymous_bootstrap.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --chrome "$CHROME" --host-port 52461 --public-port 52462 --pair-port 52463 \
  --output "$WORK/formal"
```

重建双包时，原始产物继续匹配登记整表。归档包装摘要变化时，入口核对登记的逐文件内容，并按实际归档 SHA-1 校验对应锁定位，再比对其余冻结锁。实测沿用登记的同次统计摘要。独立重建如果统计文件摘要变化，按双包指南核对同次构建及脚本来源后，通过 `--stats-sha256` 传入当次已登记的摘要。入口仍核对 FESM、实际全局脚本读取及相应浏览器字节。若某侧输入不可核验或前端端口无法绑定，满足自身和共享前提的另一侧继续，整体退出非零。收尾核对本轮实际绑定的监听。报告用各侧状态和跨侧比较结果区分缺少前置输入、启动失败和两侧观测差异。

## 证据与收尾

正式实跑记录在验收机的 `.git/plan-r5-angular19-anonymous/implementation/revision/formal/`。其中 `report.json` 的 SHA-256 为 `b7b8975621708a4a355e9dbf91c0be39aecb4ee5a071b0a0876e775552cdfa49`。目录内保留两侧服务清单、白名单浏览器证据、两个进程及 SQL 读回。初版实跑证据与复审修订的报告均已保留。两端静态服务、Chrome、Host 和 Migrator 已关闭。专用 SQL 容器及库已移除，未产生匿名卷。四个本轮环回端口均已释放，临时服务目录及进程环境目录已清理。

分别传入错误的双包统计摘要和缺失的公开输入，各次仅受阻侧不启动，合格侧实际通过，整体均退出 `1`。用正式报告回放错误脚本字节、缺少回执、非匿名、HTTP 跳转、单侧受阻和两侧局部自洽但值不同，均被拒绝。复审修订中，用公开观测代码调用固定 Angular 实装中的全局脚本构建器，生成的九条读取记录均原样通过来源核验。独立占用公开前端端口时，双包侧实际通过，占用者的监听仍可连接。定向判定和全套 Python 回归分别通过 11 项和 96 项。

本轮未执行登录、租户切换、角色业务、SignalR、其他平台或发行。前端和后端构建沿用经核验的封存输入。

### 封存归档身份复审

2026-11-28 离线复核两份封存 tarball 的 SHA-256、SRI、锁定位 SHA-1 和全部实装文件，适配器 25 个文件、资源包 42 个文件均逐字节吻合。适配器原件的 64 位 SHA-256 已在上文更正。正式报告原样保留，`sides.pair.input.packages.abp-ng2-module` 的实际 `sha256` 一直正确。入口登记的封存摘要漏写 `fb`，因此报告将适配器的 `matchesSealedArchive` 记为 `false`，资源包记为 `true`。[双包原件登记](r5-angular19-package-pair.md#固定输入)

该字段描述归档与封存原件的字节匹配。原报告的内容、实装、锁和构建核验均通过，双侧浏览器结果仍为 `passed`，跨侧为 `equal`。本次离线修复沿用原始浏览器和 SQL 证据，Chrome 和 SQL Server 均未重跑。稳定规范已同步，三项修复任务已归档。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-匿名启动双包输入报告准确标记封存归档) · [封存身份修复归档](../../openspec/changes/archive/2026-11-28-fix-r5-angular19-sealed-archive-identity/tasks.md)

修正后的 `verify_pair` 直接读取双包证据目录 `.git/plan-r5-angular19-pair/implementation/` 中的 `inputs/`、`frozen/source/angular/` 及 `frozen/global-reads.jsonl`。两份原件、原实装的 25/42 个文件、同次统计、九条全局脚本读取及 1193 个 production 文件均核验通过。历史正式报告仍为上述 SHA-256 `b7b8975621708a4a355e9dbf91c0be39aecb4ee5a071b0a0876e775552cdfa49`。完整的 `sides.pair.input` 中唯一变化是适配器的 `matchesSealedArchive` 从 JSON `false` 变为 JSON `true`。资源包始终为 `true`，其他字段、类型及结构均一致。[回放判定](../../openspec/changes/archive/2026-11-28-fix-r5-angular19-sealed-archive-identity/design.md#decisions)

验收机从主仓根目录执行 `python3 -B .git/review-r5-sealed-archive/implementation/replay-formal.py`，退出 `0`。同目录的 `formal-replay.json` 保存完整双包输入和逐文件证据，SHA-256 为 `617025c06aac25fa2e6d67a62f34611756217e83779f94866df368e98578f6cb`。

按双包指南的独立摘要，旧登记值在定向回归中仅适配器断言失败，修正后 17 项全部通过。同一份重包装适配器和原样资源包在旧锁下被拒绝，仅更新适配器的 `resolved` SHA-1 后通过，两包分别标记为 `false` 和 `true`。归档内容、实际安装或其余冻结锁偏离的独立反例分别在对应校验处被拒绝。[独立摘要](r5-angular19-package-pair.md#固定输入)

主仓 Python 回归通过 102 项。定向、全仓 16 项和历史归档 31 项 OpenSpec 严格校验、文档相对链接及锚点和差异检查均通过。

### 修复交付读回

2026-11-28 核对 GitHub `main` 为 `7e2a193df4df6e91536e22438c722ee3331de9f4`，该提交的 `verify-r0` 通过。10 个交付文件的 Git blob 全部对账，3 项归档任务已复核，稳定规范与增量的一项要求及六个场景逐字一致。归档后复核稳定规范 15/15、历史归档 32/32，Python 回归重跑 102 项通过。独立核对两份真实 tarball、原始正式报告及离线回执的摘要。Chrome 和 SQL Server 证据来自原匿名首次启动实跑。[GitHub 交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/7e2a193df4df6e91536e22438c722ee3331de9f4) · [GitHub Actions 回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46129306876) · [归档任务](../../openspec/changes/archive/2026-11-28-fix-r5-angular19-sealed-archive-identity/tasks.md)

## TENANT-01 匿名租户切换

2026-11-28，两侧在 macOS ARM64 上分别用新 Chrome 上下文通过真实模板弹窗完成宿主 → `Default` → 宿主。两侧与跨侧分别为 `passed`、`passed` 和 `equal`，命令退出 `0`。BOOT-01 原有入口仍在首次到达未选择租户的空登录表单时结束。[验收设计](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-tenant-switch/design.md) · [实施任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-tenant-switch/tasks.md)

| 阶段 | 双侧实际浏览器及 API 证据 |
| --- | --- |
| 初始宿主 | 根路径直接收到本侧 production index（HTTP 200），在同一文档进入登录页。当前租户未选择，真实弹窗输入为空，租户 Cookie 缺省，GetAll 为宿主（2），Session 无租户。 |
| 选中 `Default` | 唯一一条租户可用性 POST 实收 HTTP 200、业务成功及 `Available`，租户 ID 为 SQL 种子的 `1`，随后进入新主文档。GetAll 为租户（1），Session 租户 ID、租户名和显示名与 SQL 一致，Cookie 匹配种子，真实弹窗预填 `Default`。 |
| 返回宿主 | 清空后由保存动作进入第三个主文档，仍到达 `/account/login`。该窗口无额外选择 POST，租户 Cookie 已移除，本阶段实收 GetAll 和 Session 恢复宿主语义。 |

三阶段均显示同一本地化的空登录表单。每个文档独立取得本侧应用配置、GetAll 和 Session 各一次，用户和模拟身份持续为空。两个宿主阶段的连字符头缺省，已选租户的三条 GET 均实际携带该头且匹配种子。点号头在应用配置和 GetAll 随阶段变化，Session 实测缺省。每侧七条 OPTIONS 预检独立记录。报告使用主框架 `loaderId` 和请求 `requestId` 核对每次响应，并把 Chrome 实读的 `PerformanceNavigationTiming.type` 绑定到对应主文档。两侧三阶段原值均为 `navigate → reload → reload`，再用清空后的文档独立核对宿主回执。

Chrome 为 `158.0.8127.37`，.NET SDK 为 `10.0.404`，运行时为 `10.0.15`。标准 Migrator 在本轮独占 SQL Server Developer `16.0.4236.2` 实例中迁移新库。实际服务端为 `r5-role-649cb3332b603b18`，库为 `r5_role_649cb3332b603b18_r5`，数据库 ID 为 `5`，GUID 为 `3FA9E509-2EA0-46C9-AC17-10FDC4E5E063`。库身份、30 条迁移及启用的共享库租户种子 `(1, Default, Default)` 前后读回一致。SQL 会话按 PID 对账到同一实际 Web.Host。三个应用环回监听分别为全公开前端 `52462`、双包前端 `52463` 和 Web.Host `52461`，另有容器分配的独占 SQL 环回端口。

### 复跑 TENANT-01

沿用本文[普通克隆准备说明](#从普通克隆复跑)的公开冻结前端、双包实物及独立登记的后端准备报告。正式运行使用两份封存 tarball，两个 `matchesSealedArchive` 均为 `true`，对应前端各有 1193 个冻结文件。实际环境为 Python `3.14.7`、Playwright `1.59.0` 和 pymssql `2.3.13`。先按准备说明取得登记的 SQL 镜像和所需工具，再从主仓根目录执行。

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-tenant-switch.XXXXXXXX")"
python -B eng/r5_angular_anonymous_tenant_switch.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --chrome "$CHROME" --host-port 52461 --public-port 52462 --pair-port 52463 \
  --output "$WORK/formal"
```

正式证据位于验收机的 `.git/plan-r5-angular19-tenant-switch/implementation/formal-v3/`。其中 `report.json` 的 SHA-256 为 `6b9d7fb77c8af3904a9dcf3c1c1366eac5be277b5f9435b573707b20f9a140ae`。报告记录原始白名单网络事件、DOM 实读、SQL 前后回执及进程退出状态，并随附两份服务清单。两侧上下文、Chrome、静态服务、Web.Host 和 Migrator 均已退出，独占容器及新库已移除，四个端口已释放，无卷或临时服务目录残留。两侧原前端、两份 tarball 及后端准备输入复核通过。实测范围到返回宿主空表单为止，登录提交、已鉴权切换、失效租户、角色业务、SignalR、其他平台与发行仍属各自验收范围。

错误的双包构建统计摘要使该侧在输入核验时受阻，全公开侧仍实测通过。占用全公开侧端口时，双包侧仍实测通过，原监听可连接。两次命令均按预期退出 `1`。从正式回执用同内容的初始宿主 GetAll 替换返回宿主回执，两侧均拒绝。旧 BOOT-01 独立复跑退出 `0`，两侧均只有首次启动的一个主文档。同 URL 的 Chrome 对照中，普通链接加载了新文档且返回 `navigate`。将该实读值代入任一次保存后的正式回执时，两侧均判失败。主仓匿名场景定向回归 39 项、全套 Python 回归 124 项通过。

### TENANT-01 归档与交付核对

2026-11-28，本地归档前已按最终清单核对 11 份候选文件及上列正式报告摘要。一条要求及五个场景已同步至稳定规范，四项实施任务已归档。39 项定向回归、124 项全套 Python 回归、双侧 Chrome / SQL Server 实跑和 12 次离线反例回放均为本地证据。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名租户切换) · [归档任务](../../openspec/changes/archive/2026-11-28-validate-r5-angular19-anonymous-tenant-switch/tasks.md)

2026-11-28，TENANT-01 已交付至 GitHub `main` 的 `b1dd9a27528db78bac5cfa33787a23f439e8ba03`。回读远端提交树，13 个交付文件的 Git blob 均一致。该提交触发的 `verify-r0` 已完成并通过，R0 Python 定向验证与 R0 完整复验均成功。CI 的 Python 入口只运行 `test_verify_r0.py`。本节的 TENANT-01 浏览器、SQL Server 和定向回归结果来自本地验收。[GitHub 交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/b1dd9a27528db78bac5cfa33787a23f439e8ba03) · [GitHub Actions 回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46157795310) · [工作流](../../.github/workflows/verify-r0.yml) · [CI 测试入口](../../eng/tests/run_verify_r0_tests.py)

## LANG-01 匿名宿主语言切换

2026-11-28，两侧各用新 Chrome 上下文，通过登录页实际显示的 `Français` 和 `English` 链接完成 `en → fr → en`。全公开侧和双包侧均为 `passed`，跨侧为 `equal`，命令退出 `0`。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可对照双包候选的匿名宿主语言切换) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-language-switch/tasks.md)

| 实测项目 | 初始英语 | 切至法语 | 返回英语 |
| --- | --- | --- | --- |
| Chrome 主文档导航类型 | `navigate`，根路径 HTTP 200 并在同一文档进入登录页 | `reload` | `reload` |
| 前端语言 Cookie | 缺省 | `fr` | 显式 `en` |
| GetAll 实发 `.AspNetCore.Culture` | `c=null\|uic=null` | `c=fr\|uic=fr` | `c=en\|uic=en` |
| 应用配置和 Session 实发 `.AspNetCore.Culture` | 缺省 | `fr` | `en` |
| 三条初始化 GET 实发 `Accept-Language` | 浏览器默认 `en-US` | `fr` | `en` |
| GetAll 当前语言与独立核对的登录标题和按钮 | `en`，`Log in` | `fr`，`Se connecter` | `en`，`Log in` |
| 英法链接中可点击的入口 | `Français` | `English` | `Français` |

每侧的三个主文档各有独立 loader 和请求标识。每个文档实收本侧 production index、入口、全局脚本及应用配置，双包侧还实收候选适配器 chunk。应用配置 → GetAll → Session 各一次 HTTP 200，GetAll 和 Session 的响应允许各自前端来源。每侧有六条独立记录的 OPTIONS。三阶段均为匿名宿主（2），用户、租户和模拟身份均为空。两侧共 18 条初始化 GET 按各自请求标识读到 Chrome 实发头，`Abp-TenantId` Cookie 均缺省。登录页作用域的 Cookie 快照也没有租户值。三个文档显示的空表单占位文本与各阶段响应相符，每阶段可见语言入口与该文档的 GetAll 对齐。初始 Chrome 首选语言独立实读为 `en-US`。首文档的实发头按缺省、已知值或其他表示记录，跨侧比较只区分该默认头是否发出。法语和返回英语阶段继续逐条要求实发 `fr` 或 `en`。

实际环境为 macOS ARM64 `27.2.1`、Chrome `158.0.8127.37`、Python `3.14.7`、Playwright `1.59.0`、pymssql `2.3.13`、SDK `10.0.404` 和 .NET 共享运行时 `10.0.15`。两份封存包的 `matchesSealedArchive` 均为 `true`，两侧各使用 1193 个冻结 production 文件。标准 Migrator 在隔离的 SQL Server Developer `16.0.4236.2` 实例 `r5-role-2914bb8bb5e1bfec` 建立专用新库 `r5_role_2914bb8bb5e1bfec_r5`，数据库 ID `5`、GUID `C6C72C52-8A83-47EB-941D-950A8A36443F`。浏览器运行前后库身份、30 条迁移和宿主 `en`（`English`）、`fr`（`Français`）种子一致，两条种子均唯一、启用且未删除。Web.Host PID `71129` 的实际 SQL 会话在两侧对账到同一个新库。

### 复跑 LANG-01

按[普通克隆准备说明](#从普通克隆复跑)准备全公开冻结前端、后端报告和独立报告摘要。双包侧需要与[固定输入登记](r5-angular19-package-pair.md#固定输入)摘要匹配的两份封存 tarball，以及相应冻结实装、production、同次统计和实际脚本读取记录。在主仓根目录使用三个空闲环回端口运行。

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-language-switch.XXXXXXXX")"
python -B eng/r5_angular_anonymous_language_switch.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --chrome "$CHROME" --host-port 52461 --public-port 52462 --pair-port 52463 \
  --output "$WORK/formal"
```

正式证据保存在验收机的 `.git/plan-r5-angular19-language-switch/implementation/review-revision/formal/`，`report.json` 的 SHA-256 为 `ce6a76549392c95a91bf312a27ad50009970eed2ea16eb3961ec0d9ebef9977d`。报告及兄弟目录的命令回执保留两个生产清单、白名单 DOM 和网络证据、Host 与 Migrator 的运行身份、SQL 前后读回及退出码。成功与失败运行均读回本轮资源终态。正式运行的两个浏览器上下文、Chrome、两个静态服务、Host 和 Migrator 已关闭，专用 SQL 容器及库已移除，四个端口释放，临时服务目录已清理，无残留卷。原件摘要和后端准备输入复核通过。

单独重包装适配器和资源包后，各只更新对应的锁定位。两组分别从无 `dist` 和 Angular 构建缓存的独立冻结实装副本完整运行 production 构建。各组的九条全局脚本读取、`stats.json` 和产物来自同一次构建，两个 `dist` 均有 1196 个文件并与原固定目录逐文件吻合。两组输入均通过校验，标记依次为 `(false, true)` 和 `(true, false)`，BOOT-01 双侧均通过。LANG-01 分别报告不匹配的包名和实际 SHA-256，并在创建双包侧上下文前阻止该侧。全公开侧完成整个往返，整体退出 `1`，预先占用的双包侧监听仍可连接。独立反例中，仅应用配置实际携带路径限定的租户 Cookie 时，登录页 Cookie 快照依然干净，GetAll 和 Session 依然为匿名宿主，LANG-01 仍拒绝该侧。对应用配置屏蔽实发头采集也拒绝该侧，两次的另一侧均通过。错误的双包构建统计摘要也使该侧在输入阶段受阻，全公开侧通过。错库身份和停用法语种子分别使两侧在 Chrome 启动前受阻。

匿名入口定向 Python 回归通过 54 项，全套通过 139 项。OpenSpec 定向及全仓严格校验均通过。

2026-11-29，LANG-01 已交付至 GitHub `main` 的 `bc55f69ea31dc30fea646cca5e6600e908e11824`。该提交推送触发的 `verify-r0` 完成了 R0 Python 定向验证、完整基线复验及证据上传，其中 Python 步骤只运行 `test_verify_r0.py`。本节的 LANG-01 双侧 Chrome、SQL Server 和匿名入口定向回归结果来自本地验收。[GitHub 交付提交](https://github.com/dusdong/du.aspnetboilerplate/commit/bc55f69ea31dc30fea646cca5e6600e908e11824) · [GitHub Actions 回执](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46201942464)

实测到返回英语的匿名空登录页为止。登录提交、已鉴权语言设置、租户语言配置、其他文化或平台与发行属于各自验收范围。

## CONF-01 随身份变化加载用户配置

2026-11-29 正式运行 `0776d2107a1f968d` 在 macOS ARM64 使用 Chrome for Testing `158.0.8127.88`。Angular `19.2.1` 的全公开和双包冻结前端各核验 1193 个生产文件，双包侧的适配器和资源包均匹配封存原件。两侧使用独立隐私上下文，共用公开 `v10.5.2` R5 Web.Host 和标准 Migrator 创建的专用 SQL Server `16.0.4236.2` 新库 `r5_role_0776d2107a1f968d_r5`。运行前后库标识相同，库内有 30 个标准迁移、零条宿主 `App.UiTheme` 覆盖。两侧 Host 实际连接与该库一致。SQL 只读核对到 `Default` 租户 ID `1`、`admin` 用户 ID `2`、Admin 角色和 `Pages.Users` 授权。

| 实际操作 | 两侧一致的普通业务观察 |
| --- | --- |
| 从根路径打开匿名宿主，再在租户弹窗选择 `Default` | 宿主 GetAll、页面设置表及设置 API 均读到 `red`。租户选择触发一次成功 POST 和整页重载。两份主文档均无用户，页面权限为 `false`。 |
| 从登录表单登录并打开 Users | 登录后的两份初始化请求带 Bearer，GetAll 和 Session 对应 SQL 种子，页面权限为 `true`。Users 菜单触发独立的自动列表请求。 |
| 依次搜索零命中词和 `admin` | `conf01-no-match-74b89e231` 返回总数 `0`、空结果和零条真实数据行。随后 `admin` 返回总数 `1`、唯一用户 ID `2`，同页显示一条 `admin` 数据行。 |
| 从 Users 页顶部菜单正常退出 | 新主文档显示空登录表单，`Default` 仍被选中，GetAll 和 Session 无用户。两处权限定义仍在，授予消失，页面权限恢复为 `false`。 |

**Chrome for Testing 的 CONF-01 双侧本地补验通过。** 两侧各自的初始隐私上下文无认证 Cookie。退出前，完整清单均显示 `/` 作用路径上的 `Abp.AuthToken` 和 `enc_auth_token` 非空。退出后，全上下文清单均只剩空的 `Abp.AuthToken`。新 GetAll 和 Session 各自无 Bearer 和非空认证 Cookie，`Default` 保留，匿名权限恢复。原版 Chrome `158.0.8127.37` 历史报告的全上下文存储仍为缺项。稳定规范已同步，六项任务已归档。[稳定规范](../../openspec/specs/template-maintenance-package-consumption/spec.md#requirement-固定-angular-19-模板可从匿名宿主进入租户用户列表并退出) · [归档场景](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-user-configuration/specs/template-maintenance-package-consumption/spec.md) · [归档任务](../../openspec/changes/archive/2026-11-29-validate-r5-angular19-anonymous-user-configuration/tasks.md)

请求证据绑定打开 Users 后的正常第一方请求、退出后的新主文档和两条初始化请求。存储证据由测试浏览器在自身隐私上下文中按环回域枚举所有路径及分区，浏览器内投影为空或非空。同名同路径只要有一项非空，存储投影就为非空；实发请求逐项核对发送状态和空值状态。流程核对两侧上下文相异，各侧三份主文档隶属同一标签页及上下文。报告只存状态、作用路径和归属标识。[Chrome 请求和 Cookie 类型](https://raw.githubusercontent.com/ChromeDevTools/devtools-protocol/master/pdl/domains/Network.pdl) · [Chrome Cookie 存储接口](https://developer.chrome.com/docs/extensions/reference/api/cookies)

### 复跑 CONF-01

按[普通克隆准备说明](#从普通克隆复跑)取固定前端、两份封存 tarball 和公开后端准备报告。确认模板子模块已初始化，三个示例端口可供本轮独占使用。从主仓根目录执行。

全上下文存储补验使用官方发行的 macOS ARM64 Chrome for Testing `158.0.8127.88`。归档 SHA-256 为 `6caf16b007aafaf6d4a4db252262be8ebbf0d91a2af005257e388996dbe463d6`。将 `CHROME` 指向解包后的测试浏览器可执行文件，加上 `--test-browser`。入口校验实际浏览器可执行文件及框架摘要。[Chrome for Testing 发行清单](https://googlechromelabs.github.io/chrome-for-testing/158.0.8127.88.json)

本机 macOS 深度签名校验退出 `1`。本轮保留该结论，另核对了官方下载对象的 MD5、归档 SHA-256、可执行文件及框架摘要。复审逐项对照封存 ZIP 和解包副本，应用包内 341 个普通文件的内容和 5 个符号链接的目标均一致，共 346 项；ZIP 中应用包外另有 4 个普通文件也匹配。

```sh
WORK="$(mktemp -d "${TMPDIR:-/tmp}/r5-angular-user-configuration.XXXXXXXX")"
python -B eng/r5_angular_anonymous_user_configuration.py \
  --prepared "$PREPARED" --report-sha256 "$REPORT_SHA256" \
  --public-source "$PUBLIC_SOURCE" --pair-build "$PAIR_ANGULAR" \
  --pair-inputs "$PAIR_INPUTS" --global-reads "$PAIR_READS" \
  --test-browser --chrome "$CHROME" --host-port 52501 --public-port 52502 --pair-port 52503 \
  --output "$WORK/formal"
```

### 只读复核正式报告

从主仓根目录指定原始报告及其独立登记的 SHA-256，保留报告同目录的两份服务清单。

```sh
python -B eng/r5_angular_anonymous_user_configuration.py review \
  --report "$CONF_REPORT" --report-sha256 "$CONF_REPORT_SHA256"
```

复核命令从已封存的正式报告读回模板、双侧服务及 Host/SQL 身份，重新核对页面、请求和回包。它与现场入口使用同一个退出判定器。若报告已有同次运行的状态观测，则按侧、退出前后主文档和两条新请求 ID 核对归属，再判断 Cookie 状态。摘要区分证据缺失、归属错误和状态不符。总判定还核对报告中的进程、专用 SQL、监听端口和临时目录终态。曾在浏览器阶段失败的一侧保留现场首个失败及阶段，另一侧独立复核。复核期间原始报告保持只读。

验收机返修实跑报告为 `.git/plan-r5-angular19-user-configuration/implementation/formal-review-revision/report.json`，SHA-256 为 `c79b4c09283f85673ece13e818cb3455cabb65ac4496b57fcc9d53a879577126`。上轮报告 `formal-candidate/report.json` 的 SHA-256 仍为 `03e4f61232b5c793a6d947f63a984265bd4020656491387b3b6b5451fbb4222b`。两份报告复核均退出 `1`，上轮报告中新初始化请求的 `Authorization` 头状态为未观测。返修实跑的两个上下文、Chrome、Host 和 Migrator 已关闭，专用 SQL 容器已移除，四个环回端口释放，无遗留任务卷或临时服务目录。

本次复核入口修订复用了上述实跑报告。Python 3.12 的单文件发现运行无需额外模块路径，CONF-01 定向 30/30、既有 R5 三组 54/54、全套 Python 173/173 通过。

正常会话原始报告为 `.git/plan-r5-angular19-user-configuration/implementation/normal-session-final/report.json`，SHA-256 为 `6ab4a0b759d66154912bdb898d84d7c62a6373b84d3212447a16a64c15b36438`。旧入口当时退出 `0`，已撤回该整体通过结论。按修正后的判定器只读复核，两侧实发认证状态通过，全上下文存储状态均为缺失，整体退出 `1`。原始报告和双侧资源终态保持原样。本轮复用现场证据，修正后的 Python 3.12 单文件定向回归 41/41、既有 R5 三组 54/54、全套 Python 184/184 通过。

Chrome for Testing 补验报告为 `.git/plan-r5-angular19-user-configuration/implementation/test-browser-formal-final/report.json`，SHA-256 为 `b24821fce253a449b8ae82b4130d2553e814adb37ff11c99143d29d86ef5c9e2`。两侧均通过，普通业务观察一致，正式入口与只读复核均退出 `0`。两侧隐私上下文、测试浏览器、Host 和 Migrator 已关闭，专用数据库容器已移除，四个环回端口已释放。Python 定向 46/46、既有 R5 三组 54/54、全套 Python 189/189 通过。

分区归并修正后的正式报告为 `.git/plan-r5-angular19-user-configuration/implementation/test-browser-formal-partitions/report.json`，SHA-256 为 `3ec6b3d0834959eb6586693848252571ad5dba2239f540d10c142feddf5c7931`。新一轮退出 `0`，双侧各自通过且业务观察一致。新旧两份 Chrome for Testing 报告均通过只读复核。同名同路径的两空、两种空与非空顺序及单侧不符合用合成数据验证。修正后定向 49/49、既有 R5 三组 54/54、全套 Python 192/192 通过。

### CONF-01 GitHub CI 回执

实施提交 `db01920e826b45790f2ffa211834a39bae5d40aa` 推送到 `main` 后，R0 与 R5 均通过。R0 的 Python 定向 17/17、完整基线复验与证据上传均通过，产物为 `verify-r0-1`（ID `15293554731`）。R5 用 Python `3.12.10` 实跑 BOOT-01 17 项、TENANT-01 22 项和 LANG-01 15 项，共 54 项，零失败、零错误、零跳过，退出 `0`。CONF-01 的 Chrome for Testing 和 SQL Server 双侧验收、49 项定向测试及 192 项全套 Python 结果均来自本地。[R0 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46221676263) · [R5 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46221676249)

2026-11-29 按回执提交 `60ef394` 重新核对。稳定规范与归档的一项要求、七个场景逐字一致，六项任务已完成。只读复核分区修正后的正式报告退出 `0`，原版 Chrome 的历史报告因全上下文存储缺项退出 `1`。独立导出主仓提交可复跑 CONF-01 49/49 和匿名三组 54/54；使用带 Git 元数据的干净浅克隆可复跑全套 192/192。[回执提交](https://github.com/dusdong/du.aspnetboilerplate/commit/60ef3945f2210c55689fcf0d0c1609686899226c)

## 主仓 R5 匿名判定回归

2026-11-29，GitHub Actions 在完整主仓检出上使用标准库 Python `3.12.10` 执行 `verify-r5-anonymous`。两次自动运行都退出 `0`，检查结论均为 `success`。 [维护基线规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-主仓-ci-按组验证-r5-匿名判定) · [归档任务](../../openspec/changes/archive/2026-11-29-add-r5-anonymous-regression-ci/tasks.md)

- **main 实施**。推送事件为 `push`，分支为 `refs/heads/main`，`before` 为 `92d1c9e103004964b70d46cc5dfca3545e17e000`。`after`、运行的 `head_sha` 和日志的实际检出均为 `a7992472f60f3d54e9b63726ae285497a9436a48`。 [实施提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a7992472f60f3d54e9b63726ae285497a9436a48) · [R5 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46208631386) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46208631386/job/141177035685)
- **单文件自动触发**。向已存在的 `refs/heads/codex/r5-anonymous-ci-evidence-9ba99c4d847f` 第二次推送，事件为 `push`。`before` 为 `a7992472f60f3d54e9b63726ae285497a9436a48`。`after`、运行的 `head_sha` 和日志的实际检出均为 `9ba99c4d847f8260e773b41d1dedece4553b4a9d`。两提交间唯一变更为 `eng/r5_angular_anonymous_language_switch.py` 的注释。取证提交未进入 `main`，取证分支已清理并回读确认。 [单文件提交](https://github.com/dusdong/du.aspnetboilerplate/commit/9ba99c4d847f8260e773b41d1dedece4553b4a9d) · [R5 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46208770214) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46208770214/job/141177485583)

| 组 | main 实施与单文件触发各自的发现／实际执行／失败／错误／跳过 |
| --- | --- |
| BOOT-01 | 17 / 17 / 0 / 0 / 0 |
| TENANT-01 | 22 / 22 / 0 / 0 / 0 |
| LANG-01 | 15 / 15 / 0 / 0 / 0 |
| 总计 | 54 / 54 / 0 / 0 / 0 |

同一 `main` 实施提交的 `verify-r0` 成功完成 17 项 Python 定向验证、完整基线复验和证据上传。R5 检查覆盖匿名证据判定。固定 Angular 模板的 Chrome 和 SQL Server 实测分别见本页的 BOOT-01、TENANT-01 和 LANG-01 记录。 [R0 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46208631303) · [BOOT-01](#浏览器实测) · [TENANT-01](#tenant-01-匿名租户切换) · [LANG-01](#lang-01-匿名宿主语言切换)

从主仓根目录用 Python 3.12 复跑。 [工作流](../../.github/workflows/verify-r5-anonymous.yml) · [入口](../../eng/tests/run_verify_r5_anonymous_tests.py)

```sh
python3 -E -S -B eng/tests/run_verify_r5_anonymous_tests.py
```

## 主仓维护工具 Python 回归

保留 Git 元数据，从普通主仓克隆的根目录用 Python 3.12 标准库复跑。主仓浅克隆即可，无需初始化子模块或准备浏览器、SQL Server 和现场报告。[本地入口](../../eng/tests/run_verify_maintenance_python_tests.py)

```sh
python3 --version
python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py
```

入口分别输出 `CONF-01` 和 `FULL` 的发现、实际执行、失败、错误、跳过和退出状态，最后输出 `TOTAL` 退出状态。全套按 `eng/tests` 下的 `test_*.py` 发现，包含 CONF-01。两个范围均实际执行且通过时退出 `0`，发现数和实际执行数随测试变化。

`verify-maintenance-python` 检查每次 `main` 推送。核对运行链接与推送 SHA，确认日志中的 `after` 和 `checkout_sha` 一致，并读取同次运行的两份计数及退出状态。[工作流](../../.github/workflows/verify-maintenance-python.yml)

既有 R0、R5 匿名回归和 CONF-01 的 Chrome for Testing／SQL Server 现场结果见对应回执。[CONF-01 实测](#conf-01-随身份变化加载用户配置) · [原 CONF-01 提交的 R0 与 R5 回执](#conf-01-github-ci-回执) · [R5 匿名判定](#主仓-r5-匿名判定回归)

### 实施推送回执

2026-11-29，`main` 的 `push` 从 `60ef3945f2210c55689fcf0d0c1609686899226c` 更新到 `c90863e8b9126ea0278f830d93a6f867f63a6162`。`verify-maintenance-python` 的 `head_sha`、实际检出 SHA 和事件 `after` 一致。作业用 Python `3.12.10` 执行，整体退出 `0`，结论为 `success`。[GitHub Actions 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226582742) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226582742/job/141232895789)

| 范围 | 发现 | 实际执行 | 失败 | 错误 | 跳过 | 退出状态 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CONF-01 | 49 | 49 | 0 | 0 | 0 | 0 |
| FULL | 201 | 201 | 0 | 0 | 0 | 0 |

同一交付树在 macOS ARM64 的无子模块干净浅克隆中，以 Python `3.12.14` 实际执行 CONF-01 49 项与全套 201 项，两项和整体验证均退出 `0`。

同次推送的 `verify-r0` 通过 17 项 Python 定向、完整基线复验及证据上传，产物为 `verify-r0-1`（ID `15296003847`）。`verify-r5-anonymous` 实际执行 BOOT-01 17 项、TENANT-01 22 项、LANG-01 15 项，合计 54 项通过，退出 `0`。CONF-01 的 Chrome for Testing 与 SQL Server 双侧结果见正式实测。[R0 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226582696) · [R5 匿名运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226582724) · [CONF-01 实测](#conf-01-随身份变化加载用户配置)

### 仅更新回执文档的推送

`main` 的独立 `push` 从 `c90863e8b9126ea0278f830d93a6f867f63a6162` 更新到 `7444e5e9924c1723cd7ed45ce383f72f111f0e73`，唯一改动是本指南的实施回执。变更路径在既有 R5 匿名工作流的触发范围之外。`verify-maintenance-python` 自动运行，`head_sha` 与实际检出均等于该次 `after`。Python `3.12.10` 实际执行 CONF-01 49 项和全套 201 项，发现数与实际执行数一致，均零失败、错误和跳过，各范围及作业均退出 `0`，检查结论为 `success`。[GitHub Actions 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226824583) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46226824583/job/141233654340)

一项要求与六个场景已同步到维护基线，四项任务已归档。[维护基线规范](../../openspec/specs/maintenance-baseline/spec.md#requirement-主仓持续验证-conf-01-定向及维护工具-python-全套) · [归档任务](../../openspec/changes/archive/2026-11-29-add-maintenance-python-regression-ci/tasks.md)

### 归档提交的 CI 回执

2026-11-29，`main` 从 `7444e5e` 推送到 `9bbd7898d853a2f240fb201a36734c7456697498`。归档作业的事件 `after` 和实际检出 SHA 均为该提交。`verify-maintenance-python` 用 Python `3.12.10` 执行 CONF-01 **49/49**、主仓全套 **201/201**，两项均零失败、错误和跳过，作业退出 `0`。全套已包含定向用例。以同一 SHA 在 macOS ARM64 干净浅克隆中用 Python `3.12.14` 复跑，两个范围及整体的结果一致。[归档 CI 运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46227392885) · [作业日志](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/46227392885/job/141235405049)
