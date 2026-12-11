# 公开预发布实施与验收

实施及验收 **11/11**。正式批次使用修订实物和重新核验的仅登录回执，按授权完成逐件发布及公开预发布。[依赖修订任务](../2026-12-11-remediate-next-major-preview-dependencies/tasks.md) · [发行设计](design.md) · [公开发行回执](../../../../docs/maintenance/next-major-preview-release.md)

## 1. 并行准备

- [x] 1.1 复算冻结 ZIP、清单、十一对归档及四类回执，核对框架提交、两个沿用映射包和六个 gitlink。从实际 nuspec 输出发布顺序，登记版本索引、tag、已有运行、草稿、权限可见范围及相关审计项，交付带时间的批次表和差异结论。[清单与核对回执](../../../../docs/maintenance/next-major-preview-inventory.md)
- [x] 1.2 实现本批托管工作流及单件上传、记账、接续入口，用实际冻结目录在断开外部写入的演练中调用同一校验路径。用同版本 C3、错误 SHA、缺少已验依赖、未验主包先传符号、重复意向、受理后断线和延迟索引验证拒绝或续查行为。补运行手册，复验旧发行入口。[托管发行操作手册](../../../../docs/maintenance/next-major-preview-hosted.md)
- [x] 1.3 建立匿名签后主包、符号、最小后端及 Samples 的公开源核验入口，准备精确版本安装指南、SQL 演练与校验附件底稿。用有已知签后件和公开 PDB 的旧版正例及混入本地源、错签、错 PDB、误填旧批回执的反例实跑。底稿清楚区分冻结值与待公开观测值。[公开安装与核验](../../../../docs/maintenance/next-major-preview-public.md) · [校验附件底稿](../../../../docs/maintenance/next-major-preview-public-checks.draft.json)

## 2. 集成、权限与 tag

- [x] 2.1 在主仓集成前述工具、工作流、指南并独立复审。运行定向及全套维护回归、OpenSpec 严格校验、链接和差异检查。按本轮 Git 交付授权合入 `main`，由普通克隆演练并回读实际 CI。交付完整工作流 SHA、拟用 tag 目标准则、六个 gitlink、冻结清单摘要及可执行的授权清单。拟用 tag 的完整目标 SHA 在本轮仅文档收口通过推送 CI 后登记。[交付回读](../../../../docs/maintenance/next-major-preview-hosted.md#21-交付回读)
- [x] 2.2 核实发布账号对十一包的权限与 Trusted Publishing 对本批工作流、环境的绑定。分别记录 `login-only` 在获核准 `main` 的 run、attempt、身份与上传跳过，以及实际 owner、scope 和包名规则覆盖十一 ID 的证据。若需另配策略或人工操作，给出账号、目标字段及复核方法。

  原核验提交 `7ec74396` 的 `48735614027/1` 返回 HTTP 401 `Workflow mismatch`，上传为 `skipped`，实际运行标题另有末尾空格。修复标题并按授权创建专用策略后，账号内确认策略 Active、唯一的新版本 scope 及十一包精确匹配。核准提交 `e9b017ca` 的 `48739203306/1` 通过 OIDC 和发行工具的运行身份检查，上传为 `skipped`。[首次仅登录及复验](../../../../docs/maintenance/next-major-preview-hosted.md#22-首次仅登录及复验)

- [x] 2.3 接收修订批次的审计处置、生产提交、ZIP 与清单摘要、六个 gitlink、新仅登录回执及维护者对该批的公开发行授权。重查版本占用、上传意向、tag、草稿及远端目标，按获准版本与主仓完整 SHA 建立或接续相应附注 tag 和预发布草稿，复算 tag 指向、附件 ID 和每件上传摘要。既有对象冲突须记录并解决后再写入。 [附注 tag 和草稿回读](../../../../docs/maintenance/next-major-preview-hosted.md#23-修订批次-tag-与草稿)

## 3. 逐件上传与匿名核验

- [x] 3.1 依实际包图逐件持久化主包上传意向并执行获准运行。待每一前序公开签后件核实再放行后继。匿名取得十一份 `.nupkg`，验证可信 nuget.org 仓库签名和签名来源，逐成员对照冻结内容、依赖与 DLL。交付含上传和下载两份摘要、运行收据及签后回读的清单。[逐件回执](../../../../docs/maintenance/next-major-preview-package-readback.json)
- [x] 3.2 各主包公开核验通过后单独提交对应 `.snupkg`。用公开 DLL 的调试标识匿名请求符号服务，对账十一份 PDB 的内容、标识和生产提交源码。登记索引等待、失败及恢复。中断时从持久化意向、原运行及外部证据确定已受理件和可继续的件。[逐件回执](../../../../docs/maintenance/next-major-preview-package-readback.json)

## 4. 公开消费与交付

- [x] 4.1 用签后五核心从空缓存、仅 nuget.org 还原运行最小后端，验证 HTTP 201/200、SQLite 跨作用域唯一读回、五份实载 DLL；验证旧目标精确引用新包的 `NU1202` 和沿用旧公开包的成功对照。用公开签后映射组合验证配置、对象与集合更新和投影。[公开消费结果](../../../../docs/maintenance/next-major-preview-public.md#校验附件)
- [x] 4.2 用普通克隆和独立空缓存按指南构建 Samples 双入口，逐件核对 Host 的十一件及 Migrator 的八件框架包和各两个映射包的来源、签后摘要、发布和实载状态。隔离 SQL 实跑 K1、备份恢复、迁移、匿名 401、授权 200、K2 写入、旧 Host 回切及独立 SQL，对账数据库身份、迁移历史和业务读数。[公开消费结果](../../../../docs/maintenance/next-major-preview-public.md#校验附件)
- [x] 4.3 独立复核 22 件上传账目、十一件签后主包、十一份公开 PDB 和消费结果。以普通消费者身份按固定指南取得精确版本，核实稳定和预发布入口。按授权从同一草稿移除暂存件，公开标记为 prerelease 的 Release、脱敏校验附件和说明。匿名回读 tag、Release 状态、附件摘要及安装链接，再更新维护记录和采用文档，完成严格校验与 Git 交付。

  2026-12-11，独立复核及消费者复跑通过。GitHub 匿名读回同一 Release ID `477979244`、预发布状态、正文及校验附件。稳定 Latest 仍为 `v10.5.4`。[公开回执](../../../../docs/maintenance/next-major-preview-release.md)

## Workflow follow-up

- 完成并复审后按授权同步规范、归档本变更，在归档后的普通克隆核对文档和工具入口。若公开授权暂缺，继续独立准备，逐项列出已完成的编号和待授权动作。
- 依据预发布采用反馈、具名兼容问题及实测范围决定后续 preview 或稳定版。记录已发布件的真实状态与采用方回切办法。
