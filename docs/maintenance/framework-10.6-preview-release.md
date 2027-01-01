# 10.6.0-preview.1 公开验收回执

2026-12-13，nuget.org 已受理十一份主包及十一份符号包。十一份签后主包及对应公开 PDB 均可匿名取得，四个入口的冷还原、业务验证及样例回切通过。[GitHub 预发布](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.6.0-preview.1)已公开，仅供 `net10.0` 隔离试用。当前生产默认使用 [v10.6.0 正式版](106-stable-guide.md#生产默认组合)，.NET 9 存量应用仍使用 [v10.5.4 稳定组合](r5-public-install.md#webhook-出站保护安装)。4.1 公开验收时尚未执行具名应用试用。后续隔离试用通过，见[4.2 验收决定](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/tasks.md#42-验收决定)。

[固定安装与核验指南](https://github.com/dusdong/du.aspnetboilerplate/blob/571f274e2b3ed1928091c3753a2506cba7099d82/docs/maintenance/framework-10.6-preview-public.md) · [公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.6.0-preview.1/framework-10.6-preview-public-checks.json) · [同字节仓内副本](framework-10.6-preview-public-checks.json)（SHA-256 `e71d5c03ccbf8ce731e58e3d6f79edc698d1b034175f21a79dd39fec28aed244`）。文件中的 `beforePublication` 记录公开 GitHub Release 前的快照。

## 从冻结到公开取件

- 附注 tag `v10.6.0-preview.1` 对象 `64837385aaa3573bd7606058d623330a0f5d1869` 指向主仓及工作流提交 `571f274e2b3ed1928091c3753a2506cba7099d82`。核对六个 gitlink、[冻结批次](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-freeze.md)和[生产映射](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/candidate-mapping.json)。经典仓为 `d557e857`，批次 SHA-256 为 `2bb259a4a8c0bd675fe04b68bf5189185f2d4afdb607255581bb1455348be20d`。同号首轮和历史 11 批未参与。
- 维护者确认无同号待处理或旧件外发，发布者 `dusdong` 的 `next-major-preview-release` 有效，授权覆盖十一款确切包名和对应符号。核对公开占用、托管账目及草稿附件字节。[仅登录运行](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/49053871896)使用 `publish-next-major-preview.yml`、环境 `nuget-r5`，首次运行成功，上传跳过。
- 北京时间 10:13:56 至 10:59:15，按冻结 nuspec 直接前序验签后放行后继主包，符号等对应主包核实后放行。22 次独立运行均为首次尝试，HTTP 201、CLI 退出 0。逐件作业、上传摘要、前序与待查次数见 `uploads`。索引延迟期间只续验，含 EntityFrameworkCore 符号先返回 404，至 11:34 全批核实，未重复提交。
- 再次以固定指南的 `check-receipt --symbols` 和 `verify-reuse` 匿名复取。十一份主包均通过 nuget.org 仓库验签，除新增签名外成员集合和字节一致。按 DLL 调试标识取得的 PDB 与冻结摘要、Source Link 生产提交一致。871 项源码取件沿用冻结时同字节 PDB 的记录。沿用签后 Du.AutoMapper 14.0.1 和 Du.AutoMapper.Collection 11.0.1。逐件结果见 `framework`、`reuse`。

## GitHub 公开前的官方源实装与回切

macOS ARM64，SDK `10.0.405`，.NET 和 ASP.NET Core `10.0.16`。仅用 nuget.org，独立空缓存，核对签后摘要、解析图、发布或构建资产与实载。另在空目录按下列命令实装三项直接引用，解出六个本批框架包和两个沿用包。

```sh
set -eu
dotnet new web -f net10.0 --no-restore
dotnet add package Du.Abp.AspNetCore --version '[10.6.0-preview.1]' --no-restore
dotnet add package Du.Abp.EntityFrameworkCore --version '[10.6.0-preview.1]' --no-restore
dotnet add package Du.Abp.AutoMapper --version '[10.6.0-preview.1]' --no-restore
cat > NuGet.Config <<'XML'
<configuration><packageSources><clear/><add key="nuget.org" value="https://api.nuget.org/v3/index.json"/></packageSources></configuration>
XML
dotnet restore --configfile NuGet.Config --no-http-cache
```

从固定 tag 按指南运行 `backend`、`mapping`、`install-public` 及 `baseline` 后的 `upgrade --public`。除旧基线外均指定 `--release-version 10.6.0-preview.1`。四个最终入口的结果见校验文件 `consumer`。

| 入口 | 还原包数 | 业务和实载 |
| --- | ---: | --- |
| 最小后端 | 48 | 实载五个核心 DLL，写入 201、跨作用域查询 200，SQLite 唯一读回。同一 net9.0 项目稳定组合成功，本批 Web 与 EF Core 取件后各报 NU1202。 |
| 映射 | 46 | 配置、对象和集合更新、SQLite 查询投影通过。 |
| SimpleTaskSystem Migrator | 66 | 八个框架包及两个沿用包，退出 0，SQL 核对 29 条迁移。映射适配器及两个映射 DLL 随发布物交付，未观察到加载。 |
| SimpleTaskSystem Web.Host | 94 | 实载十一款框架 DLL 和映射引擎，Collection 仅随发布物交付。Swagger、创建、授权查询均为 200，匿名查询 401，同租户 SQL 命中一条。 |

Samples 固定 `19de4d9f`，使用 SQL Server 2022 Developer（linux/amd64 容器）。封存的稳定版两入口使用 SDK `10.0.404`、共享框架 `10.0.15`。旧 Host 写 K1 后备份，另库恢复仅含 K1。候选接续原隔离库读 K1、写 K2，旧 Host 回切原库读回两键，独立 SQL 核对通过，29 条迁移及架构未变。真实应用须另验迁移兼容性，恢复旧备份前须保全并对账恢复点后的写入。

## 公开前的公告范围和首次异常

沿用[当日公告输入与回补证据](../../openspec/changes/archive/2026-12-13-align-framework-runtime-version-lines/integrated-audit.md)，对公开件四张最终图复算。实际 ID 命中均为零，映射和样例两入口各有三项上游 AutoMapper 命中，按同字节引擎回补处理，未观察到真实 CLR 低栈触发。实测共享框架在所查影响区间外。结论不覆盖旧运行时、SDK、其他平台或中间项目独用。

**Web.Core 单独还原**解析 Microsoft.Bcl.Cryptography `10.0.2`，触发 `NU1903`。Web.Host 直接约束下限和最终解析均为 `10.0.16`，该 DLL 随应用发布，未观察到加载。独用 Web.Core 仍需处理告警。

- 首次仓库查询因多余尾斜线返回 404。登录回执检查因版本选项位置错误退出 2，改放子命令前通过。上传预检误读 `releaseWave`，修正预检后才派发。
- 取件转发曾有连接重置及非官方源请求被拒，四图均核实仅用官方源。公告区间工具首次受固定 SDK 约束，仅该工具切回 10.0.404。消费复核首次误查 POST 的 DLL 字段，按 GET 实载证据复核通过。业务首轮通过。
- 固定链接分轮核对均遇超时，首次组装缺少结束状态。汇总两轮成功响应后核对两页及九份原始文件，重新组装通过。

## GitHub 预发布与公开后复验

北京时间 2026-12-13 12:09:35，按授权逐件移除并回读确认 22 份草稿暂存副本后，以原草稿 ID `480012814` 公开。请求指定 `prerelease=true` 和 `make_latest=false`。匿名按 ID 和 tag 读取均为 `draft=false`、`prerelease=true`，Latest 仍为 `v10.5.4`（ID `467126422`）。

| 匿名回读项 | 与发布输入逐字节一致的 SHA-256 |
| --- | --- |
| 标题 `Du ASP.NET Boilerplate 10.6.0-preview.1 · .NET 10 预发布` | `ce12d9bfb0eea07a6976f8f979d7be541bf20e153961129d5dcd57881d66086e` |
| 正文 | `f3130ac5e29bc899da6e69bc294e857049f0582c94dc70d4f039cb8fc6508594` |
| 唯一附件 `framework-10.6-preview-public-checks.json`（ID `872979786`） | `e71d5c03ccbf8ce731e58e3d6f79edc698d1b034175f21a79dd39fec28aed244` |

固定指南及稳定安装两页和九份原始文件核对通过。从公开 tag 对应的发行正文提取上方三包命令，使用 SDK `10.0.405`、全新目录和独立空缓存还原成功。仅用官方源，三项精确引用、八个 Du 包的解析版本和签后摘要均相符。按固定指南重新匿名验签十一份主包、核对公开 PDB 及两个沿用包，逐件对照附件通过。公开后未重复执行逐文件源码取件、四入口业务与数据库回切。

- 首次核验沿用草稿下载地址，公开后地址已按 tag 切换。第二次脚本改写失败，空脚本的成功退出无效。第三次下载附件一致，但误从 Latest 提取命令，未执行安装。改从预发布 tag 回读正文后完成上述实装。
- 首次将附件中的精简记录交给 `check-receipt`，十一件均因缺少完整回执被拒。改用 `verify --symbols` 直接复取，并结合本轮已通过的两份 `verify-reuse` 结果完成核对。
