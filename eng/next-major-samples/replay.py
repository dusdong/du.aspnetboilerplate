#!/usr/bin/env python3
"""在专属 SQL Server 实例对账 Samples 升级、恢复点和同库回切。"""

import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
SPEC = spec_from_file_location("r5_replay", ROOT / "eng/r5-samples-runtime/replay-net10.py")
r5 = module_from_spec(SPEC)
SPEC.loader.exec_module(r5)
sys.path.insert(0, str(ROOT / "eng"))
from next_major_archive import ARCHIVE
from next_major_public import FRAMEWORK_10_6, VERSION
from next_major_runtime import RUNTIME, SDK, check_shared_paths
from r3_template_upgrade_sql import CATALOG
from verify import VerificationError

MAPPING_PATH = ARCHIVE / "candidate-mapping.json"
ENTRY_PATH = r5.ENTRY_BASE
ROLES = ("Migrator", "Web.Host")
FRESH_STAGES = ("baseline", "install", "install-public")
require = r5.require
read = r5.read
write = r5.write
sha = r5.sha
r5.LABEL = "du.next11.samples"


def candidate_shared(loaded, role, dotnet, runtime=RUNTIME):
    asp = "Microsoft.AspNetCore." + ("Hosting" if role == "Web.Host" else "Identity")
    shared = {}
    for name, family in (("System.Private.CoreLib", "Microsoft.NETCore.App"), ("System.Text.Json", "Microsoft.NETCore.App"),
                         (asp, "Microsoft.AspNetCore.App")):
        matches = [row for row in loaded["assemblies"] if row["name"] == name and row["isDefaultContext"]]
        require(len(matches) == 1, f"{role} 应唯一实载 {name}")
        shared[name] = matches[0]
        check_shared_paths(((name, family, matches[0]["path"]),), dotnet, runtime)
    return shared


