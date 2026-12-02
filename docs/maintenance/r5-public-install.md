# 用 R5 公开包安装固定模板

**当前新装请从 [`v10.5.3` 应用视图保护单包安装](#应用视图保护单包安装)开始。** 按该节顺序，在第一次还原前将 Web.Core 的 `Du.Abp.AspNetCore` 精确引用改为 `[10.5.2]`，还原和构建后只用该节的签后校验及 `v10.5.3` 的公开校验附件。

本指南从 nuget.org 还原维护包，用 `net10.0` 构建 ASP.NET Core 免费模板的 Migrator 和 Web.Host。在新 SQL Server 测试库执行模板迁移，再检查 Web.Host 的 Swagger JSON。模板源码固定为 `2e9536872673a7ff1986a19e798c51684d16afe5`。[固定模板](https://github.com/dusdong/module-zero-core-template/tree/2e9536872673a7ff1986a19e798c51684d16afe5)

下表及单包章节之前的基础示例对应 R5 映射补丁 `v10.5.2`。该批次的 Web.Core 使用 `Du.Abp.AspNetCore [10.5.1]`。

| 包 | `v10.5.2` 映射补丁示例解析的版本 |
| --- | --- |
| [Du.Abp.AutoMapper](https://www.nuget.org/packages/Du.Abp.AutoMapper/10.5.2) | `10.5.2`，由 Core 精确引用 |
| [Du.AutoMapper](https://www.nuget.org/packages/Du.AutoMapper/14.0.1) | `14.0.1`，由映射包的精确依赖传递引入 |
| [Du.AutoMapper.Collection](https://www.nuget.org/packages/Du.AutoMapper.Collection/11.0.1) | `11.0.1`，由适配器的精确依赖传递引入 |
| 其余被引用的 Du 框架包 | `10.5.1`，沿用 R4 公开包 |

准备 Bash、Python 3、curl、tar、Go 版 `sqlcmd` 以及 .NET SDK `10.0.404`。该 SDK 包含 .NET 和 ASP.NET Core `10.0.15` 共享运行时。准备独立的 SQL Server 测试实例，以及有权创建数据库、执行模板迁移和访问新库的 SQL 登录。在终端启动 `bash`，并在同一会话中依次执行命令。Host 使用环回端口 `5008`，占用时将下文的 `host_port` 改为其他空闲端口。[.NET 10 下载](https://dotnet.microsoft.com/en-us/download/dotnet/10.0) · [sqlcmd 安装](https://learn.microsoft.com/sql/tools/sqlcmd/sqlcmd-download-install)

## 取得模板并固定引用

```bash
set -euo pipefail
work="$(mktemp -d "${TMPDIR:-/tmp}/du-r5-install.XXXXXXXX")"
printf '工作目录 %s\n' "$work"
template=2e9536872673a7ff1986a19e798c51684d16afe5
cd "$work"
curl --fail --silent --show-error --location --retry 2 \
  "https://codeload.github.com/dusdong/module-zero-core-template/tar.gz/$template" \
  -o template.tar.gz
tar -xzf template.tar.gz
mv "module-zero-core-template-$template" template

cat > global.json <<'EOF'
{"sdk":{"version":"10.0.404","rollForward":"disable"}}
EOF
test "$(dotnet --version)" = 10.0.404
dotnet --list-runtimes

cd template/aspnet-core
python3 - <<'PY'
from pathlib import Path

prefix = "AbpCompanyName.AbpProjectName"
framework_refs = {
    "Core": ("Abp.ZeroCore.EntityFrameworkCore", "Abp.AutoMapper"),
    "Web.Core": ("Abp.AspNetCore", "Abp.ZeroCore", "Abp.AspNetCore.SignalR"),
    "Web.Host": ("Abp.Castle.Log4Net",),
    "Migrator": ("Abp.Castle.Log4Net",),
}
microsoft_refs = {
    "EntityFrameworkCore": ("Microsoft.EntityFrameworkCore.SqlServer",
                            "Microsoft.EntityFrameworkCore.Design",
                            "Microsoft.EntityFrameworkCore.Tools"),
    "Web.Core": ("Microsoft.AspNetCore.Authentication.JwtBearer",),
    "Web.Host": ("Microsoft.EntityFrameworkCore.Design",),
}

def replace_once(text, old, new, path):
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one {old}")
    return text.replace(old, new)

for name in ("Core", "Application", "EntityFrameworkCore", "Web.Core", "Web.Host", "Migrator"):
    project = f"{prefix}.{name}"
    path = Path("src") / project / f"{project}.csproj"
    text = replace_once(path.read_text(encoding="utf-8"), "<TargetFramework>net9.0</TargetFramework>",
                        "<TargetFramework>net10.0</TargetFramework>", path)
    for package in framework_refs.get(name, ()):
        version = "10.5.2" if package == "Abp.AutoMapper" else "10.5.1"
        text = replace_once(text, f'Include="{package}" Version="10.2.0"',
                            f'Include="Du.{package}" Version="[{version}]"', path)
    for package in microsoft_refs.get(name, ()):
        text = replace_once(text, f'Include="{package}" Version="9.0.5"',
                            f'Include="{package}" Version="10.0.15"', path)
    path.write_text(text, encoding="utf-8")
PY
```

Core 直接引用 `Du.Abp.AutoMapper [10.5.2]` 和 `Du.Abp.ZeroCore.EntityFrameworkCore [10.5.1]`。示例中其余直接引用的 Du 包也精确固定为 `[10.5.1]`。模板代码继续使用 `Abp` 命名空间。

## 仅从 nuget.org 还原并构建

从上一节结束的 `template/aspnet-core` 目录继续。两个入口分别使用本次新建的空缓存。显式传入独立 NuGet 配置，避免读取模板自带的包源配置。

```bash
cat > "$work/NuGet.Config" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <fallbackPackageFolders><clear /></fallbackPackageFolders>
</configuration>
EOF

prefix=AbpCompanyName.AbpProjectName
for entry in Migrator Web.Host; do
  cache="$work/nuget-$entry"
  mkdir "$cache"
  mkdir "$cache"/{packages,http,plugins,scratch}
  export NUGET_PACKAGES="$cache/packages" NUGET_HTTP_CACHE_PATH="$cache/http"
  export NUGET_PLUGINS_CACHE_PATH="$cache/plugins" NUGET_SCRATCH="$cache/scratch"
  project="src/$prefix.$entry/$prefix.$entry.csproj"
  dotnet restore "$project" --configfile "$work/NuGet.Config" \
    --source https://api.nuget.org/v3/index.json --packages "$NUGET_PACKAGES" \
    --no-http-cache --force --disable-build-servers -p:Configuration=Release \
    -p:RestoreAdditionalProjectSources= -p:RestoreFallbackFolders= \
    -p:RestoreAdditionalProjectFallbackFolders= -p:DisableImplicitNuGetFallbackFolder=true
  dotnet build "$project" --configuration Release --no-restore --disable-build-servers
  cp "src/$prefix.$entry/obj/project.assets.json" "$cache/project.assets.json"
done
```

检查两个入口的 `obj/project.assets.json` 和 Release 输出。这里的包图和 DLL 检查确认还原版本与可供加载的文件。Collection 由映射功能按需使用，Migrator 中的引擎和适配器也属于按需资产。本示例的迁移和 Swagger 请求只验证这两个入口的启动与运行路径。

```bash
python3 - "$prefix" <<'PY'
import json
import sys
from pathlib import Path

expected = {
    "Du.Abp.AutoMapper": ("10.5.2", "Abp.AutoMapper.dll"),
    "Du.AutoMapper": ("14.0.1", "AutoMapper.dll"),
    "Du.AutoMapper.Collection": ("11.0.1", "AutoMapper.Collection.dll"),
}
for entry in ("Migrator", "Web.Host"):
    project = Path("src") / f"{sys.argv[1]}.{entry}"
    graph = json.loads((project / "obj/project.assets.json").read_text(encoding="utf-8"))
    resolved = graph["targets"]["net10.0"]
    for package, (version, dll) in expected.items():
        matches = [key for key in resolved if key.split("/", 1)[0].casefold() == package.casefold()]
        if matches != [f"{package}/{version}"]:
            raise SystemExit(f"{entry}: expected {package}/{version}, found {matches}")
        output = project / "bin/Release/net10.0" / dll
        if not output.is_file():
            raise SystemExit(f"{entry}: missing {output}")
        print(f"{entry}: {matches[0]} -> {dll}")
PY
```

## 创建空库并验证迁移和 HTTP

输入专用 SQL Server 的地址（如 `127.0.0.1,1433`）、SQL 登录和密码。密码输入时隐藏。本次连接信任该测试实例的证书，仅用于隔离测试。脚本每次生成新的库名，创建成功后先确认用户表数为零，随后运行 Migrator。

```bash
(
  read -r -p 'SQL Server: ' sql_server
  read -r -p 'SQL login: ' sql_login
  read -r -s -p 'SQL password: ' SQLCMDPASSWORD
  printf '\n'
  export SQLCMDPASSWORD
  sql() { sqlcmd -b -C -W -S "$sql_server" -U "$sql_login" "$@"; }

  db="DuAbpR5Smoke_$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
  sql -d master -Q "CREATE DATABASE [$db]"
  sql -d "$db" -Q "
  SET NOCOUNT ON;
  IF EXISTS (SELECT 1 FROM sys.tables WHERE is_ms_shipped = 0)
    THROW 50000, 'Expected an empty test database', 1;
  SELECT DB_NAME() AS DatabaseName, COUNT(*) AS UserTableCount FROM sys.tables WHERE is_ms_shipped = 0;
  " | tee "$work/sql-before.txt"

  export ConnectionStrings__Default="Server=\"${sql_server//\"/\"\"}\";Database=$db;User ID=\"${sql_login//\"/\"\"}\";Password=\"${SQLCMDPASSWORD//\"/\"\"}\";Encrypt=True;TrustServerCertificate=True"
  export ASPNETCORE_ENVIRONMENT=Development DOTNET_ENVIRONMENT=Development
  (
    cd "src/$prefix.Migrator/bin/Release/net10.0"
    exec dotnet "$prefix.Migrator.dll" -q
  ) | tee "$work/migrator.log"
  printf 'Migrator exit 0\n'

  sql -d "$db" -Q "
  SET NOCOUNT ON;
  IF OBJECT_ID(N'dbo.__EFMigrationsHistory', N'U') IS NULL
    THROW 50001, 'Missing EF migration history', 1;
  IF NOT EXISTS (
    SELECT 1 FROM dbo.__EFMigrationsHistory WHERE MigrationId = N'20170424115119_Initial_Migrations'
  )
    THROW 50002, 'Missing template migration', 1;
  IF (SELECT COUNT(*) FROM dbo.__EFMigrationsHistory) <> 30
    THROW 50003, 'Unexpected template migration count', 1;
  SELECT DB_NAME() AS DatabaseName, COUNT(*) AS MigrationCount FROM dbo.__EFMigrationsHistory;
  " | tee "$work/sql-after.txt"

  host_port=5008
  base="http://127.0.0.1:$host_port"
  cd "src/$prefix.Web.Host/bin/Release/net10.0"
  export Kestrel__Endpoints__Http__Url="$base"
  export App__ServerRootAddress="$base/"
  dotnet "$prefix.Web.Host.dll" > "$work/host.log" 2>&1 &
  pid=$!
  printf 'Web.Host PID %s\n' "$pid"
  trap 'kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT

  status="$(curl --noproxy '*' --fail --silent --show-error --retry 30 --retry-connrefused \
    --retry-delay 1 --max-time 5 --retry-max-time 45 \
    -o "$work/swagger.json" -w '%{http_code}' "$base/swagger/v1/swagger.json")"
  kill -0 "$pid"
  grep -F "Now listening on: $base" "$work/host.log"
  test "$status" = 200
  python3 - "$work/swagger.json" <<'PY'
import json
import sys
from pathlib import Path

document = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if not document["openapi"].startswith("3.") or document["info"]["version"] != "v1":
    raise SystemExit("Unexpected Swagger document")
print("HTTP 200, Swagger v1")
PY
)
```

检查 `Migrator exit 0`、SQL 返回的新库名和迁移条数，以及 `HTTP 200, Swagger v1`。固定模板的迁移历史应有 30 条记录。命令结束时会关闭此次启动的 Web.Host，保留测试库及工作目录中的包图、日志和 Swagger 响应。

<a name="应用视图保护单包安装草案"></a>

## 应用视图保护单包安装

公开版 `v10.5.3` 在 R5 映射组合上替换 [Du.Abp.AspNetCore 10.5.2](https://www.nuget.org/packages/Du.Abp.AspNetCore/10.5.2)，其余十二包按原版本解析。以下流程使用公开签后包。独立消费者从空库执行了固定指南，Migrator 退出 0、库内有 30 条迁移记录、Swagger 返回 HTTP 200。[发行说明](https://github.com/dusdong/du.aspnetboilerplate/releases/tag/v10.5.3) · [公开校验附件](https://github.com/dusdong/du.aspnetboilerplate/releases/download/v10.5.3/R5-APP-VIEW-PACKAGE-CHECKSUMS.json) · [实跑的固定指南](https://github.com/dusdong/du.aspnetboilerplate/blob/791a6d46ff82c5de304ff132a396f456f82fd998/docs/maintenance/r5-public-install.md#应用视图保护单包安装草案)

按页首要求准备工具与独立 SQL Server 测试实例。先执行[取得模板并固定引用](#取得模板并固定引用)，完成 `net10.0` 引用转换。在首次还原前，从 `template/aspnet-core` 目录执行以下替换。

```bash
python3 - <<'PYTHON'
from pathlib import Path

project = Path("src/AbpCompanyName.AbpProjectName.Web.Core/AbpCompanyName.AbpProjectName.Web.Core.csproj")
text = project.read_text(encoding="utf-8")
original = 'Include="Du.Abp.AspNetCore" Version="[10.5.1]"'
if text.count(original) != 1:
    raise SystemExit("Web.Core 中预期有一处 R5 基线引用")
project.write_text(text.replace(original, 'Include="Du.Abp.AspNetCore" Version="[10.5.2]"'), encoding="utf-8")
PYTHON
```

只执行[仅从 nuget.org 还原并构建](#仅从-nugetorg-还原并构建)中的第一个命令块。随后直接运行本节的签后检查。命令按精确包 ID 和版本从 nuget.org 的匿名下载接口另取签后归档并验签，用这些下载字节校验两个独立缓存、所选 DLL 与 Release 输出。保留 `$work/nuget-reference` 和检查记录。用 `v10.5.3` 的公开校验附件复核记录里的各包签后下载摘要和主包的 `net10.0` DLL 摘要。

```bash
python3 - "$work" "$prefix" 10.5.2 <<'PY' | tee "$work/app-view-package-assets.txt"
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen
from zipfile import ZipFile

work, prefix, app_view_version = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
public = "https://api.nuget.org/v3/index.json"
config = work / "NuGet.Config"
reference = work / "nuget-reference"
reference.mkdir(exist_ok=True)
downloads = {}
mapping = {"Du.Abp.AutoMapper": "10.5.2", "Du.AutoMapper": "14.0.1", "Du.AutoMapper.Collection": "11.0.1"}
core = ("Du.Abp", "Du.Abp.Castle.Log4Net", "Du.Abp.EntityFramework.Common", "Du.Abp.EntityFrameworkCore",
        "Du.Abp.Zero.Common", "Du.Abp.ZeroCore", "Du.Abp.ZeroCore.EntityFrameworkCore")
web = {"Du.Abp.AspNetCore": app_view_version, "Du.Abp.AspNetCore.SignalR": "10.5.1", "Du.Abp.Web.Common": "10.5.1"}

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def public_archive(name, version):
    filename = f"{name}.{version}.nupkg"
    if filename not in downloads:
        url = f"https://www.nuget.org/api/v2/package/{name}/{version}"
        with urlopen(url, timeout=60) as response:
            actual = urlsplit(response.geturl())
            if (response.status != 200 or actual.scheme != "https" or
                    actual.hostname != "globalcdn.nuget.org" or actual.path != f"/packages/{filename}"):
                raise SystemExit(f"Unexpected archive response for {name}/{version}")
            payload = response.read()
        archive = reference / filename
        archive.write_bytes(payload)
        downloads[filename] = (archive, sha256(payload).hexdigest())
    return downloads[filename]

for entry in ("Migrator", "Web.Host"):
    cache = work / f"nuget-{entry}"
    packages = cache / "packages"
    graph = json.loads((cache / "project.assets.json").read_text())
    restore = graph["project"]["restore"]
    if (set(restore["sources"]) != {public} or {Path(path).resolve() for path in graph["packageFolders"]} != {packages}
            or Path(restore["packagesPath"]).resolve() != packages or restore.get("fallbackFolders")
            or [Path(path).resolve() for path in restore["configFilePaths"]] != [config]):
        raise SystemExit(f"{entry}: unexpected config, package sources or folders")
    output = Path("src") / f"{prefix}.{entry}" / "bin/Release/net10.0"
    nodes = {key: row for key, row in graph["targets"]["net10.0"].items() if row["type"] == "package"
             and key.split("/")[0].casefold().startswith(("du.", "abp", "automapper"))}
    expected = dict.fromkeys(core, "10.5.1") | mapping
    if entry == "Web.Host":
        expected.update(web)
    elif any(list(output.rglob(name.removeprefix("Du.") + ".dll")) for name in web):
        raise SystemExit("Migrator: unexpected Web assembly")
    if set(nodes) != {f"{name}/{version}" for name, version in expected.items()}:
        raise SystemExit(f"{entry}: unexpected maintenance packages: {sorted(nodes)}")
    for key, row in sorted(nodes.items()):
        name, version = key.lower().split("/")
        package = packages / graph["libraries"][key]["path"]
        metadata = json.loads((package / ".nupkg.metadata").read_text())
        compile_asset, = row["compile"]
        runtime_asset, = row["runtime"]
        if metadata["source"] != public or compile_asset != runtime_asset:
            raise SystemExit(f"{entry}: unexpected source or assets for {key}")
        archive, public_sha = public_archive(name, version)
        if digest(package / archive.name) != public_sha:
            raise SystemExit(f"{entry}: cached archive differs from nuget.org for {key}")
        with ZipFile(archive) as signed:
            asset_sha = sha256(signed.read(runtime_asset)).hexdigest()
        dll = digest(output / Path(runtime_asset).name)
        if dll != asset_sha or digest(package / runtime_asset) != asset_sha:
            raise SystemExit(f"{entry}: different cached asset or Release output for {key}")
        if name == "du.abp.aspnetcore" and runtime_asset != "lib/net10.0/Abp.AspNetCore.dll":
            raise SystemExit(f"{entry}: unexpected TFM for {key}")
        print(entry, key, metadata["source"], public_sha, runtime_asset, dll, flush=True)

subprocess.run(["dotnet", "nuget", "verify", "--configfile", str(config),
                *(str(archive) for archive, _ in downloads.values())], check=True)
PY
```

继续[创建空库并验证迁移和 HTTP](#创建空库并验证迁移和-http)，登记 Migrator 退出 0、30 条迁移历史及 Swagger HTTP 200。需验证旧 AngularJS 正常视图时，按宿主的实际运行配置检查受控启用及其允许目录。[应用视图保护配置](r5-app-view-protection.md) · [公开发行验收规则](../../openspec/specs/public-package-release/spec.md)

## Webhook 出站保护安装草案

此节用于待发的 `v10.5.4`。在八个新主包可以从 nuget.org 匿名下载并成功验签前，新装继续用本页的 [v10.5.3 安装流程](#应用视图保护单包安装)。此节的版本和操作待独立新装验收。

### 固定模板及引用

使用本页的 [固定模板取得命令](#取得模板并固定引用)，将模板固定在 `2e9536872673a7ff1986a19e798c51684d16afe5`。新装使用 `net10.0`。运行该节后，在首次还原前将以下四个项目的七处维护包直接引用改为精确 `[10.5.4]`。存量项目应修改对应的引用和实际生效的中央版本声明。

```bash
python3 - <<'PY'
import re
from pathlib import Path

prefix = "AbpCompanyName.AbpProjectName"
refs = {
    "Core": ("ZeroCore.EntityFrameworkCore", "AutoMapper"),
    "Web.Core": ("AspNetCore", "ZeroCore", "AspNetCore.SignalR"),
    "Web.Host": ("Castle.Log4Net",),
    "Migrator": ("Castle.Log4Net",),
}
for entry, names in refs.items():
    project = Path("src") / f"{prefix}.{entry}" / f"{prefix}.{entry}.csproj"
    source = project.read_text()
    for suffix in names:
        previous = "10.5.2" if suffix == "AutoMapper" else "10.5.1"
        pattern = re.escape(f'Include="Du.Abp.{suffix}" Version="[{previous}]"')
        source, changed = re.subn(pattern, f'Include="Du.Abp.{suffix}" Version="[10.5.4]"', source)
        if changed != 1:
            raise SystemExit(f"{project}: unexpected template reference for Du.Abp.{suffix}")
    project.write_text(source)
PY
```

最小消费者可按使用的 API 精确引用 `Du.Abp [10.5.4]`、`Du.Abp.AspNetCore [10.5.4]` 或两者。ASP.NET Core 包在 `net9.0` 和 `net10.0` 均要求精确的核心版本。实际读取各发布目标的 `obj/project.assets.json`，确认对应的核心版本、依赖边和选用的 DLL。两代均使用各自运行时。既有项目从旧的公开组合升级时，核对旧直接引用和两个目标的生效版本。

- `NU1605` 常见于项目仍直接精确引用 `Du.Abp [10.5.1]`。还原即使允许警告并退出 0，资产图仍可能留在旧核心。核对入口的 `deps.json`、`bin/Release/<TFM>/Abp.dll` 和进程内读取的该程序集路径与 SHA-256。实际仍加载旧 DLL 时，修改限制核心版本的引用后重新还原、构建并重启进程。
- `NU1608` 常见于旧 `Du.Abp.AutoMapper [10.5.2]` 对旧核心的精确依赖。将受影响的适配器与核心一起升级到 `[10.5.4]`。
- `NU1107` 可由旧 `Du.Abp.Castle.Log4Net [10.5.1]` 与新版 ASP.NET Core 对核心的不同精确约束引起。根据实际依赖路径将日志适配器和对应的框架包升级到 `[10.5.4]`。
- 启用中央包管理时，更新实际生效的 `Directory.Packages.props` 中受影响的 `PackageVersion`，例如 `<PackageVersion Include="Du.Abp" Version="[10.5.4]" />`。项目文件中的 `PackageReference` 保持无 `Version`。检查嵌套的中央文件、导入以及显式的 `VersionOverride`，重新核对两个目标的还原图和进程 DLL。

### 冷还原、签后对账与新库检查

只执行 [仅从 nuget.org 还原并构建](#仅从-nugetorg-还原并构建) 的第一个命令块，然后在同一目录运行下列检查。本命令通过匿名 NuGet 源取各精确版本的包和仓库签名证书，可以在 GitHub Release 附件公开前运行。验签记录中保存两个独立冷缓存的精确归档和所选 DLL 摘要。

```bash
python3 - "$work" "$prefix" <<'PY' | tee "$work/webhook-package-assets.jsonl"
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

work, prefix = Path(sys.argv[1]).resolve(), sys.argv[2]
source = "https://api.nuget.org/v3/index.json"
signature_index = "https://api.nuget.org/v3-index/repository-signatures/5.0.0/index.json"
main = ("Abp", "Abp.AspNetCore", "Abp.AspNetCore.SignalR", "Abp.AutoMapper", "Abp.Castle.Log4Net",
        "Abp.Zero.Common", "Abp.ZeroCore", "Abp.ZeroCore.EntityFrameworkCore")
carried = {"Abp.EntityFramework.Common": "10.5.1", "Abp.EntityFrameworkCore": "10.5.1",
           "Abp.Web.Common": "10.5.1", "AutoMapper": "14.0.1", "AutoMapper.Collection": "11.0.1"}
web = {"Abp.AspNetCore", "Abp.AspNetCore.SignalR", "Abp.Web.Common"}
rules = dict.fromkeys(main, "10.5.4") | carried
official = work / "webhook-signed"
official.mkdir()
verify_config = ET.parse(work / "NuGet.Config")
trusted = ET.SubElement(verify_config.getroot(), "trustedSigners")
repository = ET.SubElement(trusted, "repository", name="nuget.org", serviceIndex=source)
with urlopen(signature_index, timeout=45) as response:
    upstream = urlsplit(response.geturl())
    assert response.status == 200 and upstream.scheme == "https"
    assert upstream.hostname in {"api.nuget.org", "nuget.azure.cn"}
    index = json.load(response)
    assert index["allRepositorySigned"] is True
    for row in index["signingCertificates"]:
        fingerprint = row["fingerprints"]["2.16.840.1.101.3.4.2.1"]
        assert len(bytes.fromhex(fingerprint)) == 32
        ET.SubElement(repository, "certificate", fingerprint=fingerprint, hashAlgorithm="SHA256",
                      allowUntrustedRoot="false")
verification = official / "NuGet.Config"
verify_config.write(verification, encoding="utf-8")

for entry in ("Migrator", "Web.Host"):
    scratch = work / f"nuget-{entry}"
    cache = scratch / "packages"
    graph = json.loads((scratch / "project.assets.json").read_text())
    restore = graph["project"]["restore"]
    assert set(restore["sources"]) == {source} and {Path(path).resolve() for path in graph["packageFolders"]} == {cache}
    assert [Path(item).resolve() for item in restore["configFilePaths"]] == [work / "NuGet.Config"]
    outputs = Path("src") / f"{prefix}.{entry}" / "bin/Release/net10.0"
    planned = {f"Du.{name}/{version}" for name, version in rules.items() if entry == "Web.Host" or name not in web}
    nodes = {key: value for key, value in graph["targets"]["net10.0"].items() if value["type"] == "package"
             and key.split("/")[0].startswith(("Abp", "Du.", "AutoMapper"))}
    assert nodes.keys() == planned, (entry, sorted(nodes))
    if entry == "Migrator":
        assert not any((outputs / f"{name}.dll").exists() for name in web)
    for key, node in sorted(nodes.items()):
        name, version = key.lower().split("/")
        filename = f"{name}.{version}.nupkg"
        path = official / filename
        if not path.exists():
            with urlopen(f"https://www.nuget.org/api/v2/package/{name}/{version}", timeout=60) as response:
                url = urlsplit(response.geturl())
                assert response.status == 200 and url.scheme == "https" and url.hostname == "globalcdn.nuget.org"
                assert url.path.lower() == f"/packages/{filename}"
                path.write_bytes(response.read())
            command = ["dotnet", "nuget", "verify", str(path), "--verbosity", "detailed", "--configfile", str(verification)]
            result = subprocess.run(command, check=True, capture_output=True, text=True,
                                    env=os.environ | {"DOTNET_CLI_UI_LANGUAGE": "en-US"})
            (official / f"{filename}.verify.log").write_text(result.stdout + result.stderr)
            assert "Signature type: Repository" in result.stdout and f"Service index: {source}" in result.stdout
        package = cache / graph["libraries"][key]["path"]
        record = json.loads((package / ".nupkg.metadata").read_text())
        assert record["source"] == source and (package / filename).read_bytes() == path.read_bytes()
        digest = sha256(path.read_bytes()).hexdigest()
        with ZipFile(path) as archive:
            compile_asset, = node["compile"]
            runtime_asset, = node["runtime"]
            assert compile_asset == runtime_asset
            dll = archive.read(runtime_asset)
            assert (package / runtime_asset).read_bytes() == dll == (outputs / Path(runtime_asset).name).read_bytes()
        print(json.dumps({"entry": entry, "package": key, "archiveSha256": digest,
                          "dll": runtime_asset, "dllSha256": sha256(dll).hexdigest()}))
PY
```

继续 [创建空库并验证迁移和 HTTP](#创建空库并验证迁移和-http)，保留 Migrator 退出 0、30 条迁移历史、Host PID 和 Swagger HTTP 200 的记录。两代应用支持范围以最终发行证据为准。当前准备覆盖的是固定模板、SQL Server、两代宿主、迁移器及代表性通知路径。

### 存量接续和受保护回退

在切换 `net9.0` 至 `net10.0` 之前，保留旧引用和实际解析图，将备份在独立库恢复并确认可读。升级使用同一业务库，检查迁移历史、实际连接、租户登录、授权查询以及迁移前后业务和通知记录。回退到 `v10.5.3` 时使用该版已验签的旧包组合，先确认宿主视图保护和独立出站控制均已生效，再放行测试业务。按允许端与拒绝端分别核对计数、原始签名、发送尝试和任务结果。自定义 HTTP 客户端、代理或独立出口的配置和回退责任由应用与出口的维护者共同确认。 [v10.5.3 安装与签后证据](#应用视图保护单包安装) · [定制传输和回退边界](r5-webhook-stable-handoff.md#定制客户端代理与内网订阅)
