#!/usr/bin/env python3
"""用独立摘要和脱敏原件复核两代 Samples 实载、迁移及认证证据。"""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


INPUT = Path(__file__).with_name("net10-input.json")
ROLES = ("Migrator", "Web.Host")
SQL = "Microsoft.Data.SqlClient"
JWT = "Microsoft.AspNetCore.Authentication.JwtBearer"
DB_FIELDS = ("serverName", "database", "databaseId", "databaseGuid")
EF_CONTEXT = "SimpleTaskSystem.EntityFrameworkCore.SimpleTaskSystemDbContext"
USER_PATH = "/api/services/app/User/GetAll"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    records = []
    with path.open("rb") as source:
        for line_number, line in enumerate(source, start=1):
            location = f"{path}:{line_number}"
            try:
                record = json.loads(line.decode("utf-8"))
            except UnicodeDecodeError as error:
                raise ValueError(f"{location}: UTF-8 无法解码（行内字节 {error.start + 1}）") from error
            except json.JSONDecodeError as error:
                raise ValueError(f"{location}: JSON 无法解析（列 {error.colno}）") from error
            require(isinstance(record, dict), f"{location}: 证据行应为 JSON 对象")
            records.append(record)
    return records


def one(items, detail):
    require(len(items) == 1, detail)
    return items[0]


def verify_manifest(folder, manifest):
    checks = {}
    for line in manifest.read_text(encoding="ascii").splitlines():
        expected, path = line.split("  ", 1)
        relative = PurePosixPath(path)
        require(not relative.is_absolute() and ".." not in relative.parts
                and path == relative.as_posix() and path not in checks, f"清单路径无效或重复 {path}")
        actual = digest(folder / path) if (folder / path).is_file() else "缺失"
        checks[path] = {"expected": expected, "actual": actual}
    files = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    mismatches = {path: row for path, row in checks.items() if row["expected"] != row["actual"]}
    unlisted = sorted(files - checks.keys())
    return {"passed": len(checks) == 85 and not mismatches and not unlisted,
            "manifestSha256": digest(manifest), "listed": len(checks),
            "matched": len(checks) - len(mismatches), "mismatches": mismatches, "unlisted": unlisted}


