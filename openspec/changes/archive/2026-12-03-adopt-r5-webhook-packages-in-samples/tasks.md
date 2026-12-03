# Tasks

候选包验证可先于真实发行授权。公开消费使用同一批签后证据。逐次登记 Samples 提交和目录树、包源和清单摘要、平台、SDK、运行时、命令、退出码、实物路径及未决事项。

## 1. 固定输入及落实 Samples 依赖声明

- [x] 1.1 从 Samples `master@3cf1c6be8ae88ec2afa657d8d629b0aede7f1a7f` 确认两个样例的实际入口和原版输入。用 `eng/r5_webhook_release_batch.py verify` 对独立冻结摘要 `6b9f93d3d7495f7c3783740034c2fa6c33734099f4024781c57f3b20875138a6` 验证实物，按 nuspec 实际依赖边核对 5+4 与 6+4。记录签后材料的接收条件与历史固定输入。 [本地交接](../../../../docs/maintenance/r5-webhook-stable-handoff.md#固定输入和接收材料)
- [x] 1.2 修改 Samples 两个 Core 项目各自的 `Du.Abp.AutoMapper`、`Du.Abp.ZeroCore.EntityFrameworkCore` 和双库 Migrator 的 `Du.Abp.Castle.Log4Net`，只在 `R5Sample=true` 条件下精确引用 `[10.5.4]`。核对实际求值和还原后直接范围及两个默认入口的 TFM、原版包和 EF Core SQL Server Provider。

## 2. 本地候选及历史复跑

- [x] 2.1 更新 InterceptionDemo 验收说明与证据留存，按 Samples 自身的两个入口运行。以独立空缓存还原同批本地候选，验证项目图、选取资产、Release 输出和探针实载核心摘要。原版及候选逐侧核对十个固定标识各一次、PASS、汇总和各阶段退出码。
- [x] 2.2 更新双库 README 和 `validation/verify-r5.py`、`verify_packages.py` 的包预期与证据输入，复用现有 SQL 检查和运行资产对账。在专用环境复跑原版对照并记录既有差异。用同批本地候选冷还原，分别核对 Probe 与 Migrator 的包图、输出及实载。按 DB-01 至 DB-04 执行两库首迁与种子、真实仓储提交和新上下文读回、独立 SQL 与连接归属、同库重跑及专用资源终态。
- [x] 2.3 在候选 Samples 检出中核对制备工具仍从冻结清单声明的 `3cf1c6be` 导出，验证该对象存在且两个旧引用各可匹配一次，记录原命令适用范围。用历史固定提交与旧公开附件定位双库旧复跑，核对历史原件与输入保持可追溯。 [历史样例证据](../../../../docs/validation/samples.md)

## 3. 公开源验收

- [x] 3.1 接收公开发行提供的固定签后证据及独立摘要，核对与同批冻结清单的关系、下载归档和所选成员。将实际可用的签后材料接入双库现有校验入口，验证默认公开定位和 `--manifest` 均以固定 SHA-256 核对，旧清单或错批不能通过。将公开复跑命令与材料位置写入两项 Samples 说明。 [签后证据任务](../2026-12-03-publish-r5-webhook-outbound-release/tasks.md#6-汇总签后主包和符号的公开证据)
- [x] 3.2 对新 Samples 候选内容仅从 nuget.org 冷还原、Release 构建并运行 InterceptionDemo 原版及 R5。按入口核对有效源、图、精确直接范围、下载包与包内所选资产、实际加载身份和 SHA-256。十个固定标识各一次且全部通过后记录覆盖、汇总和退出码。
- [x] 3.3 同样从 nuget.org 冷还原双库候选，用已更新的 `verify-r5.py` 在两个专用空库复跑。分别核对 Probe、Migrator 的依赖闭包、下载包和实际加载的框架及 Provider SHA-256，保存不同阶段的 SQL 结果、已知原版差异和三次实际业务进程的退出码。核对首迁、种子、路由、新上下文读回、连接与重跑前后快照后更新主仓样例证据入口。 [现场证据索引](../../../../docs/validation/samples.md#r5-webhook-1054-样例采用)

## 4. 子仓与主仓交付

- [x] 4.1 取得对应 Git 授权后，核对已验内容与待交付树一致，先交付 Samples 维护分支。用 `.gitmodules` 登记的远端在独立检出取得交付提交，复走两项样例说明并对账实际验收输入和历史回放对象。
- [x] 4.2 按授权完成主仓 gitlink 和证据接入。保留基线原件，在样例文档定位本地候选和公开签后各次新回执。核对稳定规范的两个原要求、制备独立新增要求与各历史场景，运行 `openspec-cn validate --all --strict --no-interactive` 与差异检查，交付后以 `git ls-tree <主仓交付提交> -- aspnetboilerplate-samples` 和远端回读核对实际 Samples 身份。

## Workflow follow-up

- 在就绪且获授权后同步增量并办理归档，保留制备的独立冻结场景，核对归档移动后的链接。发行后审查、跨平台和其他 Provider 扩展、AUTH-02、冻结 ERROR-01 与生产部署沿各自条件推进。

交付与复跑见[样例实测](../../../../docs/validation/samples.md#r5-webhook-1054-样例采用)。
