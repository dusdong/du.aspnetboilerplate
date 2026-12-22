# Tasks

本清单追踪[设计](design.md)的实施。首发按[原变更](../2026-12-17-establish-independent-npm-release/tasks.md)独立记录。勾选项仅覆盖下方记录的实测范围，远端设置和真实发行各按具体授权执行。

## 1. 组件仓的独立 CI

- [x] 1.1 在 `abp-ng2-module` 提取本地和托管共用的组件检查脚本。由生产清单确定版本，核对目标、开发根保护和原锁，消除测试与临时消费夹具重复的版本常量。保留上游对照及历史输入。
- [x] 1.2 增加 `npm-ci.yml`，覆盖 master 推送及 PR。用原锁实跑组件回归、production partial、一次制包、归档契约、类型及包内拦截器。核对事件、提交、环境与退出状态。验证错误清单、锁变化、缺件、重复打包和超时均失败。

## 2. 组件仓的单一发行入口

- [x] 2.1 实现 `npm-release.yml` 的 prepare、stage、verify 分支和受信数据核验器。固定 GitHub 托管 runner、Action、工具、公开来源和接口。默认禁用写入，仅环境保护的 stage job 可申请 OIDC，隔离 PR、缓存和凭据。
- [x] 2.2 用本地合成的两仓、Actions 运行和 npm 响应测试正向流程，断言仅授权运行提交一次原始 tgz。覆盖伪造来源、产物替换、摘要漂移、缺失验收、空包与占位、已占用、已有待审、并行、重放、取消及回执丢失。断言其他路径零写入，无直接发布、审批或标签操作。
- [x] 2.3 更新组件 README、PUBLISH 与操作说明。按授权交付组件提交 A，核对登记源可取、主线实检 SHA 与 CI 结果，明确本地模拟和真实托管状态。

## 3. 发行仓工具与交接

- [x] 3.1 按 R 的 Git 对象解析固定的 gitlink、组件提交 A、生产清单和原锁。扩展候选、回读与消费工具，提供设计中的 prepare 和 verify 接口。保留 13.1.0 原命令和错误来源拒绝用例，验证后续批次无需改动工具内版本。
- [x] 3.2 实现许可、检查、代表性验收及原件清单的生成和独立核验，覆盖错误 gitlink、同摘要旧清单、非许可运行、缺组、双副本、错误 registry、标签、依赖或 SRI、过期产物及只读复跑。按公开路径复核 R 与 P 的关系。
- [x] 3.3 对一个独立测试批次从干净环境执行一次制包和六组隔离消费，保留两代全名及别名的锁、依赖闭包、类型、生产构建和浏览器记录。用已公开的固定输入单独验证匿名读取和公开消费，不以模拟结论代替实测。
- [x] 3.4 更新发行指南、兼容矩阵、交接格式和恢复说明。在发行仓执行 `openspec-cn validate --all --strict --no-interactive`。
- [x] 3.5 按授权在发行仓提交并交付组件 gitlink 和配套工具，按提交执行 `git ls-tree` 核对实际指针与两仓登记源。另核托管只读入口，记录提交、命令、退出码与未执行项。后续正式制包提交 R 须固定所选后续版本的组件提交。

## 4. 首次配置核对

- [x] 4.1 完成手动首发与公开消费核实后，单独核对两仓分支保护、组件仓 npm-stage 环境与必需审核人、npm 包的 Trusted Publisher 身份和仅暂存权限。记录配置回读及禁用步骤，不上传探测包。

