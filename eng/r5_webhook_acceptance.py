"""复核冻结候选与公开回退的模板业务、正常视图和 SQL 恢复。"""
import argparse
from contextlib import contextmanager
from copy import copy
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import shlex
import sys
import socket
import subprocess
import time
import uuid
from urllib.error import HTTPError
from urllib.parse import urlencode
from zipfile import ZipFile

from r3_template_net9_runtime import check_migration_target
from r3_template_original_rollback import verify_query_target
from r3_template_runtime import HTTP, RuntimeSupport, available, inventory, shared_runtime_trace
from r3_template_upgrade_sql import UpgradeDatabase
from r3_web_host import R3Run, artifact, project_path, write_json
from verify import ROOT, VerificationError, read_json, require, sha256

from r4_template_assets import OPTIONAL, WEB_ONLY
from r5_webhook_consumer import consumption_inputs, public_arguments, public_binding, selected_downloads
from r5_webhook_delivery import ATTEMPTS, IMAGE as WEBHOOK_IMAGE, Delivery
from r5_webhook_runtime import SQL_IMAGE

SQL_VERSION = "16.0.4236.2"
VIEW = "/AbpAppView/Load"
USER_FIELDS = ("name", "surname", "emailAddress", "isActive")
USER_ROW = """
SELECT Id AS id, TenantId AS tenantId, UserName AS userName, Name AS name, Surname AS surname,
       EmailAddress AS emailAddress, IsActive AS isActive, CreatorUserId AS creatorUserId,
       CONVERT(nvarchar(33), CreationTime, 126) AS creationTime
FROM dbo.AbpUsers WHERE TenantId = %s AND UserName = %s AND IsDeleted = 0
"""


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class Acceptance(RuntimeSupport, R3Run):
    def __init__(self, args):
        super().__init__(ROOT, args.output)
        self.args = args
        self.dotnet = Path(self.dotnet).resolve()
        config = self.evidence / "runtime-config.json"
        ports = (port(), port())
        require(len(set(ports)) == 2 and all(available(item) for item in ports), "本轮端口未空闲")
        write_json(config, {"hostPort": ports[0], "frontendPort": ports[1], "chrome": str(args.chrome)})
        self.setup_runtime(config)
        self.report.update(profile="r5-webhook-business", runId=self.run_id, stages={}, runtime={}, sql={},
                           rounds={}, viewRequests={}, recoveries={}, webhooks={},
                           coverageNotRun=["未来 Webhook 候选公开签后复验", "其他平台与数据库 Provider",
                                           "真实通知之外的组件分支由工作包二登记"])
        self.report["inputs"] = {"repository": str(ROOT), "candidateBatchSha256": args.batch_sha256,
                                 "driverSha256": sha256(Path(__file__))}
        self.prefix = f"webhook_{self.run_id}"
        self.owned_databases = set()
        self.container_id = None
        self.db = None
        self.releases = {}
        self.browser_output = self.evidence / "angular-browser"
        self.save()

    def stage_record(self, name):
        self.report["stages"][name] = {"status": "not_run", "exitCode": None, "commands": [], "evidence": []}

    def build_helper(self, name, project, extras=()):
        target = self.evidence / name
        shutil.copytree(ROOT / "eng" / name, target, ignore=shutil.ignore_patterns("bin", "obj"))
        write_json(target / "global.json", {"sdk": {"version": "10.0.404", "rollForward": "disable"}})
        self.command([self.dotnet, "build", project, "-c", "Release", "--disable-build-servers",
                      "-p:UseSharedCompilation=false", *extras], target, name + "-build.log", extra_env=self.env)
        return target / "bin/Release"

    def inputs(self):
        super().inputs()
        self.runtime["chrome"] = str(self.args.chrome)
        args = self.args
        matrix, manifest = consumption_inputs(args.batch, args.batch_sha256, formal=args.formal)
        downloads = selected_downloads(args, args.batch, args.batch_sha256)
        built = read_json(args.build / "matrix.json")
        expected_binding = public_binding(args) if downloads else None
        require(built.get("publicBinding") == expected_binding, "四入口公开签后批次登记与业务输入不同")
        if downloads:
            if not args.verify_inputs_only:
                require(args.net9_webhook_image and
                        re.fullmatch(r"mcr\.microsoft\.com/dotnet/sdk@sha256:[0-9a-f]{64}", args.net9_webhook_image),
                        "公开双目标业务需要已登记且本机缓存的 .NET 9 SDK 镜像摘要")
                require(args.minimal_public and read_json(args.minimal_public / "inputs.json") == expected_binding,
                        "核心默认发送需要同批签后公开最小消费者")
            self.report["inputs"]["candidatePublicBinding"] = expected_binding
            self.signed_downloads = downloads
            core_members = manifest["packages"]["Du.Abp"]["members"]
            self.signed_core_members = {tfm: core_members[f"lib/{tfm}/Abp.dll"] for tfm in ("net9.0", "net10.0")}
            self.report["coverageNotRun"].remove("未来 Webhook 候选公开签后复验")
        require(built["manifestSha256"] == args.batch_sha256 and not built["failures"]
                and set(built["entries"]) == set(matrix["entries"]), "候选四入口或批次不符")
        self.report["inputs"]["builds"] = {}
        for label in sorted(built["entries"]):
            folder = args.build / label
            build = read_json(folder / "build.json")
            tfm, entry = label.split("-", 1)
            source = folder / "bin/Release" / tfm
            require(build["inputManifestSha256"] == args.batch_sha256 and build["tfm"] == tfm
                    and build["entryName"] == entry and build["buildExitCode"] == build["restoreExitCode"] == 0
                    and inventory(source) == build["outputInventory"]
                    and sha256(source / Path(build["entry"]).name) == build["entrySha256"],
                    f"{label} 冻结 Release 校验失败")
            require(set(build["packageOutputs"]) == matrix["entries"][label]["packages"].keys(),
                    f"{label} 包闭包不符")
            for name, expected in build["rawAssets"].items():
                require(sha256(folder / "raw-assets" / f"{name}.project.assets.json") == expected,
                        f"{label} {name} 原始还原图摘要不符")
            require(build.get("publicBinding") == expected_binding, f"{label} 签后下载登记不同")
            record = {"source": source, "entry": Path(build["entry"]).name,
                      "packages": build["packageOutputs"], "tfm": tfm}
            self.register_release("candidate-" + tfm, entry, record, manifest, matrix,
                                  candidate_downloads=downloads, folder=folder)
        public = args.public_build
        if public:
            report = read_json(public / "report.json")
            meta = report["inputs"]
            require((meta["templateCommit"], meta["templateTree"]) == (matrix["baseline"]["templateCommit"], matrix["baseline"]["templateTree"])
                    and meta["targetFramework"] == "net10.0" and meta["entry"] == "Web.Host"
                    and report["exitCode"] == 0 and meta["packageSourceMode"] == "public",
                    "公开回退固定模板构建身份不符")
            binding_file = public / meta["buildAssets"]["path"]
            require(sha256(binding_file) == meta["buildAssets"]["sha256"], "公开回退构建资产摘要不符")
            binding = read_json(binding_file)
            source = public / "source/aspnet-core" / project_path("Web.Host").parent / "bin/Release/net10.0"
            output_file = public / "Web.Host-output.json"
            release = read_json(output_file)
            require(binding["packages"].keys() == matrix["entries"]["net10.0-Web.Host"]["packages"].keys()
                    and inventory(source, exclude=("Logs/Logs.txt",)) == release["files"]
                    and sha256(source / release["entry"]["path"]) == release["entry"]["sha256"],
                    "公开依赖闭包或 Release 摘要不符")
            self.report["inputs"]["publicBuild"] = {item.name: sha256(item) for item in
                                                    (public / "report.json", binding_file, output_file)}
            packages = {name: {"assembly": row["assembly"], "member": row["asset"], "sha256": row["assetSha256"],
                               "archiveSha256": row["restoredArchive"]["sha256"]}
                        for name, row in binding["packages"].items()}
            name = release["entry"]["path"]
            self.register_release("public-net10.0", "Web.Host",
                                  {"source": source, "entry": name, "packages": packages, "tfm": "net10.0"},
                                  manifest, matrix, public=True)

        tree = matrix["baseline"]["templateCommit"]
        path = "aspnet-core/" + project_path("EntityFrameworkCore").parent.as_posix()
        git = ["git", "-C", str(ROOT / "module-zero-core-template")]
        names = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", tree, path + "/Migrations"], text=True)
        self.expected_migrations = sorted(Path(name).stem for name in names.splitlines()
                                          if re.match(r"^\d{14}_", Path(name).name) and not name.endswith(".Designer.cs"))
        require(len(self.expected_migrations) == 30, "固定模板迁移数不符")
        seed = subprocess.check_output([*git, "show",
            f"{tree}:{path}/EntityFrameworkCore/Seed/Tenants/TenantRoleAndUserBuilder.cs"], text=True)
        self.admin_password, = re.findall(r'\.HashPassword\(adminUser, "([^"]+)"\)', seed)
        self.passwords.append(self.admin_password)
        require(sha256(args.angular_manifest) == args.angular_sha256, "固定 Angular 清单摘要不符")
        self.original_frontend = args.angular
        self.original_angular = read_json(args.angular_manifest)
        self.frozen_angular(args.angular_sha256)
        self.observer = self.build_helper("r3-template-observer", "Observer.csproj") / "net9.0/Observer.dll"
        refs = self.releases["candidate-net9.0", "Web.Host"]["output"]
        self.fixture = self.build_helper("r5-webhook-acceptance", "Fixture.csproj",
                                         (f"-p:FixtureRelease={refs}",)) / "net9.0/Fixture.dll"
        self.report["inputs"]["observer"] = artifact(self.observer, self.evidence)
        self.report["inputs"]["fixture"] = artifact(self.fixture, self.evidence)

    def register_release(self, label, entry, record, manifest, matrix, *, public=False,
                         candidate_downloads=None, folder=None):
        source = record.pop("source")
        output = self.evidence / "release" / label / entry
        shutil.copytree(source, output, ignore=shutil.ignore_patterns("Logs"))
        archive_names = matrix["packages"]
        for name, row in record["packages"].items():
            if candidate_downloads:
                from r3_leaf_packages import checked_file

                expected = candidate_downloads[name]["downloadSha256"]
                require(row["archiveSha256"] == expected, f"{label} {name} 不属于本批签后下载")
                archive = checked_file(folder, row["archive"], expected)
                require(manifest["packages"][name]["members"][row["member"]] == row["sha256"],
                        f"{label} {name} 归档成员与冻结 DLL 不符")
            elif public:
                pkg = archive_names[name]
                if self.args.formal:
                    archive = self.args.batch / manifest["packages"][name]["publicBaseline"]["file"]
                else:
                    archive = self.args.batch / "originals" / f"{name.lower()}.{pkg['publicBaseline']['version']}.nupkg"
                require(pkg["publicBaseline"]["sha256"] == row["archiveSha256"], f"{label} {name} 签后摘要不符")
            else:
                pkg = manifest["packages"][name]
                archive = self.args.batch / ("carry" if pkg["kind"] == "public-carry" else "candidates") / Path(pkg["file"]).name
            require(sha256(archive) == row["archiveSha256"], f"{label} {name} 归档不符")
            with ZipFile(archive) as item:
                from hashlib import sha256 as hash_bytes
                require(hash_bytes(item.read(row["member"])).hexdigest() == row["sha256"]
                        == sha256(output / (row["assembly"] + ".dll")), f"{label} {name} 包成员不符")
        record.update(output=output, inventory=inventory(output))
        self.releases[label, entry] = record
        self.report["inputs"]["builds"].setdefault(label, {})[entry] = {
            "output": str(output), "inventory": record["inventory"]["sha256"], "packages": record["packages"]
        }

    def output_for(self, label, entry):
        release = self.releases[label, entry]
        require(inventory(release["output"], exclude=("Logs/Logs.txt",)) == release["inventory"],
                f"{label} {entry} 运行副本变化")
        return release["output"], release

    def process_environment(self, entry):
        label = self.phase
        common = {"DOTNET_STARTUP_HOOKS": str(self.observer),
                  "R3_TEMPLATE_OBSERVER_MODE": "host" if entry == "Web.Host" else "migrator",
                  "R3_TEMPLATE_OBSERVER_EVIDENCE": str(self.evidence_file(
                      f"{label}-loaded.json" if entry == "Web.Host" else f"{label}-migration.jsonl"))}
        if entry == "Migrator":
            return common | {"R3_TEMPLATE_OBSERVER_ASSEMBLIES": str(self.evidence_file(f"{label}-loaded.json"))}
        common["DOTNET_STARTUP_HOOKS"] += os.pathsep + str(self.fixture)
        common.update(DU_WEBHOOK_VIEWS=self.mode, DU_WEBHOOK_VIEW_RECEIPT=str(self.evidence_file(f"{label}-views.jsonl")),
                      ASPNETCORE_STATICWEBASSETS=str(self.evidence / "empty.staticwebassets.json"))
        if self.searches:
            common.update(R3_TEMPLATE_OBSERVER_REQUESTS=str(self.evidence_file(f"{label}-queries.jsonl")),
                          R3_TEMPLATE_OBSERVER_SEARCHES=json.dumps({request_id: spec["keyword"]
                                                                  for spec, request_id in self.searches.values()}))
        write_json(self.evidence / "empty.staticwebassets.json", {"ContentRoots": [], "Root": {"Children": {}}})
        return common

    def events(self, label):
        path = self.evidence / label
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def loaded(self, build, entry, observation, pid, *, mounted=None):
        release = self.releases[build, entry]
        require(observation["pid"] == pid, f"{build} {entry} 实载 PID 不符")
        loaded = {}
        expected = release["packages"]
        if entry == "Migrator":
            require(not {row["name"] for row in observation["assemblies"]}
                        & {item.removeprefix("Du.") for item in WEB_ONLY}, "Migrator 实载 Web 组件")
        for name, package in expected.items():
            items = [row for row in observation["assemblies"] if row["name"] == package["assembly"]]
            require(len(items) == 1 or (not items and name in OPTIONAL[entry]), f"{build} {name} 实载缺失")
            if items:
                item, = items
                require(item["sha256"] == package["sha256"] and item["isDefaultContext"]
                        and item["diskFullName"] == item["fullName"]
                        and Path(item["path"]) == (mounted or release["output"]) / (package["assembly"] + ".dll"),
                        f"{build} {name} 实载与包成员不符")
                loaded[name] = item
        return loaded

    def migrate(self, label, build, database):
        self.phase = label
        self.db.source = database
        output, _ = self.output_for(build, "Migrator")
        with self.process(output, "Migrator", ["-q"], database, label, trace=True) as (process, console, launch):
            require(process.wait(timeout=300) == 0, f"{label} Migrator 失败，见 {console.name}")
        events = self.events(f"{label}-migration.jsonl")
        check_migration_target(events, launch["pid"], self.container_name, database)
        self.report["runtime"][label] = {"process": launch, "sharedRuntime": shared_runtime_trace(console, label),
            "connections": events, "packages": self.loaded(build, "Migrator",
                read_json(self.evidence / f"{label}-loaded.json"), launch["pid"])}
        self.save()

    @contextmanager
    def host(self, label, build, database, *, mode="default", searches=None):
        self.phase, self.mode, self.searches = label, mode, searches or {}
        self.db.source = database
        self.output, _ = self.output_for(build, "Web.Host")
        self.host_inventory = inventory(self.output)
        original = self.dotnet
        if mode == "rollback":
            sandbox = shutil.which("sandbox-exec")
            require(sandbox is not None, "公开浏览器 Host 需要 macOS 专用出站限制")
            wrapper = self.evidence / "rollback-dotnet"
            profile = self.evidence / "rollback-host.sb"
            profile.write_text(f'(version 1)\n(allow default)\n(deny network-outbound)\n'
                               f'(allow network-outbound (remote tcp "localhost:{self.sql_port}"))\n')
            self.verify_rollback_sandbox(sandbox, profile)
            wrapper.write_text("#!/bin/sh\nexec " + shlex.join([sandbox, "-f", str(profile), str(original)]) + ' "$@"\n')
            wrapper.chmod(0o700)
            self.dotnet = wrapper
        try:
            with self.launch_host(database, label) as launched:
                yield launched
        finally:
            self.dotnet = original
        self.report["runtime"][label] = {"process": launched, "mode": mode,
            "packages": self.loaded(build, "Web.Host", read_json(self.evidence / f"{label}-loaded.json"), launched["pid"])}
        self.save()

    def verify_rollback_sandbox(self, sandbox, profile):
        # 只有本轮 SQL 端口获准出站。另一个同时监听的自有端口必须被系统拒绝。
        probe = ("import errno, socket, sys\n"
                 "try:\n"
                 "    with socket.create_connection(('127.0.0.1', int(sys.argv[1])), 4): pass\n"
                 "except PermissionError as e:\n"
                 "    if e.errno not in (errno.EACCES, errno.EPERM): raise\n"
                 "    raise SystemExit(42)\n")
        with socket.socket() as refused:
            refused.bind(("127.0.0.1", 0))
            refused.listen()
            base = [sandbox, "-f", str(profile), sys.executable, "-c", probe]
            self.command([*base, str(self.sql_port)], self.evidence, "rollback-sandbox-allowed.log")
            self.command([*base, str(refused.getsockname()[1])], self.evidence, "rollback-sandbox-refused.log",
                         accepted=(42,))
        self.report["inputs"]["rollbackBrowserEgress"] = artifact(profile, self.evidence)

    def view(self, label, launched, kind, expected_status, *, gate=False):
        receipt = f"{label}-views.jsonl"
        before = len(self.events(receipt))
        path = f"~/Views/WebhookAcceptance/{kind}/Index.cshtml"
        url = self.runtime["host"] + VIEW + "?" + urlencode({"viewUrl": path})
        try:
            with HTTP.open(url, timeout=20) as response:
                status, body = response.status, response.read().decode("utf-8")
        except HTTPError as response:
            status, body = response.code, response.read().decode("utf-8")
        events = self.events(receipt)[before:]
        observed = [row for row in events if row["kind"] in ("find", "get")]
        renders = [row for row in events if row["kind"] == "render"]
        gated = [row["value"] for row in events if row["kind"] == "host-gate"]
        self.report["viewRequests"].setdefault(label, []).append(
            {"path": path, "status": status, "body": body, "events": events, "pid": launched["pid"]})
        self.save()
        require(status == expected_status and all(row["pid"] == launched["pid"] for row in events),
                f"{label} {kind} HTTP {status}，预期 {expected_status}")
        require(gated == (["allow" if status == 200 else "deny"] if gate else []), "宿主视图保护回执不符")
        if status == 200:
            require(body.strip() == f"<section>Webhook acceptance {kind.lower()} fixture</section>"
                    and len(observed) == len(renders) == 1 and renders[0]["value"] == path[1:],
                    "允许视图的选择、渲染或正文不符")
        else:
            require(not observed and not renders, "拒绝后仍选择或渲染视图")

    def sql(self):
        name = "webhook-r5-" + self.run_id
        self.container_name = name
        endpoint = self.read_command(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                                     self.evidence, "docker-context.log")
        require(endpoint.startswith("unix://") and not os.environ.get("DOCKER_HOST"),
                "仅使用本机专用 Docker")
        self.read_command(["docker", "image", "inspect", "--format", "{{.Id}} {{.Os}}/{{.Architecture}}", SQL_IMAGE],
                          self.evidence, "docker-image.log")
        password = "DuS!" + secrets.token_hex(20)
        self.passwords.append(password)
        # 命令登记只记录变量名。测试密码只传入子进程环境。
        argv = ["docker", "run", "--detach", "--pull=never", "--platform", "linux/amd64",
                "--name", name, "--hostname", name, "--label", f"du.appview.run={self.run_id}",
                "--publish", "127.0.0.1::1433", "--env", "ACCEPT_EULA=Y", "--env", "MSSQL_PID=Developer",
                "--env", "MSSQL_SA_PASSWORD", SQL_IMAGE]
        result = subprocess.run(argv, env=os.environ | {"MSSQL_SA_PASSWORD": password},
                                capture_output=True, text=True, timeout=60)
        self.stage["commands"].append({"argv": argv, "cwd": str(Path.cwd()), "exitCode": result.returncode,
                                       "stdout": self.redact(result.stdout.strip()),
                                       "stderr": self.redact(result.stderr.strip())})
        require(result.returncode == 0, "专用 SQL Server 容器启动失败")
        self.container_id = result.stdout.strip()
        mapping = self.read_command(["docker", "port", self.container_id, "1433/tcp"],
                                   self.evidence, "sql-port.log")
        number = re.fullmatch(r"127\.0\.0\.1:(\d+)", mapping)
        require(number, "SQL 未仅绑定环回入口")
        self.sql_port = int(number[1])
        self.backup_directory = self.evidence / "recovery-media"
        self.backup_directory.mkdir()
        config = {"sqlPort": self.sql_port, "sqlServerName": name,
                  "sqlBackupDirectory": "/var/opt/mssql/data", "localBackupDirectory": self.backup_directory}
        self.db = UpgradeDatabase(config, "sa", password, self.run_id)
        failures = self.report["sql"]["startupAttempts"] = []
        deadline = time.monotonic() + 120
        while True:
            try:
                self.db.query("master", "SELECT 1 AS ready")
                break
            except self.db.client.Error as error:
                failures.append(self.redact(str(error)))
                require(time.monotonic() < deadline, "专用 SQL Server 未就绪")
                time.sleep(1)
        identity = self.db.preflight()
        require(identity["productVersion"] == SQL_VERSION, f"实际 SQL Server 版本 {identity['productVersion']}")
        self.report["sql"]["instance"] = identity | {"containerId": self.container_id, "endpoint": mapping,
                                                       "containerImage": SQL_IMAGE}

    def seed(self, database):
        data = self.db.seed(database, self.expected_migrations)
        data["identity"] = self.db.state_identity(database)
        return data

    def user(self, database, seed, keyword):
        row, = self.db.query(database, USER_ROW, (seed["tenant"]["tenantId"], keyword))
        return row

    def add_user(self, label, build, database, suffix):
        seed = self.seed(database)
        keyword = f"webhook{self.run_id}{suffix}"
        def created(receipt):
            self.report["sql"].setdefault("candidateWriteReceipts", {})[label] = {
                "hostPid": launched["pid"], "database": seed["identity"], "tenantId": seed["tenant"]["tenantId"],
                "route": "/api/services/app/User/Create", **receipt}
            self.save()

        with self.host(label, build, database) as launched:
            expected = self.create_fixture_user(seed, keyword, on_created=created)
        row = self.user(database, seed, keyword)
        require((row["id"], row["userName"], row["name"], row["surname"], row["emailAddress"], row["isActive"],
                 row["creatorUserId"]) == (expected["id"], keyword, "Runtime", "Fixture", keyword + "@example.invalid",
                                            True, seed["account"]["userId"]), "候选写入的 SQL 行不符")
        self.report["sql"].setdefault("candidateWrites", {})[label] = {"database": seed["identity"], "row": row}
        self.save()
        return row

    def browser(self, label, build, database, rows, *, protection=False, default_views=False):
        seed = self.seed(database)
        self.business = seed
        before = self.db.successful_logins(database, seed)
        searches = {}
        for row in rows:
            keyword = row["userName"]
            observed = self.user(database, seed, keyword)
            require(observed == row, f"{label} 同库候选写入行已变更")
            matches = [{field: row[field] for field in ("id", "userName", *USER_FIELDS)}]
            searches[keyword] = (seed | {"keyword": keyword, "matches": matches, "searchFields": USER_FIELDS},
                                 secrets.token_hex(10))
        self.mode = "rollback" if protection else "default"
        self.searches = searches
        self.phase = label
        self.db.source = database
        output, manifest = self.output_for(build, "Web.Host")
        self.output, self.host_inventory = output, inventory(output)

        # RuntimeSupport.round 使用已有的静态服务器、隔离 Chrome 会话与相同的启动路径。
        result = self.observed_round(label, build, database, searches, protection, default_views)
        after = self.db.successful_logins(database, seed)
        require(after[:-1] == before and len(after) == len(before) + 1, f"{label} 登录 SQL 增量不符")
        require(self.seed(database) == seed, f"{label} 迁移历史、租户或数据库身份变化")
        for row in rows:
            require(self.user(database, seed, row["userName"]) == row, f"{label} 授权读回行已改变")
        events = self.events(f"{label}-queries.jsonl")
        connections = {}
        for keyword, (_, request_id) in searches.items():
            selected = [row for row in events if row["requestId"] == request_id]
            verify_query_target(selected, result["host"]["pid"], self.container_name,
                                database, result["steps"]["searches"][keyword], request_id, keyword)
            connections[keyword] = [row for row in selected if row["kind"] == "connection"]
        self.report["sql"].setdefault("browser", {})[label] = {
            "database": seed["identity"], "rows": rows, "loginRowsBefore": before,
            "loginRowsAfter": after, "newLogin": after[-1], "actualQueries": connections}
        self.save()

    def observed_round(self, label, build, database, searches, protection, default_views):
        # 让仓内入口在同一个已核对进程中执行浏览器流和视图 HTTP 检查。
        from functools import partial
        from http.server import ThreadingHTTPServer
        from threading import Thread
        from r3_template_browser import browser_round
        from r3_template_runtime import SpaHandler

        mode = "rollback" if protection else "default"
        result = self.report["rounds"][label] = {"database": database,
                                                "frontendSha256": self.angular_inventory["sha256"]}
        require(inventory(self.browser_output, include_app_data=True) == self.angular_inventory,
                "实际 Angular 服务副本发生变化")
        with self.host(label, build, database, mode=mode, searches=searches) as launched:
            result["host"] = launched
            if protection:
                self.view(label, launched, "Allowed", 200, gate=True)
                self.view(label, launched, "Other", 404, gate=True)
            elif default_views:
                for view in ("Allowed", "Other"):
                    self.view(label, launched, view, 404)
            handler = partial(SpaHandler, directory=str(self.browser_output))
            with ThreadingHTTPServer(("127.0.0.1", self.ports["frontendPort"]), handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    browser_round(self.runtime, self.browser_output, self.business, self.admin_password,
                                  result, searches=searches)
                finally:
                    server.shutdown()
                    thread.join()
        return result

    def enabled(self, label, build, database):
        with self.host(label, build, database, mode="enabled") as launched:
            self.view(label, launched, "Allowed", 200)
            self.view(label, launched, "Other", 404)

    def create_database(self, name):
        database = f"{self.prefix}_{name}"
        self.db.source = database
        self.db.create_source()
        self.owned_databases.add(database)
        tables = self.db.query(database, "SELECT name FROM sys.tables WHERE is_ms_shipped=0 ORDER BY name")
        require(tables == [], f"{database} 迁移前并非空库")
        self.report["sql"].setdefault("empty", {})[name] = {"identity": self.db.state_identity(database), "tables": tables}
        return database

    def checkpoint(self, label, database, rows, destinations):
        original = self.seed(database)
        for row in rows:
            require(self.user(database, original, row["userName"]) == row, "备份来源行与候选写入不符")
        old_logins = self.db.successful_logins(database, original)
        old_catalog = self.db.catalog(database)
        record = self.report["recoveries"][label] = {"source": original, "restored": {}, "rows": rows,
            "logins": old_logins}
        catalog_path = self.evidence_file(f"{label}-catalog.json")
        write_json(catalog_path, old_catalog)
        record["schemaCatalog"] = artifact(catalog_path, self.evidence)
        for dest in destinations:
            medium = copy(self.db)
            medium.source = medium.backup_source = database
            medium.restored = f"{self.prefix}_{dest}"
            medium.name = f"{medium.restored}.bak"
            medium.server_backup = f"{medium.config['sqlBackupDirectory']}/{medium.name}"
            medium.local_backup = self.backup_directory / medium.name
            medium.require_new_backup()
            require(medium.local_backup.parent == self.backup_directory, "恢复介质目录偏离本轮")
            medium.query("master", f"BACKUP DATABASE [{database}] TO DISK = %s WITH COPY_ONLY, CHECKSUM",
                         (medium.server_backup,))
            # 先核对服务端校验和，再从本轮容器获得介质字节。介质只在临时目录落盘。
            medium.query("master", "RESTORE VERIFYONLY FROM DISK = %s WITH CHECKSUM", (medium.server_backup,))
            self.command(["docker", "cp", f"{self.container_id}:{medium.server_backup}", medium.local_backup],
                         self.evidence, f"{dest}-backup-copy.log")
            header = medium.backup_header()
            backup = {"database": database, "serverPath": medium.server_backup, "position": header["Position"],
                      "backupSetId": str(uuid.UUID(str(header["BackupSetGUID"]))), "size": medium.local_backup.stat().st_size,
                      "sha256": sha256(medium.local_backup), "verifiedWithChecksum": True}
            restoration = medium.restore(backup)
            self.owned_databases.add(medium.restored)
            restored = self.seed(medium.restored)
            require(restored["identity"]["databaseGuid"] != original["identity"]["databaseGuid"]
                    and restored["identity"]["familyGuid"] == original["identity"]["familyGuid"]
                    and restored["migrations"] == original["migrations"]
                    and restored["tenant"] == original["tenant"] and restored["account"] == original["account"]
                    and self.db.catalog(medium.restored) == old_catalog
                    and self.db.successful_logins(medium.restored, restored) == old_logins
                    and [self.user(medium.restored, restored, row["userName"]) for row in rows] == rows,
                    "恢复点行、迁移历史、数据库标识或目录不符")
            record["restored"][dest] = {"backup": backup, "restoration": restoration, "state": restored,
                                        "catalogMatches": True, "rowsMatch": True, "loginRowsMatch": True}
            self.save()

    def install(self):
        database = self.create_database("install")
        build = "candidate-net10.0"
        self.migrate("install-net10-migrator", build, database)
        self.report["sql"]["installSeed"] = self.seed(database)
        row = self.add_user("install-net10-write", build, database, "install")
        self.browser("install-net10-browser", build, database, [row], default_views=True)
        self.enabled("net10-enabled", build, database)

    def start_upgrade(self):
        self.upgrade_database = database = self.create_database("upgrade")
        build = "candidate-net9.0"
        self.migrate("upgrade-net9-migrator", build, database)
        self.upgrade_seed = self.seed(database)
        self.report["sql"]["upgradeNet9Seed"] = self.upgrade_seed
        self.upgrade_rows = [self.add_user("upgrade-net9-write", build, database, "source")]
        self.browser("upgrade-net9-browser", build, database, self.upgrade_rows, default_views=True)
        self.enabled("net9-enabled", build, database)

    def finish_upgrade(self):
        database, build = self.upgrade_database, "candidate-net10.0"
        before = self.seed(database)
        catalog = self.db.catalog(database)
        logins = self.db.successful_logins(database, before)
        require(before == self.upgrade_seed, "两代迁移之间数据库身份或迁移记录变化")
        self.migrate("upgrade-net10-migrator", build, database)
        require(self.seed(database) == before and self.db.catalog(database) == catalog
                and self.db.successful_logins(database, before) == logins
                and [self.user(database, before, row["userName"]) for row in self.upgrade_rows] == self.upgrade_rows,
                "升级后数据库身份、迁移、目录或候选业务行发生变化")
        self.report["sql"]["upgradeNet10Seed"] = self.seed(database)
        user = self.add_user("upgrade-net10-write", build, database, "target")
        self.upgrade_rows = [*self.upgrade_rows, user]
        self.browser("upgrade-net10-browser", build, database, self.upgrade_rows)

    def candidate_net9_delivery(self):
        Delivery(self, "candidate-net9", "candidate-net9.0", self.upgrade_database,
                 host_image=self.args.net9_webhook_image).execute()

    def candidate_core_delivery(self):
        for tfm, image in (("net9.0", self.args.net9_webhook_image), ("net10.0", WEBHOOK_IMAGE)):
            root = self.args.minimal_public / f"{tfm}-core-install"
            observation = read_json(root / "observation.json")
            name = "Du.Abp"
            process = observation["process"]
            assembly, = process["assemblies"]
            expected = self.signed_downloads[name]
            package = observation["packages"][name]
            require(observation["references"] == {name: expected["version"]}
                    and observation["restoreExit"] == observation["processExit"] == 0
                    and package["archiveSha256"] == expected["downloadSha256"]
                    and self.signed_core_members[tfm] == assembly["sha256"],
                    f"{tfm} 同批核心签后最小消费者证据不符")
            source = root / "bin" / "Release" / tfm
            Delivery(self, f"core-{tfm}", f"core-{tfm}", None, host_image=image).execute_core(
                source, {"sha256": assembly["sha256"], "archiveSha256": expected["downloadSha256"],
                         "version": expected["version"]}, tfm)

    def candidate_delivery(self):
        Delivery(self, "candidate", "candidate-net10.0", self.upgrade_database).execute()

    def rollback(self):
        target = self.report["recoveries"]["after-upgrade"]["restored"]["rollback"]["state"]
        database = target["identity"]["database"]
        self.browser("rollback-candidate", "candidate-net10.0", database, self.upgrade_rows)
        self.browser("rollback-public", "public-net10.0", database, self.upgrade_rows, protection=True)
        candidate = self.report["webhooks"]["candidate"]
        definition = candidate["publication"]["definition"]
        before = self.db.query(database, ATTEMPTS, (definition,))
        self.report["recoveries"]["after-upgrade"]["candidateWebhookBeforeRollback"] = before
        require(before == candidate["attempts"], "恢复点缺失候选 Webhook 发送记录")
        net9 = self.report["webhooks"].get("candidate-net9")
        if net9:
            original = self.db.query(database, ATTEMPTS, (net9["publication"]["definition"],))
            require(original == net9["attempts"], "恢复点缺失 .NET 9 候选发送记录")
        Delivery(self, "rollback", "public-net10.0", database, rollback=True).execute()
        after = self.db.query(database, ATTEMPTS, (definition,))
        require(self.seed(database) == target and after == before, "同库回退后迁移、租户或候选通知记录变化")
        recovery = self.report["recoveries"]["after-upgrade"]
        recovery["candidateWebhookReadback"] = after
        if net9:
            restored = self.db.query(database, ATTEMPTS, (net9["publication"]["definition"],))
            require(restored == original, ".NET 9 候选发送记录在同库回退后变化")
            recovery["candidateNet9WebhookReadback"] = restored

    def cleanup(self):
        super().cleanup()
        if self.db:
            write_json(self.evidence_file("sql-commands.json"), self.db.commands)
        if self.container_id:
            owned = self.read_command(["docker", "inspect", "--format",
                                      '{{index .Config.Labels "du.appview.run"}}', self.container_id],
                                     self.evidence, "sql-cleanup-owner.log")
            require(owned == self.run_id, "清理目标未匹配本轮 SQL 容器标记")
            self.command(["docker", "rm", "--force", "--volumes", self.container_id],
                         self.evidence, "sql-cleanup-remove.log")
            code, _ = self.command(["docker", "inspect", "--format", "{{.Id}}", self.container_id],
                                   self.evidence, "sql-cleanup-absent.log", accepted=(1,))
            self.report["cleanup"].update(containerAbsent=code == 1, containerId=self.container_id,
                                           ownedDatabases=sorted(self.owned_databases),
                                           sqlPort={"number": self.sql_port, "released": available(self.sql_port)})
            require(self.report["cleanup"]["sqlPort"]["released"], "专用 SQL 端口未释放")
        if getattr(self, "backup_directory", None):
            names = [path.name for path in self.backup_directory.iterdir()]
            self.report["cleanup"]["retainedMedia"] = sorted(names)
        if self.browser_output.exists():
            shutil.rmtree(self.browser_output)
        for name in ("runtime-home", "release"):
            directory = self.evidence / name
            if directory.exists():
                shutil.rmtree(directory)

    def execute(self, *, inputs_only=False):
        steps = [("runtime_inputs", self.inputs), ("sql_container", self.sql), ("install-net10", self.install),
                 ("upgrade-net9", self.start_upgrade),
                 ("before-upgrade", lambda: self.checkpoint("before-upgrade", self.upgrade_database,
                                                            self.upgrade_rows, ("sourcecheck",))),
                 ("upgrade-net10", self.finish_upgrade), ("webhook-candidate", self.candidate_delivery),
                 ("after-upgrade", lambda: self.checkpoint("after-upgrade", self.upgrade_database,
                                                           self.upgrade_rows, ("rollback",)))]
        if self.args.public_release_manifest:
            steps.insert(4, ("webhook-candidate-net9", self.candidate_net9_delivery))
            steps.append(("webhook-candidate-core", self.candidate_core_delivery))
        if self.args.public_build:
            steps.append(("rollback", self.rollback))
        if inputs_only:
            steps = steps[:1]
            self.report["profile"] = "r5-webhook-inputs"
        for name, _ in [*steps, ("cleanup", self.cleanup)]:
            self.stage_record(name)
        failure = None
        try:
            for name, action in steps:
                self.step(name, action)
        except Exception as error:
            failure = self.redact(str(error))
            self.stage.update(status="failed", exitCode=1, reason=failure)
        finally:
            try:
                self.step("cleanup", self.cleanup)
            except Exception as error:
                self.report["cleanupError"] = self.redact(str(error))
                failure = failure or self.report["cleanupError"]
        self.report.update(status="failed" if failure else "verified", exitCode=int(bool(failure)))
        if failure:
            self.report["error"] = failure
            print(failure, flush=True)
        self.save()
        return self.report["exitCode"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "batch", "build", "public-build", "angular", "angular-manifest", "chrome"):
        parser.add_argument(f"--{name}", type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--batch-sha256", required=True)
    parser.add_argument("--formal", action="store_true", help="核验正式冻结清单")
    parser.add_argument("--verify-inputs-only", action="store_true",
                        help="核对同批 Release、签后回退与 Angular 实物，不运行数据库或业务")
    parser.add_argument("--angular-sha256", required=True)
    public_arguments(parser)
    parser.add_argument("--net9-webhook-image", help="公开双目标业务使用的本机 .NET 9 SDK 镜像摘要")
    parser.add_argument("--minimal-public", type=lambda value: Path(value).resolve(), help="同批签后最小消费者输出")
    args = parser.parse_args()
    args.output.mkdir()
    return Acceptance(args).execute(inputs_only=args.verify_inputs_only)


if __name__ == "__main__":
    raise SystemExit(main())
