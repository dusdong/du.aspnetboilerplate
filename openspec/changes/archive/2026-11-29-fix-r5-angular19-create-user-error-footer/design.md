# Design

## Context

模板注册 Angular zoneless 变更检测。创建用户进入失败回调后赋值 `saving = false`，页脚依赖该字段。原正式报告的直接读数显示两按钮持续禁用，随后的用户名输入事件恢复了页脚。这与异步回调的赋值尚未反映到视图相符。组件已在异步角色查询回调中显式调用注入的 `ChangeDetectorRef.detectChanges()`。[组件实现](../../../../module-zero-core-template/angular/src/app/users/create-user/create-user-dialog.component.ts) · [原报告及复跑](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-重名后的表单恢复)

## Goals / Non-Goals

只需让创建用户失败回调的保存状态及时反映到当前页脚，保留表单值和既有错误提示。测试沿用原 ERROR-01 现场语义及夹具判定。生产组件改动限于创建用户失败回调。

## Decisions

1. 复用创建组件已有的 `ChangeDetectorRef`。恢复 `saving` 后立即显式刷新当前视图，使保存与取消绑定在下一次操作者输入前完成更新。
2. 在独立临时索引生成候选 Git 树，只装入组件文件，保留当前两仓索引和分支引用。用同一树导出两套 Angular 源码，与 Git 树完整核对。公开侧保留原锁，双包侧使用已登记的本地包声明和冻结锁。实际执行冻结安装及 production 构建，记录完整源码清单、目标改动摘要、同次 stats 和文件清单。
3. 用独立入口校验候选准备报告的外部登记 SHA-256，在开始正式运行前和运行后核对实物及来源。复用 ERROR-01 的浏览器、Host、SQL 和实际夹具。以构建统计找到含修复组件的 chunk，并核对 Chrome 实收字节。原冻结入口保留原固定哈希约束。
4. 新旧组合各自按实际报告登记。新报告沿用首次独立就绪的页脚读数，取样时尚未编辑用户名。原输入的 750 ms 失败观察和证据留存。

## Risks / Trade-offs

- 若任一侧依赖、准备回执、运行入口或清单身份不符，保留首个失败并停止该侧验收。两侧均符合原 ERROR-01 场景后才登记新候选通过。
- 新模板树仅用于本地证据与源码导出。正式交付时，主仓 gitlink 指向实际提交，并须核对该提交的树与验收树相同。
