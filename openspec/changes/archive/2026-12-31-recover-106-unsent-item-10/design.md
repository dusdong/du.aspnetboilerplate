## Context

**2026-12-29 专项评审。** 按单维护者、单个受控发行入口处理。原第 10 件处于 `pending`，准备失败、未尝试放行，两条上传步骤跳过。派发端五轮未核得精确标题。托管端读取登录日志时 `gh` 非零退出，确切原因未查明。现有 [Ledger.plan](../../../../eng/publish_106_stable.py) 拒绝三件普通恢复。本地已移除[旧实现](https://github.com/dusdong/du.aspnetboilerplate/blob/b74063cb5f332907d73cb7897926d9ea941260e5/eng/stable_106_recover.py)及其只读工作流，普通路径拒绝旧标记和恢复行。以下决定替代原现场接入方案，普通提交仍拒绝同件重发。

## Decisions

### 1. 与 ABP Framework 对照

对照 [11.0.1 发行入口](https://github.com/abpframework/abp/blob/11.0.1/deploy/_run_all.ps1#L37-L44) 和 [dev 快照](https://github.com/abpframework/abp/tree/efb7d0737184830b245867d84c7bf329d10430f5)。两版打包、上传和总入口脚本相同。公开材料不能证明其私有 CI 如何保管凭据和处理撤销。

| 评审项 | 可复核的依据 | 取舍 |
| --- | --- | --- |
| 独立控制 | [上传入口](https://github.com/abpframework/abp/blob/11.0.1/deploy/3-nuget-push.ps1)接收 NuGet Key。[创建 Release](https://github.com/abpframework/abp/blob/11.0.1/.github/workflows/publish-release.yml)另用 GitHub 凭据 | 取消第二套身份、独立控制进程和控制分支写入计划。同一维护者核范围，由固定工作流通过 [Trusted Publishing](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing) 取短期凭据。只核本包的所有者、符号权限、签名策略和实际发行环境，不为一件重新签认其余 25 个包 |
| 可信登记 | [推送脚本](https://github.com/abpframework/abp/blob/11.0.1/nupkg/push_packages.ps1#L12-L27)启动时清理旧失败清单 | 取消系统目录、逐代许可、已用文件及独立撤销服务。沿用原账、原锁、不可改写的原始回执、GitHub 运行号和 NuGet 结果。失败清单只做提示。若本地记录丢失或可能被还原，暂停写入并对照远端处理 |
| 符号交付 | [公共属性](https://github.com/abpframework/abp/blob/11.0.1/common.props#L15-L25)允许主包带 PDB 并配置 Source Link。[打包脚本](https://github.com/abpframework/abp/blob/11.0.1/nupkg/pack.ps1#L17-L37)移动主包 | 原 10.6 保留已冻结的独立符号。新批优先评估随主包交付。只有普通还原成本、真实调试和符号服务需求通过[同源对照](../../../../docs/maintenance/release-symbols.md)才能切换，不追改旧包 |
| 人工授权 | [批量上传](https://github.com/abpframework/abp/blob/11.0.1/nupkg/push_packages.ps1#L58-L123)含跳重、重试及失败汇总 | 去掉纯本地读取、重复校时、同范围查证和报告的逐步审批。诊断和实际写入分两次决定。新批走[冻结清单一次核准](../../../../docs/maintenance/dual-release-paths.md)。未知结果暂停，禁止自动重投 |

抽查 NuGet 11.0.1 [Core](https://www.nuget.org/packages/Volo.Abp.Core/11.0.1)、[HangFire](https://www.nuget.org/packages/Volo.Abp.HangFire/11.0.1)、[BackgroundJobs.HangFire](https://www.nuget.org/packages/Volo.Abp.BackgroundJobs.HangFire/11.0.1)、[AspNetCore.Mvc](https://www.nuget.org/packages/Volo.Abp.AspNetCore.Mvc/11.0.1)。四包 SHA-512 与 NuGet 元数据一致，分别有 6、6、6、1 组同目录 DLL 和 Portable PDB。单独符号下载当时均为 404，不能推定无提交。样本 nuspec 指向 `34a618fc`，[版本标签另有四次提交](https://github.com/abpframework/abp/compare/34a618fc92362c2f17a5ff49eee514886d45616c...11.0.1)，核源码以包内实际来源为准。

本项目[三包实测](../../../../docs/maintenance/release-symbols.md)中，PDB 随包使普通还原的三个主包合计从 439409 增至 967112 字节（增加 120.1%），主符全取则节省 1.76%。SDK 默认未把 PDB 复制到应用输出。新批只有在真实调试满足要求、可接受默认还原成本并确认不需要独立符号服务时，才适合把两件合一。

### 2. 第 10 件最低恢复条件

1. **离线查原件。** 复读九行快照、派发及查账后十行、独立账的 5、6 引用、原回执和三份作业。核原运行、首次轮次、准备失败、未尝试放行和两条上传均跳过。原正式回执只有七步，不能替代完整作业。任何不符只报告缺口。
2. **诊断决定。** 另批一个明确时窗内的本件只读查证、全新仅登录及不带上传能力的托管诊断。核原运行无重跑、其他实际发送渠道无冲突或在途，主包与冻结符号、三个 PDB、来源和权限相符。复用现有登录和作业检查，不重建专用控制流程。仅登录独立交换凭据，诊断作业无写权限和 OIDC。用同一提交证明精确标题在可放行状态及时出现、托管身份能读到对应登录日志。限制实际等待和请求时间，失败即停。不能为测试启动真实上传。
3. **发送决定。** 给维护者看实际包名、版本、原意向、归档摘要、执行提交、登录和期限，明确批准一次后才可写入。原锁内复核未变，原账持久关联唯一新意向后才派发，绑定首次运行号，先记录可能放行再放行。新决定不跨进程自动续发。响应丢失、超时、冲突或撤回均停止新增动作，只查已产生的事实。
4. **收尾。** 同次决定覆盖限定查账、有限续验和报告。核实符号 201、公开归档、同版 DLL、服务 PDB、源码、主包消费复用和凭据处置。已有受理只续验，已有同名实物先对账，不明只查。核完停在第 10 件，不能隐式选择后件。

### 3. 复用原有入口

- 维护回归保留推送触发，增加仅手动触发的 Ubuntu 登录诊断。只核同一提交的首次成功登录，读取签发事件，只输出脱敏结论。无发布环境、上传权限、任意命令和 OIDC。派发端观察非终态标题，原发布工作流及其文件身份不变。首轮诊断复现托管端 `gh` 非零退出后，改用 GitHub 的作业日志 REST 接口。只在托管作业内按 API 返回的临时地址下载一次，作业令牌仅用于首次 API 请求。保留本地 `gh` 管道，双方共用事件校验。
- 登录前后核定原账及第 9 件时点例外、发布队列、原运行、目标和执行提交。新进程不得读取旧批准续发。诊断成功后展示实际审批摘要及期限，在当次进程等待明确决定。过期或取消停止。
- 复用原锁、`recovery.prior`、首次运行绑定和查账入口。原十行与恢复关联必须可重算。只有原第 10 件的本次失败允许使用该关联，保留两条上传路径的原始作业核对。无论何时中断，不能再申请一次。改用普通入口、复制旧意向或借此继续第 11 件都应被拒绝。

## Risks / Trade-offs

[主包接口](https://learn.microsoft.com/en-us/nuget/api/package-publish-resource)拒绝相同 ID 和版本，[符号接口](https://learn.microsoft.com/en-us/nuget/api/symbol-package-publish-resource)允许多次提交，409 可表示正在处理。[跳重参数](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-push#options)不能证明本次归档已受理。404、CLI 退出码或旧账均不能单独授予重试权。

单人方案不承诺在所有本地记录整体回退后仍可离线发现撤销。仅保留本次在线决定，不从文件恢复发送权，实际写入前重新核对已知渠道和当前远端。存在失联、并发、历史缺口或无法排除旧请求时保持关闭。若以后需要多写者或无人值守跨重启恢复，再评估外部持久控制。现有冻结分支保留，不解除规则，不接入新写者。
