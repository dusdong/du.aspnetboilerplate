# Design

## Context

模板 `b8deeca` 的编辑页脚将 Cancel 绑定到 `bsModalRef.hide()`。成功更新时，编辑组件另外发出保存提示和 `onSave`，父列表订阅该事件并刷新。重新打开编辑框会按目标 ID 加载详情和角色目录。这些入口分别给出组件计数与真实页面的观察点。[编辑模板](../../../../module-zero-core-template/angular/src/app/users/edit-user/edit-user-dialog.component.html) · [编辑组件](../../../../module-zero-core-template/angular/src/app/users/edit-user/edit-user-dialog.component.ts) · [父列表](../../../../module-zero-core-template/angular/src/app/users/users.component.ts)

## Goals / Non-Goals

沿用 macOS ARM64、Chrome for Testing `158.0.8127.88`、Angular `19.2.1`、公开锁中的 `abp-ng2-module 12.1.0` 与 `abp-web-resources 6.1.0`，以及公开 R5 Host、Migrator 和隔离 SQL 库。验证的操作入口是页脚 Cancel。成功重试沿用现有独立用例，封存双包和旧冻结 ERROR-01 由各自的历史报告界定。[既有环境与复跑命令](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#复跑编辑用户现场)

## Decisions

1. 复用编辑用例的表单、角色目录和受控异步响应。在调用时复制更新参数，释放重名错误，等 Angular 完成自身已调度的渲染后读取仍连接的原表单。确认待提交值仍为重名、仅 B，页脚 Cancel 可用，`hide` 计数为零。保持当前输入及页签，直接点击该按钮一次并等待本次交互完成，确认 `hide` 计数为一。两个观察点的 `update` 调用总数均为一，均使用同一份被拒调用的参数快照（原 ID、重名、仅 B），成功通知和 `onSave` 均为零。取消回归使用维护基线中登记的独立 Jasmine 全名。
2. 复用主仓 `eng/r5_angular_edit_user_error.py` 的公开前端准备、专用库、浏览器和请求记录。为取消分支准备仅 A 的普通目标用户、占用重名的对照用户和无业务授权的 A、B 两种角色。以目标独有的邮箱筛选，将唯一 PUT 与真实重名响应关联。关闭错误提示后，在表单第一次就绪时确认仍是原弹窗、待提交值仍为重名及仅 B，直接点击页脚 Cancel 一次，确认原弹窗消失。随后从原筛选行重开，按本次新发的详情请求核对目标 ID、原用户名与仅 A 的直接角色，并读取实际页面的全部角色复选框。初始、重名被拒后和重开后各做一次真实同库 SQL 读回，核对目标始终是原 ID、原用户名和仅 A，对照用户也保持原值。
3. 取消判定使用独立模拟样本。固定重开的详情和 DOM 为原用户名、仅 A，初始及拒绝后 SQL 也保持原值。先确认三份 SQL 都是原值时样本可通过，再只把重开后 SQL 中的目标直接角色改为仅 B，要求判定失败。模拟样本用于验证判定逻辑，真实页面验收仍需三次实际 SQL 读回。成功重试分支继续接受最终 SQL 为更正后的新用户名、仅 B，取消和重试分别使用各自的初始数据。

## Risks / Trade-offs

- 在错误后轮询按钮、切换页签或派发输入可能掩盖页脚故障。用表单就绪与弹窗动画结束确定采样时机，一次读取按钮和勾选；对取消动作只派发用户实际点击。
- 原列表本来就有旧用户名。记录从首次打开到重开完成的所有更新及保存提示，再以本次新发的详情响应、重开后的 DOM 和独立 SQL 交叉核对。
- 若现有组件未通过，保存原输入下的首次失败，定位后才做最小修正。组件与现场均在同一候选树上复验，报告注明各自的输入与结果。
