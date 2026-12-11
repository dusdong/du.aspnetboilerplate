#!/usr/bin/env python3
"""运行留存的 .NET 10 Samples 双入口，并采集脱敏回执。"""

import argparse
import base64
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE / "net10-input.json").read_text())
ENTRY_BASE = "SimpleTaskSystem."
SDK = "10.0.404"
RUNTIME = "10.0.15"
IMAGE = "mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c"
LABEL = "du.r5.samples.sqlclient"
USER_PATH = "/api/services/app/User/"
REPLAY_ERRORS = (ValueError, OSError, RuntimeError, KeyError, subprocess.SubprocessError)
ENTRIES = {"both": ("Migrator", "Web.Host"), "migrator": ("Migrator",), "host": ("Web.Host",)}
SQL_WRAPPER = (
    'export SQLCMDPASSWORD="$(cat /run/secrets/sts-sa)"; '
    'exec /opt/mssql-tools18/bin/sqlcmd -S 127.0.0.1 -U sa -C -b -l 4 -t 20 "$@"'
)
SQL_IDENTITY = """
SELECT CONVERT(nvarchar(128),SERVERPROPERTY('ServerName')), DB_NAME(), DB_ID(),
       CONVERT(nvarchar(36),database_guid), @@SPID,
       CONVERT(nvarchar(128),SERVERPROPERTY('ProductVersion')),
       CONVERT(nvarchar(128),SERVERPROPERTY('Edition'))
FROM sys.database_recovery_status WHERE database_id=DB_ID();
"""
REQUIRE_FRESH_INSTANCE = "IF EXISTS(SELECT 1 FROM sys.databases WHERE database_id>4) " \
                         "THROW 51000,'Expected a new instance',1;"
SQL_FIELDS = ("serverName", "database", "databaseId", "databaseGuid")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def checked_copy(source, destination, expected):
    require(sha(source) == expected, f"{source} 与独立摘要不符")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    require(sha(destination) == expected, f"{destination} 副本摘要不符")


def published_files(path):
    files = {}
    for file in path.rglob("*"):
        require(not file.is_symlink(), f"发布目录含有符号链接 {file}")
        if file.is_file():
            files[file.relative_to(path).as_posix()] = sha(file)
    return files


def stage(index, role, evidence, work, run):
    entry = ENTRY_BASE + role
    reference = INPUT["entries"][role]
    target = "net10.0"
    handoff = Path(index["handoff"])
    original = Path(index["publish"])
    retained = evidence / role / "input"
    publish = work / role / "publish"
    records = {
        "projectFileSha256": (Path(index["project"]), entry + ".csproj"),
        "buildRecordSha256": (Path(index["buildRecord"]), "capture.json"),
        "fullPublishSha256": (Path(index["publishFullReadback"]), "publish-full-readback.json"),
        "assetsSha256": (Path(index["assets"]), "project.assets.json"),
        "depsSha256": (original / (entry + ".deps.json"), entry + ".deps.json"),
        "manifestSha256": (handoff / "publish-sha256.json", "publish-sha256.json"),
    }
    originals = {}
    for digest, (source, filename) in records.items():
        checked_copy(source, retained / filename, reference[digest])
        originals[source] = reference[digest]
    record = read(retained / "capture.json")
    require(record == {key: reference[key] for key in ("assetsSha256", "depsSha256", "manifestSha256")}
            | {"project": entry, "assembly": entry, "target": target}, f"{role} 构建记录身份不符")
    manifest = read(retained / "publish-sha256.json")
    full = read(retained / "publish-full-readback.json")
    require(all(full.get(name) == digest for name, digest in manifest.items())
            and full.get(entry + ".dll") == reference["entrySha256"], f"{role} 清单或入口 DLL 身份不符")
    require(published_files(original) == full, f"{role} 发布原件目录与完整摘要不符")
    shutil.copytree(original, publish)
    require(published_files(publish) == full, f"{role} 发布副本与完整摘要不符")
    run(f"{role}-publish-preflight", [sys.executable, "-B",
        str(HERE.parent / "verify_r5_consumer_package_preflight.py"), "publish",
        "--project", entry, "--assembly", entry, "--target", target,
        "--assets", str(retained / "project.assets.json"), "--assets-sha256", reference["assetsSha256"],
        "--publish-dir", str(publish), "--deps", str(retained / (entry + ".deps.json")),
        "--deps-sha256", reference["depsSha256"], "--publish-manifest", str(retained / "publish-sha256.json"),
        "--manifest-sha256", reference["manifestSha256"]])
    for field in ("assetsSha256", "depsSha256"):
        file = handoff / records[field][1]
        require(sha(file) == reference[field], f"{file} 与独立摘要不符")
        originals[file] = reference[field]

    assets = read(retained / "project.assets.json")
    deps = read(retained / (entry + ".deps.json"))
    runtime_target = deps["runtimeTarget"]["name"]
    require(runtime_target == ".NETCoreApp,Version=v10.0", f"{role} deps 不是框架依赖目标")
    runtime_config = entry + ".runtimeconfig.json"
    checked_copy(publish / runtime_config, retained / runtime_config, full[runtime_config])
    checked_copy(publish / (entry + ".dll"), retained / (entry + ".dll"), reference["entrySha256"])
    providers = {}
    for package, expected in reference["packages"].items():
        name, version = package.split("/")
        filename = f"{name.lower()}.{version}.nupkg"
        original_package = Path(index["packages"]) / name.lower() / version / filename
        nupkg = retained / filename
        checked_copy(original_package, nupkg, expected)
        originals[original_package] = expected
        # NuGet 的 contentHash 是包图身份，签名后的原包字节另以独立 SHA-256 核对。
        content_hash = assets["libraries"][package]["sha512"]
        require(content_hash and deps["libraries"][package]["sha512"] == "sha512-" + content_hash,
                f"{role} {package} 的两份 NuGet 图内容摘要不符")
        is_sql = name == "Microsoft.Data.SqlClient"
        assembly = name + ".dll"
        member = ("runtimes/unix/lib/net9.0/" if is_sql else "lib/net10.0/") + assembly
        section = "runtimeTargets" if is_sql else "runtime"
        for graph in (assets["targets"][target], deps["targets"][runtime_target]):
            require(member in graph[package][section], f"{role} {package} 的 {member} 未登记")
            if is_sql:
                require(graph[package][section][member]["rid"] == "unix", f"{role} {package} RID 不符")
        relative = member if is_sql else assembly
        with ZipFile(nupkg) as archive:
            require(archive.namelist().count(member) == 1, f"{role} {package} 的 {member} 不唯一")
            digest = hashlib.sha256(archive.read(member)).hexdigest()
        require(full[relative] == digest, f"{role} {package} 包成员与发布文件不符")
        checked_copy(publish / relative, retained / "published" / relative, digest)
        providers[name] = {"package": name, "version": version, "nupkg": filename, "nupkgSha256": expected,
                           "member": member, "publishPath": relative, "sha256": digest}
    write(evidence / role / "providers.json", providers)
    return publish, providers, original, full, originals


