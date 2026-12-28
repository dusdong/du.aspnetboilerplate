# 10.6 稳定候选仅登录验证

此入口只核对指定工作流提交能否以 `dusdong` 完成 NuGet Trusted Publishing 登录。登录成功无法证明任一包可写，也不授予上传权限。通用仅登录不接收归档。原批第 10–12 件[限定续接](106-component-acceptance.md#原批限定续接)必须指定本件冻结归档名。稳定版上传须按[单件发行指南](106-stable-publishing.md)另行获准。

工作流提交须符合固定的执行指针。经典仓为 `a910ecf97`，其余六个与生产指针相同。生产提交仍为 `9ef84628b`，由[单件发行](106-stable-publishing.md)核对附注标签。

## 已验范围

[运行 51236584138](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51236584138) 仅验证了提交 `a5b39fedfa8841be05dd9db92ba47e86103bedd1`。当时只有 `publish` 一个写入作业，详见[原布局验收记录](../../openspec/changes/archive/2026-12-23-verify-106-stable-login/tasks.md)。新增 `stable-publish` 后，必须按最终工作流提交独立验证登录和两个写入作业的跳过状态。旧回执不能用于新提交。

## 本地检查

在含发行仓历史提交的检出中，使用 Python 3.12、Git 和 Ruby 自带的 YAML 解析器运行离线回归。

```sh
python3 -E -S -B -m unittest -v eng.tests.test_106_stable_login eng.tests.test_next_major_hosted_titles
```

测试对照发行提交 `17a55995fd8d6978f9646a7fd98a5858d3e5179b` 的根树和原预览作业。托管[检查脚本](../../eng/check_106_stable_login.py)只需检出运行提交，登录前后分别读取远端 main、该提交及根树，核实七个 gitlink 与固定执行表完全一致。测试使用模拟的手动事件和远端响应，不交换凭据。

## 单独获准后手动验证

1. 先核对 GitHub 操作者、主源 `dusdong/du.aspnetboilerplate`、当前 main 完整 SHA、[登记工作流](../../.github/workflows/publish-next-major-preview.yml)和 `nuget-r5` 环境。独立核对 NuGet 账号与 Trusted Publishing 策略中的仓库、工作流、环境、26 个精确 ID、所有者及范围。已发布的 `Du.AutoMapper 14.0.2` 只复用。
2. 确认当前没有冲突的 `nuget-r5` 运行。只在获得本次派发授权后，在该工作流的 **Run workflow** 中选择 `main`，核对以下输入并派发一次。操作前复核所选模式，原 `login-only` 和 `publish` 均属于预览。

   | 输入 | 值 |
   | --- | --- |
   | `mode` | `stable-login-only` |
   | `workflow_commit` | 已核准的最终 main 提交，40 位小写十六进制 |

   仅续接三件填写 `archive`，其余登录留空。

   `tag_commit`、`tag_object`、`draft_id`、`asset_id`、`intent`、`login_run` 全部留空。基线提交只用于固定生产指针，实际运行须指向已经交付该工作流的提交。
3. 记录运行号和首次尝试。按运行详情和作业记录核实实际事件为 `workflow_dispatch`、分支为 `main`、运行标题为 `Next major preview NuGet stable-login-only`，仓库、操作者、工作流、环境及完整 SHA 与审批一致。核实稳定作业仅有 `contents: read` 和 `id-token: write` 的显式授权。
4. 核实 `stable-login-only` 检出、登录前检查、固定 `NuGet/login` 动作、非空检查和登录后检查全部成功。续接三件须看到“核验单件登录签发期限”成功，固定动作及其非空检查明确跳过，两条路径不得同时交换。对照两次输出的运行号、尝试号、工作流路径、提交、`gitlinks`（执行指针）和 `productionGitlinks`（生产指针）。`publish` 和 `stable-publish` 两个写入作业均须明确跳过且无执行步骤。只保存脱敏结果，不记录临时凭据。整体运行显示成功仍须逐项核对。

缺授权、身份不符、main 前移、交换失败、作业全跳过或证据缺失时停止，注明阻断和已核实范围。保留原运行记录，禁止重跑旧作业、试探上传或将本次回执用于预览放行。需重新验证时另行核准提交和派发。公开发行另按[发行规范](../../openspec/specs/public-package-release/spec.md)办理。
