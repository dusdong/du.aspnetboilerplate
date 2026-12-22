# Mit14 公开预览验收

**2026-12-22，[10.6.0-preview.2](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.2) 已公开供 .NET 10 隔离试用。** 见[27 件冻结清单](inventory.md)和[安装与回退](../../../../docs/maintenance/mit14-preview-release.md#安装与回退)。稳定版仍为 [v10.5.4](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.4)。

## 交付与准入

- 协调仓首次维护检查因浅检出缺少冻结基线，三项失败。改用完整历史后，[托管回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50977506000)通过 49 项和 771 项，缺少 ripgrep 跳过的一项已在本地补验。按登记源回读[最终提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a8c8a99753772d579d267a7e923fc0f5f7578817)及七个 gitlink。
- 核对 12 个更新、14 个首发的版本占用和权限声明，复核环境与审批。[仅登录运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50979511486)在上述提交首次成功，OIDC 交换和登录后 main 复核通过，归档准备、写入检查与上传均跳过。登录成功未能发现下述单包权限漏项。

## 逐件发行

按直接前置逐件核准，26 对新归档全部获受理并完成公开核验。保留两次早期未成功记录。

- 集合主包[首次上传](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50986642216)返回 403。修复精确包名漏项后，按独立复核的证据和新审批[关联续作一次](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/50999009711)，验签和成员核对通过。一次性许可已用完。
- Du.Abp.ZeroCore.OpenIddict 符号[首次运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51015842571)的身份查询返回空值，本地未放行，上传步骤跳过。确认未送出后，按常规审批[关联新运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51018619900)，未使用集合例外。
- 符号可见有延迟，末件约 40 分钟后读回。已受理件只续查。先按小写文件名和两种 GUID 大小写读取，仅在 404 后向同一符号站按 CodeView 原名补查。16 份后续核验中 7 份通过原名路径取得，均核对调试身份与冻结摘要。

## 公开验收

- 连同复用引擎，匿名核验 27 个签后主包、27 份公开 PDB。仓库签名、所有者、生产提交和签名外的冻结成员一致。按同摘要复核嵌入文档，按 Source Link 每包匿名取一份源码，27 份摘要均符。
- macOS ARM64、SDK 10.0.405、运行时 10.0.16，仅从 nuget.org 独立冷还原。最小后端 SQLite 写读、映射更新与投影通过。SimpleTaskSystem Migrator 和 Web.Host 在 SQL Server 2022 Developer 上验证新装、升级、授权写读及同库切回，29 条迁移，切回后可读新旧两条记录。保留 [Web.Core 单独消费限制](#公告与依赖限制)。
- 14 个增量单根及组合共 18 图、28 次实调。SDK 与 Web SDK 组合各自然加载 16 件、显式补载 11 件。核实 SQLite 设置与仓储、事务回滚及本机 OTLP 日志、追踪、指标。扩展测试的 SQL Server 和 PostgreSQL 仅核驱动识别及查询生成。
- 附注标签对象 `b0ae9b55240818d81df12e3dfe150f7c26fc7e5c` 指向上述工作流提交。按授权精确移除 52 份草稿副本。首次更新正文未显式传标签名，草稿关联变为临时名。确认原 Git 标签不变后，在同一草稿显式恢复标签和目标提交。10:25:07 UTC 公开为预发布，匿名复核正文、固定指南与[唯一校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.6.0-preview.2/framework-10.6.0-preview.2-public-checks.json)，附件 SHA-256 为 `4dd579f3197eec076876afeb414cebe46237f29f5f6894b7b03880a4bc39895a`。
- 标签固定的是发行时提交。集合单次审批、运行身份空值处理和符号原名补查在发行时使用本地修复，随标签之后的维护更新保留。原标签与托管工作流不变。下文保留制备与演练当时的证据。

## 离线接收

从发行仓根运行[核验入口](../../../../eng/inventory_mit14_preview.py)。`FROZEN` 指向含 `inventory.json`、`mit14-preview.zip` 和 `reuse.json` 的接收目录。`REUSE` 下的 `feed`、`symbols` 分别提供独立的 Du.AutoMapper 14.0.2 签后主包和原符号包。以下摘要独立于接收目录。

```sh
python3 -B eng/inventory_mit14_preview.py verify "$FROZEN" "$REUSE" \
  --inventory-sha256 3e40e84ff1dc0079ddaa3c8bb13e06fdfbf6eca41116f08a840ad466079d7840
```

| 核对对象 | SHA-256 |
| --- | --- |
| ZIP，含 52 件新归档和 manifest.json | `a83b78b28ce3ba3f160886d8a1f4039c19ec9a2ef32d0f8e3191dc780243588c` |
| manifest.json | `e5c8a1947abe37417db41c9379f4c125151ee53c2a331a4e6930e9f180073763` |
| reuse.json | `69dcb036158660ea35b60297dd5b96a555796b25766b8410fef80a616a48a668` |
| 生产证据清单 | `e4a49a2488b8db4df228e31c1056534e9b35fe335137b5f9a9de64fa889a51d5` |
| 核验入口 | `a1f0baa8613d6a88cd26d3d2970765e327dfbeec419d7afae043c7ea238a5811` |

独立复算 54 个文件的 387 个成员和 67 条前置，含 40 条主包受控依赖、26 条新符号前置及 1 条复用符号前置。两次退回均保留了原件。

- 四扩展首制缺少 Source Link。原件拒收，四件一起换号并更新精确依赖，显式传入映射后复查成品。
- 首次冻结将复用引擎符号的主包来源误标为 `batch`，生成与自验共用判断，独立检查发现差异。修正为 `reuse` 后重新冻结，ZIP 逐字节不变。首份清单 `8b4914d7…` 已弃用，禁止凭相同 ZIP 跳过清单复核。

## 实物与源码

- 复取签后引擎主包与已验摘要一致，以既有仓库证书指纹和离线吊销模式复核签名。本地制备时 PDB 请求返回 HTTP 403，沿用同日 09:54 匿名 HTTP 200 的同摘要记录。该次制备未计下载成功，后续公开验收已实际取得。
- 新归档逐件核对主包与符号包身份、元数据、来源、许可、资源、DLL 与 PDB 配对及严格 API 对照。主包许可必填，SDK 生成的符号包未单列许可，若明示须一致。27 份 PDB 的 1,238 条文档全部嵌入，含重复引用。1,221 条按生产源码核对，17 条按构建生成内容核对。检查路径及 Source Link，按既有公开源树、未变文件摘要和新增文件匿名读回核实来源。
- 独立重写后验证 CommonHelper 的 19 个方法、转换器继承契约和旧调用 DLL。旧 Web 调用方未重编，换入新依赖图后通过 13 项调用验证。兼容结论限所测调用，不能推及引擎 16 专有 API。

## 实包消费

macOS ARM64，SDK 10.0.405，候选进程实载适用的 .NET 和 ASP.NET Core 10.0.16。按角色从独立空缓存和限定离线源还原，逐项核归档、依赖、编译及发布资产与实际装载。前两阶段验收的 13 件和 23 件均与最终清单对应行一致。

| 入口 | 核验结果 |
| --- | --- |
| 最小后端 | POST 201、GET 200，独立工作单元、事务提交和 SQLite 唯一行一致，五件自然加载 |
| 映射 | 配置校验、对象和集合原位更新、按键增删、SQLite 查询投影通过 |
| SimpleTaskSystem Migrator | SQL Server 2022 Developer 隔离实例新装 29 项迁移，原库升级退出 0，既有结构和迁移历史保持 |
| SimpleTaskSystem Web.Host | 匿名查询 401，授权写读 200。任务与租户用户按 API 和独立 SQL 对账。升级读回旧键 K1 并写 K2，旧发布物回切同库后重新登录读到两键。另验异库备份恢复点仅有 K1 |
| 旧目标 | 补齐缺少的 SDK 引用包后，同一 net9.0 工程用 10.5.x 成功，新组合两个直接根均返回 NU1202 |

- 十四件增量分别作为唯一直接引用，从空缓存还原并运行。覆盖 OpenIddict 模型和中间件、EF 建模、MIME、LDAP 设置、作业派发捕获、Redis 序列化、HTML 清理、两项观测及四个扩展。未连接实际邮件、目录或 Redis 服务。
- 普通 SDK、Web SDK 各用 13 个直接引用展开 27 件，完成 13 项调用。两者各 16 件自然加载、11 件测试补载。Web.Extension、Infrastructure 在组合中补载，在各自单根中自然加载。Host 的集合包和 Migrator 的适配器、引擎、集合仅发布，未计实载。
- AspectInjector 织入验证同步、Task 失败、ValueTask 取消与成功。回环 OTLP 实收日志和追踪各 1 次，指标 2 次且累计值均为 1。关闭导出后零请求，本地日志保留。
- 设置服务和仓储完成 SQLite 内存写读、格式转换及事务回滚。实际 SqlSugar.dll 来自 SqlSugarCoreNoDrive 5.1.4.222。扩展的 SQL Server、PostgreSQL 仅核离线连接识别和查询生成。未验证其他原生平台或生产环境。

## 公告与依赖限制

按 2026-12-21 15:24:17 UTC 的 NuGet 公告快照复核，27 组声明下限、23 张验收图和共享框架版本未命中公告。用 NewtonsoftJson 和 Bcl.Cryptography 10.0.15 作对照，两项均命中。结论不覆盖后续变化、其他厂商公告或以下原始中间项目图。

- **单独使用 SimpleTaskSystem.Web.Core 有额外约束。** 原图解析 Microsoft.Bcl.Cryptography 10.0.2，命中 GHSA-jhxf-6qff-p2jg。单独使用时按宿主下限直接引用 `<PackageReference Include="Microsoft.Bcl.Cryptography" Version="10.0.16" />`。仅在副本冷还原、编译通过，92 包中只有该项变化。原样例未改，原始独立图仍未通过。
- 四入口最终图中，Microsoft.AspNetCore.Mvc.NewtonsoftJson 的成品下限为 10.0.16，最小后端和 Host 均解析至该版，映射和 Migrator 缺席。Microsoft.Bcl.Cryptography 仅 Host 有，原 Host 约束已选 10.0.16。这两件均未见 Host 实载。
- 对照 63 个第三方直接依赖，55 个取当日最新稳定版，五个 ASP.NET Core 或 EF Core 依赖留在 .NET 10 补丁线。Microsoft.Extensions.Options 的引擎下限保留 8.0.0，框架取 11.0.1。MailKit 保留 4.18.2，5.2.0 依赖 MimeKit.Core，MimeKit 元包仍不提供原 MimeKit.dll。OpenTelemetry.Instrumentation.Hangfire 1.22.0-beta.1 已实载，未见稳定版，晋级前另评估。

## 放行演练与未验项

- 实物复验拒绝错批、错提交、摘要不符、缺引擎和已弃用清单。新旧入口相关测试 11 项通过。
- 用真实清单和文件，模拟授权、公开响应及意向。缺少任一直接前置的 66 个场景全部停止。52 件逐一验证目标不明、受理不明、仅见 404 和错意向均不能重试。模拟明确拒绝派发且目标不可见后，按原意向重新核本地文件，在远端操作前停止。
- 此阶段未执行[公开放行](specs/public-package-release/spec.md)或签后冷还原，后续实测见[公开验收](#公开验收)。

## 正式入口离线演练

2026-12-22。工作流和本地放行入口共用[第二份冻结清单](../../../../eng/mit14-preview/inventory.json)与[复用件记录](../../../../eng/mit14-preview/reuse.json)。版本选择为 `--release-version 10.6.0-preview.2`，各包按清单自身的实际版本读回。两个旧批仍各为 22 件和六针。旧工作流演练按各自历史提交取文件。

从仓根运行[托管演练](../../../../eng/tests/rehearse_mit14_hosted.py)。`BUNDLE` 指已核验 ZIP 的解压目录，`ENGINE` 指独立签后主包文件，`OUT` 须为新目录。需要 SDK 10.0.405、Python 3 和 Ruby。

```sh
python3 -B eng/tests/rehearse_mit14_hosted.py \
  --bundle "$BUNDLE" --engine "$ENGINE" --evidence "$OUT" -v
```

- 8 项通过。核实全部 52 份新文件、签后引擎摘要和工作流条件。用真实扩展 DLL 与 Portable PDB 验证调试标识、校验和及同摘要源码证据的绑定。对应主包的签后结果用替身提供。
- 模拟协调头及服务响应，验证仅登录无标签、附件或上传请求。拒绝旧六针、未前进的七针、错批、错误生产提交、缺前置的 66 种情况及重复放行。模拟上传响应丢失后，即使目标 404 仍停止。派发明确拒绝且原意向查证通过，才可按获准的后继提交和新登录接续。
- 外部写入 0 次。未以离线演练认定协调提交已交付、真实 OIDC 已通过、账号具备首发资格或新件已签。另按[任务](tasks.md)复核交付与权限。

## 制备前的历史演练

以下保留制备前输入和结论。推演使用最初拟定版，四扩展当时均为 `0.2.0-preview.1`。

2026-12-22。在发行仓 `b00e82dfc` 的既有工具上离线核对[准备清单](inventory.md)。该次演练没有生产新包、请求远端服务或执行托管工作流。

### 输入与结果

- 从已有 27 份主包读取 nuspec，逐件核 ID、版本和所有 Du 直接依赖的单版本范围，与同日版本登记逐行比对。40 条精确边全部指向表中更早一行。拟定版只用于推演，未复查线上占用。用 `git ls-tree HEAD` 核七个子仓指针。
- 复用既有符号检查结果。27 份 PDB 的 1,238 条文档均嵌入源码，含重复与生成项。引擎有非空 Source Link，集合无映射，经典仓二十五件为空映射。新批须重新验证生产来源和可公开内容，不能套用旧路径记录。
- 从发行仓根运行下列只读测试，五项通过。标题测试使用模拟数据，另两项核错批回执和将上传件冒作签后下载件的拒绝行为。

```sh
PYTHONPATH=eng/tests python3 -B -m unittest -v \
  test_next_major_hosted_titles \
  test_next_major_public.PublicPreviewTests.test_rejects_verified_old_release_receipt \
  test_next_major_public.PublicPreviewTests.test_rejects_frozen_main_as_signed_download
```

### 现有入口的内存对照

用 [next_major_hosted.py](../../../../eng/next_major_hosted.py) 的旧 10.6 预览输入构造 Release，核得 22 个文件和六个指针。按表中 26 个新 ID 与版本组合分别构造主包及符号文件名。旧 Release.item 拒绝全部 52 个文件名。

另以表中直接前置构造内存行，替换公开查询响应，单独调用 Release.gate。前置均验签且目标模拟未见时 52 行通过。依次将一项直接前置改为 pending，40 个主包依赖场景和 26 个符号等待主包场景均停止。模拟 Ledger 已有同件意向且状态 unknown，替换 approved 的返回值，逐件调用 submit，52 次均在查证原意向前拒绝重试。目标查询的 404 不解除既有意向的不确定状态。

该次演练只覆盖既有函数与假定输入，当时任务 2.1–3.2 尚未完成。后续已按[候选规范](specs/release-candidate-verification/spec.md)复验新实物、消费、错提交、摘要漂移和安全续作。正式绑定和公开读回已按[公开发行规范](specs/public-package-release/spec.md)另行核准。
