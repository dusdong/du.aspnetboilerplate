# 私有 Zero 组合交付记录

2026-12-12 在主 worktree 验证。公开检出和实际维护操作见[复跑指南](../../../../docs/maintenance/zero-workspace.md)。历史交接保留原始对象，旧产品仍按原 gitlink 取件。本轮不更改协调仓可见性、公开 CI 或 NuGet 发行。

## 主源和版本映射

| 来源 | 交付结果 |
| --- | --- |
| Forgejo 模板 `master` 的 `9483371c0cdaf163bacbe486b812ecf1936e26ee` | [GitHub 脱敏根提交](https://github.com/dusdong/abpzero.template/commit/71bd11668abed73a0ff5dcad77f7170c420a7fdd) 为 `71bd11668abed73a0ff5dcad77f7170c420a7fdd`，无父提交。初次验收锁定 [master 的集成提交](https://github.com/dusdong/abpzero.template/commit/cb3bceee184307ef06d5655c72805b9576200478) `cb3bceee184307ef06d5655c72805b9576200478` |
| 旧模板 `17af9f8f73620f5c0ee8dc07fd52f2c8785df69f` | 在集成提交移植制包、条件引用及夹具，原始 Plastic 线和其依赖组合保留在 Forgejo |
| 旧模板 `992a3fb15330de3aceec01fc477de6a37f3bba9d` 与 `51ed0ee4a8cae50403fbf253304d5b43e6523c60` | 继续在 Forgejo 取件，未映射到新 SHA。共核对十个旧消费项目，以上三种锁定值均能从原仓取得 |
| Forgejo Utilities `main` 的 `6c2646bca9487f85f95e4d578f12c07cc5186e26` | [原始提交](https://github.com/dusdong/abpzero.utilities/commit/6c2646bca9487f85f95e4d578f12c07cc5186e26) 保留同一 SHA。模板清单锁定 [main 的选装提交](https://github.com/dusdong/abpzero.utilities/commit/f69e3e2be3aa4a88bc6a3d582d2ba8f017234700) `f69e3e2be3aa4a88bc6a3d582d2ba8f017234700` |

两个 GitHub 目标均为可读写私仓，交接前为空。以同名引用冲突模拟验证拒绝覆盖，按单分支推送并回读默认分支。首次交接时两仓各两个提交，均通过 Git 对象检查。维护检出以 GitHub 为 `origin` 的读写目标，分别跟踪 `origin/master`、`origin/main`，原源留作 `forgejo`。取件时遇到 HTTPS 连接超时，改用同一账号的 SSH 传输，保留 HTTPS 配置。回查 Forgejo 模板六条分支、Utilities 一条分支，均无标签，引用值与交接前一致。

模板原仓 251 个提交内检查 8,522 个文件对象，Utilities 检查 376 个。未发现 LFS 指针，最大对象分别约 4.4 MB、53 KB。涉及原厂材料、WOPI 和 SOAP 的内容限授权私仓使用。模板排除了四个临时私钥文件、两份历史管理脚本，清理部署配置和启动参数，口令由运行环境提供。旧凭据仍须在其实际使用环境轮换。旧产品、同级原 Utilities 目录和其远端均未改动。历史回退使用独立 Forgejo 克隆，禁止将历史分支或旧配置合并到新仓。新旧维护提交先分别保全，再按功能核对差异。

## Git 交付

经典框架仓的 [七文件提交](https://github.com/dusdong/aspnetboilerplate/commit/17724930b205d27ae6ef86a69da29a01635f2ceb) 为 `17724930b205d27ae6ef86a69da29a01635f2ceb`。它直接基于 `adc9e95`，七项内容与前次验证摘要一致。模板 [组合清单](https://github.com/dusdong/abpzero.template/commit/71281965f96d672dac6639798b116f14ef1c448d) 为 `71281965f96d672dac6639798b116f14ef1c448d`，锁定同一个框架提交、原有 Utilities 提交以及本轮批号 `0.2.0-preview.delivery1`。两仓均在远端回读并独立取件。主仓初始化入口固定模板提交，主仓 gitlink 固定经典仓提交，复建无须下文的历史补丁。

## 初次输入与验收范围

- 协调仓 `b85323578e548d3d7ee7311eecfcdcfdd7effdc0` 的提交树仍指向经典仓 `adc9e9597e375ddfaa955cc31de334c441b522b4`。当时主仓及经典仓改动仍在本地。主工作树的 10.6 工作、经典仓既有 Dapper 和文档改动、产品仓内的 16 项改动均排除在本轮源码输入外。
- 干净复跑使用匿名浅克隆的主仓、现有六个 gitlink，加本轮 `.gitignore` 和初始化脚本。经典仓以提交树版本加七文件补丁复建，补丁 SHA-256 为 `33abd2821994ab8ef1b3613fa9c287e59024d258dcc3ee98e3311cff4472627b`。补丁保存在本机私有批次的 `framework/changes.patch`。初次浅克隆缺八包脚本锁定的 `4ee958b9747dbff17030aa470a15750d5b513d2c`，构建只读借用了本机同一 Git 对象，随后从指定 GitHub 仓直接取回该对象核对。
- 匿名递归检出以及再次更新均通过。公开发行指南与五项预发布清单测试仍可用。八项临时仓测试覆盖重复执行、权限拒绝模拟、对象缺失、版本和来源不符、独立推送地址、已修改与未跟踪文件、目录链接和忽略规则。新端首次只取模板和同级 AbpCore，后续选装和重复执行后主仓状态不变。
- 运行环境为 macOS ARM64、.NET SDK 10.0.103、.NET 与 ASP.NET Core 10.0.16，经典扩展 SDK 10.0.405。源码对照从 AbpCore `8b8cef1ba7cbb37f6e648e1d95be82a0a435cad1` 导出五个项目。私有 `Abp.Extension` 从 `5ebc829677101c51bbac55f7b17aa5a957d00017` 生产。`CommonHelper` 公开移交条件未确认，当前保留原私有来源。无需新增扩展仓。
- 首轮候选 `0.2.0-preview.zero1`，新主源独立复跑 `0.2.0-preview.replay1`。五个扩展、模板六层和两项选装组件按批次锁定。八个集成包保持 `0.1.0-preview.2`。扩展构建的 201 项输入摘要一致。新模板导出的 1,008 个输入逐一匹配 Git 对象。各批次使用隔离包源，核心消费目录不含 Utilities 和产品源码。

## 结果与边界

| 项目 | 实际验证 |
| --- | --- |
| 经典扩展 | 两条 AutoMapper 组合的配置、用户更新、集合与查询投影输出一致。公共回归 16/16、产品组合 2/2、Hangfire 9/9。独立消费者 97 包，验证事务、回滚、超时、日期、错误响应、本地化和设置转换。五个 DLL 的严格 API 对照未发现中断性变化，两侧都有四项可选 Oracle 引用解析警告 |
| 原版源码 | 默认模式发布 Web.Host 14 项目、178 包，Migrator 8 项目、108 包。保留维护版 10.5.1 和 Microsoft 10.0.15 依赖。模板没有引入 Utilities |
| 纯包消费 | Web.Host 199 包，含六层和 19 个本地包。Migrator 115 包，含三层和 10 个本地包。两个图均为零项目引用。归档对应的 33 和 22 个 DLL 通过发布摘要核对。原厂 Core、Web 从源码组合的程序集版本 5.0.0.0、1.0.0.3 切到 5.1.0.0 |
| 反例和资源 | 缺失私包触发 `NU1101`，错源被拒绝。移除依赖选择时有五个 DLL 在编译和运行图中共十项冲突，恢复后为零。夹具验证八个装载摘要、中文资源、邮件、授权页和控制器。真实请求未自然加载 AutoMapper.Collection，另由夹具显式装载核对 |
| 真实后端 | 独立 SQL Server 2022 新库安装与隔离复验通过，53 条迁移，两个管理员、一个租户与合成账号。检查错误实例、库、独立租户及缓存目标的拒绝路径。每轮三项健康检查通过，直接从独立 Redis 读回测试值，Swagger 有 275 条路径。匿名会话 200、受限列表 401，登录、会话与唯一用户查询均为 200，身份与 SQL 读回一致 |
| 回退 | 将源码备份恢复到第三个实例并重启源码宿主，核对同一迁移清单和业务标记。Du 备份另存并校验，未做 Du 备份恢复 |
| 独立选装 | WebClient 107 包，14 个相关 DLL，模板零层，租户设置刷新通过。WebService 136 包，21 个相关 DLL，经 Application 取得五层，用户、租户契约和中文资源通过 |

映射探针初用 net9.0 时因依赖不兼容报 `NU1202`，改在副本按 net10.0 复核。消除源码构建共享临时目录干扰后空缓存复跑。装配夹具曾因缓存在工程目录内触发 `CS0234`，改为外置缓存后通过。以上结果只覆盖本机测试后端及选装契约。未验证旧 MVC、前端、移动端、全套业务产品、其他平台、Oracle 或生产部署。扩展和模板仍依赖私有源，不能据此推断可完全从公共源安装。

本机受限记录位于 `.private/runs/zero1/`。原始引用与消费锁定见 `*.refs`、`consumers.json`。首轮与干净复跑分别见 `final/` 和 `replay/` 内的 `runtime/{build,source,du,recovery}.json`、`du/verified-{packages,runtime}.json` 和 `optional/{WebClient,WebService}.json`。扩展记录见 `framework/receipt.json`、`replay/framework/replay.json`。原始配置、备份及组件包不随公共记录分发。

## 首轮及补丁复跑核对

| 批次 | 源码 / Du / 恢复的宿主 PID | 运行结果 |
| --- | --- | --- |
| 首轮 | 15723 / 19123 / 23583 | 使用脱敏根提交完成源码对照，再消费本地候选并验证恢复 |
| 新主源复跑 | 63627 / 92902 / 1203 | 使用集成提交从空缓存重建，三个实际进程的 7 次 HTTP 状态序列均与首轮一致 |

每个宿主跟踪到含入口的 32 个 DLL，每次迁移器进程为 21 个。两个批次均核对了源码与 Du 的备份摘要、恢复时使用的备份、宿主摘要、SQL 读回及独立容器身份。12 个临时数据库和缓存容器均已移除。组合清单见本机 `verified-combination.json`，可在批次根目录用 `python3 -B verify-run.py` 配合指向批次的 `ZRUN` 环境变量重新校验。只保留必要的包、产物、发布目录、原始图和回执，重新执行还原须用新目录。

主仓 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 的 CONF-01 为 49/49，全套为 671/671，无跳过。主仓与涉及子仓执行差异及空白检查，`openspec-cn validate --all --strict --no-interactive` 通过 21 项。

## 远端无补丁复验

2026-12-12 从 GitHub [主仓交付提交 `9babb0b`](https://github.com/dusdong/du.aspnetboilerplate/commit/9babb0bdd4229cd3b1e96b184491d52f46ad9fe7) 全新浅克隆，检出六个公开子模块。执行 `git ls-tree 9babb0bdd4229cd3b1e96b184491d52f46ad9fe7 -- aspnetboilerplate` 返回 `160000 commit 17724930b205d27ae6ef86a69da29a01635f2ceb`，与模板清单及实际检出一致。浅克隆另从同一 GitHub 仓取得八包依赖的历史提交 `4ee958b`。全程未复制本地补丁、未借用相邻仓对象库。运行组合以这个交付提交为准。

按[复跑指南](../../../../docs/maintenance/zero-workspace.md)先初始化模板和 AbpCore，使用 `0.2.0-preview.delivery1` 在新目录重建。源码、Du 两轮启动时均未检出 Utilities。Du 库验收完成后才执行两次带 `--utilities` 的初始化，并从另一个目录制备选装包。所有十个检出最终均无文件差异。

| 项目 | 远端复验结果 |
| --- | --- |
| 生产输入 | 七个已交付文件及 201 个框架构建输入摘要与上轮一致，模板生产导出 8,940 个文件逐一匹配新提交。八个集成包、五个扩展包、六个模板包全部重建，五包消费者还原 97 包，产品映射 2/2 和 Hangfire 9/9 通过 |
| 入口和反例 | 源码 Host 与 Migrator 分别为 14 和 8 项目。Du 分别还原 199 和 115 个包，零项目引用，发布 DLL 核对 33 和 22 个。六次迁移器进程各 21 个装载项，Host 32 个，装载文件与预期摘要一致。缺包和错源被拒绝，重复提供方从十项降至零，八个显式装载项及资源快测通过 |
| 数据与 HTTP | 源码、Du、源码备份恢复的 Host PID 分别为 28724、47816、56052。每轮 53 条迁移、三项健康、Redis 独立读回、275 条 Swagger 路径，匿名会话和受限查询为 200/401，登录、会话、唯一用户查询均为 200。两份备份摘要通过，另库恢复后宿主与原业务键一致。六个本轮容器已移除 |
| 选装 | 客户端 107 包，无模板层，设置切换通过。服务端 136 包，含五层，用户及租户契约与中文资源通过。两个独立缓存中的 14 和 21 个相关 DLL 均与归档相符 |
| 主仓回归 | 远端交付版本执行 `python3 -E -S -B eng/tests/run_verify_maintenance_python_tests.py` 全套 663/663，无跳过，含八项 Zero 初始化测试。与之前工作树的 671 项相比，少的八项均为未交付的 10.6 测试。GitHub Actions 的 [R0 基线](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48929363886)、[维护工具](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48929363943)及 [R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/48929364043) 均通过 |

本轮私有证据单独保存在主工作树 `.private/runs/zero-delivery/`，见 `verified.json` 中的提交组合和文件摘要。原始回执和备份位于该目录的 `clone/.private/runs/delivery1/`。此前工作树覆盖和旧版本仅用于历史对照。
