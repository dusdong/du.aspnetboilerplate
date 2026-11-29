# Design

## Context

创建弹窗提交时设置 `saving`，页脚据此禁用保存和取消。创建成功时通过适配器的 `NotifyService.info` 显示保存提示，关闭弹窗并通知 Users 刷新。删除则由 Users 调用 `abp.message.confirm`，确认回调才调用删除代理；成功后调用 `abp.notify.success` 并刷新。模板把 Web Resources 的 `abp.js`、SweetAlert2 和自己的消息适配脚本打入 production。这一条路径能同时观察三者在消费者页面的行为。[创建组件](../../../../module-zero-core-template/angular/src/app/users/create-user/create-user-dialog.component.ts) · [页脚绑定](../../../../module-zero-core-template/angular/src/app/users/create-user/create-user-dialog.component.html) · [Users 操作](../../../../module-zero-core-template/angular/src/app/users/users.component.ts) · [模板消息实现](../../../../module-zero-core-template/angular/src/assets/abp-web-resources/abp.sweet-alert.js)

## Goals / Non-Goals

验收维度为公共前端依赖与封存本地双包的消费差异，两侧均沿用模板已提交的服务代理和英语资源。UI-01 的等待状态具体取创建弹窗页脚；Users 模板的列表未将 `primengTableHelper.isLoading` 绑定到可见遮罩。列表刷新以实际数据行和可见分页器取证。服务代理重新生成的结果另见 PROXY-01。[列表模板](../../../../module-zero-core-template/angular/src/app/users/users.component.html) · [代理实测](../../../../docs/maintenance/r5-angular19-service-proxies.md)

## Decisions

1. **为每侧分配自己的测试用户。** 复用两套冻结生产产物及封存归档核验、实际 R5 Host、标准迁移专用库和独立 Chrome 上下文。由 `Default/admin` 正常登录，两侧的用户名、邮箱和测试全名按运行与侧区分。预读确认用户名未使用且筛选无匹配。核实本侧新建用户身份及页面行后才能执行删除步骤，排除已有用户、管理员和另一侧用户。[环境与包身份](../../../../docs/maintenance/r5-angular19-anonymous-bootstrap.md#固定输入与共享环境)
2. **在创建请求完成前读页脚。** 依次采集空表单、有效表单尚未提交、实际请求待完成时的两个按钮状态。按模板填写必需字段，维持角色默认未选。点击保存后，暂缓放行本侧真实请求，采到两按钮禁用后原样送往 Host 并接收实际回执。等待设上限，结束时解除拦截。创建响应只留目标 ID、用户名和状态，登录和创建口令均不留存。[创建表单](../../../../module-zero-core-template/angular/src/app/users/create-user/create-user-dialog.component.html) · [页脚按钮](../../../../module-zero-core-template/angular/src/shared/components/modal/abp-modal-footer.component.html)
3. **连续记录写请求及提示。** 每侧操作开始前挂接网络监听，以请求发起事件计数，以请求身份配对 Host 回执。分别标记保存、两次开框、取消和 `Yes` 点击，监听持续至终态核对完成，覆盖再次开框后等待点击的间隔。按阶段读取可见 DOM 的 `Saved successfully`、包含本侧全名的 `User {0} will be deleted.` 及确认后的 `Successfully deleted`。取消阶段覆盖首次开框至再次开框前，包括关闭、重新查询及 SQL 读回，用新出现的通知核对该阶段。[英文业务字典](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Core/Localization/SourceFiles/AbpProjectName.xml) · [确认框字典](../../../../aspnetboilerplate/src/Abp.Web.Common/Web/Localization/AbpWebXmlSource/AbpWeb.xml)
4. **分别核对持久化和渲染。** 创建和删除后等待组件触发的刷新，取消后通过页面重新搜索。逐次关联筛选参数、响应、数据行和可见分页器，预期依次为 0、1、1、0。模板 `IUserDto` 提供 `id` 和 `userName`，用它们将创建和非空筛选响应对应到 `AbpUsers` 同一行。`CreateAsync` 从 `AbpSession.TenantId` 设置租户，因此 SQL 行的 `TenantId` 与该侧登录 Session 的 `Default` 租户 ID 核对。按同一个本侧用户 ID 跟踪软删除，保留首次失败位置和清理记录。[服务代理](../../../../module-zero-core-template/angular/src/shared/service-proxies/service-proxies.ts) · [用户服务](../../../../module-zero-core-template/aspnet-core/src/AbpCompanyName.AbpProjectName.Application/Users/UserAppService.cs) · [软删除实现](../../../../aspnetboilerplate/src/Abp.EntityFrameworkCore/EntityFrameworkCore/AbpDbContext.cs) · [列表取证方法](../../../../eng/r5_angular_service_proxies.py)

## Risks / Trade-offs

toast 显示时间短，列表也可能异步刷新。点击前开始监听本侧提示和网络事件，使用实际响应后的 DOM 和可见总数确认当前阶段。请求成功、提示可见和 SQL 变更分别判定，任一证据缺失时保留该项定位。
