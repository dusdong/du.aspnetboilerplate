# Samples 的 SqlClient 和 JwtBearer 复验回执

2026-12-08 完成两代各两个现场入口及一轮普通克隆断网复核。主仓基点 `8dcf0518e996a963bbfee15a42533767c6f453ec`，框架 gitlink `4ee958b9`，Samples `19de4d9f0c2caaeb69af31a52fe3633d37750c15`。四份框架依赖发布物由 SDK `10.0.404` 编译，使用公开 `v10.5.4` 包组合。现场为 macOS 27.2.1 ARM64、Docker Server 29.10.1 Linux/ARM64，专属 SQL Server 2022 Developer `16.0.4236.2` 容器为 Linux/amd64。两代观察器分别用 SDK `9.0.306` 和 `10.0.404` 构建。[发布物独立摘要](../2026-12-08-verify-r5-samples-preflight-handoff/receipt.md#同轮独立摘要) · [任务](tasks.md)

## 四入口实载与业务

| 入口 | 进程及共享框架实载补丁 | SqlClient 包与精确成员 | JwtBearer 包与精确成员 |
| --- | --- | --- | --- |
| `net9.0` Migrator | 39398，`9.0.10` | `5.1.6`，`runtimes/unix/lib/net6.0/Microsoft.Data.SqlClient.dll` | 不适用 |
| `net9.0` Web.Host | 39545，`9.0.10` | `5.1.6`，`runtimes/unix/lib/net6.0/Microsoft.Data.SqlClient.dll` | `9.0.10`，`lib/net9.0/Microsoft.AspNetCore.Authentication.JwtBearer.dll` |
| `net10.0` Migrator | 22519，`10.0.15` | `6.1.7`，`runtimes/unix/lib/net9.0/Microsoft.Data.SqlClient.dll` | 不适用 |
| `net10.0` Web.Host | 22651，`10.0.15` | `6.1.7`，`runtimes/unix/lib/net9.0/Microsoft.Data.SqlClient.dll` | `10.0.15`，`lib/net10.0/Microsoft.AspNetCore.Authentication.JwtBearer.dll` |

两种 SqlClient 成员按包内相对路径发布。两种 JwtBearer 成员都发布在入口目录的根层。下表摘要在命中的每个入口分别从原包精确成员、实际留存发布文件和进程观察记录对账。

| 资产 | 原包 SHA-256 | 精确成员、发布和实载 SHA-256 |
| --- | --- | --- |
| SqlClient `5.1.6` | `58a8866e7c5bfc1d60f723cea58151b08a822e7e5e3b3558d3e2f5e5b84e1876` | `22721854b6b91e848b994de842cfeecb3017827ec7c0867dd0633f7ec515a8c8` |
| JwtBearer `9.0.10` | `ea5d65745c9a6a3decd3af156bdfdd075aff6f0cf6f32bd716b46aa9e0293b5a` | `859051138a8fa790c64ebe018d23f6851955826cc259f784d678df87ba783b68` |
| SqlClient `6.1.7` | `fb285ea5d1f882c38b071dbf0d5c397116b41dac1cf9fd34d162240102c079fb` | `456036d24e04f605be8a969034a7bba670e76d93fd0ca949aa540b6d7c9932c3` |
| JwtBearer `10.0.15` | `2f6924b5dbef4d00cda6e4c7d2d4b8660a4c9ee4b76339fdab81ecc1c023bb79` | `72e92fee361e22a2955d133084062dd816f1282473c7fc11d1d76f905883318f` |

每个 Migrator 实际执行 `dotnet exec --fx-version <patch> SimpleTaskSystem.Migrator.dll -q` 并退出 `0`。C 对本代同一 PID 的 32 条 EF 迁移命令逐笔核对实际连接实例、库身份和命令标识。独立 SQL 在同一库读回固定 Samples 的 29 个有序 `MigrationId`，保留每行实写 `ProductVersion`。A 的每行为 `9.0.18`，B 的每行为 `10.0.15`。[固定 29 条 ID](../../../../eng/r5-samples-runtime/net10-input.json)

| 入口组 | 实例及专属库 | 同库 Host 查询 |
| --- | --- | --- |
| A · `.NET 9` | `f7ded7defb86`／`sts_a_22727aba1595`，库 ID 5，GUID `2b2dcd24-be54-4291-82ed-84105056c67d` | 401 原始体 205 字节，`result=null`。200 原始体 382 字节，唯一用户 `3/r5a22727aba1595`。 |
| B · `.NET 10` | `b98f4634f664`／`sts_b_2543e61f3134`，库 ID 5，GUID `dee4e0db-a400-4c3f-be5d-a5c089dd9401` | 401 原始体 205 字节，`result=null`。200 原始体 382 字节，唯一用户 `3/r5b2543e61f3134`。 |

两代均以 `Default` 租户（ID 1）管理员 `2/admin` 的有效会话准备本代业务键。同一 Host 的 `GET /api/services/app/User/GetAll` 两请求使用相同租户、业务键、`SkipCount=0`、`MaxResultCount=10`。A 的匿名／授权标记为 `c0649e2b9f184d017efe943726b7f232`／`b3902c40475f41ccaea48616fb9b217e`，B 为 `1bec7052ec4d4beffe1517a33fff7548`／`516da6da43b17df550316633b131b705`。授权计数、取数 SQL 使用会话 90，并与请求标记、ActivityId、命令及 Host PID 对上。独立 SQL 用会话 92 在同一库读回租户、业务用户和管理员。每代 Host 正常退出 `0`，各自的临时容器、卷及凭据已回收。

## 保管方取件

原件和摘要分开取，使用下列相对于保管批次 `round-20261208-sqlclient-nextmajor/` 的定位。普通克隆需要向保管方另行取得这些文件。

| 用途 | 保管位置 | 独立摘要清单的 SHA-256 |
| --- | --- | --- |
| A 脱敏证据 | `A/attempt-1/`，另取 `A/evidence.sha256` | `a29ea1dd07f2a9ee36a1b312d5c5f79841ad97b4f074c1851d81a99fa038c631` |
| B 脱敏证据 | `B/attempt-6/`，另取 `B/review-history-version/evidence.sha256` | `dbef0fe17285eda84c78ede7a58183723e795f7189288469df8963d1c0386b82` |
| C 命令及原始结果 | `C/offline-recheck/`，模板双入口为 `C/template-build/` | C 交接列出取件清单。 |

每代均为 85 件。逐角色 `input/` 提供项目、assets、deps、独立构建记录、留存和完整发布摘要、入口 DLL、runtimeconfig、精确原包及所选的发布 DLL。逐入口的 `providers.json`、`loaded.json`、`sql.jsonl` 配合全局 `registration.json`、`commands.jsonl` 和两份独立 SQL 原始输出用于复算。Host 的会话、创建、匿名和授权响应保留原始体；登录保留状态及长度。

常规 .NET 10 现场复跑使用预检 C 的原 `取件索引.json` 及 B 对应两份完整发布目录、项目、还原图、交接目录、独立构建记录、完整发布摘要和原包。先更新索引的本机路径。在主仓根目录执行：

```sh
python3 -B eng/r5-samples-runtime/replay-net10.py --index "$pickup_index" --evidence "$evidence_dir"
```

A 已为固定 `.NET 9` 源端取证一次。涉及旧证据读取时可先断网核对。迁移、回退或具名旧应用涉及旧宿主行为时，从保管方取得 A 的 `replay-net9.py`、`net9-input.json`、`pickup-index.json`、两份 `net9.0-*-publish-full-readback.json`、`tool-sources.sha256`，以及索引对应的完整发布、包、项目及预检交接原件。两代均使用本地固定镜像 `mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c`。使用与 B 捕获时字节相同的运行脚本和观察器，按工具摘要核对。两代 SDK、共享框架及其余准备见脚本指南。[两代运行条件与历史命令](../../../../eng/r5-samples-runtime/README.md#一次性封存-net-9-源端)

## 普通克隆复算

首次 C 验收在上述普通克隆基点取 `C/offline-recheck/overlay/` 中两份尚未提交的文件，按下表的 SHA-256 核对后放到对应位置。该目录保留用于复现首次验收。日常复算使用[当前修订版](#host-请求与迁移行号诊断)。Python 实测版本为 `3.14.7`。从克隆根目录执行命令。C 使用 macOS 沙箱拒绝联网及读取实施工作树和本机 NuGet 缓存。另用两个访问探针确认环回、外部地址、实施工作树和包缓存均被拒绝。

| 文件 | SHA-256 |
| --- | --- |
| `eng/r5-samples-runtime/net10-input.json` | `4596ccb21cd814af7032f418999ec7f2b829d8be8a2be6fee1e899ae2fb5b379` |
| `eng/r5-samples-runtime/verify-evidence.py` | `df4913171b13625b25f70ddea29f131ab83ff4b30838cc5c8753f0432d6f4e7d` |

```sh
python3 -B eng/r5-samples-runtime/verify-evidence.py \
  --net9 "$a_evidence" "$a_digest" \
  --net10 "$b_evidence" "$b_digest" > result.json
```

| 同一命令的输入 | 整批退出 | 实际定位和结果 |
| --- | ---: | --- |
| 原件 | 0 | 两份摘要各 85/85，19 项均通过，覆盖六项资产、四个 PID、两代迁移和两代 Host 的认证与同库读回。 |
| 通用同名 SqlClient DLL | 1 | 在 B Migrator 副本，以原包 `lib/net9.0/Microsoft.Data.SqlClient.dll` 覆盖留存的 Unix 发布成员。指出该成员的实际和预期摘要，同时 B 的独立清单定位到该文件。其余 17 项与原件逐项一致。 |
| 跨代 Host 请求 | 1 | 在 A Host 的 `sql.jsonl` 副本，将其 Bearer 起始记录换成 B 的同类型记录。报告预期 PID 39545、实际 PID 22651 及错放标记，同时 A 的独立清单定位到该文件。其余 17 项与原件逐项一致。 |
| 补回两份原件 | 0 | 19 项逐字节恢复。首次通过及恢复的报告 SHA-256 均为 `e95e67edf2241e77e254c773374b97e4433b20911382ea94887a13c0ead20748`。 |

反例的具体复制及比较命令保留在 `C/offline-recheck/exercise.sh`。直接从普通克隆执行时，命令使用相邻的 `../inputs/A`、`../inputs/B`、`../inputs/A.sha256`、`../inputs/B.sha256`，接收一个既有结果目录和 Python 解释器路径作为参数。

## 离线核对器修订

后续复核发现，若某条迁移观察的 `migrator` 为 `null` 或其他非字符串，首次 C 的核对器会中断，无法写出整批 JSON。修订版仍使用 A、B 原件和原独立清单。对于格式损坏、整行不是 JSON 对象或 `migrator` 类型不符，报告给出对应入口、文件及行号，整批退出 `1`，其余独立分项继续输出。

P2-C 实测在普通克隆 `8dcf0518e996a963bbfee15a42533767c6f453ec` 中使用 `P2-C/overlay/`、`P2-C/overlay.sha256`。这两处保留供复现该轮验收。按独立摘要核对后放入该克隆，在根目录运行上节同一命令。第三份文件用于普通克隆中的定向回归。[命令说明](../../../../eng/r5-samples-runtime/README.md#普通克隆离线核对)

| 修订版文件 | SHA-256 |
| --- | --- |
| `eng/r5-samples-runtime/net10-input.json` | `4596ccb21cd814af7032f418999ec7f2b829d8be8a2be6fee1e899ae2fb5b379` |
| `eng/r5-samples-runtime/verify-evidence.py` | `1e5bc6b3e3e25766147f95a8ac1a3a2bc306ba055e28f5d70cc005ab7bd94058` |
| `eng/tests/test_r5_samples_offline_evidence.py` | `83731fcef411e81f7b16238191f9c012abe1685559e3e76535b346eb03556863` |

```sh
python3 -B -m unittest discover -s eng/tests -p test_r5_samples_offline_evidence.py -v
```

断网普通克隆在 `net9.0/Migrator/sql.jsonl` 副本第 7 行分别置入空值、数字、数组整行及无效 JSON。四次均返回完整报告，定位到该文件及行，独立摘要定位到该文件，整批退出 `1`。每次其余 17 项与原件结果一致。原有同名 DLL、跨代 Host 请求反例继续退出 `1` 并正确定位。补回原件后 19 项与首次 C 的通过报告逐字节一致。修订轮原始读数由保管方在 `P2-C/` 另行留存。

## Host 请求与迁移行号诊断

最新修订沿用两代封存原件、独立摘要和普通克隆命令。Host 的请求头为 `null`、标量、数组或缺失时，报告定位 `commands.jsonl` 中的请求步骤及行号。非字符串 URL 也按请求行定位。会话响应或请求标记的对象结构不符时，报告定位到相应的原始证据文件。迁移命令 JSONL 中非法 UTF-8 按实际文件行号及行内字节定位。重复 `commandId` 同时登记重复行和首次行，空文件有文件级诊断。

主仓提交 `e40ecc690130c22fb36ad3655e940f2560d9de9d` 已收录下表三份文件。在该提交的普通克隆中，按表复算摘要后即可用两代封存原件执行离线命令。要复现先前的验收环境，从保管方另取 `C-host-diagnostics/implementation/overlay/` 和 `C-host-diagnostics/implementation/overlay.sha256`，在基点 `8dcf0518e996a963bbfee15a42533767c6f453ec` 的普通克隆按摘要核对后放入对应路径。继续使用上节同一离线命令。第三份文件用于本组定向回归，执行命令与上一轮相同。[当前采用方说明](../../../../eng/r5-samples-runtime/README.md#普通克隆离线核对)

| 当前修订版文件 | SHA-256 |
| --- | --- |
| `eng/r5-samples-runtime/net10-input.json` | `4596ccb21cd814af7032f418999ec7f2b829d8be8a2be6fee1e899ae2fb5b379` |
| `eng/r5-samples-runtime/verify-evidence.py` | `507376df0c46de5e97ccc36018c0ec9b850ae62f035a3920f74e28ff952a17e8` |
| `eng/tests/test_r5_samples_offline_evidence.py` | `7366e25259670e8193a202926eba0d3743f356cd52034559579e8fbb4f0474e0` |

断网普通克隆实际将 B 的授权请求第 43 行分别置入四种错误请求头形状，并复现 URL、会话响应和请求标记类型错配。迁移副本的非法 UTF-8 以及重复命令均定位第 10 行，重复命令同时定位首次出现的第 2 行。迁移空文件给出文件级结果。每个独立损坏的副本均返回完整 19 项，失败限于被改动文件的独立摘要和对应入口，整批退出 `1`，其余 17 项与原件报告一致。原同名 DLL 和错放跨代 Host 请求的结果与首次 C 报告逐字节一致。补回原件后退出 `0`，成功报告仍与首次 C 的成功报告逐字节一致。该轮命令、离线输出及退出码由保管方在 `C-host-diagnostics/implementation/` 另行留存。

## 新装和维护政策复核

| 场景 | 本轮复核 |
| --- | --- |
| 固定模板新装 | 重新取得模板 `2e9536872673a7ff1986a19e798c51684d16afe5`，压缩包 SHA-256 `f553ce8ece1871c84d3466d7eb2eedfce23fe3c59d0342e51abcb5847b811300`。按新装指南在首次还原前将 6 个项目从 `net9.0` 切到 `net10.0`，升级归档示例中的 Microsoft 包并精确固定公开 R5。两入口分别使用新缓存从 nuget.org 冷还原和 Release 构建，均为零错误。实际 SDK `10.0.404`，安装的验收共享框架补丁 `10.0.15`。C 此项执行了取件、引用转换、冷还原和构建。部署采用执行时仍受支持的服务补丁。[新装指南](../../../../docs/maintenance/r5-public-install.md#webhook-出站保护安装) |
| 常规回归与旧宿主复验 | B 优先完成，两入口实载 .NET 和 ASP.NET Core `10.0.15`。常规回归选择实际影响的 .NET 10 入口。旧端实载 `9.0.10` 的 A 用于封存参照；旧资料解析、迁移、回退和具名应用按实际影响选取离线或运行复验。C 使用了两代原始 assets、deps 和独立清单。[运行时支持政策](../../../../docs/maintenance/r5-runtime-support-policy.md#回归怎样选入口) |
| 包 TFM 与主版本 | 新模板实际以 `net10.0` 构建。Host 选中 13 个公开维护包资产，分为 `net10.0` 5 个、`net9.0` 6 个、`net8.0` 2 个；Migrator 的 10 个选中资产分别为 3、5、2 个。Samples B 实载的 SqlClient 包成员也为 `net9.0` 资产。现行 `10.5.x` 延续按包兼容承诺。移除已承诺 TFM 按相应组件新主版本验证，单独评估映射引擎发行，下一框架主版本五个核心包的单目标候选仍在独立变更中。[签后包清单](../../../../docs/maintenance/r5-webhook-public-evidence/package-evidence.json) · [下一主版本](../2026-12-11-target-next-major-core-net10-only/proposal.md) |

| 模板输出 | SHA-256 |
| --- | --- |
| `AbpCompanyName.AbpProjectName.Migrator.dll` | `c55708c1101ea55b144376974049d976f293144252793bcee36967b130cd5437` |
| `AbpCompanyName.AbpProjectName.Web.Host.dll` | `98a4a1d193b6ba4546b9c9746b8c9196747db337eff470e542e5b957b7fc9457` |
