# 复跑 SimpleTaskSystem 的 R5 同库迁移与恢复

在独立工作目录使用 Bash、Docker、Python 3、jq、curl、OpenSSL 和 .NET SDK `10.0.404`。安装所测的 .NET 与 ASP.NET Core 共享运行时。本轮是 macOS ARM64、源 `9.0.10`、目标 `10.0.15` 和 SQL Server Developer 2022。自建复跑使用合成业务，按本轮生成的端口、库名与备份读数记录结果。按使用当天的支持政策选择部署版本。[现场回执](r5-site-runtime-migration.md) · [微软支持策略](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)

## 离线核验

使用已取得的主仓普通克隆，在根目录断网执行。默认核验和定向回归使用 Python 标准库及仓内的签后包登记、脱敏回执和补充清单。核验器先读取 `SHA256SUMS` 校验原回执、补丁、补充清单和自身的摘要，再对四入口、六进程实载、独立 SQL 库身份、29 条迁移、两代业务和恢复写入执行语义核验。[校验清单](r5-site-runtime-evidence/SHA256SUMS) · [补充清单](r5-site-runtime-evidence/receipt-supplement.json)

```bash
evidence="$PWD/docs/maintenance/r5-site-runtime-evidence"
(cd "$evidence" && shasum -a 256 -c SHA256SUMS)
python3 -E -S -B "$evidence/verify.py"
python3 -I -B -m unittest discover -s eng/tests -p 'test_verify_r5_site_runtime.py' -v
```

