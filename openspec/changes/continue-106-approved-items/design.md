## Context

[正式单件](../prepare-106-stable-publishing/design.md)有原账独占锁及一次性附件标记。[预检与复核](../streamline-106-release-approvals/design.md)分开核准仅登录和上传。[隔离路径](../simplify-component-release-execution/design.md)只作对照。本次只处理原序列 10–12。

## Decisions

- 新索引从独立登记的核准摘要进入，限定凭据决定所在位置，防止复制后丢失停用标记。以原序编码复算第九件时的原账，逐文件核对原两账清单。后缀只收同批连续普通件，逐项核前缀、原底稿和回执。登记后只认当前同一意向，写前重读。旧读者不接受截断账本。
- 第九件按当时前缀复算旧汇总并比对原字节。复用同版签后主包及实际消费，不复用角色处置、操作许可或未来关闭。额外原件、时序冲突、链接替换、读中漂移均阻断。
- 仅三件在现有工作流中选择同进程交换。依据 [NuGet/login](https://github.com/NuGet/login/blob/8d196754b4036150537f80ac539e15c2f1028841/src/index.ts) 固定受众、用户名及令牌端点，按 [NuGetGallery](https://github.com/NuGet/NuGetGallery/blob/e7340a6efd1b81e20fbd6d1406575009b6685d80/src/NuGetGallery/Controllers/TokenApiController.cs) 读取同一响应的 expires。密钥仅传原 CLI。只保留脱敏事件，以 GitHub 首次运行、作业、步骤和已核工作流取证，独立读取 GitHub HTTPS UTC。旧报告按旧步骤回放。
- 离线只重读独立核准的脱敏证据。受控入口另核托管来源。过期时间晚于交换及上传，独立时钟已达期限才允许以届期关闭。不可推断实际失效。来源不明或发生冲突即停，保留原意向。

## Risks and rollback

GitHub 记录可能过期，服务响应或时间格式可能变化。缺一项时只查原件，禁止重新交换。回退时停止新增动作，保留所有旧账和新增意向，继续按原执行版本查证，不回写历史。

## 作业日志读取

GitHub CLI 可能因其他步骤包含终端转义拒绝输出。先离线确认本机选项，只为受控的进程间管道启用该选项，每次只请求指定作业日志一次。登录复核、两角色签发取证及单条 CLI 取证共用该读取函数。目标行限可打印 ASCII 和严格 UTC 前缀，拒绝重复与控制字符，完整日志和诊断不出管道。CLI 行还要通过原上传回执检查，验证固定序列化后才可交给报告。
