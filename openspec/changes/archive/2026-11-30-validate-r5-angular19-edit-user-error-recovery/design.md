# Design

## Context

在模板 `048cb540` 中，编辑弹窗先按 ID 获取用户，再加载角色并刷新视图。保存调用 `UserServiceProxy.update`；成功回调发出通知、关闭弹窗并触发 `onSave`，失败回调只清除 `saving`。页脚绑定此字段。已交付的创建回归说明何时应读取按钮，但编辑页面的失败状态仍待测。[编辑组件](https://github.com/dusdong/module-zero-core-template/blob/048cb5401a409979f5ac2fca532a486a61b66ec8/angular/src/app/users/edit-user/edit-user-dialog.component.ts) · [编辑表单](https://github.com/dusdong/module-zero-core-template/blob/048cb5401a409979f5ac2fca532a486a61b66ec8/angular/src/app/users/edit-user/edit-user-dialog.component.html)

## Goals / Non-Goals

验证已存在的普通用户从重名错误恢复后的账号身份和直接角色。组件套件使用公开锁和受控异步服务，页面使用同一候选构建的公开依赖前端、公开 R5 Host 和专用 SQL 库。旧冻结 ERROR-01、封存双包结果及已交付 CI 的证据均沿用各自输入。

## Decisions

1. **先测生产源码未改动的基线。** 在模板测试层使用与应用一致的 zoneless 变更检测，等 `get(id)`、`getRoles()` 返回且 A、B 和初始勾选已渲染，再持有原表单。用真实输入、角色勾选和 Save 按钮提交，分别控制两次 `update` 的响应。提交渲染完成后才返回第一次错误。等 Angular 完成已调度的渲染，在再次编辑或切换页签前一次读取原表单、字段、Save、Cancel 及各角色复选框的 `checked`。用关联标签识别角色，核对仅 B 勾选。错误返回至采样期间，测试不得主动刷新视图、派发输入或轮询等待按钮符合预期。每次调用时复制 DTO 和角色集合，核对原 ID、仅 B 的 `roleNames` 以及两次快照间唯一变化的 `userName`。

   只改用户名后，确认 `update` 仍只调用一次。再次点击 Save，保持第二次响应待完成，确认调用已达两次，成功通知、`BsModalRef.hide()` 和 `onSave` 各为零。释放成功响应后，再确认三项各一次且调用总数仍为两次。[已有创建回归](https://github.com/dusdong/module-zero-core-template/blob/048cb5401a409979f5ac2fca532a486a61b66ec8/angular/src/app/users/create-user/create-user-dialog.component.spec.ts)
2. **让失败结果决定修复范围。** 若出现页脚仍禁用等偏差，保留基线的首次状态和断言，再定位更新回调。若原因确为视图未刷新，沿用已验证的组件内变更检测，在同一套件复跑；若基线通过，直接交付新增回归与现场证据。将编辑用例的 Jasmine 全名加入模板既有判定脚本，测试删去该用例时仍会被检出，以及未来额外用例可通过。获准交付时回读模板真实作业的四项关键用例及全套结果。
3. **用明确的数据区分失败和成功。** 在专用库的 `Default` 租户准备不重名的目标与对照普通用户、无业务授权的角色 A 和 B。目标初始仅有 A，重试名尚未使用。以目标独有且保持不变的完整邮箱筛选，确认列表初始仅匹配目标，再从该行打开编辑弹窗。记录目标及对照 ID、字段、完整直接角色集合和该租户用户 ID 集合（含软删除）。编辑时以对照用户名触发一次真实重名拒绝，同时把待提交角色由 A 改为 B。核对该 PUT 的 HTTP 500、ABP 失败正文及含冲突用户名的英语错误提示。关闭提示后，在原表单首次就绪且尚未切换页签或编辑时，同次读取页脚和全部角色复选框，确认两按钮可用且仅 B 勾选。重试前单独查询 SQL，目标仍是原名与 A。重试只改用户名，两次 PUT 的请求体都携带原 ID 和仅含 B 规范化名称的 `roleNames`。成功后捕获保存自动触发的 `User/GetAll`，确认 `Keyword` 仍为该邮箱，唯一结果为原 ID 和新名。从该行重开，核对新发的 `User/Get` 请求及响应的 ID、弹窗中的新名及仅 B 的勾选，再独立读取同库最终状态。准备数据的写入与两次编辑分段计数。[服务端更新顺序](https://github.com/dusdong/module-zero-core-template/blob/048cb5401a409979f5ac2fca532a486a61b66ec8/aspnet-core/src/AbpCompanyName.AbpProjectName.Application/Users/UserAppService.cs) · [已有角色与 SQL 验收](../../../../docs/maintenance/r5-angular-user-role-edit.md#分步结果)
4. **从同一候选取得两层证据。** 登记模板树、锁文件、实装包版本、本次 production 清单和 Chrome 实收 Users 脚本；用实际登录 Session 与 SQL 确认读写同一测试库。组件内检查 `onSave` 次数，页面通过新出现的通知、列表请求和重开结果检查用户所见。现场退出时核对专用进程、容器、卷与监听释放。主仓文档分别登记组件、页面及数据库结果。

## Risks / Trade-offs

- 初始化角色回执触发的刷新可能遮住错误回调的偏差。先完成初始渲染，再释放失败响应；分别记录组件采样和页面关闭错误提示后的状态。
- 成功重试可能掩盖失败时提前改名或授予角色。失败回执之后、重试之前独立读 SQL，并保留两次 PUT 的 ID、请求快照和对应回执。已有角色验收提供了核对直接分配集合的方法。
