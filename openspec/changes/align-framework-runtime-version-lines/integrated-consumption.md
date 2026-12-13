# P3a 集成实包消费与 SimpleTaskSystem 回执

2026-12-13（上海），主仓 `main@a2d5d547` 当前工作树，经典仓 gitlink 仍为 `161aa6d1`。本轮只使用[集成制包](integrated-packages.md)的 `d557e85701b4570b96ac25cd262fb4a79ea5beb9`，版本 `10.6.0-preview.1`，生产清单 SHA-256 为 `bd20ca868d69609fde23256828e05609da9a07cc824168b74b01f2b8c8108cf2`。首轮[消费](consumer-receipt.md)、[样例](samples-receipt.md)和[冻结](freeze-receipt.md)仅供追溯。

## 实际命令与环境

主仓根目录执行。证据根开工可用约 8.7 GiB。macOS ARM64，候选 SDK 10.0.405，两套共享框架 10.0.16。样例旧宿主 SDK 10.0.404，两套共享框架 10.0.15。隔离宿主清单见 `S/dotnet-inputs.log`。使用[首轮登记](samples-receipt.md#固定输入和命令)的 Samples `19de4d9f`、SQL Server 2022 Developer 16.0.4236.2 Linux/amd64 镜像（摘要前缀 `0ec7739e1c5e`）和旧双入口发布物（取件索引摘要前缀 `f726ed89`）。

```sh
E=$PWD/.git/align-10.6.kO2GBz6O
P=$E/packages/official
D=$E/consumer
S=$E/samples
R=$D/next-major-s8w_ail0
A=$PWD/.git/preview-revision-session/a/dotnet/dotnet
B=$PWD/.git/preview-publish-session/c/old-dotnet/dotnet
I=$PWD/.git/r5-samples-preflight-handoff-20261208/C/取件索引.json
mkdir -m 700 "$D" "$S" "$S/install-final" "$S/upgrade"
python3 -B eng/verify_next_major_consumer.py --dotnet /usr/local/share/dotnet/dotnet --production-candidate "$P" --evidence-root "$D"
python3 -B eng/next-major-samples/replay.py install --run "$S/install-final" --dotnet "$A" --production-candidate "$P"
python3 -B eng/next-major-samples/replay.py baseline --run "$S/upgrade" --dotnet "$B" --old-index "$I"
python3 -B eng/next-major-samples/replay.py upgrade --run "$S/upgrade" --dotnet "$A" --production-candidate "$P"
```

复跑另建目录，按输出替换随机生成的 `R`。各入口的 `.command`、`.exit`、`.log` 在 D 或 S 下。内部实际命令与退出见 `R/report.json`、样例阶段及 build 下的 `commands.jsonl`、`P/mapping/commands.jsonl`。

## 后端与映射

最小后端首次运行 14 阶段通过，退出 0。独立冷还原 48 包，五条精确边齐全。PID 40955 在回环端口 56889 写入返回 201，SQLite 活动事务与同一工作单元 Completed 事件一致。另一请求更换作用域、工作单元和 DbContext 后读回 200。只读 SQL 查得唯一记录 `8df27508-4dd1-45f5-b9c6-927f43e5fd1b / r2-sqlite`。五份框架 DLL 从候选归档至实载摘要一致，关停后 PID 与监听均消失。

同一 net9.0 项目精确引用公开 AspNetCore 10.5.4 与 EntityFrameworkCore 10.5.1 成功解析 66 包。改用本批两入口冷还原退出 1，两个 NU1202 均明确仅支持 net10.0。缺边副本仍可还原，图检查拒绝。独立 `--check-candidate-graph` 加 `--candidate-version 10.6.0-preview.1` 对实图退出 0，混入 Du.Abp 11.0.0-preview.1 后退出 1。另以首轮同号完整实物运行，因生产清单摘要不符在 candidate-input 退出 1。详见 D 下 positive、mixed、old-batch 日志。

复算 P2 独立缓存的映射实包运行（PID 24323），十份探针及模板输入、六包来源、选中成员、输出和实载摘要相符。初始化、对象更新保留目标和角色引用、集合匹配增删、SQLite 查询投影均通过。

## 双入口与数据库

新装、基线及升级首次均退出 0，四次候选还原使用独立空缓存。新装库 `f1507b70-849d-42a0-bfcb-5da0b1512306` 初始用户表为 0。Migrator PID 52228，32 条迁移 SQL 事件，29 条历史。Host PID 65025 创建用户 ID 3，匿名读 401，授权读 200，SQL 同租户唯一命中。

- 旧版 Migrator 90627、Host 91047 在原库 `c37b5e54-7e2e-41f1-adbe-4e2dacbfc4e7` 写入 K1（`next11k1b8d5d9f3d143`，ID 3，租户 1）。校验升级前备份并恢复到 `2af926b5-ef36-47ea-bfe6-3ceeaf986778`，旧 Host 91684 和 SQL 只读到 K1。
- 候选 Migrator 95630 有 3 条同库迁移 SQL 事件。Host 96013 匿名 401、授权 200 读回 K1，写入并读回 K2（`next11k2b8d5d9f3d143`，ID 4，租户 1），均为 200。
- 旧 Host 96472 在原库读回两键均为 200。独立 SQL 与各阶段 HTTP 相符。29 条有序迁移以及列、键、索引、外键摘要一致。另库恢复点不含 K2，若采用该恢复点须另行处理原库新增写入。保留 `S/upgrade/baseline/pre-upgrade.bak`，SHA-256 为 `4c7ccac8c858bcb9eb9472f295f889ffb7dc4a9dfa3586ee7ad044f4d20ef370`。
- 新装与升级包图逐入口相同。Migrator 66 包，8 个框架包中 7 个实载。适配器及两独立映射包仅发布。Web.Host 94 包，11 个框架 DLL 和独立映射引擎实载，Collection 及 Bcl.Cryptography 10.0.16 仅发布。两个入口均实载 SqlClient 6.1.7。旧进程实载 10.0.15，候选实载 10.0.16。

## 复核与取件

以下分别在主仓根执行，前两项标准输出留作 D、S 下的 `reconciled.json`，摘要分别为 `7aaaa3cea14c33f0db5ffcc631fb7fbfc46ca11999721b075533cb3b06546789`、`6479ab17a3fa6a72b1250c8a09440cd529bf290488c26a789f6e31a2e619e9c9`。三项退出 0。首轮外部脚本仅作为只读参考。本轮无业务初败。辅助查询曾误把整数包数当作列表求长度，按实际字段复查。升级运行中提前统计的迁移日志当时尚未生成，结束后复查 3 条。

```sh
python3 -B "$D/reconcile.py" "$P" "$R"
python3 -B "$S/reconcile.py" "$P" "$I"
python3 -B "$D/handoff.py" samples
```

| 四图原始 project.assets.json | SHA-256 | 来源及实载 |
| --- | --- | --- |
| R/candidate-net10/obj/ | `6b4e701e0e62647e40d97545b4c783adbf5fa3a9deeaa048d839468dd8b1adbc` | R 下 candidate-consumer-input.json、candidate-assets-inventory.json、report.json、net10.0-http.json |
| P/mapping/consumer/obj/ | `69ff32b33cac359fe07e158f29f42c278f21cbaf4bebd463c65ba76eaa69ca9d` | P/mapping 下 consumed.json、source.json、business.json |
| S/upgrade/upgrade-1/build/Web.Host/ | `b35fe64fd383f7b106eb7a4b6ae8d73bf36384af041ba52efcd0c1ed9d8a460b` | 同目录 package-identity.json、published/，升级目录 Web.Host/loaded.json 与 load-reconciliation.json |
| S/upgrade/upgrade-1/build/Migrator/ | `8f50d2c9b624ca6274d3bb2bbe954ae477604773a4ea9976e9aee8b1e100d554` | 同目录 package-identity.json、published/，升级目录 Migrator/loaded.json 与 load-reconciliation.json |

新装对照原件在 `S/install-final/install/`。全部八个样例 PID 退出，两轮专属容器、卷与私有工作副本清除，原十个容器仍运行。交接提取与复验三份消费回执通过，见 `S/handoff.log`。正式交接只接受唯一成功升级，核对同批输入、原库和两入口原件。定向 unittest 的 make_preview_handoff、verify_preview_handoff、verify_next_major_consumer、next_major_samples 分别 6、25、14、13 项通过，命令与输出见 D 下 final_*。实测范围限上述平台和 Provider。公告核查、绑定主仓提交的完整冻结及断网托管另验。