以上 11 项保留原编号。3.6–3.9 见[验证工具改进](../2026-12-23-improve-npm-publishing-verification/tasks.md)，4.2–4.4 见[真实发行验收](../../validate-trusted-npm-release/tasks.md)。[原任务和场景对照](../../../../docs/maintenance/npm-automation.md#自动化变更对照)逐项列出证据和限制。以下为原验收记录，配置结论只对应回读时点。

## 验证记录（2026-12-17）

### 组件仓

- **1.1–1.2、2.3** [组件提交 ad333f6e](https://github.com/dusdong/abp-ng2-module/commit/ad333f6ed76621ec1e11f8d8cb7d2dda9bf22a31) 已推送。[npm CI 的 master 推送运行](https://github.com/dusdong/abp-ng2-module/actions/runs/49976769646)成功，事件、检出与 HEAD 一致。Linux 原锁冻结安装、组件 68/68、production partial、单次制包及实包检查通过，拦截器 8/8。该次 13.1.0 测试包不用于发行。PR 触发条件已核对，未实跑 PR。
- 本地 macOS ARM64 首轮 Chrome 捕获超时，未制包。改用回环动态端口和独立无头浏览器后，在原时限内完成组件 68/68、归档契约 6/6、类型检查和拦截器 8/8。
- **2.1–2.2** 两个工作流已登记。组件自动化回归 12/12 通过。合成运行验证原件仅提交一次、错误来源与重放被拒、超时或缺回执不重发。并发限制核对了工作流配置，未在托管环境并发暂存。匿名预检曾误拒正式版旁保留的 `0.0.0-stage`。修正后先核实首发原件，仅跳过身份完整且 `stub=true` 的占位记录，拒绝仅占位、伪造标识和重发首版。

### 发行仓

- **3.1–3.2** 发行仓 npm 工具测试 21/21 通过。合成 Git 提交模拟 R、A、P，调用实际校验器生成许可草稿。错误指针、缺件、验收篡改、错误入口、来源错误、运行编号变更和矩阵缺组七例均在匿名请求前退出 1。运行编号变更由许可摘要拦截。应用验收、待审状态与运行身份均为模拟输入。
- **3.3 首发公开复验** 用[首发登记的固定输入](../../../../docs/maintenance/npm-13.1.0.md)执行 [historical](../../../../docs/maintenance/npm-automation.md)，匿名读取包、精确版本和下载件均为 HTTP 200，归档逐字节一致。Angular 21.2.4、22.0.0、22.3.3 各以全名及旧名别名从 npmjs 严格安装、构建和运行，六组通过，浏览器场景 42/42。
- **3.3 后续版演练** 仅在合成检出使用 13.1.1。按原锁实跑组件检查并制包一次，归档 SHA-256 为 `7df75508fd48d4b8b276b55613c34083e5db0217805462dc3d86ff6a84178762`。执行 `prepare` 后同一矩阵隔离消费 6/6、浏览器场景 42/42。两批各 30 条消费子命令均退出 0。后续版公开响应仅为模拟，未上传，未选定下一版本。
- **3.4** 已更新[发行指南](../../../../docs/maintenance/npm-package-release.md)、[消费步骤](../../../../docs/maintenance/npm-consumer.md)和[批次交接与恢复](../../../../docs/maintenance/npm-automation.md)。严格校验 24/24 通过，退出 0。
- **3.5 交付回读** [发行仓提交 5a20adbe](https://github.com/dusdong/du.aspnetboilerplate/commit/5a20adbecc40b87707e34c1efb0e6358f096e375) 已推送。`git ls-tree 5a20adbe -- abp-ng2-module` 退出 0，gitlink 指向上述组件提交 `ad333f6e`。两个登记源主线与检出一致。该组合交付自动化工具，生产清单仍为 13.1.0。
- **3.5 托管只读检查** 组件仓运行见上方 npm CI。发行仓同一次推送触发的两项检查均检出 `5a20adbe`，在仓根用 `python3 -E -S -B` 执行以下脚本，均退出 0。[R5 匿名回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/49978589554)执行 `eng/tests/run_verify_r5_anonymous_tests.py`，三组分别通过 17、22、15 项。[维护工具回归](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/49978589467)执行 `eng/tests/run_verify_maintenance_python_tests.py`，CONF-01 通过 49/49，全套执行并通过 748/749。托管机缺少 ripgrep，跳过一项仓库搜索测试，本地全套通过 749/749。

### 4.1 仅暂存配置已启用

- 组件仓 `master`、发行仓 `main` 均已回读为受保护分支，禁止删除和强制推送，保留普通快进推送。组件仓 `npm-stage` 环境仅限 `master`，须由指定维护者审核，允许本人审批，禁止管理员绕过。
- `@du-abp/abp-ng2-module` 的 npm Trusted Publisher 绑定组件仓的 `npm-release.yml` 和 `npm-stage`。创建后独立执行 `npm trust list` 回读，仅有 `createStagedPackage` 权限，无直接发布或标签管理权限。组件仓 Actions 变量 `NPM_STAGE_ENABLED=true` 已回读。此时发行工作流运行次数为 0，待审队列为空，公开版本列表未变，`latest` 仍指向 13.1.0。未上传探测包或新版本，尚未实跑托管 `prepare`、OIDC 暂存、npm 人工 2FA 批准或托管 `verify`。
- [npm 信任有效期](https://docs.npmjs.com/trusted-publishers/#trusted-publisher-configuration-expiry)要求新配置在创建后两天内首次成功发布，逾期失效。本次仅核对配置。下批操作前须复核有效性。按[组件操作手册](../../../../abp-ng2-module/PUBLISH.MD)停用时将开关设为 `false`，按授权撤销对应信任。若已过期，保持开关关闭，获授权后删除失效配置、重建仅暂存信任并回读，再开启开关。
