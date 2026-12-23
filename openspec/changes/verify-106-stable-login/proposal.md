## Why

10.6 稳定候选的七个 gitlink 中有五个与已发布预览的托管输入不同。现有仅登录入口按预览提交检查，直接沿用会拒绝稳定组合。维护者需要在不上传任何文件的前提下，独立核实稳定组合的 NuGet Trusted Publishing 登录。

## What Changes

- 在已登记的 `publish-next-major-preview.yml` 增加手动模式 `stable-login-only`。独立作业与原预览作业互斥，只读仓库内容并请求 OIDC，复用固定的登录动作、账号和 `nuget-r5` 环境。
- 仅接受核准的当前 `main` 完整提交，拒绝所有单件上传输入。登录前后核对工作流、检出、首次运行、远端分支及稳定七个 gitlink。
- 保留原预览身份与放行规则，兼容同一工作流中新增作业明确跳过的回读。提供离线回归、维护指南与另行授权后的回读标准。

## Capabilities

### Modified Capabilities

- `public-package-release` 增加 10.6 稳定候选的仅登录验证和回执隔离要求。

## Impact

仅涉及发行仓工作流、维护脚本、测试及指南。七个公开子模块只核对指针。26 对候选归档及复用的 `Du.AutoMapper 14.0.2`、包依赖、消费项目和默认版本均不变。此次不增加稳定上传能力，不修改发布策略、环境、标签或 Release。实际派发须单独获准。
