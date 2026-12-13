# P1b 与 P2 模板制包及双入口回执

2026-12-13，macOS ARM64，SDK 10.0.103，运行时 10.0.16。主仓 44ef0ab8，模板 aec35f3b 加本包工作区差异。经典仓 d557e857 与主仓 gitlink 一致，committed 校验 17 项通过。沿用 AbpCore 源码锁 8b8cef1b 和[经典十五件](classic-packages.md)的制包对象及输入。未提交、推送或发包。

## 冻结与复算

- 私包 21 件同版 `0.2.0-preview.z106.1`。模板 eng/zero-workspace.json 固定 eng/zero-trial.json 的 SHA-256 为 `e25c480d9515487ae0522b6bbb32a6b0ad73959337184ba0c86f9b94e38ecf49`。按内列模板基线、项目及工具摘要、经典回执、公开回执、逐包摘要和 Du 直接边复核。公开包按[签后报告](../../../../docs/maintenance/framework-10.6-preview-public-checks.json)复算 11 件，应用排除公共映射适配器。
- 首制六层全部 net10.0，逐包对照 P0，私有及框架直接边精确锁定，第三方直接声明未变。六层 ApiCompat 严格含参数名 6/6 通过。十五件复用同摘要前包结果。制包保留 CS0108、CS0114、CS8632、缺自述文件及工作负载提示。
- 八项目各做 Source、旧 19、旧观测、试用四组 MSBuild 引用检查。首次断言错误要求 Core.Shared 有项目引用，核实该叶项目用原厂包后修正测试。源码锁测试 15 项，旧回退测试 4 项。旧 19 只重验选择夹具、项目引用及恢复条件，实际恢复范围见 [P0](baseline.md)。旧观测实物复查 1185 项及原指纹通过。

## 独立消费

各入口仅复制真实入口和必要配置到独立目录。21 个 ID 精确映射本机源，其余使用 nuget.org。各自空包缓存、空 HTTP 缓存还原，随后 Release 发布使用 --no-restore。原厂 AspNetZeroCore 与 Web 5.1.0、五包剪裁和许可边界不变。两入口逐包对照 P0，仅 Microsoft.AspNetCore.Mvc.NewtonsoftJson 与 Microsoft.AspNetCore.JsonPatch 传递从 10.0.15 到 10.0.16，两件与 P1a 官方缓存一致。发布保留 ASPDEPR004、ASPDEPR008、CS0162。

| 入口 | 解析总数 | 私有 | 签后框架 | 校验 DLL（不含入口） | 探针含入口 | 业务 PID |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Web.Host | 221 | 21 | 10 | 35 | 36 | 待 P3 |
| Migrator | 115 | 10 | 9 | 22 | 23 | 待 P3 |

- 首轮 Host 误将 NuGet 内容哈希与签后归档 SHA-512 比较，原厂 5.1.0 被拒。核实原件 SHA-256 与 P0 相同，改为内容哈希对 assets、文件 SHA-512 对缓存旁件，另核签后及本机 SHA-256。首轮复核通过，再开空目录重做双入口。verified-packages.json SHA-256 为 `7c783f4c22a61cabbcbe32b5750c14bcf3e1acf8e5075be753a73cdf3b39815d`，按已封存路径复算。独立反射探针与启动钩子逐项核对路径、摘要，旧新程序集全名及导出类型一致。未启动真实 Host、Migrator、AppHost、SQL 或 Redis。
- 产品适配器、AutoMapper 16.2.0 与 Collection 13.0.0 均单提供方。二进制夹具复验八项 DLL、授权 Razor、资源和动态控制器。以同批实物重跑配置、原对象更新、集合增删改、SQLite 投影，模块及映射 DLL 与双入口一致。
- 真实缺包还原、未剪裁重复提供方均拒绝。消费及启动脚本以实物副本验证缺件、同号错件、旧包替换、旧框架、错源、重复适配器、入口链接和错图。旧指纹首次传带 .. 路径被拒，规范路径通过。副本测试初遇只读目录与缓存元数据被通配复制覆盖，改为仅恢复副本目录写权限、精确复制归档及旁件后通过。新旧选批与独立回执路径离线验证通过。真实编排待 P5。
