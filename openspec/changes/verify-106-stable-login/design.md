## Context

发行仓 `17a55995fd8d6978f9646a7fd98a5858d3e5179b` 的根树是稳定七个 gitlink 的固定来源。对照 `eng/mit14-preview/inventory.json` 并按原规则取扩展提交，经典仓、两个映射仓、Angular 模块和样例的指针已改变。保留旧批次的清单和检查逻辑。

## Decisions

1. 保留 `.github/workflows/publish-next-major-preview.yml` 的手动触发、运行标题模板、并发组与预览 `publish` 作业条件。给 `mode` 追加 `stable-login-only`，同名作业只允许 `dusdong/du.aspnetboilerplate` 的 `refs/heads/main` 首次手动运行。两个模式分支互斥，未知模式不得登录。稳定作业限 `contents: read` 和 `id-token: write`，绑定 `nuget-r5`，不继承预览作业的写权限。
2. 只填写 `mode` 和 `workflow_commit`。作业条件与脚本均拒绝非空的 `tag_commit`、`tag_object`、`archive`、`draft_id`、`asset_id`、`intent`、`login_run`，包括空白字符串。兼容手动表单省略可选字段或传空字符串。固定检出动作按运行 SHA 检出，禁止持久化凭据。
3. 在 `eng/` 增加单用途 Python 检查。以事件输入和 GitHub 内置运行信息核对仓库、事件、分支、首次尝试、运行 ID、工作流完整引用及 SHA。核准输入必须为 40 位小写十六进制，且与运行 SHA、工作流 SHA 和检出 HEAD 相同。复用 `r5_oidc` 的只读 GitHub 请求与严格 `check_gitlinks`，核远端 main 指向该提交，根树完整且七个路径与提交完全匹配固定表。表由基线根树提取，禁止从待验提交动态接受指针。用本地 Git 对象独立复核该表，托管浅检出无需取回基线。
4. 两次执行同一检查，中间仅以现有 `NuGet/login@8d196754b4036150537f80ac539e15c2f1028841` 为 `dusdong` 登录，并在专用步骤检查输出非空。临时输出只用于该非空断言，不记录、不持久化、不交给检查脚本。无制备、附件、标签或上传步骤。环境由工作流静态绑定，另从实际运行及登记策略复核，不能用自定义环境变量代替。前检失败不交换，后检失败不认可此次登录。
5. `eng/r5_oidc.py` 的 `workflow_job` 现要求返回一个已结束的 `publish`。兼容 GitHub 同时返回被跳过的另一作业。仅当已校验的运行属于本登记文件，才可额外接受一项同名稳定作业，且状态为 `completed`、结论为 `skipped`、没有执行步骤。其余作业集合一律拒绝。由原登录回读和 `eng/next_major_hosted.py` 的预览查账定点传递工作流身份。其他工作流、历史单作业、原集合拒绝特例和预览放行条件保持原约束。

## Risks / Trade-offs

运行标题沿用 `Next major preview NuGet stable-login-only`，避免影响预览精确匹配。仅凭标题或整个运行显示成功无法排除全部作业跳过。另获授权后逐项回读首次运行的身份、环境、作业和步骤，确认实际交换、非空检查及前后复核成功，原写入作业跳过。独立核实 26 个精确包 ID、所有者及策略范围。缺少任一证据须注明未验项，禁止用试探上传补证。

## Migration Plan

本地以替身验证 GitHub 返回和工作流配置，不联网、不读凭据。Git 交付及一次实际派发分别获准后再核定最终 main SHA。若分支前移或证据不全，保留原记录并停止，不重跑旧运行。需要新的验证时重新核准提交与派发。停用新模式即可停止验证，既有包、消费者和原预览记录无需迁移。
