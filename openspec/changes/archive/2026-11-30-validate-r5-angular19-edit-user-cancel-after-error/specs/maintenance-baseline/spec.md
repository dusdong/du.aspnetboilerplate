# Spec Delta

## MODIFIED Requirements

### Requirement: 模板子仓 CI 执行公开依赖的 Angular 组件套件

模板子仓 SHALL 对影响 Angular 消费项目及其 CI 入口的变更运行公开依赖的完整组件测试，维护者可从作业日志确定受测提交、环境、实际执行的用例和结果。

#### Scenario: 从推送或 PR 的受测版本运行标准入口

- **WHEN** 推送到模板 `master` 或面向 `master` 的 PR 改动了 Angular 目录、该工作流或其判定脚本
- **THEN** GitHub 作业 SHALL 检出该事件对应的受测 SHA，记录事件、实际 HEAD、锁摘要及工具版本；从该检出的 `angular/` 冻结安装公开依赖并通过标准 test 脚本运行完整 ChromeHeadless 套件。PR 回执同时标明来源提交和实际测试的合并结果。

#### Scenario: 关键用例及同次完整套件通过

- **WHEN** 维护者查看作业的成功结果
- **THEN** 同一次运行中，该受测版本要求的关键用例 SHALL 按 Jasmine 全名各执行一次并通过。全部逐例状态、执行数与 Karma 汇总一致，零失败、零跳过，浏览器没有报错或断开，测试进程退出 0。新增用例也计入全套。
- **AND** 对仅纳入创建回归的受测版本，三项关键用例为应用创建、异步创建错误后的页脚恢复和在原表单改名重试成功。

#### Scenario: 测试失败或有效结果缺失

- **WHEN** 安装、浏览器或测试命令失败，或者命令虽退出 0 但关键用例缺失、重复、失败或跳过，或同次逐例明细与汇总不符
- **THEN** 作业 SHALL 失败并留下原始退出状态及可定位的阶段或用例。零用例、缺少汇总和截断日志均须被检出。已登记的撤回刷新反例须能从日志定位至页脚用例中的 Save 和 Cancel 断言。

#### Scenario: 在同一真实 PR 检出页脚缺陷并验证恢复

- **WHEN** 在面向模板 `master` 的同一 PR 中，以含三项用例和工作流的候选为基础，仅撤回创建失败回调的页脚刷新行，再原样恢复该行
- **THEN** 撤回时的远端作业 SHALL 执行完整套件，只有原页脚用例失败，且仅命中错误返回后、再次编辑前的 `Save in the original form after create failed` 与 `Cancel in the original form after create failed` 两条 DOM 断言。应用创建和改名重试各实际执行一次并通过，其余用例均实际通过，全套零跳过、无浏览器错误或断连，进程非零退出且作业失败。日志须包含上述两个 DOM 断言和三项关键用例各自的状态。
- **AND** 待失败作业结束后，在同一 PR 推送恢复提交。其远端作业须按完整套件成功条件通过。两份回执须记录同一 PR 号、各次不同的 PR head SHA、当次实际检出的合并 SHA、运行链接和退出码。比较两份回执的受测合并 SHA 对应的 Git 树，确认所有受测输入只差恢复的刷新行。

#### Scenario: 恢复版本合入 master 后登记三次远端结果

- **WHEN** 同一 PR 的恢复版本通过并合入模板 `master`
- **THEN** 合入后的 push 作业 SHALL 在实际推送的提交上再次通过三项关键用例及全套检查。主仓核对模板远端提交保留刷新行、主仓 gitlink 指向该提交，并关联 PR 失败、PR 恢复、`master` 通过三份远端作业回执。封存双包、HTTP 与 SQL 的结果继续引用各自的实跑记录。

#### Scenario: 编辑用户回归纳入公开锁组件 CI

- **WHEN** 受测版本已引入编辑用户重名后改名重试回归、尚未纳入失败后取消用例，并触发同一公开锁组件 CI
- **THEN** 判定脚本 SHALL 在原有应用创建、创建失败后的页脚恢复和创建改名重试三项之外，按 Jasmine 全名核对编辑用户重名恢复。四项须在同一次完整套件中各执行一次并通过，逐例结果须与 Karma 汇总和进程退出码一致。
- **AND** 编辑用例缺失、重复、失败或跳过均使作业失败。后续新增的用例仍计入全套。首次接入的三例、同一 PR 撤回刷新行的反例以及恢复与合入的回执，继续按其原受测版本核对。

#### Scenario: 取消用例纳入公开锁组件 CI

- **WHEN** 受测版本引入编辑用户重名失败后取消的独立用例，并运行公开锁 Karma 完整套件
- **THEN** 下列五项 SHALL 在同一次完整套件中按各自的 Jasmine 全名各执行一次并通过。
  - `AppComponent should create the app`
  - `CreateUserDialogComponent restores the original form footer after an asynchronous create error`
  - `CreateUserDialogComponent saves once after correcting the user name and retrying`
  - `EditUserDialogComponent restores the original form after a duplicate user name and saves the same user on retry`
  - `EditUserDialogComponent cancels from the original form after a duplicate user name without saving`
- **AND** 任一关键用例缺失、重复、跳过或失败均须使判定失败。全部用例按实际结果计入全套，逐例状态和计数须与 Karma 汇总及进程退出状态一致。
- **AND** 历史回执 SHALL 按实际受测的输入和当时适用的三例或四例核对，包括三例接入的撤回反例、恢复与合入，以及四例接入的编辑改名重试。
