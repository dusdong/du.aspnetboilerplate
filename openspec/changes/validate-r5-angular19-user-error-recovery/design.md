# Design

## Context

固定模板的 `UserServiceProxy.create` 发送 JSON 并以 `responseType: "blob"` 读取回执。创建弹窗在成功回调里显示通知并关闭，在错误回调里恢复 `saving`。适配器对非 401 的普通错误直接向订阅者传播；收到 JSON Blob 时先解码 ABP 正文并显示错误，再传播原错误。因而页面恢复与适配器传播需要两个观察位置。[生成代理](../../../module-zero-core-template/angular/src/shared/service-proxies/service-proxies.ts) · [创建弹窗](../../../module-zero-core-template/angular/src/app/users/create-user/create-user-dialog.component.ts) · [拦截器](../../../abp-ng2-module/projects/abp-ng2-module/src/lib/interceptors/abpHttpInterceptor.ts)

## Goals / Non-Goals

以一个非 401 的用户名冲突验证两种正文形态，并观察操作者能否继续完成创建。真实 Users 页保留原 production 字节，普通 JSON 的入口是独立 Angular 消费夹具。认证刷新、多请求并发和其他 HTTP 错误另有各自的触发条件。交付范围是主仓的消费验收与记录。

## Decisions

1. **每侧准备一个对照用户。** 复用 UI-01 的冻结前端身份核对、独立 Chrome 上下文、英语、公开 R5 Host 和临时 SQL 库。在 Users 页面创建本侧对照用户，登记该操作的请求和 SQL ID，再读取全部本租户用户 ID，包含软删除行。准备前核对四个目标的用户名及邮箱互异且不存在。为第二个用户预留一个新用户名和新邮箱，核对 `Default` 中包含软删除行的记录。第一次提交仅用户名与对照行冲突，第二次只更正这个字段。这能区分用户名、邮箱、密码或客户端校验造成的失败。[固定输入和现场准备](../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#从普通克隆复跑)
2. **从固定源码取得错误预期。** 用户管理器先检查重名并抛出 `UserFriendlyException`，英语字典 `Identity.DuplicateUserName` 为 `Username '{0}' is already taken.`，MVC 对该包装错误返回 HTTP 500。将字典插入本侧用户名得到独立预期，逐项匹配实发请求对应的状态、JSON 类型、`__abp=true`、`success=false`、`error.message` 和新出现的可见提示。保留真实回执的这些业务字段用于后续重放。[重名检查](../../../aspnetboilerplate/src/Abp.ZeroCore/Authorization/Users/AbpUserManager.cs) · [英语字典](../../../aspnetboilerplate/src/Abp.ZeroCore/Zero/Localization/SourceExt/AbpZero.xml) · [HTTP 状态映射](../../../aspnetboilerplate/src/Abp.AspNetCore/AspNetCore/Mvc/ExceptionHandling/AbpExceptionFilter.cs)
3. **逐次确认失败与重试的影响。** 用点击事件和实发请求 ID 分开统计准备、冲突、重试三个阶段，准备前至终态连续观察的 Create POST 恰三次，每次真实点击对应一次 POST 和本次回执。错误提示关闭后核对同一文档、路由及首次冲突保存前取得且仍连接的表单节点，读取原输入、按钮状态及成功通知次数。冲突与重试完整实发 JSON 仅用户名不同。口令只在内存中比对，报告只记是否保留。沿用 UI-01 的就绪采样，在就绪条件达成时读取两按钮，避免等到按钮符合预期才取样。用 SQL 核对冲突后全租户 ID 集合保持原样，重试后恰增加回执 ID，再将成功回执 ID 与新列表请求、页面、分页器及 SQL 对齐。专用数据库随当次运行释放。
4. **让普通 JSON 的透传可被证伪。** 每种包组合各运行一个最小 Angular 消费夹具，沿用模板的 DI 拦截器注册及包锁定方式，记录实际加载的包身份。在 Chrome 中通过 `HttpClient` 和受控后端分别返回同侧的错误对象和等价 Blob，保留状态和 Content-Type。观察订阅回调、错误类型及正文、消息服务和导航。两条请求共用同一个注入的 HttpClient。调用方不预设 X-Requested-With，受控后端分别核对适配器补入 XMLHttpRequest。Blob 还必须触发一次与正文一致的提示。撤掉注册的同包对照须独立检出 JSON 的缺参与证据与 Blob 的缺提示。真实页面使用原生成代理，上述夹具只对适配器这一层作结论。[模板注册](../../../module-zero-core-template/angular/src/main.ts) · [提示与重定向条件](../../../abp-ng2-module/projects/abp-ng2-module/src/lib/interceptors/abp-http-configuration.service.ts)

## Risks / Trade-offs

- 错误提示遮住表单。先取本次错误的可见文案，再点击提示的确认按钮，回到原表单核对字段是否保留，并通过实际重试证明可继续操作。
- 一个通用的 500、沿用旧的提示或仅凭最终行数都可能误判。定向反例应分别替换业务消息、混入额外 POST、模拟失败后残留行，并移除夹具中的 Blob 提示，确认各自对应的检查失败。
- 两侧或两种错误形态出现差异时，报告保留实际输入、结果与首个偏离阶段。浏览器、Host、SQL 与受控夹具分开登记，归档时按实际执行结果更新矩阵。