核对源码时，在下节使用独立 Samples 克隆。若本机已有包含两个固定提交的 Samples 仓库，可把克隆命令的来源替换为该本地仓库路径，保持断网。两次 `--sample-source` 应各输出 252 份文件和相同的 `sourceFileIndexSha256`。定向回归还验证通用资产与 unix 成员字节相同时，仍能按选中的 unix 路径及发布摘要通过核验。[固定源码](#固定源码) · [逐项复算结果](r5-site-runtime-migration.md#普通克隆核对)

修复前的复审副本只删除目标 Host 的整个 `provider` 对象，退出 `1` 并抛出 `KeyError: 'provider'`。候选断网复跑中，整段缺失明确报告 `processes.target-host.provider`，单项缺包继续报告该字段和包键，目标 Migrator 串库继续报告 `sql.targetMigrator.identity.databaseGuid`。三个独立副本经语义核验各退出 `1`，默认回执及两条固定源码路径各退出 `0`，五项定向回归通过。[复审任务](../../openspec/changes/archive/2026-12-07-verify-r5-samples-receipt-and-advisories/tasks.md#4-复审后续) · [定向回归](../../eng/tests/test_verify_r5_site_runtime.py)

## 固定源码

以下命令从主仓根目录开始，在同一 Bash 会话中执行各节。工作目录选在可由本地 Docker 读取的位置。凭据文件用 0600 权限，开启执行跟踪之前先退出本会话。

```bash
set -euo pipefail
set +x
umask 077
root=$PWD
evidence="$root/docs/maintenance/r5-site-runtime-evidence"
(cd "$evidence" && shasum -a 256 -c SHA256SUMS)
work=$(mktemp -d)
git clone https://github.com/dusdong/aspnetboilerplate-samples.git "$work/samples"
git -C "$work/samples" switch --detach 19de4d9f0c2caaeb69af31a52fe3633d37750c15
python3 -E -S -B "$evidence/verify.py" --sample-source "$work/samples"
```

在需要复核现场源码的形成过程时，可在干净的 Samples 克隆用下面命令切到原基点并应用归档的构建补丁。两条路径验读同一个 252 份输入文件的清单摘要。

```bash
base=$(jq -r .input.samplesCommit "$evidence/receipt.json")
git -C "$work/samples" switch --detach "$base"
git -C "$work/samples" apply --check "$evidence/samples-build-input.patch"
git -C "$work/samples" apply "$evidence/samples-build-input.patch"
python3 -E -S -B "$evidence/verify.py" --sample-source "$work/samples"
```

## 构建四入口

上述任一源码路径核验通过后，在同一会话继续。

```bash
(cd "$work" && dotnet new globaljson --sdk-version 10.0.404 --roll-forward disable)
cat > "$work/NuGet.Config" <<'XML'
<configuration>
  <packageSources><clear /><add key="nuget.org" value="https://api.nuget.org/v3/index.json" /></packageSources>
  <fallbackPackageFolders><clear /></fallbackPackageFolders>
</configuration>
XML
unset R5Sample R5SampleNet9 ObserveTaskAudit
for tfm in net9.0 net10.0; do
  for role in Migrator Web.Host; do
    dest="$work/$tfm-$role"
    entry="SimpleTaskSystem.$role"
    mkdir "$dest"
    cp -a "$work/samples/SimpleTaskSystem/aspnet-core/src" "$dest/"
    (
      cd "$dest"
      export NUGET_PACKAGES="$dest/packages" NUGET_HTTP_CACHE_PATH="$dest/http"
      export NUGET_PLUGINS_CACHE_PATH="$dest/plugins" NUGET_SCRATCH="$dest/scratch"
      flags=(-p:R5Sample=true)
      if [ "$tfm" = net9.0 ]; then flags+=(-p:R5SampleNet9=true); fi
      project="src/$entry/$entry.csproj"
      test "$(dotnet --version)" = 10.0.404
      dotnet restore "$project" "${flags[@]}" --configfile "$work/NuGet.Config" --no-http-cache
      dotnet build "$project" "${flags[@]}" -c Release --no-restore
      dotnet publish "$project" "${flags[@]}" -c Release --no-build --no-restore --self-contained false -o publish
    )
  done
done
mkdir "$work/observer"
cp "$root"/eng/r3-template-observer/*.cs "$root/eng/r3-template-observer/Observer.csproj" "$work/observer/"
(cd "$work/observer" && dotnet build -c Release)
hook="$work/observer/bin/Release/net9.0/Observer.dll"
test -f "$hook"
```

保存各入口的 `obj/project.assets.json`、发布目录中的 `.deps.json`、`.runtimeconfig.json` 和 DLL 摘要。常规观察器可采集实际程序集、迁移连接和带标记的用户关键词查询。观察器对数据库的命令关联使用服务器名、数据库名和 SQL 会话号。另用下面的独立 SQL 读回对应库 ID、GUID 并对账。本轮原件的观测探针同时从该命令连接读取数据库 ID 和 GUID。[仓内观察器](../../eng/r3-template-observer/StartupHook.cs) · [公开签后包](r5-webhook-public-evidence/README.md)

## 新建隔离实例并启动指定入口

下面生成私有凭据、容器名、卷名、四个数据库名和本机环回端口。先等 SQL 就绪，在空实例运行。所有 SQL 命令通过刚创建的完整容器 ID 进入该实例。保留该终端变量或另行记录本轮非秘密标识。

```bash
runid=$(openssl rand -hex 5)
name="sts-r5-$runid"
volume="$name-data"
seed="sts_${runid}_seed"
candidate="sts_${runid}_candidate"
pre="sts_${runid}_pre"
post="sts_${runid}_post"
old_key="r5site$runid"
new_key="r5upgrade$runid"
printf 'Sts!%s\n' "$(openssl rand -hex 22)" > "$work/sql.secret"
printf 'Sts!%s' "$(openssl rand -hex 12)" > "$work/admin.secret"
printf 'Sts!%s' "$(openssl rand -hex 12)" > "$work/fixture.secret"
openssl rand -hex 32 > "$work/jwt.secret"
docker volume create --label "du.r5.samples.site=$runid" "$volume"
cid=$(docker run -d --platform linux/amd64 --name "$name" --label "du.r5.samples.site=$runid" \
  --mount "type=volume,source=$volume,target=/var/opt/mssql" \
  --mount "type=bind,source=$work/sql.secret,target=/run/secrets/sts-sa,readonly" \
  --user 0:0 -p 127.0.0.1::1433 -e ACCEPT_EULA=Y -e MSSQL_PID=Developer --entrypoint /bin/bash \
  mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c \
  -c 'export MSSQL_SA_PASSWORD="$(cat /run/secrets/sts-sa)"; exec runuser --preserve-environment -u mssql -- /opt/mssql/bin/launch_sqlservr.sh /opt/mssql/bin/sqlservr')
assert_owner() {
  test "$(docker inspect -f '{{.Id}} {{index .Config.Labels "du.r5.samples.site"}}' "$cid")" = "$cid $runid" &&
  test "$(docker volume inspect -f '{{index .Labels "du.r5.samples.site"}}' "$volume")" = "$runid" &&
  test "$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/opt/mssql"}}{{.Name}}{{end}}{{end}}' "$cid")" = "$volume"
}
sql() {
  assert_owner || return 2
  docker exec -i --user 0:0 "$cid" bash -c \
    'export SQLCMDPASSWORD="$(cat /run/secrets/sts-sa)"; exec /opt/mssql-tools18/bin/sqlcmd -S 127.0.0.1 -U sa -C -b -l 4 "$@"' -- "$@"
}
listen=$(docker port "$cid" 1433/tcp)
[[ $listen =~ ^127\.0\.0\.1:[0-9]+$ ]]
sql_port=${listen##*:}
ready=
for attempt in $(seq 1 75); do
  if sql -d master -Q 'SELECT 1;' >/dev/null 2>&1; then ready=1; break; fi
  sleep 1
done
test "$ready" = 1
sql -d master -Q "IF EXISTS(SELECT 1 FROM sys.databases WHERE database_id>4) THROW 51000,'Expected a new instance',1; CREATE DATABASE [$seed];"
```

在隔离目录按下面的函数启动。Host 端口从本机环回自动取得。Host 以后台进程运行时记录其 PID，并在结束这个阶段后用 `kill -TERM "$host_pid"` 和 `wait "$host_pid"` 收回应用。每个 Host 用新会话认证，目标 Host 与源端采用相同业务参数。

```bash
port() { python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'; }
origin="http://127.0.0.1:$(port)"
launch() {
  test "$BASH_SUBSHELL" -gt 0 || return 2
  local tfm=$1 role=$2 db=$3 label=$4 marker=${5:-} keyword=${6:-}
  assert_owner
  case "$db" in "$seed"|"$candidate"|"$pre"|"$post") ;; *) exit 2 ;; esac
  cd "$work/$tfm-$role/publish"
  export ConnectionStrings__Default="Server=127.0.0.1,$sql_port;Initial Catalog=$db;User ID=sa;Password=$(cat "$work/sql.secret");Encrypt=True;TrustServerCertificate=True"
  export ASPNETCORE_ENVIRONMENT=Production DOTNET_ENVIRONMENT=Production
  export Authentication__JwtBearer__SecurityKey="$(cat "$work/jwt.secret")"
  export Authentication__IdentitySession__IsEnabled=false
  export COREHOST_TRACE=1 COREHOST_TRACEFILE="$work/$label.framework.log"
  export DOTNET_HOST_TRACE=1 DOTNET_HOST_TRACEFILE="$work/$label.framework.log"
  export DOTNET_STARTUP_HOOKS="$hook"
  export R3_TEMPLATE_OBSERVER_ASSEMBLIES="$work/$label.loaded.json"
  if [ "$role" = Migrator ]; then
    export R3_TEMPLATE_OBSERVER_MODE=migrator R3_TEMPLATE_OBSERVER_EVIDENCE="$work/$label.sql.jsonl"
    exec dotnet SimpleTaskSystem.Migrator.dll -q
  fi
  export Kestrel__Endpoints__Http__Url="$host" App__CorsOrigins="$origin"
  export App__ServerRootAddress="$host/" App__ClientRootAddress="$origin/"
  export R3_TEMPLATE_OBSERVER_MODE=host R3_TEMPLATE_OBSERVER_EVIDENCE="$work/$label.loaded.json"
  export R3_TEMPLATE_OBSERVER_REQUESTS="$work/$label.sql.jsonl"
  export R3_TEMPLATE_OBSERVER_REQUEST_ID="$marker" R3_TEMPLATE_OBSERVER_KEYWORD="$keyword"
  exec dotnet SimpleTaskSystem.Web.Host.dll
}
(launch net9.0 Migrator "$seed" seed-migrator)
```

在首次认证前轮换当前专用库的两个种子管理员密码。以下值只流经权限受限的文件和管道。Python 按 ASP.NET Core Identity V3 序列化本轮的随机种子口令。

```bash
python3 - "$work/admin.secret" <<'PY' | sql -d "$seed"
import base64, hashlib, pathlib, secrets, struct, sys
def hash_password(password):
    salt = secrets.token_bytes(16)
    subkey = hashlib.pbkdf2_hmac("sha512", password, salt, 100_000, 32)
    return base64.b64encode(b"\x01" + struct.pack(">III", 2, 100_000, len(salt)) + salt + subkey).decode()
print("SET XACT_ABORT ON; BEGIN TRANSACTION;")
for tenant, password in [("=1", pathlib.Path(sys.argv[1]).read_bytes()), ("IS NULL", secrets.token_bytes(24))]:
    print(f"UPDATE dbo.AbpUsers SET [Password]=N'{hash_password(password)}',SecurityStamp=CONVERT(nvarchar(36),NEWID()) WHERE TenantId {tenant} AND UserName=N'admin' AND IsDeleted=0;")
    print("IF @@ROWCOUNT<>1 THROW 51001,'Expected one isolated admin',1;")
print("COMMIT;\nGO")
PY
```

## 请求、备份和恢复

下面的请求函数向同一个已启动的 Host 发送 `Abp-TenantId: 1`，带 Origin，认证令牌留在权限受限文件。令牌响应直接转为请求头文件。阶段结束后删除该专用文件。先读取 Swagger 确认对应 Host 已启动，并在会话与权限响应中核对 `Default`、管理员 ID 和 `Pages.Users`。

```bash
web() { curl -fsS --noproxy '*' -H "Origin: $origin" -H 'Abp-TenantId: 1' "$@"; }
login() {
  jq -cn --rawfile password "$work/admin.secret" '{userNameOrEmailAddress:"admin",password:$password}' |
    web -H 'Content-Type: application/json' --data-binary @- "$host/api/TokenAuth/Authenticate" |
    jq -er '.result.accessToken | "Authorization: Bearer " + .' > "$work/bearer"
  web -H @"$work/bearer" "$host/api/services/app/Session/GetCurrentLoginInformations" |
    jq -e '.result | select(.tenant.tenancyName == "Default" and .tenant.id == 1 and .user.id == 2) | {tenant:.tenant.id,user:.user.id}'
  web -H @"$work/bearer" "$host/AbpUserConfiguration/GetAll" |
    jq -e '.result.auth.grantedPermissions["Pages.Users"] | select(. == "true" or . == true)'
}
create_user() {
  jq -cn --arg key "$1" --rawfile password "$work/fixture.secret" \
    '{userName:$key,name:"Samples R5",surname:"Migration",emailAddress:($key+"@example.invalid"),isActive:true,roleNames:[],password:$password}' |
    web -H @"$work/bearer" -H 'Content-Type: application/json' --data-binary @- "$host/api/services/app/User/Create" |
    jq -e '.result | {id,userName}'
}
read_user() {
  web -G -H @"$work/bearer" --data-urlencode "Keyword=$1" --data 'SkipCount=0&MaxResultCount=10' \
    --data-urlencode "r3RollbackRequest=$2" "$host/api/services/app/User/GetAll" |
    jq -e '.result | {totalCount,items:[.items[]|{id,userName}]}'
}
snapshot() {
  sql -d "$1" -Q "SELECT DB_NAME() AS database_name,DB_ID() AS database_id,database_guid,family_guid FROM sys.database_recovery_status WHERE database_id=DB_ID();
    SELECT MigrationId,ProductVersion FROM dbo.__EFMigrationsHistory ORDER BY MigrationId;
    SELECT Id,TenantId,UserName FROM dbo.AbpUsers WHERE TenantId=1 AND UserName IN (N'$old_key',N'$new_key') AND IsDeleted=0;
    SELECT Id,UserId,TenantId,CreationTime FROM dbo.AbpUserLoginAttempts WHERE UserId=2 AND TenantId=1 AND Result=1 ORDER BY Id;
    SELECT Id,TenantId,UserId,ServiceName,MethodName,ExecutionTime FROM dbo.AbpAuditLogs ORDER BY Id;"
}
catalog() {
  python3 -B - "$root/eng" <<'PY' | sql -d "$1"
import sys
sys.path.insert(0, sys.argv[1])
from r3_template_upgrade_sql import CATALOG
print("SET NOCOUNT ON;")
for query in CATALOG.values():
    print(query.strip() + ";\nGO")
PY
}
```

对同一个目标调用 `backup_db`、`restore_db` 时，分别指定本轮数据库和已生成的备份标签。备份集元数据经 `msdb` 读回。恢复前核对两个逻辑文件名并用新物理路径。以下函数使用限定的数据库与介质标签，不接受任意 SQL 源或库名。

```bash
backup_db() {
  local db=$1 label=$2 media
  case "$db" in "$seed"|"$candidate") ;; *) return 2 ;; esac
  case "$label" in deployment|before|after) ;; *) return 2 ;; esac
  media="/var/opt/mssql/data/$runid-$label.bak"
  test ! -e "$work/$label.bak" || return 2
  assert_owner || return 2
  docker exec "$cid" test ! -e "$media" || return 2
  sql -d master -Q "BACKUP DATABASE [$db] TO DISK=N'$media' WITH COPY_ONLY,CHECKSUM,NAME=N'$runid-$label';
    RESTORE VERIFYONLY FROM DISK=N'$media' WITH CHECKSUM;
    SELECT database_name,backup_set_uuid,is_copy_only,has_backup_checksums,backup_start_date,backup_finish_date FROM msdb.dbo.backupset WHERE name=N'$runid-$label';" > "$work/$label.backup.txt"
  docker cp "$cid:$media" "$work/$label.bak"
  chmod 600 "$work/$label.bak"
  shasum -a 256 "$work/$label.bak"
}
restore_db() {
  local from=$1 to=$2 label=$3 media original imported files data log
  case "$from" in "$seed"|"$candidate") ;; *) return 2 ;; esac
  case "$to" in "$candidate"|"$pre"|"$post") ;; *) return 2 ;; esac
  case "$label" in deployment|before|after) ;; *) return 2 ;; esac
  assert_owner || return 2
  sql -d master -Q "IF DB_ID(N'$to') IS NOT NULL THROW 51002,'Expected a new restore database',1;"
  original=$(shasum -a 256 "$work/$label.bak" | cut -d' ' -f1)
  test "$original" = "$(docker exec "$cid" sha256sum "/var/opt/mssql/data/$runid-$label.bak" | cut -d' ' -f1)" || return 2
  media="/var/opt/mssql/data/$to-input.bak"
  docker cp "$work/$label.bak" "$cid:$media"
  docker exec --user 0:0 "$cid" chown mssql:mssql "$media"
  docker exec --user 0:0 "$cid" chmod 600 "$media"
  imported=$(docker exec "$cid" sha256sum "$media" | cut -d' ' -f1)
  test "$original" = "$imported" || return 2
  files=$(sql -d "$from" -h -1 -W -Q "SET NOCOUNT ON; SELECT name FROM sys.database_files ORDER BY file_id;")
  data=$(printf '%s\n' "$files" | sed -n '1p')
  log=$(printf '%s\n' "$files" | sed -n '2p')
  [[ $data =~ ^[A-Za-z0-9_]+$ && $log =~ ^[A-Za-z0-9_]+$ && "$data" != "$log" ]] || return 2
  sql -d master -Q "IF DB_ID(N'$to') IS NOT NULL THROW 51002,'Expected a new restore database',1;
    RESTORE VERIFYONLY FROM DISK=N'$media' WITH CHECKSUM;
    RESTORE DATABASE [$to] FROM DISK=N'$media' WITH CHECKSUM,
    MOVE N'$data' TO N'/var/opt/mssql/data/$to.mdf', MOVE N'$log' TO N'/var/opt/mssql/data/${to}_log.ldf', RECOVERY;"
}
```

依次执行以下阶段。每次启动 Host 都先用 `host="http://127.0.0.1:$(port)"` 分配新端口，再运行 `(launch <TFM> Web.Host <库名> <阶段名> <请求标识> "$old_key") & host_pid=$!`。用 `web "$host/swagger/v1/swagger.json"` 确认 Host 已就绪后调用 `login`。启动参数中的请求标识与 `read_user "$old_key" <请求标识>` 必须一致。关闭 Host 后再做备份或迁移。

1. 在 `"$seed"` 启动 .NET 9 Host，执行 `create_user "$old_key"` 和同键查询，按 `snapshot "$seed"` 对账。执行 `backup_db "$seed" deployment` 和 `restore_db "$seed" "$candidate" deployment`，保存恢复后的 SQL 读数。
2. 执行 `(launch net9.0 Migrator "$candidate" source-migrator)`，在候选库启动 .NET 9 Host，以新会话读回初始业务。执行 `backup_db "$candidate" before` 和 `restore_db "$candidate" "$pre" before`，保存候选与升级前恢复库的 SQL 读数。
3. 先以 `catalog "$candidate" > "$work/catalog-before.txt"` 采集目录，再执行 `(launch net10.0 Migrator "$candidate" target-migrator)`，保存迁移后目录并比较列、键、索引和外键。重新核对数据库身份和迁移清单。通过目标 Host 新会话查询同一键，再执行 `create_user "$new_key"` 和新键查询。在独立 SQL 对账初始与新增用户、登录和审计序号。
4. 执行 `backup_db "$candidate" after` 和 `restore_db "$candidate" "$post" after`。用 `snapshot` 保存恢复后、登录前的数据。用 .NET 9 Host 读升级前恢复库，用 .NET 10 Host 读升级后恢复库。以同样的授权会话分别读两键，升级前库只含初始用户，升级后库两条都在。完成后再执行 `snapshot`，将恢复验证自身新增的登录和审计按数据库身份及时间单列。
5. 保留两份恢复点、源部署介质和脱敏回执。删除专用的 `"$work/bearer"`。运行 `assert_owner && docker stop "$cid"` 停止本次容器，数据卷和原件继续留存。记录本轮验证面、实际读数、失败步骤及需要在对应部署重新验证的组合。
