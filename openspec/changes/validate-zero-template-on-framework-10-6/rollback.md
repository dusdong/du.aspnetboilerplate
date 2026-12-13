# P4 旧 Du → 候选 → 旧 Du

2026-12-13，macOS ARM64，SDK 10.0.103，.NET 与 ASP.NET Core 10.0.16，本机 Docker Unix socket。仅使用新建回环 SQL Server 2022 Developer 16.0.4236.2 和 Redis 7.4 容器。按模板 validation/runtime/README.md 的双版本回切段运行 crossover.py。原 rollback-du 对旧 19 包的限制不变。

## 输入与授权

- 旧版为 [P0 封存批](baseline.md) obs1，独立指纹 `8eb6fd729a8530cd5bf32e7ceb9337ce27ab2309f751f87c84dcfeadab10ddf5`。候选为 [P2](template-packages.md) z106.1，指纹 `835a287489cd65a1c8806925e1333e7388f14d69c52761c6e688f70608c7cc33`。两批各 21 包，运行前后逐件核对原件和独立发布副本。未复用 P0 或 P3 数据库与备份。
- 夹具只建同租户 Admin 与 User 测试身份。每站先执行七步，再核 Swagger 的 POST /api/services/app/User/CreateOrUpdateUser。两个写入站均用空 ID、启用状态、随机口令和禁发激活邮件。应用保留内部欢迎通知逻辑，沙箱只放行专用回环依赖，阻断外联。
- 每次新增均先收到匿名 401 和受限用户 403，每次拒绝后核对 SQL，无新增用户或业务键。授权管理员创建返回 200，SQL 核对唯一、有效、未删除、租户和创建人，登录后按用户名授权查询并逐条核对 ID 和状态。合成租户 ID 1，创建人 ID 3，K1、K2 的用户 ID 为 5、6。

## 分站结果

| 顺序 | 实例与操作 | Migrator PID | Host PID | SQL 与授权查询 |
| --- | --- | --- | --- | --- |
| 1 | 新建原库，旧版安装并写 K1，停写备份 B1，先在独立实例还原并核 SQL | 46187 | 47386 | 空 → K1 |
| 2–3 | 原库候选迁移和复验，登录读 K1，写 K2，停写备份 B2 | 50835、51216 | 51713 | K1 → K1、K2 |
| 4 | 旧版直接登录原库 | 未执行 | 53757 | K1、K2 |
| 5 | 复用第 1 步的 B1 独立还原实例，旧版复验 | 54912 | 55592 | 仅 K1 |
| 6 | 新实例从 B2 还原，旧版复验，最后再查原库 | 58933 | 59577 | 两库均有 K1、K2 |

五次 Migrator 均退出 0，五次 Host 的健康、Swagger、匿名与授权七步均通过。首次安装前独立核对本轮新库身份、账号范围及空库，-s 只负责跳过确认。其余迁移使用 --verify-isolated。53 个迁移 ID、Default 租户、两类种子管理员和静态角色关系保持一致。每站独立 SQL 登录，Host 使用不同回环端口和独立 Redis ACL 账号，切换时换入空缓存。原库容器、实例、库名、创建时间、数据库 ID 和 GUID 均未变，恢复历史始终为 0。两个恢复实例各自独立，恢复历史各为 1。备份还原会保留服务代理 GUID，不能仅凭它断定是原库。

按 PID 逐件核对实载路径、摘要及各自 verified-packages.json。各 Host 含入口 34 件，均有两个观测模块，各 Migrator 含入口 21 件。未自然装载的 Host 项为 Abp.SqlSugar 和 AutoMapper.Collection，Migrator 项为 Abp.Castle.Log4Net 和 AutoMapper.Collection。以业务实际装载为准。

## 备份与反例

两次停写后分别使用独立备份文件、CHECKSUM、VERIFYONLY 和实恢复，两个备份均为 659456 字节。受限索引 P4 的 one/verified.json 绑定两批输入、进程、SQL 状态与恢复点。

| 本地保管件 | SHA-256 |
| --- | --- |
| B1/du.bak | `aab0d5004535b2e92b1b54bd15be741e58ae5b70237f9b397062a866619a04be` |
| B2/du.bak | `1264afa8892bf85cf674300b10ff3b13d4e8de45a7325e165b788023c6409465` |
| verified.json | `48fdd052a5aa8d1fa28791aa191b7bb87e0a8744e3ed2db46e4f883a71fb63e7` |

首次全流程即通过。22 项单测通过。实际封存目录交叉指定批次和指纹被拒。另用本次回执和备份离线交叉代入，调换批次、错库、错备份、错时间点、构造缺键和恢复冒充原库全部被拒。模拟分支另验中断不自动清库和失败不回写。

实际中断另用本轮 B2 的新还原副本演练。向演练进程发送 SIGTERM，确认两容器仍在，原始 B2 未变，保全当前库应急备份，逐键核实相对 B1 多出 K2。本次未中断正式六步流程。主流程与演练分别在核实证据后按完整 ID 回收，共 8 个容器。未涉及编排、发布或父变更的版本决定。
