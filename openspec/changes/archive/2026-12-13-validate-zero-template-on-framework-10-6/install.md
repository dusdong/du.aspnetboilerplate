# P3 新装与运行回执

2026-12-13，macOS ARM64，SDK 10.0.103，.NET 和 ASP.NET Core 10.0.16，SQL Server 2022 Developer 16.0.4236.2，Redis 7.4.8。使用 [P2 冻结批次](template-packages.md) 0.2.0-preview.z106.1，指纹 `835a287489cd65a1c8806925e1333e7388f14d69c52761c6e688f70608c7cc33`。P0 旧批只核对指纹、清单和复制件。未跨代、未编排。

在模板仓按 validation/runtime/README.md 的试用新装段运行单测和 trial.py。独立 HOME、缓存、临时目录及本机 Docker Unix socket，复制双入口、配置和钩子共 1147 个文件，运行前后逐路径核对 SHA-256。应用沙箱只放行专属 SQL 回环端口，Host 另放行本轮 Redis。两组新容器各自使用 ZeroLocal，以不同容器 ID、实例和库 GUID 区分。票据绑定连接摘要、实例、库及权限，迁移账号名由入口限定为 zero_migration，口令随机。正常 Host 使用随机 SQL 读写账号与 Redis ACL 账号。

## 实跑拒绝路径

- 迁移器 --zero-migrate 在缺少 db_owner、库 GUID 错误时分别退出 1。--verify-isolated 缺参、错宿主库、错实例均退出 1。五次前后均无用户对象、表、迁移或用户表更新。错 Redis 地址由验收入口对照真实端口拒绝，默认库为空，未连接错误目标。
- 仅故障组以服务器触发器阻断创建 AbpUsers。PID 98139 进入迁移后报 SQL 51001，退出 1，留下空 __EFMigrationsHistory，已完成迁移为零。对该未登记非空库再次申请新装，PID 98365 拒绝，表、历史、对象数和更新计数不变。该组无 Host 装载记录。保留 partial.bak。-s 自身跳过确认，只有票据检查通过后才由入口内部选择。
- 正常组已有租户临时指定未授权独立连接，PID 4009 在迁移开始前拒绝，退出 1，表与迁移清单不变，用户表索引更新计数保持 168。撤回测试配置后才复验。另禁用 Redis 默认账号并确认 NOAUTH，真实 Host PID 4983 抛 RedisConnectionException、RedisServerException 后退出 -6，未就绪。重启专属 Redis、复核回环端口并设置随机 ACL 后另起正常 Host。
- 模拟与离线检查另计。原有及新增单测共 16 项通过，含凭据不符、缺失授权、链接、替换和拒绝后发生写入。错租户、重置口令、二次验证为构造响应，错 PID 为实际日志交叉代入。

## 成功进程与数据

| 入口 | PID | 实载含入口 | P2 已发布但本场景未自然装载 |
| --- | --- | ---: | --- |
| 新装、复验 Migrator | 2947、4457 | 各 21 | Abp.Castle.Log4Net、AutoMapper.Collection |
| Web.Host | 5497 | 34 | Abp.SqlSugar、AutoMapper.Collection |

装载钩子按 PID 逐件核对路径和摘要，匹配 P2 的 verified-packages.json。Host 实载 Abp.Serilog 和 Abp.OpenTelemetry。包版本按冻结图与摘要识别，Abp.dll 和 Abp.AutoMapper.dll 的程序集版本仍为 10.5.1.0。迁移使用票据日志，业务路径未调用 SqlSugar 和集合映射，未将独立探针并入实载。

两次迁移退出 0，按源码逐条核对 53 个 ID。初始 Default 租户一个，宿主及租户管理员各一，用户、静态 Admin 角色、关联 ID 三元组分别为 (1,1,1)、(2,2,2)。AppRoleConfig 默认授予静态管理员权限，SQL 核实无用户管理权限拒绝覆盖。添加合成标记后共 3 用户。复验及 Host 运行前后迁移、管理员关联、租户和原标记一致。

健康 200，数据库、用户检查和缓存均 Healthy。Redis DB 4 读回本轮唯一新增 TestCache 键的 123。Swagger 200 共 275 路径。匿名会话 200 且用户为空，匿名查询 401，登录、授权会话和用户名筛选均 200。唯一命中 SQL 读回的租户 1、用户 3 及相同合成名。备份 651264 字节，CHECKSUM 和 RESTORE VERIFYONLY 通过，未在本阶段另行还原。

## 首败与复算

首轮触发器 XML 查询过早报 SQL 1934，第二轮按对象名未命中。显式设置 SQL 选项并按事件库名和对象名限定后命中 51001。第三轮票据目录与新装目录重名，改为按轮分目录。第四轮主动 SIGTERM，退出 130，保全应急备份。第五轮全量通过。所有 14 个容器按 ID 复核已移除，成功进程均已退出。

受限索引 P3 的 five.log、audit.log、index.log 对应命令输出、逐进程复核及文件摘要。five/loaded.json 的 SHA-256 为 `9c32a49f7e372ad4899de5ee256ecdbbf9dd12e1bf1cd58cf1111b9b0944daf8`，five/install/install.bak 为 `c1deebe29a191b10b34e4f9f778090f1c4e31159a59605095eb7df863e327103`。仅本机保留原始日志、票据、路径和备份。