class Upgrade(r5.Replay):
    def __init__(self, directory, stage, dotnet=None):
        self.directory = directory
        self.private = directory / "work"
        if stage in FRESH_STAGES:
            self.private.mkdir(mode=0o700)
        evidence = directory / stage
        evidence.mkdir()
        super().__init__(self.private, evidence)
        self.dotnet = str(Path(dotnet or shutil.which("dotnet")).resolve())
        self.baseline_dotnet = self.dotnet if stage == "baseline" else None
        self.name = "sts-next11-" + self.run_id
        self.database = "sts_next11_" + self.run_id
        self.volume = self.name + "-data"
        self.keys = ["next11k1" + self.run_id, "next11k2" + self.run_id]
        if stage not in FRESH_STAGES:
            state = read(directory / "baseline/state.json")
            for field in ("run_id", "name", "database", "volume", "keys", "cid", "sql_port", "initial"):
                setattr(self, field, state[field])
            self.baseline_dotnet = state.get("baselineDotnet", str(Path(shutil.which("dotnet")).resolve()))
            require(re.fullmatch(r"[0-9a-f]{12}", self.run_id)
                    and self.name == "sts-next11-" + self.run_id and self.database == "sts_next11_" + self.run_id
                    and self.volume == self.name + "-data", "专属运行身份不符")
            self.password = (self.work / "sql.secret").read_text().strip()
            self.secrets = [self.password]
            self.volume_created = True
            self.hook = self.work / "observer/bin/Release/net10.0/Observer.dll"
        write(evidence / "environment.json", {"stage": stage, "platform": platform.platform(),
              "python": platform.python_version(), "sdk": r5.SDK if stage == "baseline" else SDK,
              "runtime": r5.RUNTIME if stage == "baseline" else RUNTIME,
              "dotnet": self.dotnet, "baselineDotnet": self.baseline_dotnet, "baselineRuntime": r5.RUNTIME, "sqlImage": r5.IMAGE,
              "samples": r5.INPUT["samplesCommit"]})

    def sql(self, name, database, query, *, private=False, check=True):
        if database != self.database + "_restore":
            return super().sql(name, database, query, private=private, check=check)
        primary = self.database
        try:
            self.database = database
            return super().sql(name, database, query, private=private, check=check)
        finally:
            self.database = primary

    def snapshot(self, label):
        db, history = self.migration_history(label + "-history")
        selected = ", ".join(f"N'{key}'" for key in self.keys)
        business = r5.sql_rows(self.sql(label + "-business", self.database, f"""
SELECT Id,TenantId,UserName FROM dbo.AbpUsers WHERE UserName IN ({selected}) AND IsDeleted=0 ORDER BY UserName;
""").stdout)
        catalog = {name: self.sql(label + "-" + name, self.database, query.strip() + ";").stdout
                   for name, query in CATALOG.items()}
        record = {"database": db, "migrations": history, "business": business,
                  "catalogSha256": {name: sha(self.evidence / (label + "-" + name + ".stdout")) for name in catalog}}
        write(self.evidence / (label + "-snapshot.json"), record)
        return record

    def launch(self, role, publish):
        return super().launch(role, publish, dotnet=self.baseline_dotnet)

    def migrate_role(self, publish, providers, *, old, runtime=RUNTIME):
        folder = self.evidence / "Migrator"
        folder.mkdir(exist_ok=True)
        if old:
            self.migrate(publish, providers)
            return
        process = self.migrator = super().launch(
            "Migrator", publish, dotnet=self.baseline_dotnet if runtime == r5.RUNTIME else self.dotnet, runtime=runtime)
        try:
            code = process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            process.kill()
            code = process.wait(timeout=15)
            self.record(step="Migrator-timeout", pid=process.pid, exitCode=code)
            raise
        self.record(step="Migrator-exit", pid=process.pid, exitCode=code)
        if code:
            self.diagnostics("Migrator")
        require(code == 0, "候选 Migrator 执行失败")
        self.match_candidate("Migrator", publish, providers, process.pid, runtime)
        db, history = self.migration_history("migration-history")
        observed = r5.rows(folder / "sql.jsonl")
        require(observed and all(row["pid"] == process.pid and r5.same_database(row, db)
                    and row["migrator"].startswith("Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.")
                    and row["commandId"] and row["clientConnectionId"] and row["sessionId"] > 0
                    for row in observed), "候选迁移命令和独立 SQL 不是同一库")
        write(folder / "result.json", {"pid": process.pid, "exitCode": code, "database": db, "migrations": history})

    def match_candidate(self, role, publish, providers, pid, runtime=RUNTIME):
        loaded = read(self.evidence / role / "loaded.json")
        require(loaded["pid"] == pid, f"{role} 实载 PID 不符")
        allowed_published_only = {"AutoMapper.Collection", "Microsoft.Bcl.Cryptography"}
        if role == "Migrator":
            allowed_published_only.update(("Abp.AutoMapper", "AutoMapper"))
        result = {}
        for name, expected in providers.items():
            matches = [row for row in loaded["assemblies"] if row["name"] == name]
            if not matches and name in allowed_published_only:
                result[name] = expected | {"status": "published-only"}
                continue
            require(len(matches) == 1, f"{role} 应唯一实载 {name}")
            row = matches[0]
            require(row["isDefaultContext"] and row["fullName"] == row["diskFullName"]
                    and Path(row["path"]).resolve() == publish / expected["path"] and row["sha256"] == expected["sha256"],
                    f"{role} 实载 {name} 与发布文件不符")
            result[name] = expected | {"status": "loaded", "observed": row}
        shared = candidate_shared(loaded, role, self.dotnet, runtime)
        write(self.evidence / role / "load-reconciliation.json", {"pid": pid, "assemblies": result, "shared": shared})

    def launch_host(self, publish, searches, *, old):
        self.assert_owner()
        folder = self.evidence / "Web.Host"
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.host_port = listener.getsockname()[1]
        host = f"http://127.0.0.1:{self.host_port}"
        jwt = secrets.token_hex(32)
        self.secrets.append(jwt)
        values = {
            "ASPNETCORE_ENVIRONMENT": "Production", "DOTNET_ENVIRONMENT": "Production",
            "DOTNET_STARTUP_HOOKS": str(self.hook), "R3_TEMPLATE_OBSERVER_DATABASE_GUID": "1",
            "ConnectionStrings__Default":
                f"Server=127.0.0.1,{self.sql_port};Initial Catalog={self.database};User ID=sa;"
                f"Password={self.password};Encrypt=True;TrustServerCertificate=True",
            "Authentication__JwtBearer__SecurityKey": jwt, "Authentication__IdentitySession__IsEnabled": "false",
            "Kestrel__Endpoints__Http__Url": host, "App__CorsOrigins": host,
            "App__ServerRootAddress": host + "/", "App__ClientRootAddress": host + "/",
            "R3_TEMPLATE_OBSERVER_MODE": "host", "R3_TEMPLATE_OBSERVER_EVIDENCE": str(folder / "loaded.json"),
            "R3_TEMPLATE_OBSERVER_REQUESTS": str(folder / "sql.jsonl"),
            "R3_TEMPLATE_OBSERVER_SEARCHES": json.dumps(searches),
        }
        dotnet, runtime = (self.baseline_dotnet, r5.RUNTIME) if old else (self.dotnet, RUNTIME)
        command = [dotnet, "exec", "--fx-version", runtime, ENTRY_PATH + "Web.Host.dll"]
        with (self.work / "Web.Host.log").open("wb") as log:
            self.host = subprocess.Popen(command, cwd=publish, env=self.env | values,
                                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        self.record(step="Web.Host-start", command=command, cwd=str(publish), pid=self.host.pid,
                    environment={k: ("<private>" if k in {"ConnectionStrings__Default",
                         "Authentication__JwtBearer__SecurityKey"} else v) for k, v in values.items()})
        self.host_shutdown_attempted = False

    def host_role(self, publish, providers, *, actions, old, local=False):
        folder = self.evidence / "Web.Host"
        folder.mkdir(exist_ok=True)
        markers = {f"{action}-{index}": secrets.token_hex(16) for index, (action, _) in enumerate(actions)
                   if action != "create"}
        searches = {markers[f"{action}-{index}"]: self.keys[key] for index, (action, key) in enumerate(actions)
                    if action != "create"}
        write(folder / "requests.json", {"markers": markers, "searches": searches})
        password = "Sts!" + secrets.token_hex(12)
        self.secrets.append(password)
        updates = ["SET XACT_ABORT ON; BEGIN TRANSACTION;"]
        for tenant, secret in (("=1", password), ("IS NULL", secrets.token_hex(24))):
            updates.append(f"UPDATE dbo.AbpUsers SET [Password]=N'{r5.password_hash(secret)}', "
                           "SecurityStamp=CONVERT(nvarchar(36),NEWID()) "
                           f"WHERE TenantId {tenant} AND UserName=N'admin' AND IsDeleted=0; "
                           "IF @@ROWCOUNT<>1 THROW 51001,'Expected one isolated admin',1;")
        self.sql("rotate-admin", self.database, "\n".join([*updates, "COMMIT;"]), private=True)
        self.launch_host(publish, searches, old=old)
        try:
            def ready():
                require(self.host.poll() is None, f"Host 启动失败 {self.host.returncode}")
                try:
                    code, _ = self.request("GET", "/swagger/v1/swagger.json", label="host-ready")
                    return code == 200
                except ConnectionRefusedError:
                    return False

            r5.wait_until(ready, "Web.Host")
            code, raw = self.request("POST", "/api/TokenAuth/Authenticate", label="login",
                                     body={"userNameOrEmailAddress": "admin", "password": password})
            require(code == 200, f"登录失败 {code}")
            token = json.loads(raw)["result"]["accessToken"]
            self.secrets.append(token)
            code, raw = self.request("GET", "/api/services/app/Session/GetCurrentLoginInformations", token=token, label="session")
            (folder / "session.body").write_bytes(raw)
            session = json.loads(raw)["result"]
            require(code == 200 and session["tenant"]["id"] == 1 and session["tenant"]["tenancyName"] == "Default"
                    and session["user"]["id"] == 2 and session["user"]["userName"] == "admin", "默认租户会话不符")
            result = []
            for index, (action, key) in enumerate(actions):
                label = f"{action}-{index}"
                result.append(self.user_operation(folder, label, action, self.keys[key], markers.get(label), token))
            self.check_observed_queries(folder, searches, result)
        except r5.REPLAY_ERRORS:
            self.diagnostics("Web.Host")
            raise
        finally:
            self.stop_host()
        if old and not local:
            r5.match_loaded(self.evidence, "Web.Host", self.host.pid, publish, providers)
        else:
            self.match_candidate("Web.Host", publish, providers, self.host.pid, r5.RUNTIME if old else RUNTIME)
        write(folder / "result.json", {"pid": self.host.pid, "exitCode": self.host.returncode,
              "actions": result, "database": self.initial})

    def user_operation(self, folder, label, action, key, marker, token):
        if action == "create":
            password = "Sts!" + secrets.token_hex(12)
            self.secrets.append(password)
            code, raw = self.request("POST", r5.USER_PATH + "Create", token=token, label=label,
                     body={"userName": key, "name": "Samples", "surname": "Next11",
                           "emailAddress": key + "@example.invalid", "isActive": True, "roleNames": [], "password": password})
        else:
            query = urlencode({"Keyword": key, "SkipCount": 0, "MaxResultCount": 10, "r3RollbackRequest": marker})
            code, raw = self.request("GET", r5.USER_PATH + "GetAll?" + query,
                                     token=None if action == "anonymous" else token, label=label)
        (folder / f"{label}.body").write_bytes(raw)
        outcome = {"action": action, "key": key, "marker": marker, "status": code}
        if action == "anonymous":
            require(code == 401 and (not raw or json.loads(raw).get("result") is None), "匿名应返回 401 且无业务行")
            return outcome
        require(code == 200, f"{label} 实际返回 {code}")
        data = json.loads(raw)["result"]
        if action == "read":
            require(data["totalCount"] == 1 and len(data["items"]) == 1, f"{label} 未唯一读回")
            data = data["items"][0]
        require(data["userName"] == key and data["id"] > 0, f"{label} 业务键不符")
        sql = self.sql(label + "-sql", self.database, r5.SQL_IDENTITY + f"""
SELECT Id,TenantId,UserName FROM dbo.AbpUsers WHERE UserName=N'{key}' AND IsDeleted=0;
SELECT TenantId,UserName FROM dbo.AbpUsers WHERE Id=2 AND IsDeleted=0;
SELECT TenancyName FROM dbo.AbpTenants WHERE Id=1 AND IsDeleted=0;
""")
        db, user, admin, tenant = r5.sql_rows(sql.stdout)
        require(r5.same_database(r5.identity(db), self.initial) and user == [str(data["id"]), "1", key]
                and admin == ["1", "admin"] and tenant == ["Default"], f"{label} 与同库 SQL 不符")
        return outcome | {"id": data["id"], "tenantId": 1}

    def check_observed_queries(self, folder, searches, outcomes):
        events = r5.rows(folder / "sql.jsonl")
        require(all(event["pid"] == self.host.pid and event["requestId"] in searches for event in events),
                "Host 观察器 PID 或请求标记不符")
        for outcome in outcomes:
            marker = outcome["marker"]
            if not marker:
                continue
            start, *commands, end = [event for event in events if event["requestId"] == marker]
            require(start["kind"] == "request" and start["path"] == r5.USER_PATH + "GetAll"
                    and start["keyword"] == outcome["key"] and end["kind"] == "response"
                    and end["status"] == outcome["status"] and start["activityId"]
                    and all(event["activityId"] == start["activityId"] for event in [*commands, end]),
                    "Host 查询请求与响应观测不符")
            if outcome["action"] == "anonymous":
                require(not commands, "匿名请求执行了受保护查询")
                continue
            connections = [event for event in commands if event["kind"] == "connection"]
            completed = [event for event in commands if event["kind"] == "completed"]
            require(len(commands) == 4 and len(connections) == len(completed) == 2
                    and {event["step"] for event in connections} == {"count", "list"}
                    and all(r5.same_database(event, self.initial) and event["sessionId"] > 0 and event["clientConnectionId"]
                            for event in connections)
                    and {(event["step"], event["commandId"]) for event in connections}
                    == {(event["step"], event["commandId"]) for event in completed}, "Host 计数及取数连接未完成同库对账")

    def recovery_probe(self, publish, providers):
        source = self.database
        target = source + "_restore"
        media = f"/var/opt/mssql/data/{source}-pre.bak"
        self.sql("backup-pre-upgrade", "master", f"""
BACKUP DATABASE [{source}] TO DISK=N'{media}' WITH COPY_ONLY,CHECKSUM,NAME=N'Samples Next11 pre-upgrade';
RESTORE VERIFYONLY FROM DISK=N'{media}' WITH CHECKSUM;
SELECT database_name,backup_set_uuid,is_copy_only,has_backup_checksums
FROM msdb.dbo.backupset WHERE name=N'Samples Next11 pre-upgrade';
""")
        self.assert_owner()
        backup = self.evidence / "pre-upgrade.bak"
        self.run("copy-recovery-point", ["docker", "cp", f"{self.cid}:{media}", str(backup)])
        backup.chmod(0o600)
        digest = sha(backup)
        media_digest = self.run("verify-backup-digest", ["docker", "exec", self.cid, "sha256sum", media]).stdout.split()[0]
        require(media_digest == digest, "数据库恢复点摘要不符")
        self.sql("restore-validation-db", "master", f"""
IF DB_ID(N'{target}') IS NOT NULL THROW 51002,'Expected a new restore database',1;
RESTORE DATABASE [{target}] FROM DISK=N'{media}' WITH CHECKSUM,
MOVE N'{source}' TO N'/var/opt/mssql/data/{target}.mdf',
MOVE N'{source}_log' TO N'/var/opt/mssql/data/{target}_log.ldf', RECOVERY;
""")
        primary_db = self.initial
        self.database = target
        self.reset_evidence(self.directory / "restored")
        try:
            probe = self.sql("restored-identity", target, r5.SQL_IDENTITY)
            self.initial = r5.identity(r5.sql_rows(probe.stdout)[0])
            require(self.initial["serverName"] == primary_db["serverName"] and self.initial["database"] == target
                    and self.initial["databaseId"] != primary_db["databaseId"]
                    and self.initial["databaseGuid"] != primary_db["databaseGuid"], "恢复验证库归属不符")
            restored = self.snapshot("recovered")
            baseline = read(self.directory / "baseline/pre-upgrade-snapshot.json")
            require(all(restored[field] == baseline[field] for field in ("migrations", "business", "catalogSha256")),
                    "恢复库结构、历史或 K1 不符")
            self.host_role(publish, providers, actions=[("read", 0)], old=True)
            write(self.evidence / "backup.json", {"backupSha256": digest, "database": self.initial, "source": primary_db})
        finally:
            self.database = source
            self.initial = primary_db
            self.reset_evidence(self.directory / "baseline")

    def reset_evidence(self, path):
        path.mkdir(exist_ok=True)
        self.evidence = path
        self.log_path = path / "commands.jsonl"


def baseline(replay, index):
    write(replay.evidence / "inputs.json", {"pickupIndexSha256": sha(index), "pickupIndex": str(index),
          "oldInputSha256": sha(ROOT / "eng/r5-samples-runtime/net10-input.json")})
    originals = read(index)["originals"]
    old = {role: r5.stage(originals["net10.0-" + role], role, replay.evidence, replay.work, replay.run) for role in ROLES}
    rollback_host = replay.work / "rollback-Web.Host/publish"
    shutil.copytree(old["Web.Host"][0], rollback_host)
    require(r5.published_files(rollback_host) == old["Web.Host"][3], "封存回切 Host 副本摘要不符")
    replay.build_observer(dotnet=replay.baseline_dotnet)
    replay.start_sql()
    replay.create_database()
    replay.migrate_role(*old["Migrator"][:2], old=True)
    replay.host_role(*old["Web.Host"][:2], actions=[("create", 0), ("read", 0)], old=True)
    state = replay.snapshot("pre-upgrade")
    require(len(state["business"]) == 1 and state["business"][0][2] == replay.keys[0], "旧库未写入唯一 K1")
    replay.recovery_probe(*old["Web.Host"][:2])
    for role, (_, _, original, full, records) in old.items():
        require(r5.published_files(original) == full and all(sha(p) == expected for p, expected in records.items()),
                f"旧 {role} 保管原件发生变化")
    write(replay.evidence / "state.json", {key: getattr(replay, key)
          for key in ("run_id", "name", "database", "volume", "keys", "cid", "sql_port", "initial")}
          | {"baselineDotnet": replay.baseline_dotnet})
    print(f"旧应用和备份恢复已通过，专属 SQL 实例 {replay.cid} 等待候选")


def same_state(left, right, fields):
    return r5.same_database(left["database"], right["database"]) and all(left[field] == right[field] for field in fields)


def upgrade(replay, args):
    from build import build_candidates

    stage = replay.evidence
    setup = read(replay.directory / "baseline/state.json")
    original = read(replay.directory / "baseline/pre-upgrade-snapshot.json")
    require((replay.directory / "restored/backup.json").is_file(), "缺少真实恢复读回证明")
    old = replay.work / "rollback-Web.Host/publish"
    old_record = read(replay.directory / "baseline/Web.Host/input/publish-full-readback.json")
    require(r5.published_files(old) == old_record, "回切 Host 发布副本不是原版")
    candidate = build_candidates(replay, args.feed, args.checksums, args.candidate_commit,
                                 stage / "build", public=args.public, production_candidate=args.production_candidate,
                                 release_version=args.release_version)
    candidate_input = read(stage / "build/candidate.json")
    replay.reset_evidence(stage)
    replay.assert_owner()
    before = replay.snapshot("before-candidate")
    stable = ("migrations", "catalogSha256")
    require(same_state(before, original, (*stable, "business")), "候选启动之前原隔离库状态不符")
    replay.migrate_role(*candidate["Migrator"], old=False)
    migrated = replay.snapshot("after-candidate-migration")
    require(same_state(migrated, before, (*stable, "business")), "候选迁移改变了同库历史、结构或 K1")
    replay.host_role(*candidate["Web.Host"],
                     actions=[("anonymous", 0), ("read", 0), ("create", 1), ("read", 1)], old=False)
    after = replay.snapshot("after-candidate-write")
    require(same_state(after, before, stable) and len(after["business"]) == 2
            and after["business"][0] == before["business"][0]
            and after["business"][1][1:] == ["1", setup["keys"][1]], "候选提交后 K1/K2 或结构不符")

    replay.reset_evidence(stage / "rollback")
    require(r5.published_files(old) == old_record, "回切 Host 发布副本不是原版")
    providers = read(replay.directory / "baseline/Web.Host/providers.json")
    replay.host_role(old, providers, actions=[("read", 0), ("read", 1)], old=True)
    reverted = replay.snapshot("after-rollback")
    require(same_state(reverted, after, (*stable, "business")), "旧版回切后业务、历史或结构不符")
    write(stage / "result.json", {"runId": replay.run_id, "candidateCommit": candidate_input["frameworkCommit"],
          "database": reverted["database"], "baseline": original["business"], "candidate": after["business"],
          "rollback": reverted["business"], "migrationCount": len(reverted["migrations"]), "structureUnchanged": True,
          "rollbackRestoredBackup": False})


def install_candidate(replay, production_candidate=None, release_version=None):
    from build import build_candidates

    stage = replay.evidence
    public = production_candidate is None
    builds = build_candidates(replay, None, None, None, stage / "build",
                              public=public, production_candidate=production_candidate, release_version=release_version)
    candidate_input = read(stage / "build/candidate.json")
    replay.reset_evidence(stage)
    replay.build_observer(sdk=SDK, dotnet=replay.dotnet)
    replay.start_sql()
    replay.create_database()
    replay.migrate_role(*builds["Migrator"], old=False)
    replay.host_role(*builds["Web.Host"], actions=[("create", 0), ("anonymous", 0), ("read", 0)], old=False)
    installed = replay.snapshot("public-install" if public else "candidate-install")
    require(len(installed["business"]) == 1 and installed["business"][0][2] == replay.keys[0],
            "新装专属库未读回唯一业务记录")
    write(stage / "result.json", {"runId": replay.run_id, "frameworkCommit": candidate_input["frameworkCommit"],
          "database": installed["database"], "migrationCount": len(installed["migrations"]),
          "business": installed["business"]})


def release_resources(replay, evidence):
    replay.reset_evidence(evidence)
    try:
        replay.cleanup()
    finally:
        if not replay.cid or replay.container_removed:
            shutil.rmtree(replay.work)
        write(evidence / "resources.json", {"hostExited": replay.host.poll() is not None if replay.host else None,
              "migratorExited": replay.migrator.poll() is not None if replay.migrator else None,
              "containerRemoved": replay.container_removed, "volumeRemoved": replay.volume_removed,
              "privateWorkRemoved": not replay.work.exists()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stage = parser.add_subparsers(dest="stage", required=True)
    local = stage.add_parser("servicing")
    local.add_argument("--run", type=Path, required=True)
    local.add_argument("--servicing", type=Path, required=True)
    local.add_argument("--servicing-sha256", required=True)
    local.add_argument("--dotnet", type=Path, default=shutil.which("dotnet"))
    old = stage.add_parser("baseline")
    old.add_argument("--run", type=Path, required=True)
    old.add_argument("--old-index", type=Path, required=True)
    new = stage.add_parser("upgrade")
    new.add_argument("--run", type=Path, required=True)
    new.add_argument("--feed", type=Path)
    new.add_argument("--checksums", type=Path)
    new.add_argument("--candidate-commit")
    new.add_argument("--public", action="store_true", help="仅使用匿名已核实的 nuget.org 签后包")
    new.add_argument("--production-candidate", type=Path, help="正式候选归档根目录")
    new.add_argument("--attempt", type=int, default=1, choices=range(1, 20))
    install = stage.add_parser("install")
    install.add_argument("--run", type=Path, required=True)
    install.add_argument("--production-candidate", type=Path, required=True, help="正式候选归档根目录")
    public_install = stage.add_parser("install-public")
    public_install.add_argument("--run", type=Path, required=True)
    for command in (new, public_install):
        command.add_argument("--release-version", choices=(VERSION, FRAMEWORK_10_6))
    end = stage.add_parser("cleanup")
    end.add_argument("--run", type=Path, required=True)
    for command in (old, new, install, public_install):
        command.add_argument("--dotnet", type=Path, default=shutil.which("dotnet"))
    args = parser.parse_args()
    if args.stage == "servicing":
        from servicing_replay import run_local
        return run_local(args)
    if args.stage == "upgrade":
        local = (args.feed, args.checksums, args.candidate_commit)
        modes = (args.public, args.production_candidate is not None, all(local))
        if sum(modes) != 1 or (any(local) and not all(local)):
            parser.error("公开升级、正式候选目录和三个历史候选取件参数只能择一使用")
        if args.release_version and not args.public:
            parser.error("--release-version 只能用于 --public 升级")
        if all(local):
            args.feed, args.checksums = args.feed.resolve(), args.checksums.resolve()
    if getattr(args, "production_candidate", None) is not None:
        args.production_candidate = args.production_candidate.resolve()
    os.umask(0o077)
    name = f"upgrade-{args.attempt}" if args.stage == "upgrade" else args.stage
    replay = Upgrade(args.run.resolve(), name, getattr(args, "dotnet", None))
    evidence = replay.evidence
    code = 0
    try:
        if args.stage == "baseline":
            baseline(replay, args.old_index.resolve())
        if args.stage == "upgrade":
            upgrade(replay, args)
        if args.stage in ("install", "install-public"):
            install_candidate(replay, getattr(args, "production_candidate", None),
                              getattr(args, "release_version", None))
    except (*r5.REPLAY_ERRORS, VerificationError) as error:
        print(str(error), file=sys.stderr)
        (evidence / "failure.txt").write_text(str(error) + "\n", encoding="utf-8")
        code = 1
    except KeyboardInterrupt:
        (evidence / "failure.txt").write_text("操作已中断\n", encoding="utf-8")
        code = 130
    finally:
        # 冷还原准备或发布失败时保留原库，便于排障后用新的工作副本重试。
        candidate_started = (evidence / "Migrator/sql.jsonl").exists() or replay.migrator is not None
        if (args.stage == "baseline" and code or args.stage in ("cleanup", "install", "install-public")
                or args.stage == "upgrade" and (not code or candidate_started)):
            try:
                release_resources(replay, evidence / "cleanup")
            except r5.REPLAY_ERRORS as error:
                (evidence / "cleanup/failure.txt").write_text(str(error) + "\n", encoding="utf-8")
                print(str(error), file=sys.stderr)
                code = 1
    (evidence / "exit").write_text(str(code) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
