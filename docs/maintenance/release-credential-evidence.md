# 发行凭据如何验收

**第 9 件按[独立历史例外](106-component-acceptance.md#第-9-件独立历史例外)关闭，第 10 件须按[限定续接](106-component-acceptance.md#原批限定续接)逐项复核。** 两次运行都缺实际处置记录。原汇总仍按[实测规则](106-component-acceptance.md#公开验收命令模板)核对。B 只适用于原批三件的新索引。B、C 均不构成实测依据。

## 先核对能取得的事实

2026-12-27 查阅 NuGet 官方文档和源码。下表区分平台设计、公开实现与本仓实际接收的输出。服务端源码无法证明某次生产交换返回了哪个具体值。

| 依据 | 能得出的结论 | 使用限制 |
| --- | --- | --- |
| [Trusted Publishing](https://learn.microsoft.com/en-us/nuget/nuget-org/trusted-publishing) | GitHub OIDC 令牌用于换取有效期一小时的临时 NuGet API Key | 一次令牌交换只对应一把临时密钥。登录与上传两次交换必须分别核实 |
| [NuGet 已接受的技术设计](https://github.com/NuGet/Home/blob/dev/accepted/2024/trusted-publishers-oidc-for-nuget-push.technical.md) | 设计明确短期密钥不在管理页面展示 | 页面无记录或出现无法归属的撤销提示，都不能证明该次处置。缺新来源时无需反复查页面 |
| [服务端响应实现](https://github.com/NuGet/NuGetGallery/blob/main/src/NuGetGallery/Controllers/TokenApiController.cs#L99-L107) | 签发响应含 `expires` | 它表达签发方给出的到期时间，不证明事后观察到撤销或失效 |
| [本仓工作流](../../.github/workflows/publish-next-major-preview.yml#L72)固定的 [NuGet/login](https://github.com/NuGet/login/blob/8d196754b4036150537f80ac539e15c2f1028841/src/index.ts#L83-L91) | 动作仅输出临时密钥，未输出 `expires` | 旧作业没有该项逐运行元数据。禁止用新登录补旧运行、留存原始响应或试用密钥 |
| [单件报告实现](../../eng/stable_106_report.py#L70-L74) | `policyUpperBound.latestExpiry` 取交换步骤完成时间加 3600 秒 | 保留 `expiresAt=null`、`lifetime=unknown`、`measured=false`。作业结束、HTTP 201 或独占窗口结束均不证明处置 |

## 证据与决定

先核[本次交换的来源](../../openspec/changes/simplify-component-release-execution/design.md#证据来源与适用范围)。逐角色核首次运行、作业、执行提交、时点和独立固定的观察原件。[现行关闭检查](../../eng/stable_106_consume.py)核格式、摘要、运行号及时序，来源是否可信仍须独立确认。不要从[上传结果](106-stable-publishing.md#查账与接续)反推处置。

| 类型 | 最低证据 | 受控入口 | 独立复核 |
| --- | --- | --- | --- |
| A 实际观察 | 可唯一定位本次运行的实际撤销或已失效记录，含来源和观察 UTC | 按现行格式核 `revoked` 或 `expired`，另核其余关闭条件 | 沿用原义，保留观察原件 |
| B 签发期限 | 受信签发来源提供本次到期 UTC，按原运行核对并以可信时钟复核 | 第 10–12 件按续接规则另核，其他批次不变 | 复读原作业事件并独立核时，届期不能记作实测失效 |
| C 政策推定 | 原交换完成 UTC、当时政策来源与上界，缺逐次签发期限 | 保持待核 | 仅原批第 9 件两次指定运行按独立核准例外采信，不能沿用至后件 |

**历史边界。** C 仅适用于[第 9 件原清单](106-component-acceptance.md#第-9-件独立历史例外)。原账记录数和已验前缀必须同时为 9。旧读者追加后不再适用。续接读者只重算原批准时点，禁止把推定写入旧 `close.json`。

**2026-12-28 个案复核。** 当时的固定动作未提供逐次到期值。两次交换分别按完成时间加一小时计算，均在证据复核前越过政策上界。核准者分别确认了规则与两次运行的采信范围、本件关闭底稿。已离线重验原审批、两账历史、目标变动、报告、公开签后主包及实际消费回执。实际失效或撤销仍未知，人工有效用时未测。结论只对相同原件及有效核准成立。决定撤销、出现新依据或材料变化即停止采信，禁止凭本页重建核准或操作后件。

**限定三件。** [同进程交换](../../eng/stable_106_issuer.py)固定 GitHub Actions 的 OIDC 请求域和 NuGet 受众、账号及 [令牌端点](https://github.com/NuGet/login/blob/8d196754b4036150537f80ac539e15c2f1028841/src/index.ts)。按[签发响应](https://github.com/NuGet/NuGetGallery/blob/e7340a6efd1b81e20fbd6d1406575009b6685d80/src/NuGetGallery/Controllers/TokenApiController.cs)只采集同一次的到期 UTC，令牌与密钥不进入输出。核准的执行提交、目标、角色、原意向和首次运行须与[作业 API](https://docs.github.com/en/rest/actions/workflow-jobs)及唯一脱敏事件吻合。独立读取 GitHub HTTPS 的 Date，拒绝过期缓存、时钟偏差超限或时序冲突。不得保存原响应、原日志、异常详情或调用凭据验证。未取得任一角色依据均不得关闭。

**新批隔离验证。** [单独诊断和主符验证](release-daily.md#登记方准备及证据)以固定工作流、本地替身、独立登记和原件复读对照 A。每次交换都要另留采集原件、运行绑定、引用和摘要，并在关闭前重读。它只证明本地进程已清空替身，公开实测仍未知。真实试点还缺逐运行受信采集渠道、独立时钟、采集权限及留存复查办法。采集和人工用时未测，不能用一小时推算。发起交换前先确认能取得逐运行的受信处置证据，缺来源先停。[B 的合成对照](../../eng/tests/test_106_acceptance.py)分别核到期前一微秒、恰到期和错误作业绑定。即使恰到期，该新批隔离对照仍不提供关闭资格。工作流或登录动作变化另审。只留脱敏时点、运行定位和证据摘要，禁止记录交换正文、令牌、临时密钥或试用过期凭据。

## 后件准入

| 查到的事实 | 当前处理 |
| --- | --- |
| 首阻已有意向或受理未知 | 只按原绑定查证。已受理的明确索引延迟按获准预算续验。冲突立即停 |
| 原账已验，主包消费、符号、来源或关闭证据未齐 | 保留前缀、失败和缺项，只补同件。新件不预检、不登录、不提交 |
| 适用验收已齐 | 只重评下一件。按当前身份、权限、前置、独占与占用重核本件许可。主符分别决定 |
| 两份修订引用未齐 | 原 13、14 禁发，第 15 件停止。见[独立符号条件分支](106-next-release-preparation.md#第-14-位的条件分支) |

现行 `summary` 只读且 `actionsAllowed=false`。[原回放](../../openspec/changes/streamline-106-release-approvals/evidence.md#13-怎样续验)依靠维护者执行停点。[程序准入](106-component-acceptance.md#只读准入与独立索引)现已覆盖本机普通件预检、底稿及提交路径。续接三件要求精确归档名，外部手动派发仅登录仍靠维护者核实授权和前件关闭。不得把本页或一份旧的通过报告当成放行依据。

## 窗口与吞吐量

独占声明、操作许可、索引等待预算和密钥期限各自计时。即使独占声明同时覆盖主符，登录发生在一小时窗口开始之后，等待一小时自然到期也会跨过窗口末端。两件复用声明只在前件已关闭且窗口仍有效时成立。旧窗口不自动延长，超期后已有意向只查原件。

[新批 P4 隔离对照](dual-release-paths.md#p4-隔离对照)比较了逐件等候和批末复核的等待、跨窗次数、并存凭据峰值和冲突影响。批末复核只作无写演算，不允许真实后件在前件待关闭时启动。
