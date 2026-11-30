# Design

## Context

模板 `13687f3` 已提供 Yarn test 脚本及 Karma 的 `JASMINE_SPEC` 和 `KARMA_RUN` 输出。全公开与封存双包本地实跑使用同一模板树、不同锁文件。模板仓库自带公开锁，可从普通检出重建；双包组合的两份 tarball 在验收机单独封存。[模板测试入口](https://github.com/dusdong/module-zero-core-template/blob/13687f3b4198fcf83d47181413795fe5aacc188a/angular/README.md#running-unit-tests) · [逐例报告器](https://github.com/dusdong/module-zero-core-template/blob/13687f3b4198fcf83d47181413795fe5aacc188a/angular/karma.conf.cjs)

## Goals / Non-Goals

首次远端验收使用公开锁与 macOS ARM64，覆盖同一真实 PR 的失败与恢复，以及最终合入后的 `master`。组件通过受控的 Users 服务观察改名重试，HTTP、提示框渲染和 SQL 写入仍由已有页面实跑提供证据。封存双包保留本地入口，主仓 Python 作业继续验证维护工具。

## Decisions

1. **在模板子仓触发。** 使用 `push` 至 `master` 以及目标分支为 `master` 的 `pull_request`，两类事件均覆盖 `angular/**`、工作流自身和其调用的判定脚本。使用只读仓库权限。记录事件 SHA 并与检出 HEAD 对照；push 应匹配推送后的提交，PR 使用 GitHub 的合并结果，并另记 PR head SHA。由日志区分两种受测版本。[GitHub 事件与 PR 合并提交](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#how-the-merge-branch-affects-your-workflow)
2. **从当次检出准备公开组合。** 首轮选与主仓已有作业相同的 `macos-26` runner 标签，检查实际架构并记录系统版本。准备 Node.js `22.22.0`、Yarn Classic `1.22.22`；从已登记的官方 macOS ARM64 发行对象准备 Chrome for Testing `158.0.8127.88`，核对 ZIP 摘要、实际版本并设置 `CHROME_BIN`。在 `angular/` 使用独立空缓存及 `--frozen-lockfile` 安装，记录检出锁的 SHA-256 与实装 Angular、适配器及资源包版本，检查锁在安装前后一致。首轮与已验公开锁 `3e55c440…` 对照；后续回执引用各提交自身的锁。[浏览器固定输入](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#复跑-conf-01) · [公开锁与包摘要](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#模板-karma-组件回归)
3. **新增独立的改名重试用例。** 复用现有 zoneless TestBed、已渲染角色和有效表单，为两次 `create` 调用分别提供独立的受控 Observable。在服务接到调用时复制 DTO 各字段及角色数组，以免同一可变对象在改名后污染第一次的实参。第一次异步返回错误后，检查弹窗未请求关闭且原表单及输入保留。只编辑用户名，用真实保存按钮重试；在第二次响应前后分别统计成功通知（对应 `SavedSuccessfully`）、`BsModalRef.hide()`、`onSave` 的次数，应从零变为一。现有页脚用例仍单独负责编辑前的 Save、Cancel 断言。[创建组件](https://github.com/dusdong/module-zero-core-template/blob/13687f3b4198fcf83d47181413795fe5aacc188a/angular/src/app/users/create-user/create-user-dialog.component.ts)
4. **同一次运行决定作业状态。** 执行 `yarn --no-default-rc test --watch=false --browsers=ChromeHeadless`，保留原始日志和命令状态。按 Jasmine 全名核对以下三项，每项须恰好执行一次。随机顺序和 `spec0` 等编号不参与身份判断。将全部逐例记录与唯一的 `KARMA_RUN` 汇总对齐，摘要记录 SHA、版本、三项状态、全套计数和退出码。用缺关键用例、跳过、断连和缺汇总样本核对失败判定。旧的两例日志可用于验证缺少重试用例时会失败。

   | 用途 | Jasmine 全名 |
   | --- | --- |
   | 应用创建 | `AppComponent should create the app` |
   | 编辑前的页脚恢复 | `CreateUserDialogComponent restores the original form footer after an asynchronous create error` |
   | 新增的改名重试 | `CreateUserDialogComponent saves once after correcting the user name and retrying` |

5. **同一 PR 取得失败和恢复两份回执。** 在实施和 Git 交付获准后，将工作流和三项用例放入真实模板 PR，仅撤回失败回调的 `this.cd.detectChanges();`。等该 head 的远端作业结束，确认只有编辑前的页脚用例失败，失败仅来自 `Save in the original form after create failed` 与 `Cancel in the original form after create failed` 两个 DOM 断言，其余用例（含改名重试）实际执行并通过，零跳过、无浏览器错误或断连，保存非零退出码。随后只恢复该行，让同一 PR 的新作业跑完并通过。分别记录 PR 号、head SHA、受测合并 SHA、运行和作业链接、逐例明细及全套汇总。直接比较两次受测合并 SHA 的 Git 树，确认工作流、测试、依赖声明、锁和其余受测输入一致，唯一差异为恢复该行。
6. **以合入后的实际提交登记交付。** 合入通过的恢复版本，核对模板 `master` push 作业的事件 SHA 与检出 HEAD，并再次核对三例及全套通过。主仓 gitlink 指向这次 push 的实际模板提交，将三次远端回执并列写入指南。

## Risks / Trade-offs

- 托管 runner 的镜像随时间更新。作业须以下载和校验成功的浏览器、实际版本和用例执行记录确认兼容；下载、启动与断言失败分别报告。
- 两份本地正例的用例执行顺序可能不同。基于全名和汇总的校验可避免把顺序变化当成回归，也能识别重复或部分执行。
