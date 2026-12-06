# 两版适配器的 Linux 参考机验收

2026 年 12 月 6 日，Barn Ubuntu 24.04.5 LTS ARM64 和 Windows 11 ARM64 参考机上的两版公开适配器均通过严格冷还原、四包逐件验签、Release 构建和最小业务探针。采用方随后指定了 `10.5.4` 的 macOS ARM64 常规样例 Host，目标严格还原退出 1。适配器专项目前 **2/4**，`10.5.2` 待指定宿主，两版包侧决定均为暂不能判定。[Windows 分版结果](r5-adapter-windows-reference.md#参考机分版结果) · [Linux 归档任务](../../openspec/changes/archive/2026-12-06-verify-r5-adapter-linux-reference/tasks.md) · [采用方专项](r5-adapter-strict-restore.md)

## 归档交付

Linux 专项 4/4 的 11 个路径（5 个修改、6 个新增）已随主仓 `0f8cb80b` 交付。12 月 6 日的推送仅触发维护工具 Python 回归，首轮实际检出该提交，CONF-01 49/49、全套 422/422，退出 0。下一个能改变适配器包侧决定的输入是采用方指定的目标宿主。[主仓提交](https://github.com/dusdong/du.aspnetboilerplate/commit/0f8cb80b51e75df1fc39d61ec15426035dabc4be) · [同提交作业](https://github.com/dusdong/du.aspnetboilerplate/actions/runs/47627746197/job/146012990290) · [分版收件与判定](r5-adapter-strict-restore.md#如何判定本版回执)

## Linux 分版结果

Barn 专用客体运行 Ubuntu 24.04.5 LTS、内核 `6.8.0-147-generic`、原生 `aarch64`，进程 RID 为 `linux-arm64`。Windows 和 Linux 均使用 SDK `10.0.404`、共享运行时 `10.0.15` 及 `net10.0`。各版五件文件均由普通公开克隆提交 `03b934b9876041d6ba1632913461c5f93fce4fd3` 重建，逐件匹配同版 Windows 摘要。每版正式还原前的六个独立目录均为空，两版均明确启用进程级验签、使用唯一公开源 nuget.org、清除回退目录，沿用正常信任、在线吊销和默认告警设置。[五件文件和固定摘要](r5-adapter-windows-reference.md#从普通克隆复跑-windows-参考轮)

| 唯一根包 | 实选内核 | 2026-12-06 正式 UTC | Linux 原生退出码 |
| --- | --- | --- | --- |
| `Du.Abp.AutoMapper [10.5.4]` | `Du.Abp 10.5.4` | 07:18:48–07:36:06 | 还原 0，适配器／内核／Collection／引擎验签各 0，Release 构建 0，探针 0 |
| `Du.Abp.AutoMapper [10.5.2]` | `Du.Abp 10.5.1` | 07:19:40–07:35:52 | 还原 0，适配器／内核／Collection／引擎验签各 0，Release 构建 0，探针 0 |

## 同版 Windows 对照

- **实际信任。** Linux 两轮还原和八次详细验签均使用 SDK `10.0.404` 的 `trustedroots/codesignctl.pem`（SHA-256 `77f5a5ab1d70964e0efabe14840decbd87a909990c48f55be2dda42702a17018`）和 `trustedroots/timestampctl.pem`（`42188f73a3ddf2c10a24827def3a2ee004a4672851103c5a8fb3571e7e41760e`）。客体上的可选系统代码签名文件缺失，系统 TLS CA 文件 `/etc/ssl/certs/ca-certificates.crt` 的 SHA-256 为 `ecd9dc38bc3efb7dbd6431f57e29d2f8d6a0f0d211e1464b3fef2cbfe266fcd2`。Windows 日志报告 .NET 选用系统默认的代码签名和时间戳信任库，回执未导出 Windows 信任库文件摘要。
- **下载、解析及选中资产。** 每版两端均有 34 个不同 nupkg 的 GET 和成功下载记录，归档清单按包 ID、版本和 SHA-256 逐项一致。最终 30 包的内容哈希、40 条声明与解析依赖边、全部 `net10.0` 目标项和资产元数据一致，包括 `runtimeTargets` 的 RID。额外下载的 `Castle.Core 4.4.0`、`Castle.Core 5.1.0`、`Microsoft.Extensions.Options 8.0.0` 和 `System.Diagnostics.EventLog 6.0.0` 未入最终图。适配器精确依赖该版内核、Collection `[11.0.1]` 和引擎 `[14.0.1]`，Collection 同样精确依赖该引擎。
- **签名、DLL 和业务。** 四件维护包在两端均通过 nuget.org 仓库主签名与时间戳验证，归档字节相同。适配器选中 `lib/net9.0/Abp.AutoMapper.dll`，内核选中 `lib/net10.0/Abp.dll`，Collection 与引擎分别选中 `lib/net8.0/AutoMapper.Collection.dll` 和 `lib/net8.0/AutoMapper.dll`。包内、缓存、Release 及进程实载摘要逐件一致，程序集全名一致，各自在 `Default` 唯一实载。Castle 解析和实例映射通过，静态结果为 `10:updated`。集合及键 10 对象保留引用，键 10 更新、30 插入、20 移除。[签后包与所选 DLL 摘要](r5-mapper-4604-release-scope.md#两版适配器的严格还原) · [探针断言](../../validation/automapper-minimal/Program.cs)
- **构建依赖清单。** 历史版 `10.5.2` 的 `Consumer.deps.json` 逐字段比较只有一处差异。包 `System.Diagnostics.EventLog/9.0.18` 的 Windows 专用 `runtimes/win/lib/net9.0/System.Diagnostics.EventLog.Messages.dll` 在 Linux 记录的 `fileVersion` 为 `9.0.1826.31522`，Windows 为 `0.0.0.0`。归档摘要、还原图中的资产路径及 RID 相同，四件维护 DLL 和业务读数无差异。当前版 `10.5.4` 的正式 Windows 原件未留存 `Consumer.deps.json`，可复核的范围是还原选中资产、签名、四件维护 DLL 及实际业务回执。

## 取证异常和撤场

- 准备时默认网络路由把 `api.nuget.org` 重定向到区域镜像。任务客体临时采用当轮公开 DNS 解析出的官方边缘，原始域名、SNI 和默认 TLS 校验照常使用，索引和版本元数据返回 HTTP 200，正式轮未启用试验代理。复跑遇到重定向时记录实际响应，重新验证公开端点。
- 两版首次预检均因 SDK 信息查询在对应 `TMPDIR` 留下内容而停止，尚未启动还原。正式轮改用新空目录，SDK 诊断使用独立临时目录。期间宿主包装日志一度覆盖启动器，已从预期摘要恢复。正式 `10.5.4` 的四次验签均已原生退出 0，取证脚本却误拒绝 SDK 回退日志措辞，且脚本命名一度遮蔽 Python 标准库模块。修正后沿用同一还原资产、归档和已取得的验签回执，再首次执行构建与探针。两版正式还原各执行一次，正式的还原和构建均为 0 警告、0 错误。
- 原件回收后于 07:42:36–07:42:37 UTC 销毁任务专用客体，`barn destroy --yes --purge` 退出 0，私有状态查询退出 4 并报告无部署。专用根盘、客体临时 hosts 配置与缓存及本任务运行状态已清理，07:43:03 UTC 宿主回查无专用进程或监听。共享客体前后状态比较退出 0。

## 原件与复核入口

以下路径相对于维护机 Git 目录的 `r5-adapter-linux-reference-20261206/`。可凭 SHA-256 向维护方取得原件或脱敏副本。普通克隆可按下节重新生成输入和完整回执。

| 范围 | 原件入口 | SHA-256 |
| --- | --- | --- |
| 客体准备与撤场 | `B/handoff.md`、`B/cleanup-handoff.md` | `B/evidence.sha256` 为 `22a009a2fd66c4f3a85d1431797b78d007e571b00e8d0a81ad32fbd25b1ffb23`，`B/cleanup.sha256` 为 `013749a679ea0b79ffa30516b9ff16db894f9940ceebf417eedf0d3a0d0f024c` |
| Linux 10.5.4 | `C-10.5.4/handoff.md`、`C-10.5.4/guest/` | `evidence.sha256` 为 `bc65bb200111eace6cda9817718bd11516763e1d924373e5f04a18f72a70ad47`，资产图为 `8125f67cc9974527047b77ec642d48ce1c6f84195789e88953495ca490db2cc2`，探针为 `f6cded877eab035deb83cdd9b9c0c09c0e2c771bd32921a06afdd07840486573` |
| Linux 10.5.2 | `C-10.5.2/handoff.md`、`C-10.5.2/guest/evidence/` | `evidence.sha256` 为 `e9c1717c4eb861e12753813cb1a20d05e4a980db0a7660b8b6705c7771dd94a6`，资产图为 `99a2a7e82c766997ade36e5525aa4d460aabb0ade6e65c7fe423343108136332`，探针为 `1ae353f998982edfa33a0323b7a889662ad83c16c863d1b59bb7ef08313c83ed` |
| 两版独立对照 | `D/handoff.md`、`D/review.json` | `review.json` 为 `80ad93041c7e9831c45ccfe17a961664358aff81fe9c1ffe9a7bbf74d9daef3d` |

Windows 端采用 10.5.4 的 `C-10.5.4/retry2/guest/` 与 10.5.2 的 `C-10.5.2/guest/` 正式原件，对应索引、资产和探针摘要见 Windows 分版表。每版原件包括原生命令、退出码、stdout、stderr、完整资产与归档清单、四件签后实包和所选 DLL。Windows 10.5.4 的缓存与 Release DLL 使用采集时的摘要，Windows 10.5.2 保留了这两组 DLL 实物。[Windows 原件索引](r5-adapter-windows-reference.md#参考机分版结果)

## 从普通克隆复跑 Linux 参考轮

在普通公开主仓克隆根目录使用 Bash，两个版本分别开一个进程。将 `dotnet` 指向已核对微软发行摘要的原生 Linux ARM64 SDK `10.0.404`，确认共享运行时 `Microsoft.NETCore.App 10.0.15`。本次官方 Linux ARM64 SDK 归档的 SHA-512 为 `3533a3869da219cac45c567aadac3d8e96cdf1c6a04fe1c1d5fdeefea5d45af8424488f0144730d11b4a751f7ad546fb11e4c2b2725cd8401efee726711f8f11`。使用宿主的正常 TLS、吊销和告警设置。确认进程没有额外源或回退目录，记录实际生效的信任环境设置。依赖 Bash、Git、GNU coreutils 和 Python 3。[Barn 项目采用指南](https://git.hangjiadianzi.com/infra/git-forgejo/src/branch/main/docs/19-Barn能力发现与项目采用.md)

先重建本版五件文件。第二版将 `version` 改为 `10.5.2`。若普通克隆缺少指定对象，先执行 `git fetch origin`。

```bash
set -euo pipefail
version=10.5.4
commit=03b934b9876041d6ba1632913461c5f93fce4fd3
work=$(mktemp -d "/tmp/du-r5-linux-${version}.XXXXXX")
consumer=$work/consumer
evidence=$work/evidence
mkdir "$consumer" "$evidence" "$work/diagnostic"
dotnet=$(type -P dotnet)
template=eng/r5-mapper-nullable-runtime
for file in Consumer.csproj global.json NuGet.Config; do
    git cat-file blob "$commit:$template/$file" > "$consumer/$file"
done
git cat-file blob "$commit:validation/automapper-minimal/Program.cs" > "$consumer/Program.cs"
git cat-file blob "$commit:validation/automapper/ProbeModule.cs" > "$consumer/ProbeModule.cs"
python3 - "$consumer/Consumer.csproj" "$version" <<'PYTHON'
from pathlib import Path
import sys

project = Path(sys.argv[1])
version = sys.argv[2].encode()
text = project.read_bytes().replace(b"<Nullable>enable</Nullable>", b"<Nullable>annotations</Nullable>")
project.write_bytes(text.replace(
    b'Include="Du.AutoMapper" Version="[14.0.1]"',
    b'Include="Du.Abp.AutoMapper" Version="[' + version + b']"',
))
PYTHON
printf '证据目录 %s\n' "$evidence"

cd "$consumer"
sha256sum Consumer.csproj NuGet.Config ProbeModule.cs Program.cs global.json > "$evidence/inputs.sha256"
cat "$evidence/inputs.sha256"
```

核对输出与 [固定五件摘要](r5-adapter-windows-reference.md#从普通克隆复跑-windows-参考轮) 完全相同，在同一进程继续。SDK 诊断隔离到不同目录，采集函数即时保存原生命令退出码。正式命令失败时停止该版，保留 `$evidence` 中已有回执、`$consumer/obj/` 中的残图和本轮缓存中的归档。

```bash
run() {
    local name=$1 start code
    shift
    start=$(date -u +%FT%T.%NZ)
    if "$@" > "$evidence/$name.stdout" 2> "$evidence/$name.stderr"; then
        code=0
    else
        code=$?
    fi
    {
        printf 'version=%s\ncwd=%s\nstart_utc=%s\nargv:' "$version" "$PWD" "$start"
        printf ' %q' "$@"
        printf '\nexit=%s\nend_utc=%s\n' "$code" "$(date -u +%FT%T.%NZ)"
    } > "$evidence/$name.command"
    return "$code"
}

uname -srmo > "$evidence/os.log"
cat /etc/os-release >> "$evidence/os.log"
run sdk env DOTNET_CLI_HOME="$work/diagnostic" TMPDIR="$work/diagnostic" "$dotnet" --info
run runtimes env DOTNET_CLI_HOME="$work/diagnostic" TMPDIR="$work/diagnostic" "$dotnet" --list-runtimes

export DOTNET_NUGET_SIGNATURE_VERIFICATION=true
for key in NUGET_PACKAGES NUGET_HTTP_CACHE_PATH NUGET_SCRATCH NUGET_PLUGINS_CACHE_PATH DOTNET_CLI_HOME TMPDIR; do
    directory=$work/$key
    mkdir "$directory"
    test -z "$(find "$directory" -mindepth 1 -maxdepth 1 -print -quit)"
    export "$key=$directory"
    printf '%s=%s entries=0\n' "$key" "$directory"
done > "$evidence/cache-before.log"
printf 'DOTNET_NUGET_SIGNATURE_VERIFICATION=%s\nNUGET_CERT_REVOCATION_MODE=%s\n' \
    "$DOTNET_NUGET_SIGNATURE_VERIFICATION" "${NUGET_CERT_REVOCATION_MODE-<unset>}" >> "$evidence/cache-before.log"
cp NuGet.Config "$evidence/"
run restore "$dotnet" restore Consumer.csproj --configfile NuGet.Config \
    --no-http-cache --force --disable-build-servers --verbosity normal
cp obj/project.assets.json "$evidence/"
sha256sum obj/project.assets.json > "$evidence/assets.sha256"
find "$NUGET_PACKAGES" -type f -name '*.nupkg' -print0 | sort -z | xargs -0 sha256sum > "$evidence/downloads.sha256"
```

从正式还原和随后四次详细验签的输出中找出代码签名与时间戳信任位置，记录实际文件的 SHA-256。在日志报告系统信任库时记录实际来源。将完整资产图和归档清单与本版对照；若包、边或资产变化，保留差异供复核。

```bash
python3 - "$version" "$NUGET_PACKAGES" > "$evidence/maintained.tsv" <<'PY'
import json
import sys
from pathlib import Path

version, cache = sys.argv[1:]
kernel = {"10.5.4": "10.5.4", "10.5.2": "10.5.1"}[version]
assets = json.loads(Path("obj/project.assets.json").read_text())
assert list(assets["project"]["restore"]["sources"]) == ["https://api.nuget.org/v3/index.json"]
assert list(assets["packageFolders"]) == [cache]
graph = assets["targets"]["net10.0"]
adapter = f"Du.Abp.AutoMapper/{version}"
collection = "Du.AutoMapper.Collection/11.0.1"
assert graph[adapter]["dependencies"] == {
    "Du.Abp": f"[{kernel}]", "Du.AutoMapper.Collection": "[11.0.1]", "Du.AutoMapper": "[14.0.1]"
}
assert graph[collection]["dependencies"]["Du.AutoMapper"] == "[14.0.1]"
for package, member in {
    adapter: "lib/net9.0/Abp.AutoMapper.dll",
    f"Du.Abp/{kernel}": "lib/net10.0/Abp.dll",
    collection: "lib/net8.0/AutoMapper.Collection.dll",
    "Du.AutoMapper/14.0.1": "lib/net8.0/AutoMapper.dll",
}.items():
    assert member in graph[package]["compile"] and member in graph[package]["runtime"]
    folder = Path(cache) / assets["libraries"][package]["path"]
    filename = package.replace("/", ".").lower() + ".nupkg"
    print(package.split("/")[0], folder / filename, member, sep="\t")
PY

while IFS=$'\t' read -r package archive member; do
    run "verify-$package" "$dotnet" nuget verify "$archive" --all --verbosity detailed --configfile NuGet.Config
    sha256sum "$archive"
done < "$evidence/maintained.tsv" > "$evidence/maintained-packages.sha256"

run build "$dotnet" build Consumer.csproj -c Release --no-restore
run probe "$dotnet" bin/Release/net10.0/Consumer.dll "$evidence/probe.json"
sha256sum -c "$evidence/assets.sha256"
cp bin/Release/net10.0/Consumer.deps.json "$evidence/"

python3 - "$evidence" > "$evidence/maintained-dlls.log" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

evidence = Path(sys.argv[1])
report = json.loads((evidence / "probe.json").read_text())
environment = report["environment"]
assert environment["RuntimeIdentifier"] == "linux-arm64"
assert environment["FrameworkDescription"] == ".NET 10.0.15"
assert report["mapping"] == {
    "castle": "Abp.AutoMapper.AutoMapperObjectMapper",
    "provider": "AutoMapper.MapperConfiguration",
    "staticMapped": {"Key": 10, "Value": "updated"},
    "collection": [{"Key": 10, "Value": "updated"}, {"Key": 30, "Value": "inserted"}],
}
assert len(report["assemblies"]) == 4
for row in (evidence / "maintained.tsv").read_text().splitlines():
    package, archive, member = row.split("\t")
    dll = Path(member)
    release = Path("bin/Release/net10.0", dll.name).resolve()
    loaded, = [item for item in report["assemblies"] if item["Name"] == dll.stem]
    with ZipFile(archive) as signed:
        member_bytes = signed.read(member)
    assert member_bytes == (Path(archive).parent / member).read_bytes() == release.read_bytes()
    assert loaded["LoadContext"] == "Default" and Path(loaded["Path"]) == release
    assert loaded["Sha256"].lower() == hashlib.sha256(member_bytes).hexdigest()
    print(package, loaded["FullName"], loaded["Sha256"], release)
PY
```

逐件核对四次验签输出中的仓库主签名、时间戳及 [历史签后包与 DLL 摘要](r5-mapper-4604-release-scope.md#两版适配器的严格还原)。探针的退出 0 同时证明实例映射和引用保留断言。导出日志、原始资产图、`Consumer.deps.json`、`probe.json` 和四件归档及 DLL 的摘要后，再停止并清理本次专用环境。

## 分版收件标准

1. 逐版保存五件输入、OS、原生 SDK／实际运行时、六个空目录、唯一源及完整信任设置。每条原生命令保留参数、目录、UTC、实际退出码、stdout 和 stderr。
2. 冷还原成功后交付下载记录、完整资产图、四条精确依赖边及四件包签名和时间戳原件。还原失败时记录包、签名类型、诊断及实际留下的归档或残图。退出信息缺失时先查同轮原生回执，无法找回则使用新空缓存重新取证。
3. 同轮保留 Release 输出、四件 DLL 摘要和实载、Castle 解析、实例、静态及集合业务结果。失败时回填已完成阶段和实际停止位置。证据导出后核对专用客体、控制状态与共享宿主状态。
