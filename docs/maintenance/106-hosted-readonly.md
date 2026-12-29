# 原批第十件的托管诊断

**该件已核验，以下记录仅供复核，禁止再次启动。** 仅处理 `Du.Abp.HangFire.AspNetCore.0.2.0.snupkg` 的首次准备失败。复用[原发布工作流](../../.github/workflows/publish-next-major-preview.yml)和[维护回归的手动作业](../../.github/workflows/verify-maintenance-python.yml)。不需要独立控制方、生产登记或控制分支写入。保留[旧版历史](https://github.com/dusdong/du.aspnetboilerplate/blob/b74063cb5f332907d73cb7897926d9ea941260e5/docs/maintenance/106-hosted-readonly.md)。

## 两处首败分别核查

| 现象 | 本次验证 | 停止条件 |
| --- | --- | --- |
| 派发端五轮未核到精确标题，排队至少 69 秒 | 仅按派发返回号观察首次和当前运行。诊断与真正上传各在 150 秒内核到对应的非终态精确标题。仅登录与诊断收尾各限 300 秒，均受总时限约束 | 只有通用标题、终态才匹配、重跑、身份变化或超时均停止。允许初次查询短暂 404，不重试派发 |
| 托管端准备阶段读取登录日志时 `gh` 非零退出 | Ubuntu 作业只读 Actions 和 Contents，不指定发布环境，不申请 OIDC。复用上传端的签发检查，仅输出已核作业号或脱敏错误 | 单次日志读取失败、签发事件缺失或重复即停。再现了 `gh` 非零退出，具体原因未知，不更换凭据或尝试上传 |

诊断和正式准备使用同一个[日志读取函数](../../eng/stable_106_issuer.py)。托管作业使用 [GitHub 作业日志接口](https://docs.github.com/en/rest/actions/workflow-jobs#download-job-logs-for-a-workflow-run)，只向 API 发送当前作业身份。收到 302 后立即用独立的 HTTPS 连接下载一次，不转发认证头。失败区分 API 与下载阶段，不输出地址、响应或日志正文。本地复核保留已登录的 `gh`。两端均在内存中提取唯一事件并复核时间、作业及件键。

## 现场执行

先按[诊断范围](106-release-approvals.md#未发送例外的核准顺序)确认本件独占时窗、原签名策略、发布权限和所有已知渠道。确认从首次失败至今没有其他提交、在途或未决请求。只在发行仓已交付的干净 `main` 上启动一次。[执行入口](../../eng/stable_106_retry.py)使用已有 GitHub CLI 身份。`UTC` 取已核准的绝对截止时间，最长一小时。`OUTPUT` 是私有运行区内尚不存在的绝对目录。

```sh
python3 -B eng/stable_106_retry.py diagnose \
  --workflow-commit "$HEAD_SHA" --work "$LEDGER" \
  --bundle "$BUNDLE" --versions "$VERSIONS" \
  --evidence-root "$ROOT" --acceptance "$INDEX" --original-jobs "$JOBS" \
  --output "$OUTPUT" --until "$UTC" --interactive
```

`ROOT` 指向原始证据根，`INDEX` 是首次提交时的第 10 件前置索引，`JOBS` 是首次失败的完整三作业 JSON。沿用原账、原冻结目录和版本清单。前检读取原件、远端队列、草稿、标签、同版主包、符号归档和三个服务 PDB。仅登录交换临时凭据，诊断只核登录日志。后检再次比对。任一不符均停止。

省略 `--interactive` 时生成底稿即退出。交互模式展示实际归档、摘要、原意向、执行提交、登录号、截止时间和 `approvalSha256`。只有维护者另行批准这一份底稿后，才在当前终端输入 `send <approvalSha256>`。其他输入、到期、撤回或中断不再发送。可在输出目录创建 `stop` 阻止下一步写入，已发请求仍须查证。不得从旧底稿恢复发送。

原锁内复核后，在原第 10 行通过 `recovery.prior` 保留首次失败和回执，分别记录新意向、运行号及可能放行。按本次 `binding.json` [查账与续验](106-item-verification.md#原第十件专用记录)。缺响应或绑定时只查原账与对应运行，不追加派发。到第 10 件停止。
