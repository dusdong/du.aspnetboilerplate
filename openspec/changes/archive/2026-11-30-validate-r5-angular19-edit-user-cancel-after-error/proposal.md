# Proposal

## Why

编辑用户重名被拒后，上一轮验证了原弹窗可以改名重试。实跑也读到了可用的 Cancel，但操作者如果此时放弃修改，角色 B 是否会留在列表或下次打开的弹窗里，还缺少直接证据。[编辑恢复实测](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#编辑用户重名后的页面恢复)

## What Changes

- 在免费模板的公开锁 Karma 套件增加独立的取消用例，从重名错误恢复的原表单直接点击一次页脚 Cancel。分别核对点击前后的关闭、更新调用、成功通知与保存事件计数，将该例加入现有逐例 CI 判定。
- 在同一候选的 production Users 页面触发真实重名错误，确认原弹窗在点击 Cancel 后消失，再从原邮箱筛选结果重开目标用户。以新的详情响应、实际勾选和三次同库 SQL 读回验证用户名和直接角色。另用模拟证据确认详情和弹窗均显示原值时，仅最终 SQL 角色变为 B 也会判失败。

## Capabilities

### New Capabilities

### Modified Capabilities

- `template-maintenance-package-consumption` 增加编辑用户重名后放弃修改、重开原账号的组件和真实消费者验收。
- `maintenance-baseline` 登记取消用例加入后同跑的五项 Jasmine 全名和失败条件，按受测版本保留历史三例和四例的验收口径。

## Impact

起点是主仓 `f32e961` 固定的免费模板 `b8deeca`。涉及模板编辑组件测试、现有 Karma 判定器、主仓页面验收入口及复跑指南。沿用 Angular `19.2.1` 公开锁、R5 `v10.5.2` Host 和专用 SQL Server。先在现有生产组件上验证；出现可复现偏差时按实际原因修正。[本轮任务](tasks.md)