def password_hash(password):
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha512", password.encode(), salt, 100_000)
    return base64.b64encode(b"\x01" + struct.pack(">III", 2, 100_000, len(salt)) + salt + key[:32]).decode()


def wait_until(action, label, timeout=90):
    stop = time.monotonic() + timeout
    while time.monotonic() < stop:
        if action():
            return
        time.sleep(1)
    raise ValueError(f"{label} 未在 {timeout} 秒内就绪")


def sql_rows(output):
    return [line.split("\t") for line in output.splitlines() if line.strip()]


def identity(row):
    server, database, database_id, guid, session, version, edition = row
    return dict(serverName=server, database=database, databaseId=int(database_id),
                databaseGuid=guid.lower(), sessionId=int(session), productVersion=version, edition=edition)


def same_database(event, expected):
    return all(str(event[field]).lower() == str(expected[field]).lower() for field in SQL_FIELDS)


def load_host_fixture(record, expected, work):
    copy = work / "fixture.json"
    checked_copy(record, copy, expected.lower())
    fixture = read(copy)
    require(fixture["samplesCommit"] == INPUT["samplesCommit"]
            and fixture["migratorEntrySha256"] == INPUT["entries"]["Migrator"]["entrySha256"]
            and re.fullmatch(r"sts_b_[0-9a-f]{12}", fixture["sourceDatabase"]), "Host 准备件的来源身份不符")
    checked_copy(record.parent / "database.bak", work / "host-fixture.bak", fixture["backupSha256"])
    return fixture


def match_loaded(evidence, role, pid, publish, providers):
    loaded = read(evidence / role / "loaded.json")
    require(loaded["pid"] == pid, f"{role} 实载 PID 不符")
    expected = {ENTRY_BASE + role: (ENTRY_BASE + role + ".dll", INPUT["entries"][role]["entrySha256"])}
    expected.update({name: (value["publishPath"], value["sha256"]) for name, value in providers.items()})
    for name, (relative, digest) in expected.items():
        matches = [row for row in loaded["assemblies"] if row["name"] == name]
        require(len(matches) == 1, f"{role} {name} 实载行应有且仅有一项")
        row = matches[0]
        require(Path(row["path"]).resolve() == publish / relative and row["sha256"] == digest
                and row["isDefaultContext"] and row["fullName"] == row["diskFullName"], f"{role} {name} 实载不符")
    anchors = {"System.Private.CoreLib": "Microsoft.NETCore.App",
               "Microsoft.AspNetCore." + ("Hosting" if role == "Web.Host" else "Identity"): "Microsoft.AspNetCore.App"}
    for name, framework in anchors.items():
        require(any(row["name"] == name and Path(row["path"]).parts[-3:-1] == (framework, RUNTIME)
                    for row in loaded["assemblies"]), f"{role} {framework} 实载版本不符")


