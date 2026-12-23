## 1. 发行仓工具

- [x] 1.1 从固定发行提交提取稳定七个 gitlink，实现独立检查脚本，复用现有只读远端提交及树校验，拒绝错身份和全部非空上传字段。
- [x] 1.2 在登记工作流增加互斥的稳定仅登录作业，限定权限和环境，固定检出和登录动作，前后复核，隔离临时输出。
- [x] 1.3 定点兼容预览登录及查账回读中的已跳过稳定作业，保留其他工作流和旧批校验。

## 2. 离线验证和交接

- [x] 2.1 用离线替身覆盖首次手动运行、各身份字段、七个上传参数、预览指针、缺失或额外指针、截断树和登录后 main 漂移。核请求仅限只读分支、提交和树。
- [x] 2.2 检查实际 YAML 的模式互斥、权限、环境、固定动作、步骤顺序和无上传路径。回归预览标题、单作业及附带跳过作业的合法响应，拒绝额外执行、重复、未知、状态不明和跨工作流响应。
- [x] 2.3 在 `docs/maintenance/106-stable-login.md` 记录输入、授权边界、运行回读与中止条件。运行定向回归和 OpenSpec 严格校验，记录结果及未验项，复核差异。

2026-12-23，使用 Python 3.12.14 按[维护指南](../../../../docs/maintenance/106-stable-login.md)运行稳定登录 9 项及预览标题 5 项，另运行原 `Mit14Tests` 的 `test_workflow` 和 `test_login_only_no_tag_assets_or_push`，共 16 项通过。检查脚本另用本地 HEAD、真实 Git 根树及模拟远端响应执行通过。变更严格校验通过。上述仅为离线验证，未连接 GitHub 或 NuGet。

## 3. 另行授权的实际核验

- [x] 3.1 由维护者独立核实登记仓库、最终 main、工作流、环境、账号及 26 个精确包 ID 的归属与范围。缺授权或缺证时记录阻断。
- [x] 3.2 仅在另获明确授权后派发一次稳定仅登录。回读首次运行、实际环境、登录前后检查、交换及非空结果，确认预览写入作业跳过。禁止上传和自动重试。

## 2026-12-23 原工作流的实际验收

- 3.1 核实主源 `dusdong/du.aspnetboilerplate`、当时的 [main 提交](https://github.com/dusdong/du.aspnetboilerplate/commit/a5b39fedfa8841be05dd9db92ba47e86103bedd1)、登记文件 `publish-next-major-preview.yml`、仅允许 main 的 `nuget-r5` 环境及账号 `dusdong`。当时生效的 Trusted Publishing 策略按 26 个精确包 ID 匹配所有者和范围，无通配，包含 Du.AutoMapper.Collection，不含复用引擎 Du.AutoMapper。
- 3.2 核准提交 `a5b39fedfa8841be05dd9db92ba47e86103bedd1` 于 03:20 UTC 首次手动派发一次 `stable-login-only`。[运行 51236584138](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51236584138) 的[登录作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/51236584138/job/158262568778)实际完成检出、前检、OIDC 交换、非空检查和后检，环境、提交与七个 gitlink 前后一致。原布局唯一的写入作业 `publish` 明确跳过，执行步骤为零。未重跑，未上传。

此处按交付后的独立记录回填。该次登录只证明上述提交的身份，无法证明任何包可写。新增 `stable-publish` 后须在新工作流提交上重新验证两个写入作业均跳过且无执行步骤，不沿用旧回执。