class Run:
    def __init__(self, folder, major, patch, samples_commit):
        self.folder = folder
        self.tfm = f"net{major}.0"
        self.patch = patch
        self.environment = read(folder / "environment.json")
        require(self.environment["samplesCommit"] == samples_commit and self.environment["runtime"] == patch,
                "运行登记的 Samples 提交或共享框架补丁不符")
        self.registration = read(folder / "registration.json")
        self.command_path = folder / "commands.jsonl"
        self.commands = rows(self.command_path)

    def located_command(self, step):
        return one([(line, command) for line, command in enumerate(self.commands, start=1) if command.get("step") == step],
                   f"{self.command_path}: {step} 命令记录缺失或重复")

    def command(self, step):
        _, command = self.located_command(step)
        return command

    def loaded(self, role, name):
        record = read(self.folder / role / "loaded.json")
        matches = [item for item in record["assemblies"] if item["name"] == name and item["isDefaultContext"]]
        item = one(matches, f"{name} 默认加载上下文资产缺失或重复")
        require(item["path"] and item["fullName"] == item["diskFullName"], f"{name} 实载程序集身份不符")
        return record["pid"], item

    def process(self, role):
        root = self.folder / role / "input"
        name = f"SimpleTaskSystem.{role}"
        dll = name + ".dll"
        config = read(root / f"{name}.runtimeconfig.json")["runtimeOptions"]
        require(config["tfm"] == self.tfm, "入口 runtimeconfig TFM 不符")
        start = self.command(role + "-start")
        stop = self.command(role + "-exit")
        command = ["dotnet", "exec", "--fx-version", self.patch, dll]
        if role == "Migrator":
            command.append("-q")
        pid, loaded = self.loaded(role, name)
        path = PurePosixPath(start["cwd"]) / dll
        require(start["command"] == command and start["pid"] == pid == stop["pid"] and pid > 0
                and stop["exitCode"] == 0 and PurePosixPath(loaded["path"]) == path, "入口、PID 或退出记录不符")
        require(loaded["sha256"] == digest(root / dll) == read(root / "publish-full-readback.json")[dll],
                "入口 DLL 与发布或实载摘要不符")
        paths = [PurePosixPath(row["path"]).parts for row in read(self.folder / role / "loaded.json")["assemblies"]
                 if row["path"]]
        for framework in ("Microsoft.NETCore.App", "Microsoft.AspNetCore.App"):
            versions = {parts[parts.index(framework) + 1] for parts in paths if framework in parts[:-1]}
            require(versions == {self.patch}, f"{framework} 实载补丁不符 {sorted(versions)}")
        return {"pid": pid, "entry": dll, "runtimePatch": self.patch, "exitCode": stop["exitCode"]}

    def provider(self, role, package, version, member, published):
        root = self.folder / role / "input"
        name = f"SimpleTaskSystem.{role}"
        assets_path = root / "project.assets.json"
        deps_path = root / f"{name}.deps.json"
        capture = read(root / "capture.json")
        require((capture["project"], capture["assembly"], capture["target"]) == (name, name, self.tfm)
                and capture["assetsSha256"] == digest(assets_path)
                and capture["depsSha256"] == digest(deps_path)
                and capture["manifestSha256"] == digest(root / "publish-sha256.json"),
                "独立构建记录与入口、TFM、assets、deps 或留存清单不符")
        assets, deps = read(assets_path), read(deps_path)
        require(assets["project"]["restore"]["projectName"] == name, "assets 根项目不符")
        dep_target = deps["runtimeTarget"]["name"]
        require(dep_target == f".NETCoreApp,Version=v{self.tfm[3:]}", "deps 的运行目标不符")
        package_key = f"{package}/{version}"
        for target in (assets["targets"][self.tfm], deps["targets"][dep_target]):
            actual_keys = [key for key in target if key.split("/", 1)[0].casefold() == package.casefold()]
            require(actual_keys == [package_key], f"还原或发布解析身份不符 {actual_keys}")
            if package == SQL:
                selected = target[package_key]["runtimeTargets"].get(member, {})
                require(selected.get("assetType") == "runtime" and selected.get("rid") == "unix",
                        f"还原或发布图缺少 Unix 运行成员 {member}")
            else:
                require(member in target[package_key]["runtime"], f"还原或发布图缺少运行成员 {member}")

        nupkg = root / f"{package.lower()}.{version}.nupkg"
        content_hash = assets["libraries"][package_key]["sha512"]
        require(content_hash and deps["libraries"][package_key]["sha512"] == f"sha512-{content_hash}",
                f"assets 和 deps 的 NuGet 内容摘要不符 {nupkg.name}")
        with ZipFile(nupkg) as zip_file:
            nuspec = ElementTree.fromstring(zip_file.read(f"{package}.nuspec"))
            metadata = nuspec.find("{*}metadata")
            require(metadata is not None and metadata.findtext("{*}id") == package
                    and metadata.findtext("{*}version") == version, f"原包 nuspec 身份不符 {nupkg.name}")
            require(zip_file.namelist().count(member) == 1, f"原包成员缺失或重复 {member}")
            expected = sha256(zip_file.read(member)).hexdigest()
        actual = digest(root / "published" / published)
        provider = read(self.folder / role / "providers.json")[package]
        record = {"package": package, "version": version, "nupkg": nupkg.name, "nupkgSha256": digest(nupkg),
                  "member": member, "publishPath": published, "sha256": expected}
        require(provider == record, f"原包成员与采集登记不符 {member}")
        require(actual == expected, f"发布文件 {published} 与精确包成员 {member} 不符，预期 {expected}，实算 {actual}")
        require(read(root / "publish-full-readback.json")[published] == expected, "完整发布清单的资产摘要不符")
        pid, loaded = self.loaded(role, package)
        start = self.command(role + "-start")
        require(pid == start["pid"] and PurePosixPath(loaded["path"]) == PurePosixPath(start["cwd"]) / published
                and loaded["sha256"] == expected, f"实际 PID、加载路径或摘要与 {published} 不符")
        return {**record, "pid": pid, "loadedPath": loaded["path"]}

    def read_database(self, step):
        command = self.command(step)
        container = self.registration["containerId"]
        database = self.registration["database"]
        args = command["command"]
        require(command["exitCode"] == 0 and args[:2] == ["docker", "exec"] and container in args
                and args[args.index("-d") + 1] == database["database"], f"{step} 使用的独立 SQL 容器、库或退出码不符")
        require(container.startswith(database["serverName"]), f"{step} 的容器与 SQL Server 实例不符")
        content = (self.folder / f"{step}.stdout").read_text(encoding="utf-8").splitlines()
        instance, *data = [line.split("\t") for line in content if line.strip()]
        server, database, db_id, guid, session, version, edition = instance
        db = dict(zip(DB_FIELDS, (server, database, int(db_id), guid.lower())))
        require(self.same_database(db) and int(session) > 0, f"{step} 的独立 SQL 读回库身份不符")
        return {**db, "sessionId": int(session), "productVersion": version, "edition": edition}, data

    def same_database(self, row):
        expected = self.registration["database"]
        return all(str(row[key]).lower() == str(expected[key]).lower() for key in DB_FIELDS)

    def migrate(self, migration_ids):
        pid = self.command("Migrator-start")["pid"]
        require(self.command("Migrator-exit")["exitCode"] == 0, "Migrator 退出码非零")
        db, data = self.read_database("migration-history")
        require(all(len(row) == 2 and row[1].strip() for row in data), "迁移历史缺少实写 ProductVersion")
        require([row[0] for row in data] == migration_ids, "29 个有序 MigrationId 不符")
        observation_path = self.folder / "Migrator/sql.jsonl"
        observed = rows(observation_path)
        require(observed, f"{observation_path}: 没有迁移命令记录")
        first_seen = {}
        for line_number, event in enumerate(observed, start=1):
            location = f"{observation_path}:{line_number}"
            migrator = event.get("migrator")
            require(isinstance(migrator, str), f"{location}: migrator 应为字符串")
            session_id = event.get("sessionId")
            ids = ("commandId", "connectionId", "clientConnectionId")
            require(event.get("pid") == pid and all(field in event for field in DB_FIELDS)
                    and self.same_database(event) and type(session_id) is int and session_id > 0
                    and all(isinstance(event.get(field), str) and event[field] for field in ids)
                    and event.get("context") == EF_CONTEXT
                    and migrator.startswith("Microsoft.EntityFrameworkCore.Migrations.Internal.Migrator.")
                    and event.get("eventName") == "Microsoft.EntityFrameworkCore.Database.Command.CommandExecuting",
                    f"{location}: 迁移命令的 PID、命令身份或实连库不符")
            command_id = event["commandId"]
            require(command_id not in first_seen,
                    f"{location}: commandId {command_id} 重复，首次见于第 {first_seen.get(command_id)} 行")
            first_seen[command_id] = line_number
        history = [{"migrationId": mid, "productVersion": version} for mid, version in data]
        result = read(self.folder / "Migrator/result.json")
        require(result == {"pid": pid, "exitCode": 0, "database": db, "migrations": history},
                "迁移独立 SQL 与入口结果登记不符")
        return {"pid": pid, "database": db, "commandCount": len(observed), "migrations": history}

    def host(self):
        folder = self.folder / "Web.Host"
        pid = self.command("Web.Host-start")["pid"]
        key = self.registration["businessKey"]
        markers = self.registration["markers"]
        require(isinstance(markers, dict), f"{self.folder / 'registration.json'}: Host markers 应为 JSON 对象")
        tenant = self.registration["tenant"]
        db, data = self.read_database("host-readback")
        user_row, admin_row, tenant_row = data
        user_id = int(user_row[0])
        require(user_id > 0 and user_row == [str(user_id), "1", key]
                and admin_row == ["2", "1", "admin"] and tenant_row == ["1", "Default"]
                and tenant == {"id": 1, "tenancyName": "Default"}, "独立 SQL 的唯一用户、管理员或租户不符")
        user = {"id": user_id, "userName": key}
        admin = {"id": 2, "userName": "admin"}

        def body(label, status, authenticated):
            raw = (folder / f"{label}.body").read_bytes()
            step = "create-user" if label == "create" else label
            line_number, http = self.located_command(step)
            location = f"{self.command_path}:{line_number} {step}"
            headers = http.get("requestHeaders")
            require(isinstance(headers, dict), f"{location}: requestHeaders 应为 JSON 对象")
            require(http.get("status") == status and http.get("hostPid") == pid and http.get("bodyBytes") == len(raw)
                    and headers.get("Abp-TenantId") == "1"
                    and headers.get("Authorization") == ("<private>" if authenticated else None),
                    f"{location}: 状态、Host PID、原始响应长度、租户头或授权头不符")
            return http, json.loads(raw) if raw else None, location

        def has(expected, actual):
            return isinstance(actual, dict) and all(actual.get(field) == value for field, value in expected.items())

        _, session, _ = body("session", 200, authenticated=True)
        _, created, _ = body("create", 200, authenticated=True)
        require(has(admin, session["result"]["user"]) and has(tenant, session["result"]["tenant"]),
                f"{folder / 'session.body'}: 原始会话响应与同库独立 SQL 不符")
        require(has(user, created["result"]), f"{folder / 'create.body'}: 原始创建响应与同库独立 SQL 不符")
        events = rows(folder / "sql.jsonl")
        for event in events:
            require(event["pid"] == pid and event["requestId"] in markers.values(),
                    f"Host 请求记录归属不符，预期 PID {pid} 和本轮标记，实际 PID {event['pid']} 标记 {event['requestId']}")
        results = {}
        for label, status in (("anonymous", 401), ("authorized", 200)):
            http, payload, location = body(label, status, authenticated=label == "authorized")
            address = http.get("url")
            require(isinstance(address, str), f"{location}: url 应为字符串")
            try:
                url = urlsplit(address)
            except ValueError as error:
                raise ValueError(f"{location}: url 无法解析") from error
            require(url.scheme == "http" and url.hostname == "127.0.0.1" and http["method"] == "GET"
                    and url.path == USER_PATH and parse_qs(url.query) ==
                    {"Keyword": [key], "SkipCount": ["0"], "MaxResultCount": ["10"],
                     "r3RollbackRequest": [markers[label]]}, f"{location}: HTTP 路径、分页、查找键或标记不符")
            related = [event for event in events if event["requestId"] == markers[label]]
            require(len(related) in (2, 6), f"{label} 请求缺少起止或 SQL 记录")
            request, *queries, response = related
            require(request["kind"] == "request" and request["method"] == "GET" and request["path"] == USER_PATH
                    and request["keyword"] == key and request["activityId"]
                    and all(event["activityId"] == request["activityId"] for event in related)
                    and response["kind"] == "response" and response["status"] == status,
                    f"{label} 的请求/响应、ActivityId 或状态归属不符")
            if label == "anonymous":
                empty = http["bodyBytes"] == 0
                require(not queries and (empty or (payload["result"] is None and payload["success"] is False)),
                        "匿名 401 原始响应或 SQL 记录出现业务数据")
            else:
                listing = payload["result"]
                require(payload["success"] is True and listing["totalCount"] == 1 and len(listing["items"]) == 1
                        and has(user, listing["items"][0]),
                        f"{folder / 'authorized.body'}: Bearer 200 原始响应的唯一用户与同库 SQL 不符")
                require(len(queries) == 4, "Bearer 200 缺少查询连接或完成记录")
                for step, conn, done in zip(("count", "list"), queries[::2], queries[1::2]):
                    require(conn["kind"] == "connection" and done["kind"] == "completed"
                            and conn["step"] == done["step"] == step and conn["commandId"] == done["commandId"]
                            and self.same_database(conn) and conn["sessionId"] > 0 and conn["clientConnectionId"]
                            and conn["connectionId"] and conn["context"] == EF_CONTEXT,
                            f"Bearer {step} SQL 未对上当前连接或完成命令")
            results[label] = {"status": status, "bodyBytes": http["bodyBytes"], "marker": markers[label],
                              "activityId": request["activityId"], "sqlConnections": queries[::2]}
        result = read(folder / "result.json")
        require(result == {"pid": pid, "database": db, "markers": markers, "tenant": tenant,
                           "user": user, "sessionUser": admin, "anonymous": 401, "authorized": 200, "totalCount": 1},
                "Host 结果登记与独立 SQL 或原始请求不符")
        return {"pid": pid, "database": db, "tenant": tenant, "user": user, "sessionUser": admin, **results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--net9", nargs=2, type=Path, required=True, metavar=("原件目录", "独立摘要"))
    parser.add_argument("--net10", nargs=2, type=Path, required=True, metavar=("原件目录", "独立摘要"))
    args = parser.parse_args()
    inputs = read(INPUT)
    report = {}

    def check(name, method, *args):
        try:
            result = method(*args)
            report[name] = {"passed": True, **result} if isinstance(result, dict) else {"passed": True}
            return result
        except (OSError, ValueError, KeyError, IndexError, TypeError, BadZipFile, ElementTree.ParseError) as error:
            report[name] = {"passed": False, "error": str(error)}
            return None

    runs = []
    for t, arguments, patch, sql_version, sql_tfm in (
        (9, args.net9, "9.0.10", "5.1.6", "net6.0"),
        (10, args.net10, "10.0.15", "6.1.7", "net9.0"),
    ):
        label = f"net{t}.0"
        folder, manifest = arguments
        check(f"{label}/独立摘要", verify_manifest, folder, manifest)
        run = check(f"{label}/运行登记", Run, folder, t, patch, inputs["samplesCommit"])
        if run is None:
            continue
        runs.append(run)
        for role in ROLES:
            entry = f"{label}/{role}"
            check(f"{entry}/进程", run.process, role)
            unix = f"runtimes/unix/lib/{sql_tfm}/{SQL}.dll"
            check(f"{entry}/{SQL}", run.provider, role, SQL, sql_version, unix, unix)
            if role == "Web.Host":
                check(f"{entry}/{JWT}", run.provider, role, JWT, patch, f"lib/{label}/{JWT}.dll", JWT + ".dll")
                check(f"{entry}/认证和数据库", run.host)
            else:
                check(f"{entry}/迁移和数据库", run.migrate, inputs["migrationIds"])

    def distinct():
        require(len(runs) == 2, "缺少一代独立运行登记")
        older, newer = (run.registration for run in runs)
        for field in ("serverName", "database", "databaseGuid"):
            require(older["database"][field] != newer["database"][field], f"两代共用 {field}")
        for field in ("containerId", "runId", "businessKey"):
            require(older[field] != newer[field], f"两代共用 {field}")

    check("两代隔离", distinct)
    passed = all(row["passed"] for row in report.values())
    print(json.dumps({"passed": passed, "checks": report}, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