class Replay:
    def __init__(self, work, evidence):
        self.work = work
        self.evidence = evidence
        self.run_id = secrets.token_hex(6)
        self.name = "sts-r5-b-" + self.run_id
        self.database = "sts_b_" + self.run_id
        self.key = "r5b" + self.run_id
        self.markers = {name: secrets.token_hex(16) for name in ("anonymous", "authorized")}
        self.password = "Sts!" + secrets.token_hex(22)
        self.secrets = [self.password]
        self.volume = self.name + "-data"
        self.cid = None
        self.volume_created = False
        self.container_removed = False
        self.volume_removed = False
        self.host = None
        self.host_shutdown_attempted = False
        self.migrator = None
        self.log_path = evidence / "commands.jsonl"
        self.env = {key: value for key, value in os.environ.items()
                    if not key.lower().startswith(("dotnet_", "aspnetcore_", "r3_template_observer_",
                                                  "connectionstrings__", "authentication__", "kestrel__", "app__",
                                                  "corehost_trace", "r5_role_"))}
        self.env.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")

    def record(self, **row):
        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    def run(self, name, command, *, cwd=None, data=None, check=True, private_input=False):
        result = subprocess.run(command, cwd=cwd, env=self.env, input=data, capture_output=True, text=True, timeout=150)
        self.record(step=name, command=command, cwd=str(cwd or Path.cwd()), exitCode=result.returncode,
                    input="<private>" if private_input else data)
        if private_input or name == "sql-ready":
            diagnostic_path = self.work / f"{name}.stderr"
        else:
            diagnostic_path = self.evidence / f"{name}.stderr"
            (self.evidence / f"{name}.stdout").write_text(result.stdout, encoding="utf-8")
        diagnostic_path.write_text(result.stderr, encoding="utf-8")
        if result.returncode and check:
            raise ValueError(f"{name} 退出 {result.returncode}")
        return result

    def assert_owner(self):
        container = self.run("check-container", ["docker", "inspect", "-f",
            '{{.Id}} {{index .Config.Labels "' + LABEL + '"}} '
            '{{range .Mounts}}{{if eq .Destination "/var/opt/mssql"}}{{.Name}}{{end}}{{end}}', self.cid]).stdout.split()
        volume = self.run("check-volume", ["docker", "volume", "inspect", "-f",
            '{{index .Labels "' + LABEL + '"}}', self.volume]).stdout.strip()
        require(container == [self.cid, self.run_id, self.volume] and volume == self.run_id, "专属容器或数据卷归属不符")

    def sql(self, name, database, query, *, private=False, check=True):
        self.assert_owner()
        require(database in {"master", self.database}, "SQL 目标库不在本轮登记中")
        return self.run(name, ["docker", "exec", "-i", "--user", "0:0", self.cid, "bash", "-c",
            SQL_WRAPPER, "--", "-d", database, "-h", "-1", "-W", "-s", "\t"],
            data="SET NOCOUNT ON;\n" + query + "\nGO\n", private_input=private, check=check)

    def start_sql(self):
        secret = self.work / "sql.secret"
        secret.write_text(self.password + "\n", encoding="utf-8")
        self.run("image", ["docker", "image", "inspect", "-f", "{{.Id}} {{.Os}}/{{.Architecture}}", IMAGE])
        self.run("volume-create", ["docker", "volume", "create", "--label", f"{LABEL}={self.run_id}", self.volume])
        self.volume_created = True
        self.cid = self.run("sql-start", ["docker", "run", "-d", "--platform", "linux/amd64", "--name", self.name,
            "--label", f"{LABEL}={self.run_id}", "--mount", f"type=volume,source={self.volume},target=/var/opt/mssql",
            "--mount", f"type=bind,source={secret},target=/run/secrets/sts-sa,readonly", "--user", "0:0",
            "-p", "127.0.0.1::1433", "-e", "ACCEPT_EULA=Y", "-e", "MSSQL_PID=Developer", "--entrypoint", "/bin/bash",
            IMAGE, "-c", 'export MSSQL_SA_PASSWORD="$(cat /run/secrets/sts-sa)"; '
            'exec runuser --preserve-environment -u mssql -- /opt/mssql/bin/launch_sqlservr.sh /opt/mssql/bin/sqlservr']).stdout.strip()
        self.assert_owner()
        listen = self.run("sql-port", ["docker", "port", self.cid, "1433/tcp"]).stdout.strip()
        require(listen.startswith("127.0.0.1:") and listen[10:].isdigit(), "SQL 端口须绑定环回地址")
        self.sql_port = int(listen[10:])
        wait_until(lambda: self.sql("sql-ready", "master", "SELECT 1;", check=False).returncode == 0,
                   "SQL Server")

    def create_database(self):
        self.sql("create-db", "master", f"{REQUIRE_FRESH_INSTANCE} CREATE DATABASE [{self.database}];")
        self.register_database("migrate-empty")

    def register_database(self, preparation):
        initial = self.sql("initial-db", self.database, SQL_IDENTITY + """
SELECT COUNT(*) FROM sys.tables;""")
        initial_id, tables = sql_rows(initial.stdout)
        self.initial = identity(initial_id)
        require(self.initial["database"] == self.database
                and (tables == ["0"] if preparation == "migrate-empty" else int(tables[0]) > 0),
                "专属库初始身份或用户表数不符")
        write(self.evidence / "registration.json", {"runId": self.run_id, "database": self.initial,
              "containerId": self.cid, "volume": self.volume, "sqlPort": self.sql_port,
              "businessKey": self.key, "tenant": {"id": 1, "tenancyName": "Default"}, "markers": self.markers,
              "databasePreparation": preparation})

    def fixture_family(self):
        baseline = self.sql("fixture-baseline", self.database, """
SELECT CONVERT(nvarchar(36), family_guid) FROM sys.database_recovery_status WHERE database_id=DB_ID();
SELECT COUNT(*), COUNT(CASE WHEN Id=1 AND TenancyName=N'Default' AND IsDeleted=0 THEN 1 END) FROM dbo.AbpTenants;
SELECT COUNT(*), COUNT(CASE WHEN UserName=N'admin' AND IsDeleted=0
    AND ((Id=1 AND TenantId IS NULL) OR (Id=2 AND TenantId=1)) THEN 1 END) FROM dbo.AbpUsers;""")
        family, tenants, users = sql_rows(baseline.stdout)
        require(tenants == ["1", "1"] and users == ["2", "2"], "Host 准备件应只有固定租户和初始管理员")
        return family[0].lower()

    def export_host_fixture(self):
        family = self.fixture_family()
        media = f"/var/opt/mssql/data/{self.database}-seed.bak"
        self.sql("backup-fixture", "master", f"BACKUP DATABASE [{self.database}] TO DISK=N'{media}' "
                 "WITH COPY_ONLY,CHECKSUM,NAME=N'R5 Samples Host synthetic seed'; "
                 f"RESTORE VERIFYONLY FROM DISK=N'{media}' WITH CHECKSUM;")
        self.assert_owner()
        folder = self.evidence / "host-fixture"
        folder.mkdir()
        backup = folder / "database.bak"
        self.run("copy-fixture-out", ["docker", "cp", f"{self.cid}:{media}", str(backup)])
        backup.chmod(0o600)
        record = folder / "fixture.json"
        write(record, {"samplesCommit": INPUT["samplesCommit"],
              "migratorEntrySha256": INPUT["entries"]["Migrator"]["entrySha256"], "sourceDatabase": self.database,
              "familyGuid": family, "backupSha256": sha(backup)})
        self.record(step="fixture-export", fixturePath=str(record), fixtureSha256=sha(record))
        print(f"Host 准备件 {record} SHA-256 {sha(record)}")

    def restore_host_fixture(self, fixture):
        self.assert_owner()
        media = f"/var/opt/mssql/data/{self.database}-seed.bak"
        self.run("copy-fixture-in", ["docker", "cp", str(self.work / "host-fixture.bak"), f"{self.cid}:{media}"])
        self.run("fixture-owner", ["docker", "exec", "--user", "0:0", self.cid, "chown", "mssql:mssql", media])
        backup = self.run("copied-fixture-sha256", ["docker", "exec", "--user", "0:0", self.cid, "sha256sum", media])
        require(backup.stdout.split()[0] == fixture["backupSha256"], "容器中的备份摘要不符")
        source = fixture["sourceDatabase"]
        self.sql("restore-fixture", "master", f"{REQUIRE_FRESH_INSTANCE} "
                 f"RESTORE VERIFYONLY FROM DISK=N'{media}' WITH CHECKSUM; "
                 f"RESTORE DATABASE [{self.database}] FROM DISK=N'{media}' WITH CHECKSUM, "
                 f"MOVE N'{source}' TO N'/var/opt/mssql/data/{self.database}.mdf', "
                 f"MOVE N'{source}_log' TO N'/var/opt/mssql/data/{self.database}_log.ldf';")
        self.register_database("restore-host-fixture")
        db, history = self.migration_history("fixture-migration-history")
        require(self.fixture_family() == fixture["familyGuid"], "还原库的备份沿袭 GUID 不符")
        write(self.evidence / "fixture-restored.json", {"source": fixture, "database": db, "migrations": history})

    def build_observer(self, *, sdk=SDK, dotnet="dotnet"):
        source = HERE.parent / "r3-template-observer"
        observer = self.work / "observer"
        shutil.copytree(source, observer, ignore=shutil.ignore_patterns("bin", "obj"))
        write(observer / "global.json", {"sdk": {"version": sdk, "rollForward": "disable"}})
        # 观察器没有外部 PackageReference，编译使用本地 SDK 引用包。
        (observer / "NuGet.Config").write_text("<configuration><packageSources><clear /></packageSources></configuration>")
        version = self.run("sdk", [dotnet, "--version"], cwd=observer).stdout.strip()
        require(version == sdk, "观察器 SDK 版本不符")
        project = observer / "Observer.csproj"
        xml = project.read_text(encoding="utf-8")
        require("<TargetFramework>net9.0</TargetFramework>" in xml, "观察器工程目标框架变更")
        project.write_text(xml.replace("<TargetFramework>net9.0</TargetFramework>",
                                       "<TargetFramework>net10.0</TargetFramework>"), encoding="utf-8")
        self.run("observer-build", [dotnet, "build", "-c", "Release", "--disable-build-servers"], cwd=observer)
        self.hook = observer / "bin/Release/net10.0/Observer.dll"
        require(self.hook.is_file(), "观察器编译后缺少程序集")

    def launch(self, role, publish, *, dotnet="dotnet", runtime=RUNTIME):
        self.assert_owner()
        folder = self.evidence / role
        jwt_key = secrets.token_hex(32)
        self.secrets.append(jwt_key)
        env = self.env | {
            "ASPNETCORE_ENVIRONMENT": "Production", "DOTNET_ENVIRONMENT": "Production",
            "DOTNET_STARTUP_HOOKS": str(self.hook),
            "R3_TEMPLATE_OBSERVER_DATABASE_GUID": "1",
            "ConnectionStrings__Default":
                f"Server=127.0.0.1,{self.sql_port};Initial Catalog={self.database};User ID=sa;"
                f"Password={self.password};Encrypt=True;TrustServerCertificate=True",
            "Authentication__JwtBearer__SecurityKey": jwt_key,
            "Authentication__IdentitySession__IsEnabled": "false",
        }
        command = [dotnet, "exec", "--fx-version", runtime, ENTRY_BASE + role + ".dll"]
        if role == "Migrator":
            command.append("-q")
            env.update(R3_TEMPLATE_OBSERVER_MODE="migrator", R3_TEMPLATE_OBSERVER_EVIDENCE=str(folder / "sql.jsonl"),
                       R3_TEMPLATE_OBSERVER_ASSEMBLIES=str(folder / "loaded.json"))
        else:
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                self.host_port = listener.getsockname()[1]
            origin = f"http://127.0.0.1:{self.host_port}"
            env.update(Kestrel__Endpoints__Http__Url=origin, App__CorsOrigins=origin, App__ServerRootAddress=origin + "/",
                       App__ClientRootAddress=origin + "/", R3_TEMPLATE_OBSERVER_MODE="host",
                       R3_TEMPLATE_OBSERVER_EVIDENCE=str(folder / "loaded.json"),
                       R3_TEMPLATE_OBSERVER_REQUESTS=str(folder / "sql.jsonl"),
                       R3_TEMPLATE_OBSERVER_SEARCHES=json.dumps(dict.fromkeys(self.markers.values(), self.key)))
        with (self.work / f"{role}.log").open("wb") as log:
            process = subprocess.Popen(command, cwd=publish, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL)
        self.record(step=f"{role}-start", command=command, cwd=str(publish), pid=process.pid,
                    environment={key: ("<private>" if key in {"ConnectionStrings__Default",
                                        "Authentication__JwtBearer__SecurityKey"} else value)
                                 for key, value in env.items() if key not in self.env})
        return process

    def diagnostics(self, role):
        path = self.work / f"{role}.log"
        if not path.exists():
            return
        pattern = re.compile(r"(Exception|Error Number|^\s+at |^Fatal)", re.IGNORECASE)
        raw = path.read_text(encoding="utf-8", errors="replace")
        for secret in self.secrets:
            raw = raw.replace(secret, "<private>")
        lines = [line for line in raw.splitlines() if pattern.search(line)]
        clean = [re.sub(r"(?i)(password|pwd|[a-z]*token)\s*[=:]\s*[^; ,]+", r"\1=<private>", line)
                 for line in lines]
        (self.evidence / role / "diagnostics.txt").write_text("\n".join(clean) + "\n", encoding="utf-8")

    def migration_history(self, label):
        sql = self.sql(label, self.database, SQL_IDENTITY + """
SELECT MigrationId,ProductVersion FROM dbo.__EFMigrationsHistory ORDER BY MigrationId;""")
        db, *history = sql_rows(sql.stdout)
        db = identity(db)
        require(same_database(db, self.initial), "迁移历史的独立 SQL 返回其他库")
        require(all(len(row) == 2 and row[1].strip() for row in history), "迁移历史缺少实写 ProductVersion")
        require([migration_id for migration_id, _ in history] == INPUT["migrationIds"],
                "迁移历史的有序 MigrationId 不符")
        return db, [{"migrationId": mid, "productVersion": version} for mid, version in history]

    def migrate(self, publish, providers):
        self.migrator = process = self.launch("Migrator", publish)
        try:
            code = process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=25)
            raise
        self.record(step="Migrator-exit", pid=process.pid, exitCode=code)
        if code:
            self.diagnostics("Migrator")
        require(code == 0, f"Migrator 退出 {code}")
        match_loaded(self.evidence, "Migrator", process.pid, publish, providers)
        db, history = self.migration_history("migration-history")
        observations = rows(self.evidence / "Migrator/sql.jsonl")
        require(observations and all(row["pid"] == process.pid and same_database(row, db)
                    and row["migrator"].startswith("Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.")
                    and row["sessionId"] > 0 and row["commandId"] and row["clientConnectionId"]
                    for row in observations), "迁移命令实连实例、库或 PID 不符")
        write(self.evidence / "Migrator/result.json", {"pid": process.pid, "exitCode": code, "database": db,
              "migrations": history})

    def request(self, method, path, *, body=None, token=None, label):
        host = f"http://127.0.0.1:{self.host_port}"
        headers = {"Abp-TenantId": "1", "Origin": host}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        if body is not None:
            headers["Content-Type"] = "application/json"
        with closing(http.client.HTTPConnection("127.0.0.1", self.host_port, timeout=15)) as client:
            client.request(method, path, None if body is None else json.dumps(body), headers)
            response = client.getresponse()
            result = response.read()
        self.record(step=label, method=method, url=host + path, status=response.status, hostPid=self.host.pid,
                    requestHeaders={key: ("<private>" if key == "Authorization" else value)
                                    for key, value in headers.items()},
                    responseHeaders={key: response.getheader(key) for key in
                                     ("Content-Type", "WWW-Authenticate", "Content-Length")},
                    bodyBytes=len(result))
        return response.status, result

    def host_work(self, publish):
        password = "Sts!" + secrets.token_hex(12)
        self.secrets.append(password)
        updates = ["SET XACT_ABORT ON; BEGIN TRANSACTION;"]
        for tenant, value in (("=1", password), ("IS NULL", secrets.token_hex(24))):
            updates.append(f"UPDATE dbo.AbpUsers SET [Password]=N'{password_hash(value)}', "
                           "SecurityStamp=CONVERT(nvarchar(36),NEWID()) "
                           f"WHERE TenantId {tenant} AND UserName=N'admin' AND IsDeleted=0; "
                           "IF @@ROWCOUNT<>1 THROW 51001,'Expected one isolated admin',1;")
        self.sql("rotate-admin", self.database, "\n".join([*updates, "COMMIT;"]), private=True)
        self.host = self.launch("Web.Host", publish)

        def ready():
            require(self.host.poll() is None, f"Host 就绪前退出 {self.host.returncode}")
            try:
                status, _ = self.request("GET", "/swagger/v1/swagger.json", label="host-ready")
                return status == 200
            except ConnectionRefusedError:
                return False

        wait_until(ready, "Web.Host")
        status, auth = self.request("POST", "/api/TokenAuth/Authenticate",
                body={"userNameOrEmailAddress": "admin", "password": password}, label="login")
        require(status == 200, f"Default 管理员登录返回 {status}")
        token = json.loads(auth)["result"]["accessToken"]
        require(bool(token), "Default 登录响应缺少令牌")
        self.secrets.append(token)
        status, raw = self.request("GET", "/api/services/app/Session/GetCurrentLoginInformations", token=token, label="session")
        require(status == 200, f"Default 会话返回 {status}")
        folder = self.evidence / "Web.Host"
        (folder / "session.body").write_bytes(raw)
        session = json.loads(raw)["result"]
        require(session["tenant"]["id"] == 1 and session["tenant"]["tenancyName"] == "Default"
                and session["user"]["id"] == 2 and session["user"]["userName"] == "admin", "Default 会话身份不符")

        fixture_password = "Sts!" + secrets.token_hex(12)
        self.secrets.append(fixture_password)
        status, raw = self.request("POST", USER_PATH + "Create", token=token, label="create-user",
                body={"userName": self.key, "name": "Samples R5", "surname": "SqlClient",
                      "emailAddress": self.key + "@example.invalid", "isActive": True, "roleNames": [],
                      "password": fixture_password})
        require(status == 200, f"创建合成用户返回 {status}")
        (folder / "create.body").write_bytes(raw)
        user = json.loads(raw)["result"]
        require(user["userName"] == self.key and user["id"] > 0, "创建合成用户结果不符")

        for label, expected in (("anonymous", 401), ("authorized", 200)):
            query = urlencode({"Keyword": self.key, "SkipCount": 0, "MaxResultCount": 10,
                               "r3RollbackRequest": self.markers[label]})
            status, raw = self.request("GET", USER_PATH + "GetAll?" + query,
                                       token=token if label == "authorized" else None, label=label)
            (folder / f"{label}.body").write_bytes(raw)
            require(status == expected, f"{label} 返回 {status}，预期 {expected}")
            if label == "anonymous":
                require(not raw or json.loads(raw).get("result") is None, "匿名响应含业务结果")
            else:
                result = json.loads(raw)["result"]
                require(result["totalCount"] == 1 and len(result["items"]) == 1
                        and result["items"][0]["id"] == user["id"] and result["items"][0]["userName"] == self.key,
                        "授权筛选应仅返回已创建用户")
        self.sql("host-readback", self.database, SQL_IDENTITY + f"""
SELECT Id,TenantId,UserName FROM dbo.AbpUsers WHERE UserName=N'{self.key}' AND IsDeleted=0 ORDER BY Id;
SELECT Id,TenantId,UserName FROM dbo.AbpUsers WHERE Id=2 AND IsDeleted=0;
SELECT Id,TenancyName FROM dbo.AbpTenants WHERE Id=1 AND IsDeleted=0;""")
        db, fixture, admin, tenant = sql_rows((self.evidence / "host-readback.stdout").read_text(encoding="utf-8"))
        db = identity(db)
        require(same_database(db, self.initial) and fixture == [str(user["id"]), "1", self.key]
                and admin == ["2", "1", "admin"] and tenant == ["1", "Default"], "独立 SQL、业务用户与会话租户不符")
        self.check_host_queries(folder, db)
        write(folder / "result.json", {"pid": self.host.pid, "database": db, "markers": self.markers,
              "tenant": {"id": 1, "tenancyName": "Default"}, "user": {"id": user["id"], "userName": self.key},
              "sessionUser": {"id": 2, "userName": "admin"}, "anonymous": 401, "authorized": 200, "totalCount": 1})

    def check_host_queries(self, folder, db):
        events = rows(folder / "sql.jsonl")
        require(all(event["pid"] == self.host.pid for event in events), "请求观测 PID 不符")
        for label, code in (("anonymous", 401), ("authorized", 200)):
            events_for_request = [event for event in events if event["requestId"] == self.markers[label]]
            request, *sql_events, response = events_for_request
            require(request["kind"] == "request" and request["method"] == "GET"
                    and request["path"] == USER_PATH + "GetAll" and request["keyword"] == self.key
                    and request["activityId"] and all(event["activityId"] == request["activityId"]
                                                    for event in events_for_request)
                    and response["kind"] == "response" and response["status"] == code,
                    f"{label} 请求起止证据不符")
            if label == "anonymous":
                require(not sql_events, "匿名请求执行了受保护查询")
                continue
            connections = [event for event in sql_events if event["kind"] == "connection"]
            completed = [event for event in sql_events if event["kind"] == "completed"]
            require(len(sql_events) == 4 and len(connections) == len(completed) == 2
                    and {row["step"] for row in connections} == {"count", "list"}
                    and all(same_database(row, db) and row["sessionId"] > 0 and row["clientConnectionId"]
                            for row in connections)
                    and {(row["step"], row["commandId"]) for row in connections}
                    == {(row["step"], row["commandId"]) for row in completed}, "授权查询所用 SQL 连接或命令完成记录不符")

    def stop_host(self):
        if self.host is None or self.host_shutdown_attempted:
            return
        self.host_shutdown_attempted = True
        if self.host.poll() is None:
            self.host.terminate()
        try:
            code = self.host.wait(timeout=25)
        except subprocess.TimeoutExpired as timeout:
            self.record(step="Web.Host-term-timeout", pid=self.host.pid, timeoutSeconds=25)
            try:
                self.host.kill()
                code = self.host.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired) as error:
                self.record(step="Web.Host-kill-failed", pid=self.host.pid, exitCode=self.host.poll(), reason=str(error))
                raise ValueError(f"Web.Host TERM 后超时，强制回收失败：{error}") from timeout
            self.record(step="Web.Host-exit", pid=self.host.pid, exitCode=code, termTimedOut=True)
            raise ValueError(f"Web.Host TERM 后超时，强制回收后退出 {code}") from timeout
        self.record(step="Web.Host-exit", pid=self.host.pid, exitCode=code, termTimedOut=False)
        require(code == 0, f"Web.Host 退出 {code}")

    def cleanup(self):
        errors = []
        for name, action in (("host", self.stop_host), ("sql", self.cleanup_sql)):
            try:
                action()
            except REPLAY_ERRORS as error:
                self.record(step=f"cleanup-{name}-error", reason=str(error))
                errors.append(str(error))
        require(not errors, "\n".join(errors))

    def cleanup_sql(self):
        if self.cid:
            self.assert_owner()
            self.run("sql-stop", ["docker", "stop", self.cid])
            self.run("sql-remove", ["docker", "rm", self.cid])
            missing = self.run("sql-absent", ["docker", "inspect", self.cid], check=False)
            require(missing.returncode != 0 and "no such object" in missing.stderr.lower(), "无法确认 SQL 容器已删除")
            self.container_removed = True
        if self.volume_created:
            current = self.run("check-volume-before-remove", ["docker", "volume", "inspect", "-f",
                '{{index .Labels "' + LABEL + '"}}', self.volume]).stdout.strip()
            require(current == self.run_id, "数据卷归属不符")
            self.run("volume-remove", ["docker", "volume", "rm", self.volume])
            missing = self.run("volume-absent", ["docker", "volume", "inspect", self.volume], check=False)
            require(missing.returncode != 0 and "no such volume" in missing.stderr.lower(), "无法确认 SQL 数据卷已删除")
            self.volume_removed = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True, help="归档取件索引 JSON")
    parser.add_argument("--evidence", type=Path, required=True, help="尚不存在的脱敏证据目录")
    parser.add_argument("--entry", choices=ENTRIES, default="both", help="本轮验收入口，默认 both")
    parser.add_argument("--export-host-fixture", action="store_true", help="在 migrator 单入口保存 Host 准备件")
    parser.add_argument("--host-fixture", type=Path, help="host 单入口所用的 fixture.json")
    parser.add_argument("--host-fixture-sha256", help="另行登记的 fixture.json SHA-256")
    args = parser.parse_args()
    if args.entry == "host":
        if not args.host_fixture or not re.fullmatch(r"[0-9a-fA-F]{64}", args.host_fixture_sha256 or ""):
            parser.error("host 单入口需要 --host-fixture 和独立的 --host-fixture-sha256")
    elif args.host_fixture or args.host_fixture_sha256:
        parser.error("只有 host 单入口使用 Host 准备件")
    if args.export_host_fixture and args.entry != "migrator":
        parser.error("只有 migrator 单入口可以导出 Host 准备件")
    entries = ENTRIES[args.entry]
    evidence = args.evidence.resolve()
    os.umask(0o077)
    evidence.mkdir()
    errors = []
    verified = []
    originals = []
    replay = tmp = None
    try:
        with tempfile.TemporaryDirectory(prefix="r5-samples-b-") as tmp:
            replay = Replay(Path(tmp).resolve(), evidence)
            write(evidence / "environment.json", {"startUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "system": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
                "sdk": SDK, "runtime": RUNTIME, "image": IMAGE, "inputIndex": str(args.index.resolve()),
                "samplesCommit": INPUT["samplesCommit"], "entries": entries,
                "databasePreparation": "restore-host-fixture" if args.host_fixture else "migrate-empty"})
            staged = {}
            try:
                index = read(args.index)["originals"]
                fixture = None
                if args.host_fixture:
                    fixture = load_host_fixture(args.host_fixture.resolve(), args.host_fixture_sha256, replay.work)
                    replay.record(step="fixture-input", fixturePath=str(args.host_fixture.resolve()),
                                  fixtureSha256=args.host_fixture_sha256.lower(), backupSha256=fixture["backupSha256"])
                replay.run("docker-version", ["docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}} {{.Server.Version}}"])
                replay.run("dotnet-runtimes", ["dotnet", "--list-runtimes"])
                for role in entries:
                    staged[role] = stage(index["net10.0-" + role], role, evidence, replay.work, replay.run)
                replay.build_observer()
                replay.start_sql()
                if fixture is not None:
                    replay.restore_host_fixture(fixture)
                else:
                    replay.create_database()
                    replay.migrate(*staged["Migrator"][:2])
                    verified.append("Migrator")
                    if args.export_host_fixture:
                        replay.export_host_fixture()
                if "Web.Host" in staged:
                    replay.host_work(staged["Web.Host"][0])
                    replay.stop_host()
                    match_loaded(evidence, "Web.Host", replay.host.pid, *staged["Web.Host"][:2])
                    verified.append("Web.Host")
            except REPLAY_ERRORS as error:
                errors.append(str(error))
                if "Web.Host" in staged:
                    replay.diagnostics("Web.Host")
            finally:
                try:
                    replay.cleanup()
                except REPLAY_ERRORS as error:
                    errors.append(str(error))
                for role, (_, _, original, full, records) in staged.items():
                    require(published_files(original) == full
                            and all(sha(path) == digest for path, digest in records.items()), f"{role} 保管原件发生变化")
                    (evidence / role / "originals-rechecked").touch()
                    originals.append(role)
        require(not Path(tmp).exists(), "工作副本与私密材料应已回收")
    except REPLAY_ERRORS as error:
        errors.append(str(error))
    write(evidence / "resources.json", {"entries": entries, "verifiedEntries": verified,
          "hostExited": replay.host.poll() is not None if replay and replay.host else None,
          "migratorExited": replay.migrator.poll() is not None if replay and replay.migrator else None,
          "containerRemoved": replay.container_removed if replay and replay.cid else None,
          "volumeRemoved": replay.volume_removed if replay and replay.volume_created else None,
          "privateWorkRemoved": not Path(tmp).exists() if tmp else None, "originalsRechecked": originals})
    code = int(bool(errors))
    (evidence / "replay.exit").write_text(f"{code}\n")
    if errors:
        diagnostic = "\n".join(errors)
        print(diagnostic, file=sys.stderr)
        (evidence / "replay.stderr").write_text(diagnostic + "\n", encoding="utf-8")
    else:
        print(f"B {', '.join(verified)} 验收通过，证据目录 {evidence}")
    return code


if __name__ == "__main__":
    sys.exit(main())
