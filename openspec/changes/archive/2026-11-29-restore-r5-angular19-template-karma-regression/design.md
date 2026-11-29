# Design

## Context

模板的 `package.json` 声明 `"type": "module"` 和 `"test": "ng test"`。`angular.json` 的 test target 加载 `karma.conf.js`，后者使用 `module.exports` 和 `require`。原树与修复树的历史运行均以 `ReferenceError: module is not defined in ES module scope` 退出，退出码为 127。模板使用显式的 `src/test.ts` 引导，既有 Jasmine 用例的全名为 `AppComponent should create the app`。Karma 的 `progress` 合计无法逐项确定实际执行和通过的用例。[测试目标](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/angular.json) · [Karma 配置](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/karma.conf.js) · [既有用例](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/src/app/app.component.spec.ts)

## Goals / Non-Goals

组件回归覆盖模板自身的错误回调和 DOM 更新。服务调用采用受控异步响应，开发者可以在没有 Host 和 SQL Server 的环境里复跑。HTTP 500、重名提示、SQL 写入及真实重试仍由已有的 ERROR-01 页面验收负责。[双侧正式实测](../../../../docs/maintenance/r5-angular19-user-dialog-lifecycle.md#error-01-模板修复候选)

## Decisions

1. **先恢复现有入口。** 从 `c09eac5` 导出模板，沿用 Node.js `22.22.0`、Yarn Classic `1.22.22` 及现有锁。先尝试让 CommonJS Karma 配置使用 `.cjs` 并更新 test target 的引用，保留项目的 ESM 模式。重跑标准入口验证配置加载，然后按实测结果逐项修正测试侧阻塞，包括必要的异步设置或组件编译等待。保留原有应用创建断言，以 ChromeHeadless 实际执行该断言且用例通过为完成条件。[测试引导](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/src/test.ts) · [模板命令](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/package.json)
2. **在真实创建组件和页脚上使用相同的正反对照时序。** TestBed 采用与 `main.ts` 一致的 zoneless 配置，提供可控制响应时点的 Users 服务。`getRoles()` 回调亦会调用 `detectChanges()`，因此在提交前完成角色响应、原表单角色渲染和相应刷新。持有原表单节点并确认表单有效，其中当前渲染的 Save 与 Cancel 均启用。从同一表单点击一次 Save，核对 `create` 恰调用一次且仍待完成，待原表单内实际渲染的两个按钮均禁用后，在独立异步步骤送出错误。等 Angular 处理已调度的渲染，在再次编辑前一次采样，确认原表单节点仍连接、原输入控件及其值保留，并读取表单内当下实际渲染的两个按钮是否均可用。提交至采样期间，测试只等待 Angular 已调度的渲染，禁止调用 `detectChanges()` 或用其他方式主动刷新、派发额外输入事件或回送延后的角色响应。[应用注册](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/src/main.ts) · [创建组件](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/src/app/users/create-user/create-user-dialog.component.ts) · [按钮绑定](https://github.com/dusdong/module-zero-core-template/blob/c09eac5b86c7a7a75d9e731575161e2371c078bf/angular/src/shared/components/modal/abp-modal-footer.component.html)
3. **在标准入口保留逐例结果。** 全公开和封存双包分别在独立目录按本侧锁冻结安装，记录锁摘要和两个包的实际来源，设置 `CHROME_BIN` 指向已登记的 Chrome for Testing。沿用 `yarn --no-default-rc test --watch=false --browsers=ChromeHeadless`，使用模板现有的 Karma 和 Jasmine 能力留存可复用的逐例明细，无需新增依赖或测试入口。每次完整套件都须能回读 Jasmine 每个用例的全名及实际状态，并与当次执行数、失败数、跳过数和命令退出码对应，两侧正例须在各自同一次运行中显示应用创建和页脚回归均通过，全套退出 0、零失败、零跳过。
4. **在其中一侧只撤回失败回调的刷新。** 在该侧临时副本仅撤回 `create` 失败回调中的 `detectChanges()` 一行，比较模板差异并从同一入口运行相同的完整套件。该次运行须显示 `AppComponent should create the app` 通过、页脚回归因错误后原表单中当前渲染的按钮仍禁用而断言失败，命令非零退出。恢复同一行再跑完整套件，须在同一次运行中确认两例通过、命令退出 0 且全套零失败、零跳过。记录两次模板差异、逐例状态、汇总和退出码。

## Risks / Trade-offs

- 配置、编译或浏览器启动失败表示套件受阻。定向运行可用于定位问题，反例结论须来自完整套件中错误后的 DOM 断言。
- 如果撤回刷新后页脚用例仍通过，检查角色回调是否已在提交前完成、测试是否触发额外刷新，以及错误回送和一次采样的时机。
- 主仓历史验收绑定模板 `2e953687` 和 `c09eac5` 的指定树。新测试配置归属新的模板候选。实施时在子仓核对差异，在主仓登记实测组合；Git 交付按授权先交付模板，再核对主仓 gitlink。
