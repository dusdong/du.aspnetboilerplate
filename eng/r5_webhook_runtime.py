"""从候选 Release 输出运行真实模板入口并核对进程装载。"""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError

from r3_template_browser import USER_CONFIG
from r3_template_runtime import HTTP, inventory, shared_runtime_trace
from r4_template_assets import OPTIONAL, WEB_ONLY
from r5_webhook_candidate import FRAMEWORK, MATRIX_PATH, file_hash, isolated_env, run, write_json
from verify import ROOT, require, VerificationError

SQL_IMAGE = "mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c"


def observer(directory, scratch):
    folder = scratch / "observer"
    shutil.copytree(ROOT / "eng/r3-template-observer", folder, ignore=shutil.ignore_patterns("bin", "obj"))
    shutil.copyfile(FRAMEWORK / "global.json", folder / "global.json")
    env = isolated_env(folder)
    run(directory / "observer-build.log", ["dotnet", "build", "Observer.csproj", "-c", "Release",
                                          "--disable-build-servers", "-p:UseSharedCompilation=false"], cwd=folder, env=env)
    return folder / "bin/Release/net9.0/Observer.dll"


def local_port():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        return server.getsockname()[1]


def runtime_entry(build, directory, scratch, hook, connection, database):
    directory.mkdir()
    report = json.loads((build / "build.json").read_text())
    source = Path(report["entry"])
    require(inventory(source.parent) == report["outputInventory"] and file_hash(source) == report["entrySha256"],
            "实际运行前 Release 输出摘要不符")
    release = scratch / "bin/Release" / report["tfm"]
    shutil.copytree(source.parent, release)
    entry = release / source.name
    require(inventory(release) == report["outputInventory"], "运行副本摘要不符")
    launch = {"entry": str(entry), "entrySha256": report["entrySha256"], "startupHook": str(hook),
              "startupHookSha256": file_hash(hook), "manifestSha256": report["inputManifestSha256"],
              "configuration": "Release", "outputInventorySha256": report["outputInventory"]["sha256"]}
    host = report["entryName"] == "Web.Host"
    home = scratch / "home"
    home.mkdir()
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "TMPDIR", "LANG", "LC_ALL", "DOTNET_ROOT")}
    env.update(HOME=str(home), DOTNET_CLI_HOME=str(home), ConnectionStrings__Default=connection,
               DOTNET_STARTUP_HOOKS=str(hook),
               R3_TEMPLATE_OBSERVER_MODE="host" if host else "migrator",
               R3_TEMPLATE_OBSERVER_EVIDENCE=str(directory / ("assemblies.json" if host else "sql-observed.jsonl")),
               COREHOST_TRACE="1", COREHOST_TRACE_VERBOSITY="4")
    if host:
        url = f"http://127.0.0.1:{local_port()}"
        # Release 移交副本的 SDK 静态清单引用构建期 obj。装载观测只使用 API。
        assets = directory / "api-only.staticwebassets.runtime.json"
        write_json(assets, {"ContentRoots": [], "Root": {"Children": {}}})
        env.update(ASPNETCORE_ENVIRONMENT="Development", ASPNETCORE_URLS=url, ASPNETCORE_STATICWEBASSETS=str(assets),
                   Kestrel__Endpoints__Http__Url=url, App__ServerRootAddress=url)
        launch.update(url=url, staticWebAssets={"path": str(assets), "sha256": file_hash(assets)})
    else:
        env["R3_TEMPLATE_OBSERVER_ASSEMBLIES"] = str(directory / "assemblies.json")
    argv = ["dotnet", str(entry)] + ([] if host else ["-q"])
    launch["argv"] = argv
    log = directory / "process.log"
    with log.open("wb") as sink, subprocess.Popen(argv, cwd=release, env=env, stdin=subprocess.DEVNULL,
                                                 stdout=sink, stderr=subprocess.STDOUT) as process:
        launch["pid"] = process.pid
        try:
            if host:
                deadline = time.monotonic() + 95
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        with HTTP.open(url + USER_CONFIG, timeout=4) as response:
                            launch["userConfigurationHttp"] = response.status
                        break
                    except (URLError, TimeoutError):
                        time.sleep(0.5)
                require(launch.get("userConfigurationHttp") == 200, "Host 未经过真实入口返回应用配置 HTTP 200")
                process.terminate()
            process.wait(timeout=300 if not host else 20)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            launch["exitCode"] = process.returncode
            raw = log.read_bytes()
            # SQL 密码只出现在子进程环境的连接串中。
            password_match = re.search(r'Password="([^"]+)"', connection)
            if password_match:
                secret = password_match.group(1).encode()
                if secret in raw:
                    log.write_bytes(raw.replace(secret, b"[redacted]"))
            write_json(directory / "launch.json", launch)
    require(launch["exitCode"] == 0, f"真实入口退出 {launch['exitCode']}")
    launch["sharedRuntime"] = shared_runtime_trace(log, report["entryName"])
    require(all(item["version"].startswith(report["tfm"].removeprefix("net") + ".")
                for item in launch["sharedRuntime"].values()), "实载共享目标与构建 TFM 不符")
    observed = json.loads((directory / "assemblies.json").read_text())
    require(observed["pid"] == launch["pid"], "加载观测 PID 与真实启动入口不符")
    names = {row["name"] for row in observed["assemblies"]}
    if not host:
        require(not (names & {name.removeprefix("Du.") for name in WEB_ONLY}), "Migrator 实载 Web 组件")
        sql = [json.loads(line) for line in (directory / "sql-observed.jsonl").read_text().splitlines()]
        require(any(row.get("pid") == launch["pid"] and row.get("database") == database for row in sql),
                "Migrator 未观测到本轮进程连接专用数据库")
        launch["database"] = database
    origins = report["packageOutputs"]
    results = {}
    for name, row in [*origins.items(), (report["entryName"], {"assembly": entry.stem, "sha256": file_hash(entry)})]:
        actual = [assembly for assembly in observed["assemblies"] if assembly["name"] == row["assembly"]]
        require(len(actual) == 1 or (not actual and name in OPTIONAL[report["entryName"]]),
                f"{name} 缺少必要实载或重复装载：{len(actual)}")
        if not actual:
            results[name] = row | {"loaded": False}
            continue
        actual, = actual
        path = release / f"{row['assembly']}.dll"
        require(actual["isDefaultContext"] and actual["fullName"] == actual["diskFullName"]
                and Path(actual["path"]) == path == path.resolve()
                and actual["sha256"] == row["sha256"] == file_hash(path), f"{name} 进程、Release 或包成员不符")
        results[name] = row | {"loaded": True, "observed": actual}
    write_json(directory / "result.json", launch | {"packages": results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scratch", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    container = None
    try:
        output.mkdir()
        builds = args.build.resolve()
        matrix = json.loads((builds / "matrix.json").read_text())
        expected = json.loads(MATRIX_PATH.read_text())["entries"]
        require(not matrix["failures"] and set(matrix["entries"]) == expected.keys(), "四入口构建尚未通过")
        endpoint = subprocess.check_output(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                                           text=True).strip()
        require(endpoint.startswith("unix://") and not os.environ.get("DOCKER_HOST"), "需要本机 Docker")
        name = "du-webhook-r5-" + secrets.token_hex(8)
        password = "DuR5!" + secrets.token_hex(20)
        docker = ["docker", "run", "--detach", "--pull=never", "--platform", "linux/amd64", "--name", name,
                  "--hostname", name, "--label", f"du.webhook.pack3={name}", "--publish", "127.0.0.1::1433",
                  "--env", "ACCEPT_EULA=Y", "--env", "MSSQL_PID=Developer", "--env", "MSSQL_SA_PASSWORD", SQL_IMAGE]
        run(output / "sql-create.log", docker, cwd=output, env=os.environ | {"MSSQL_SA_PASSWORD": password})
        container = (output / "sql-create.log").read_text().strip()
        mapping = subprocess.check_output(["docker", "port", container, "1433/tcp"], text=True).strip()
        match = re.fullmatch(r"127\.0\.0\.1:(\d+)", mapping)
        require(match, "专用 SQL Server 未仅绑定环回")
        port = int(match[1])
        write_json(output / "sql.json", {"id": container, "name": name, "image": SQL_IMAGE, "port": port})
        sqlcmd = ["docker", "exec", "--env", "SQLCMDPASSWORD", container, "/opt/mssql-tools18/bin/sqlcmd",
                  "-S", "localhost", "-U", "sa", "-C", "-b"]
        sql_env = os.environ | {"SQLCMDPASSWORD": password}
        deadline = time.monotonic() + 110
        with (output / "sql-ready.log").open("wb") as log:
            while True:
                check = subprocess.run([*sqlcmd, "-Q", "SELECT 1"], env=sql_env, stdout=log, stderr=subprocess.STDOUT)
                if check.returncode == 0:
                    break
                require(time.monotonic() < deadline, "专用 SQL Server 迟迟未就绪，见 sql-ready.log")
                time.sleep(2)
        (output / "sql-ready.exit").write_text("0\n")
        with TemporaryDirectory(prefix="r5-webhook-runtime-", dir=args.scratch) as temporary:
            scratch = Path(temporary).resolve()
            hook = observer(output, scratch)
            for tfm in ("net9.0", "net10.0"):
                database = "webhook_pack3_" + name.rsplit("-", 1)[1] + "_" + tfm.removeprefix("net")[0:2].replace(".", "")
                connection = (f'Server=tcp:127.0.0.1,{port};Initial Catalog={database};User ID=sa;Password="{password}";'
                              "Encrypt=True;TrustServerCertificate=True;Connect Timeout=15;Application Name=DuWebhookR5Pack3")
                for entry in ("Migrator", "Web.Host"):
                    label = f"{tfm}-{entry}"
                    runtime_entry(builds / label, output / label, scratch / label, hook, connection, database)
                statement = "SELECT DB_NAME() AS DatabaseName, COUNT(*) AS MigrationCount FROM dbo.__EFMigrationsHistory;"
                run(output / f"{tfm}-database-log.log", [*sqlcmd, "-d", database, "-Q", statement],
                    cwd=output, env=sql_env)
        return 0
    except (VerificationError, OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        if container:
            owner = subprocess.check_output(["docker", "inspect", "--format",
                                             '{{index .Config.Labels "du.webhook.pack3"}}', container], text=True).strip()
            require(owner == name, "SQL Server 容器归属不符")
            run(output / "sql-cleanup.log", ["docker", "rm", "--force", "--volumes", container], cwd=output)


if __name__ == "__main__":
    raise SystemExit(main())
