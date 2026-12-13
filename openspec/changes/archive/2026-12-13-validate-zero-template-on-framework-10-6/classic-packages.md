# P1a 经典仓十五包回执

2026-12-13，macOS ARM64，SDK 10.0.405、运行时 10.0.16。首批 `0.2.0-preview.z106.1` 的 15 件已制备并通过本机回归。只供 2.2、2.3 复制到独立目录，不覆盖旧 21 包。未制模板层、未启动外部数据库、未发布。

## 输入与复算

采用[试用指南](../../../../docs/maintenance/zero-framework-10.6-trial.md)列出的八集成、五扩展和两观测。运行经典仓 nupkg/zero-extensions.md 的显式试用命令。经典导出固定 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，Abp.Extension 取自 AbpCore `5ebc829677101c51bbac55f7b17aa5a957d00017`，有别于 Source 的 `8b8cef1b`。工具取自本次工作区。模板 committed 检查在原 gitlink 下复核 17 项通过，保留上游 10.5.1。导出私仓属性文件仅改目标 Zero.Common 一条边，SHA-256 从 `c56a943a564a17c42fa3af6bb78d555563d63d4866cc05e867cd20a4c5ba160b` 到 `2ab72ba2353270846fd096af1b420806040eeddc9f082fed290f599850d03b6f`。

本机 P1a 的 trial1/receipt.json SHA-256 为 `0ac262d9b2a88db40c194240c66a6123842c8c6fed8e28c0fbe5a153620228a4`。按 inputs 校验 inputs.json 中前后源文件和工具摘要，按 packages 核对 du 中 15 件、包内 DLL 与依赖，逐项对照 compare.json 的 P0 原件和 API 结果。公开底座取 P0 签后清单除公共适配器的 10 件。制包镜像和本轮消费者不代替 P2 官方冷还原。

## 结果与差异

- 逐包身份、唯一 net10.0 DLL、依赖与编译原件一致。框架直接边均为 `[10.6.0-preview.1]`，私包精确锁本批。旧新 15 包分别独立还原并实载，程序集全名及导出类型数一致。ApiCompat 10.0.100 严格含参数名逐对 15/15 通过。
- 两个十五包消费者均解析 172 包，含 15 私包、8 公开框架包和 149 第三方。用户仅允许本试用两项传递补丁。实测仅 Microsoft.AspNetCore.Mvc.NewtonsoftJson 和 Microsoft.AspNetCore.JsonPatch 从 10.0.15 到 10.0.16，来自签后 AspNetCore 下限及其依赖。无第三方直接引用改版。首轮依赖对照停在 MailKit，核查发现 net10.0 下 MailKit 与 HangFire.AspNetCore 的工程仍声明 System.Runtime 4.3.1，SDK 报 NU1510 并在 nuspec 省略该边，旧新消费图均无该包。仅对这两条已核实的省略单列断言后复验通过。保留历史 SourceLink 重复引用 NU1504 警告。
- 仅产品适配器提供 Abp.AutoMapper.dll，AutoMapper 16.2.0、Collection 13.0.0。固定模板 `2e953687` 的五文件探针通过模块配置、对象更新、集合增删改与 SQLite 取列和投影。五扩展消费及设置读写通过。固定产品映射 2/2、Hangfire 9/9、Redis 序列化 4/4。Serilog、OpenTelemetry、组合的工程与实包六次均通过，旧 Du 组合复跑通过。刷新超时来自慢关闭反例。
- 观测预检最初镜像缺 10.0.16 及配置依赖，另一次源映射排除了本机源。按官方还原补齐并隔离源映射后单镜像复验通过。首批制包退出 0。原八集成 net9.0、五扩展按旧校验器复核。经典工具测试 16/16（新增模拟 5 项），另以实物副本验证缺框架、旧件伪装、混入旧观测及缺观测均拒绝。未验 Windows、Linux、实际 Redis 服务、入口或迁移。
