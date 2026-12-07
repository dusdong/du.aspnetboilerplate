# SimpleTaskSystem 审计观察版 Host 验收

2026-12-06，观察版专项 **4/4**，稳定规范已同步并在本地归档。正式采集和独立复核确认，同一观察版 Host 的实载程序集、两笔任务和 SQL 审计记录都能关联到这一轮。范围为主仓 `0f8cb80b51e75df1fc39d61ec15426035dabc4be` 固定的 Samples `ca9eb2e994be69e8c059b85204e5412cf28227be`，以及下列构建和环境。原六入口仍按各自历史提交和选项引用。[归档任务](../../openspec/changes/archive/2026-12-06-verify-r5-sample-observed-host/tasks.md) · [原六入口](r5-maintenance-window-2026-12-05.md#包公告与运行环境)

## 固定构建和进程

| 项目 | 正式记录 |
| --- | --- |
| 源码与构建 | 主仓 gitlink、Samples 工作树及普通克隆均指向上述提交，样例工作树干净。macOS 27.2.1 ARM64，SDK `10.0.404`，框架依赖型 `net10.0`，`Configuration=Release`、`R5Sample=true`、`ObserveTaskAudit=true`。样例构建退出 `0`，五组输出均成功。 |
| 包输入 | 还原图及缓存元数据均登记唯一源 `https://api.nuget.org/v3/index.json`。同机独立探查曾看到该地址重定向至 `nuget.azure.cn`。样例脚本设置 `NuGetAudit=false`，实包核对覆盖归档摘要、所选成员和缓存文件。这一轮采用样例构建口径，采用方严格验签按其专项办理。 |
| 观察器与 Release | MSBuild 的 Compile 包含 `ObserveTaskAudit.cs`。从匹配 Portable PDB 的 Release DLL 读得 `ObservedTaskAuditingStore.Save/SaveAsync`，观察器文档 SHA-256 为 `f13a0081890c14b97f2c8fe081d57b48315475e693d264bcc479c962c96f74ca`，与固定 Git blob 相符。Web.Host DLL 的 MVID 为 `10950479-b246-47ea-835e-a279b2da0fe0`，SHA-256 为 `a88d746660be7178ef9c07f4212d6f4ca632026f021baaa65cbf6313ae40f6f4`，还原图 SHA-256 为 `c591b691c3305ab7bf71060dd1b91220e7fd2be4edd512887145531c98c43a2d`。 |
| 进程与库 | 标记 `r5auditd78d1350ecd3`，Host PID `48583`，UTC 启动 `08:55:49.385`、就绪 `08:55:51.497`、退出 `08:55:52.810`。采集器只注入观察版。独立 SQL Server 2022 `16.0.4236.2` 的环回绑定为 `127.0.0.1:54787`，库为 `STS_r5auditd78d1350ecd3`，GUID `D1CC0231-F9E1-4433-A6A9-D47A71975ABA`。正式 Host 使用动态 HTTP 环回端口，正式回执保留 HTTP 方法、路径、状态、进程及库，未记录该 HTTP 端口号。仓内采集入口已验证能额外保留 HTTP 绑定值。 |
| 退出与回收 | 原版 Migrator、原版 Host、R5 Migrator、观察版 Host、正式采集命令全部退出 `0`。容器和卷移除命令各为 `0`，按本轮标签独立复查结果均为空，两个 Host PID 已退出。私有运行副本已回收，正式证据和原构建输入单独保留。 |

## 实载对账

按最终 Host 还原图的包版本计 **94** 个。**44** 个包至少一个 Release DLL 被该进程实际加载，包括 `Du.Abp 10.5.4`、`Du.Abp.AspNetCore 10.5.4`、`Du.Abp.AutoMapper 10.5.4`、`Du.AutoMapper 14.0.1` 和 EF Core SQL Server `10.0.15`。**43** 个包有其资产进入 Release，但本轮未加载其副本，包括 `Du.AutoMapper.Collection 11.0.1`、`Azure.Core 1.50.0` 和 `Microsoft.EntityFrameworkCore.Design 10.0.15`。另 **7** 个包没有匹配的 Release DLL 副本，包括 `Microsoft.EntityFrameworkCore.Analyzers 10.0.15` 和 `System.ComponentModel.Annotations 5.0.0`。后者的同名程序集由 .NET Core 共享运行时加载，应依路径归属。[完整包与依赖表](r5-sample-observed-host-evidence/packages.tsv)

所选 DLL 按资产用途计 **172** 条，编译 74、运行 89 和 RID 目标 9。95 个对应的 Release 路径，44 个实载、51 个仅复制。Release 目录共 **484** 个 DLL，另有 5 个实载的样例项目 DLL、384 个未实载的引用和语言资源 DLL（306 个 `refs/` 文件与 78 个卫星资源）。[逐条选中资产](r5-sample-observed-host-evidence/assets.tsv) · [逐文件 Release 对账](r5-sample-observed-host-evidence/release.tsv)

| 进程内位置 | 实载条目 |
| --- | ---: |
| `$RELEASE/`，含 44 个包 DLL 和 5 个样例项目 DLL | 49 |
| `$DOTNET/shared/Microsoft.AspNetCore.App/10.0.15/` | 98 |
| `$DOTNET/shared/Microsoft.NETCore.App/10.0.15/` | 69 |
| `$HOOK/Observer.dll` | 1 |
| 动态程序集，无文件路径与磁盘摘要 | 2 |
| 合计，均在默认加载上下文 | **219** |

表中的路径根替换为复跑位置占位符，保留文件相对路径、程序集完整名、MVID、SHA-256 和加载上下文。共享框架版本来自实际文件目录。样例使用原生 macOS ARM64 进程，SQL Server 独立运行于固定 Linux AMD64 容器。[全部实载记录](r5-sample-observed-host-evidence/loaded.tsv)

## 两笔任务与独立复核

原版的 28 条 `8.0.1` 迁移后，短审计 ID `1` 的参数占 144 字节。同库只追加 `20261203100303_R5SqlServerModelAlignment`（`10.0.15`），迁移前和升级后短审计全行相同。两笔新任务创建均为 HTTP `200`。两笔创建之后的 `GET /api/services/app/Task/GetTasks?State=0` 以 HTTP `200` 返回任务，与独立 SQL `AppTasks` 的 ID、完整描述和指派一致。会话、观察器和 SQL 审计均对应宿主管理员 `UserId=1`、`TenantId=null`。

| 本轮标记 | 任务 ID／审计 ID | SQL 全文比对 |
| --- | --- | --- |
| `r5auditd78d1350ecd3-4096` | 3／3 | 持久化前 4096 个 UTF-16 单元，SQL 逐字保留，8192 字节 |
| `r5auditd78d1350ecd3-4097` | 4／4 | 持久化前 4097 个 UTF-16 单元，SQL 保留前 4093 单元加 `...`，8192 字节 |

审核副本上的同轮身份及正常 SQL 重放均退出 `0`。仅替换独立 SQL 正文中一个字符且保持长度和标记，重放退出 `1` 并输出 `r5auditd78d1350ecd3-4097 审计全文差异`。将身份工具的 `--assemblies` 指向历史真实 Host 回执后退出 `1`，输出 `Host 进程 PID 不符，期望 48583，实际 27710`。错配回执来自 Samples `2e7a9f6c`，原件 SHA-256 为 `3ba19cfb0117ea65a5364e1e6d6512796d3b5a16fb360e27aa9fa112f8606fee`。[逐笔复核结果](r5-sample-observed-host-evidence/audit-results.json) · [既有样例离线重放](../../aspnetboilerplate-samples/SimpleTaskSystem/validation/audit_replay.py)

本轮原件索引 `formal-original.sha256` 的 SHA-256 为 `19823176835ad5ffa193613e3e2f4a29a30bd98add27e8c366e5090599fcc6f7`，独立重算 20/20。正式源为取证批次 `r5-sample-observed-host-20261206` 的 `lab/formal-02/evidence/`，对应构建 `build/manifest.json` 的 SHA-256 为 `62c2fca53ad89b024e36f0d453e6c73e744d4a8ce64ec4e0757653f7100d1689`，封存构建清单 SHA-256 为 `ee30c59a213ec17e1f18feb3a3f09010c21905db850c1165879cab787d96aabd`。预检与首次采集另批保存，首次采集未取得完整原生退出回执。仓内公开对账文件可用其清单核验，正式原始文件及 Release 实物可按上述批次和摘要向维护者取件。也可由普通克隆直接重新取得一轮完整回执。[正式原件摘要索引](r5-sample-observed-host-evidence/formal-original.sha256) · [仓内文件摘要](r5-sample-observed-host-evidence/SHA256SUMS)

## 从普通克隆复跑

在独立克隆准备 Samples，并确认其 HEAD 为 `ca9eb2e994be69e8c059b85204e5412cf28227be`，工作树干净。准备 Python 3.11+、SDK `10.0.404`、两套 .NET 10 共享框架和 .NET 8 的两套共享框架。正式环境中的已登记版本为 `10.0.15` 和 `8.0.22`。将 `STS_DOTNET8` 设为独立 .NET 8 `dotnet` 的绝对路径，PATH 指向 .NET 10。以下 Bash 命令从主仓根目录运行，`docker` 的当前上下文使用本机 Docker Desktop `desktop-linux`，预先取得 [样例固定镜像](../../aspnetboilerplate-samples/SimpleTaskSystem/validation/lab.py) 并可运行 `linux/amd64`。注意保留外部命令原生退出码。

```bash
set -euo pipefail
ROOT="$PWD"
git submodule update --init aspnetboilerplate-samples
test "$(git -C aspnetboilerplate-samples rev-parse HEAD)" = ca9eb2e994be69e8c059b85204e5412cf28227be
test -z "$(git -C aspnetboilerplate-samples status --porcelain)"
: "${STS_DOTNET8:?请先设为独立 .NET 8 dotnet 的绝对路径}"
export STS_DOTNET8
WORK="$(mktemp -d)"
SAMPLE="$ROOT/aspnetboilerplate-samples/SimpleTaskSystem/validation"
OBSERVER="$ROOT/eng/r3-template-observer"
unset R5Sample ObserveTaskAudit DOTNET_STARTUP_HOOKS STS_CACHE_original_Migrator STS_CACHE_original_Web_Host
unset STS_CACHE_r5_Migrator STS_CACHE_r5_Web_Host
export NUGET_HTTP_CACHE_PATH="$WORK/http-cache"
if bash "$SAMPLE/build.sh" "$WORK/release" >"$WORK/build.log" 2>&1; then
    printf '0\n' >"$WORK/build.exit"
else
    code=$?
    printf '%s\n' "$code" >"$WORK/build.exit"
    exit "$code"
fi
HOST="$WORK/release/observed-Web.Host/aspnet-core/src/SimpleTaskSystem.Web.Host"
(cd "$HOST" && dotnet msbuild SimpleTaskSystem.Web.Host.csproj -nologo \
    -p:Configuration=Release -p:R5Sample=true -p:ObserveTaskAudit=true \
    -getProperty:R5Sample,ObserveTaskAudit,TargetFramework,NETCoreSdkVersion,Configuration \
    -getItem:Compile) >"$WORK/observed-msbuild.json"

mkdir "$WORK/hook"
cp "$OBSERVER/StartupHook.cs" "$OBSERVER/RoleRequestObserver.cs" "$WORK/hook/"
sed 's#<TargetFramework>net9.0</TargetFramework>#<TargetFramework>net10.0</TargetFramework>#' \
    "$OBSERVER/Observer.csproj" >"$WORK/hook/Observer.csproj"
cp "$WORK/release/global.json" "$WORK/hook/"
(cd "$WORK/hook" && dotnet build Observer.csproj -c Release --output out)

COLLECT="$ROOT/eng/r5_sample_observed_host.py"
HOOK="$WORK/hook/out/Observer.dll"
for session in session-1 session-2; do
    if python3 -B "$COLLECT" collect "$WORK/release" "$WORK/$session" --hook "$HOOK" \
        >"$WORK/$session.stdout" 2>"$WORK/$session.stderr"; then
        printf '0\n' >"$WORK/$session.exit"
    else
        code=$?
        printf '%s\n' "$code" >"$WORK/$session.exit"
        exit "$code"
    fi
done

cp -R "$WORK/session-1/evidence" "$WORK/review"
OUT="$WORK/review"
python3 -B "$COLLECT" verify "$OUT"
python3 -B "$SAMPLE/audit_replay.py" "$OUT"
python3 -B "$ROOT/eng/r5_sample_observed_assets.py" "$WORK/release" "$OUT" "$WORK/reconciled.json"

code=0
python3 -B "$SAMPLE/audit_replay.py" "$OUT" --sql "$OUT/wrong-text.json" \
    >"$WORK/wrong-text.log" 2>&1 || code=$?
test "$code" -eq 1
grep -F '4097 审计全文差异' "$WORK/wrong-text.log"
code=0
python3 -B "$COLLECT" verify "$OUT" --assemblies "$WORK/session-2/evidence/assemblies.json" \
    >"$WORK/wrong-process.log" 2>&1 || code=$?
test "$code" -eq 1
grep -E 'Host 进程 PID 不符|实载回执摘要不符' "$WORK/wrong-process.log"
```

两轮各自创建环回绑定的容器、新卷、运行目录和独立库。成功采集已回收其容器、卷、两个 Host 及私有运行副本。若被强制中断，可用当轮 `environment.json` 中的容器 ID 和 `local.sts.observed=<run>` 标签查询，仅移除该轮容器与 `sts-<run>-data` 卷。缺少原始组件、Release 摘要不符或进程归属不符时，按失败记录该轮并补对应原件。以同一轮新构建和新回执复核，不能用旧轮的 PID 或 DLL 摘要作新轮证据。[采集与身份工具](../../eng/r5_sample_observed_host.py) · [资产对账工具](../../eng/r5_sample_observed_assets.py) · [样例构建](../../aspnetboilerplate-samples/SimpleTaskSystem/validation/build.sh)

本结果仅覆盖该观察版样例配置。指定的适配器 `10.5.4` 严格还原使用常规 R5 Host，另有其独立单根基线及原生失败回执。12 月 7 日 Samples 自维护部署的双入口迁移与恢复结果见现场回执。[适配器专项](r5-adapter-strict-restore.md) · [Samples 现场回执](r5-site-runtime-migration.md)
