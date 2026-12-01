"""以公开锁或封存双包构建 SimpleTaskSystem，采集正常任务续期。"""

import argparse
from contextlib import contextmanager
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

from r3_web_host import write_json
from r5_conf01_test_browser import verify_browser
from r5_sample_auth_refresh_browser import process_gone, run_browser
from r5_sample_auth_refresh_evidence import (
    ARCHIVES, FORMAT, LOCKS, PAIR_LOCK, PAIR_MANIFEST, PUBLIC_LOCK, UNOBSERVED, VERSIONS,
    archive_files, compare_pair_inputs, file_hashes, package_integrity, package_location,
    sample_untracked_source, untracked_source_inputs,
)
from verify import ROOT, VerificationError, require, sha256

SAMPLES = ROOT / "aspnetboilerplate-samples"
SAMPLE = "SimpleTaskSystem"
SQL_IMAGE = "mcr.microsoft.com/mssql/server@sha256:0ec7739e1c5ec2f57861facbe1f2b74f1d3e147c7c97edf91eeea920c5944d9c"
LIFETIME = 15
ENV = os.environ.copy()
COLLECTOR_MODULES = ("r5_sample_auth_refresh_browser", "r5_sample_auth_refresh_capture", "r5_sample_auth_refresh_evidence")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], stderr=subprocess.DEVNULL)


def candidates(repo, run_dir, label):
    changed = git(repo, "diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=all", "HEAD")
    added = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    paths = sorted({os.fsdecode(path) for path in (changed + added).split(b"\0") if path})
    untracked = sorted(os.fsdecode(path) for path in added.split(b"\0") if path)
    files = {path: sha256(repo / path) if (repo / path).is_file() else None for path in paths}
    patch = f"{label}.patch"
    (run_dir / patch).write_bytes(git(repo, "diff", "--binary", "--full-index", "--no-renames",
                                     "--ignore-submodules=all", "HEAD"))
    return {"head": git(repo, "rev-parse", "HEAD").decode().strip(),
            "branch": git(repo, "branch", "--show-current").decode().strip(),
            "files": files, "untracked": untracked, "patchSha256": sha256(run_dir / patch)}


def snapshot(run_dir, run_id):
    main = candidates(ROOT, run_dir, "main")
    samples = candidates(SAMPLES, run_dir, "samples")
    gitlink = git(ROOT, "ls-tree", "HEAD", SAMPLES.name).split()[2].decode()
    index_gitlink = git(ROOT, "ls-files", "--stage", SAMPLES.name).split()[1].decode()
    require(gitlink == index_gitlink == samples["head"], "samples-head-gitlink-mismatch")
    collectors = {f"eng/{name}.py": sha256(ROOT / "eng" / f"{name}.py") for name in COLLECTOR_MODULES}
    return {"runId": run_id, "main": main, "samples": samples, "gitlink": gitlink,
            "indexGitlink": index_gitlink, "collectorSources": collectors}


def snapshot_source(work, untracked):
    paths = git(SAMPLES, "ls-files", "--cached", "-z", "--",
                f"{SAMPLE}/angular", f"{SAMPLE}/aspnet-core")
    names = {os.fsdecode(path) for path in paths.split(b"\0") if path}
    names.update(path for path in untracked if sample_untracked_source(path))
    inputs = {}
    for path in sorted(names):
        source = SAMPLES / path
        dest = work / Path(path).relative_to(SAMPLE)
        if not source.exists():
            continue
        require(source.is_file() and not source.is_symlink(), "source-file-type")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        inputs[path] = sha256(dest)
        require(sha256(source) == inputs[path], "source-copy-mismatch")
    return inputs


def preserve_untracked_sources(work, output, candidate):
    for repo, paths in untracked_source_inputs(candidate).items():
        for path, digest in paths.items():
            source = ROOT / path if repo == "main" else work / Path(path).relative_to(SAMPLE)
            dest = output / "untracked-sources" / repo / path
            require(source.is_file() and not source.is_symlink(), "untracked-source-file-type")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            require(sha256(dest) == digest, "untracked-source-copy-mismatch")


class Run:
    def __init__(self, args, output, run_id):
        self.args = args
        self.output = output
        self.id = run_id
        self.phase = "inputs"
        self.report = {"format": FORMAT, "runId": run_id, "side": args.side, "execution": "incomplete",
                       "unobserved": list(UNOBSERVED), "runtimeFailureResult": "false",
                       "cleanup": {}, "steps": []}

    def command(self, name, argv, cwd, *, env=None, timeout=90, display=None):
        entry = {"name": name, "argv": list(map(str, argv if display is None else display)), "cwd": str(cwd)}
        self.report["steps"].append(entry)
        # 子进程的原始输出只用于在内存读取固定工具字段。
        process = subprocess.run(argv, cwd=cwd, env=env, timeout=timeout,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        entry["exitCode"] = process.returncode
        require(process.returncode == 0, name + "-exit")
        return process

    def record(self, name, value):
        write_json(self.output / name, value)
        return sha256(self.output / name)

    def prepare_pair(self, angular):
        lock = angular / "yarn.lock"
        manifest = angular / "package.json"
        pair_lock = (self.args.pair_inputs / "yarn.lock").read_bytes()
        pair_manifest = (self.args.pair_inputs / "package.json").read_bytes()
        shutil.copyfile(lock, self.output / "public-yarn.lock")
        shutil.copyfile(manifest, self.output / "public-package.json")
        unchanged_entries = compare_pair_inputs(lock.read_text(), pair_lock.decode(), manifest.read_bytes(), pair_manifest)
        lock.write_bytes(pair_lock)
        manifest.write_bytes(pair_manifest)
        require(sha256(lock) == PAIR_LOCK and sha256(manifest) == PAIR_MANIFEST, "sample-pair-inputs")
        shutil.copyfile(manifest, self.output / "package.json")

        archives = angular.parent / "archives"
        archives.mkdir()
        for name, package_version in VERSIONS.items():
            filename = f"{name}-{package_version}.tgz"
            source = archives / filename
            shutil.copyfile(self.args.archives / filename, source)
            require(sha256(source) == ARCHIVES["pair"][name], f"sample-pair-archive:{name}")
            package_integrity(pair_lock.decode(), "pair", name, package_version, source.read_bytes())
        return {"publicLockSha256": PUBLIC_LOCK, "publicPackageJsonSha256": sha256(self.output / "public-package.json"),
                "unchangedLockEntries": unchanged_entries}

    def package_install(self, work):
        self.phase = "frozen-install"
        side = self.args.side
        angular = work / "angular"
        lock = angular / "yarn.lock"
        require(sha256(lock) == PUBLIC_LOCK, "sample-public-lock")
        lock_sha = LOCKS[side]
        pair = self.prepare_pair(angular) if side == "pair" else None
        archives = work / "archives" if side == "pair" else self.args.archives
        manifest = angular / "package.json"
        manifest_sha = sha256(manifest)
        node_path = str(self.args.node.parent)
        home = work / "yarn-home"
        home.mkdir()
        env = ENV | {"HOME": str(home), "PATH": node_path + os.pathsep + os.defpath,
                     "YARN_CACHE_FOLDER": str(work / "yarn-cache")}
        # 部分系统工具在 Homebrew 的安装目录。Yarn 仍用已核对的 Node 入口。
        env["PATH"] += os.pathsep + ENV.get("PATH", "")
        yarn = [self.args.node, self.args.yarn, "--no-default-rc"]
        node = self.command("node-version", [self.args.node, "--version"], angular, env=env)
        classic = self.command("yarn-version", [*yarn, "--version"], angular, env=env)
        require(node.stdout.strip() == b"v22.22.0" and classic.stdout.strip() == b"1.22.22", "node-yarn-version")
        self.report["tools"].update(node="22.22.0", yarn="1.22.22", nodeSha256=sha256(self.args.node),
                                   yarnEntrySha256=sha256(self.args.yarn))
        require(not any((angular / name).exists() for name in ("node_modules", "dist", ".angular"))
                and not (work / "yarn-cache").exists(), "frozen-install-not-clean")
        self.command("yarn-frozen", [*yarn, "install", "--non-interactive", "--frozen-lockfile"],
                     angular, env=env, timeout=360)
        require(sha256(lock) == lock_sha and sha256(manifest) == manifest_sha, "sample-frozen-inputs-changed")
        shutil.copyfile(lock, self.output / "yarn.lock")
        lock_text = lock.read_text()
        tooling = ("@angular/core", "@angular/cli", "@angular-devkit/build-angular")
        angular_versions = {name: json.loads((angular / "node_modules" / name / "package.json").read_bytes())["version"]
                            for name in tooling}
        require(set(angular_versions.values()) == {"19.2.1"}, "angular-version")
        packages = {}
        declared = json.loads(manifest.read_bytes())["dependencies"]
        for name, package_version in VERSIONS.items():
            filename = f"{name}-{package_version}.tgz"
            source = archives / filename
            require(sha256(source) == ARCHIVES[side][name], f"sample-{side}-archive:{name}")
            sri = package_integrity(lock_text, side, name, package_version, source.read_bytes())
            installed = angular / "node_modules" / name
            files = file_hashes(installed, omit_nested_dependencies=True)
            archived = archive_files(source)
            if files != archived:
                self.report["installDifference"] = {
                    "package": name, "extra": len(files.keys() - archived.keys()),
                    "missing": len(archived.keys() - files.keys()),
                    "changed": sum(files[key] != archived[key] for key in files.keys() & archived.keys()),
                }
            locator = package_location(name, package_version) if side == "pair" else package_version
            require(files == archived and declared[name] == locator
                    and json.loads((installed / "package.json").read_bytes())["version"] == package_version,
                    "sample-package-install-mismatch")
            shutil.copyfile(source, self.output / filename)
            packages[name] = {"version": package_version, "sha256": sha256(source), "integrity": sri, "files": files}
        installation = {"runId": self.id, "lockSha256": sha256(lock),
                        "packageJsonSha256": manifest_sha, "angular": angular_versions,
                        "clean": True, "packages": packages}
        if pair is not None:
            pair["afterInstallLockSha256"] = sha256(lock)
            installation["pair"] = pair
        self.report["installSha256"] = self.record("install.json", installation)
        self.phase = "production-build"
        self.command("yarn-production", [*yarn, "build"], angular, env=env, timeout=360)
        require(sha256(lock) == lock_sha and sha256(manifest) == manifest_sha, "production-frozen-inputs-changed")
        for name, package in packages.items():
            require(file_hashes(angular / "node_modules" / name, omit_nested_dependencies=True) == package["files"],
                    "production-install-changed")
        if pair is not None:
            pair["afterProductionLockSha256"] = sha256(lock)
            self.report["installSha256"] = self.record("install.json", installation)
        return angular / "dist"

    def backend_build(self, work):
        self.phase = "backend-build"
        backend = work / "aspnet-core"
        runtime = self.args.runtime
        env = ENV | {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}
        sdk = self.command("dotnet-sdk", [self.args.sdk, "--version"], backend, env=env)
        require(re.fullmatch(rb"\d+\.\d+\.\d+", sdk.stdout.strip()), "dotnet-sdk-version")
        runtimes = self.command("dotnet-runtimes", [runtime, "--list-runtimes"], backend, env=env)
        require(all(re.search(rb"(?m)^" + name + rb" 8\.0\.22 \[", runtimes.stdout)
                    for name in (rb"Microsoft\.NETCore\.App", rb"Microsoft\.AspNetCore\.App")), "dotnet-runtime-version")
        self.report["tools"].update(dotnetSdk=sdk.stdout.decode().strip(), dotnetRuntime="8.0.22")
        self.command("dotnet-build", [self.args.sdk, "build", "SimpleTaskSystem.sln", "--disable-build-servers",
                                     "-nodeReuse:false", "-p:UseSharedCompilation=false",
                                     "-p:NuGetAudit=false", "-p:RestoreIgnoreFailedSources=true"],
                     backend, env=env, timeout=240)
        src = backend / "src"
        folders = {name: src / f"SimpleTaskSystem.{name}/bin/Debug/net8.0" for name in ("Web.Host", "Migrator")}
        for folder in folders.values():
            for config in folder.glob("log4net*.config"):
                config.write_text('<log4net><root><level value="OFF" /></root></log4net>\n')
        return folders

    @contextmanager
    def database(self, work, migrator):
        self.phase = "sql-start"
        label = f"du-sts-{self.id}"
        password = "Z!a9" + secrets.token_hex(16)
        env = ENV | {"MSSQL_SA_PASSWORD": password}
        cidfile = work / "sql.cid"
        secret_query = ["docker", "exec", label, "sh", "-c",
                        'SQLCMDPASSWORD="$MSSQL_SA_PASSWORD" exec /opt/mssql-tools18/bin/sqlcmd '
                        '-S localhost -U sa -C -l 2 -b -h -1 -W -r1 -d "$1" -Q "$2"', "sh"]
        try:
            self.command("sql-run", ["docker", "run", "--detach", "--pull=never", "--platform", "linux/amd64",
                                     "--name", label, "--cidfile", cidfile, "--publish", "127.0.0.1::1433",
                                     "--env", "ACCEPT_EULA=Y", "--env", "MSSQL_SA_PASSWORD", SQL_IMAGE],
                         work, env=env)
            result = self.command("sql-port", ["docker", "port", label, "1433/tcp"], work)
            match = re.fullmatch(rb"127\.0\.0\.1:(\d+)\s*", result.stdout)
            require(match is not None, "sql-not-loopback")
            port = int(match[1])
            self.report["ports"]["sql"] = port
            image_id = self.command("sql-image-id", ["docker", "inspect", "--format", "{{.Image}}", label], work)
            require(re.fullmatch(rb"sha256:[0-9a-f]{64}\s*", image_id.stdout), "sql-image-id")
            deadline = time.monotonic() + 65
            probes = 0
            while time.monotonic() < deadline:
                probe = subprocess.run([*secret_query, "master", "SELECT 1"], cwd=work, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=10)
                probes += 1
                if probe.returncode == 0:
                    break
                time.sleep(0.7)
            else:
                raise VerificationError("sql-readiness")
            database = "SimpleTaskSystemEvidence"
            self.report["sql"] = {"image": SQL_IMAGE, "imageId": image_id.stdout.decode().strip(),
                                  "container": label, "database": database,
                                  "port": port, "readyProbes": probes}
            config = {"ConnectionStrings__Default": f"Server=127.0.0.1,{port};Database={database};"
                                                      f"User ID=sa;Password={password};TrustServerCertificate=True;",
                      "DOTNET_ROOT": str(self.args.runtime.parent)}
            self.phase = "migrate-seed"
            self.command("sample-migrator", [self.args.runtime, "SimpleTaskSystem.Migrator.dll", "-q"], migrator,
                         env=ENV | config, timeout=120)
            marker = secrets.token_hex(8)
            labels = ["Sample verification " + marker, "Completed verification " + marker]
            rows = ", ".join(f"(@owner, N'{name}', SYSUTCDATETIME(), {state})" for state, name in enumerate(labels, 1))
            seed = ("SET NOCOUNT ON; "
                    "DECLARE @owner bigint = (SELECT Id FROM AbpUsers WHERE TenantId IS NULL AND UserName=N'admin'); "
                    f"INSERT INTO AppTasks (AssignedUserId, Description, CreationTime, State) VALUES {rows}; "
                    f"SELECT Id, AssignedUserId, State FROM AppTasks WHERE Description IN (N'{labels[0]}', N'{labels[1]}') ORDER BY State;")
            ids = self.command("sql-seed", [*secret_query, database, seed], work,
                               display=["docker", "exec", label, "sqlcmd", "[seed]"]).stdout.decode().splitlines()
            values = [tuple(map(int, row.split())) for row in ids if row.strip()]
            require(len(values) == 2 and values[0][1] == values[1][1]
                    and [row[2] for row in values] == [1, 2], "sql-seed-task-identity")
            self.report["sql"]["seededOwnTasks"] = 2
            yield config, [{"id": row[0], "owner": row[1], "label": name} for row, name in zip(values, labels)]
            end = self.command("sql-final", [*secret_query, database, "SET NOCOUNT ON; "
                               "SELECT Id, AssignedUserId, State FROM AppTasks ORDER BY State;"], work,
                               display=["docker", "exec", label, "sqlcmd", "[readback]"])
            self.report["sql"]["sameTasksAfterRead"] = [tuple(map(int, row.split())) for row
                                                        in end.stdout.decode().splitlines() if row.strip()] == values
        finally:
            if cidfile.exists():
                require(re.fullmatch(r"[0-9a-f]{64}", cidfile.read_text().strip()) is not None, "sql-owned-container-id")
                self.command("sql-remove", ["docker", "rm", "--force", "--volumes", cidfile.read_text().strip()], work)
            check = self.command("sql-remaining", ["docker", "ps", "-a", "--filter", f"name=^/{label}$", "--format", "{{.ID}}"], work)
            self.report["cleanup"]["sqlRemoved"] = not check.stdout.strip()

    @contextmanager
    def host(self, work, folder, database_env, host, site):
        self.phase = "host-start"
        password = secrets.token_hex(15)
        runtime_home = work / "host-home"
        runtime_home.mkdir(mode=0o700)
        env = ENV | database_env | {
            "HOME": str(runtime_home),
            "XDG_DATA_HOME": str(runtime_home),
            "ASPNETCORE_ENVIRONMENT": "Production",
            "ASPNETCORE_CONTENTROOT": str(folder),
            "Authentication__IdentitySession__IsEnabled": "true",
            "Authentication__IdentitySession__LifetimeSeconds": "90",
            "Authentication__IdentitySession__RememberedLifetimeSeconds": "180",
            "Authentication__IdentitySession__AccessTokenLifetimeSeconds": str(LIFETIME),
            "Authentication__JwtBearer__SecurityKey": secrets.token_hex(32),
            "App__CorsOrigins": site, "App__ClientRootAddress": site,
            "Kestrel__Endpoints__Http__Url": host,
            "Kestrel__Certificates__Default__Path": str(work / "cert.pfx"),
            "Kestrel__Certificates__Default__Password": password,
            "Logging__LogLevel__Default": "None",
            "SAMPLE_R5_CERT_PASSWORD": password,
        }
        self.command("certificate", ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                                     "-subj", "/CN=localhost", "-keyout", "key.pem", "-out", "cert.pem"], work)
        self.command("certificate-export", ["openssl", "pkcs12", "-export", "-in", "cert.pem", "-inkey", "key.pem",
                                            "-out", "cert.pfx", "-passout", "env:SAMPLE_R5_CERT_PASSWORD"], work, env=env)
        dll = folder / "SimpleTaskSystem.Web.Host.dll"
        shutil.copyfile(dll, self.output / dll.name)
        self.report["host"] = {"assemblySha256": sha256(dll), "accessLifetimeSeconds": LIFETIME,
                               "argv": [str(self.args.runtime), str(dll)], "cwd": str(folder),
                               "runtimeHomeIsolated": True}
        proc = subprocess.Popen([self.args.runtime, dll], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.report["host"]["pid"] = proc.pid
        try:
            deadline = time.monotonic() + 35
            tls = ssl._create_unverified_context()
            while time.monotonic() < deadline:
                require(proc.poll() is None, "sample-host-exited")
                try:
                    with urlopen(host + "/swagger/v1/swagger.json", timeout=2, context=tls) as response:
                        require(response.status == 200 and "/api/services/app/Task/GetTasks" in json.load(response)["paths"],
                                "sample-host-route")
                        self.report["host"]["readyStatus"] = response.status
                        break
                except (URLError, TimeoutError):
                    time.sleep(0.35)
            else:
                raise VerificationError("sample-host-readiness")
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=12)
            self.report["host"]["exitCode"] = proc.returncode
            self.report["cleanup"]["hostStopped"] = process_gone(proc.pid)

    def capture(self, work):
        report = self.report
        expected_source = snapshot(self.output, self.id)
        expected_source["usedSources"] = snapshot_source(work, expected_source["samples"]["untracked"])
        preserve_untracked_sources(work, self.output, expected_source)
        report["candidateSha256"] = self.record("candidate.json", expected_source)
        report["tools"] = {"os": platform.system(), "arch": platform.machine(), "python": platform.python_version(),
                           "playwright": version("playwright")}
        try:
            report["browser"] = verify_browser(self.args.chrome)
        except (VerificationError, OSError, ValueError):
            raise VerificationError("chrome-input") from None
        dist = self.package_install(work)
        built = self.backend_build(work)
        front_port, host_port = free_ports()
        site, host = (f"https://localhost:{p}" for p in (front_port, host_port))
        report["ports"] = {"static": front_port, "host": host_port}
        scripts = {f.name: sha256(f) for f in dist.glob("*.js") if re.fullmatch(r"(main|scripts)\.[a-z0-9]+\.js", f.name)}
        require(len(scripts) == 2 and {name.split(".")[0] for name in scripts} == {"main", "scripts"}, "production-scripts")
        for name in scripts:
            shutil.copyfile(dist / name, self.output / name)
        config = dist / "assets/appconfig.production.json"
        served = json.loads(config.read_bytes())
        require(served["identitySessionRefreshEnabled"] is False, "production-default-switch")
        production = {"runId": self.id, "installSha256": report["installSha256"], "configuration": "production",
                      "files": file_hashes(dist), "scripts": scripts}
        runtime_cfg = {"appBaseUrl": site, "remoteServiceBaseUrl": host, "identitySessionRefreshEnabled": True}
        served.update(runtime_cfg)
        write_json(config, served)
        production["servedConfig"] = {"overrides": runtime_cfg, "sha256": sha256(config)}
        report["buildSha256"] = self.record("production.json", production)
        seed_source = next((work / "aspnet-core" / "src").rglob("HostRoleAndUserCreator.cs"))
        senha = re.search(r'HashPassword\(user,\s*"([^"]+)"\)', seed_source.read_text())
        require(senha is not None, "sample-seed-login")
        with self.database(work, built["Migrator"]) as (database_env, tasks):
            with self.host(work, built["Web.Host"], database_env, host, site):
                self.phase = "real-page"
                run_browser(self.args.chrome, work, dist, site, host, front_port, scripts, tasks, senha[1], report)
        self.phase = "source-readback"
        with TemporaryDirectory(dir=work) as location:
            readback = snapshot(Path(location), self.id)
        report["inputsUnchanged"] = (readback == {k: v for k, v in expected_source.items() if k != "usedSources"}
                                     and all(sha256(SAMPLES / name) == digest for name, digest
                                             in expected_source["usedSources"].items()))
        require(report["inputsUnchanged"], "sources-changed-during-run")
        report["execution"] = "observed"


def free_ports():
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        return first.getsockname()[1], second.getsockname()[1]


def port_open(port):
    with socket.socket() as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


@contextmanager
def quiet_stderr():
    # Chrome/Playwright 可能直接写文件描述符。仅发布显式选择的错误类别。
    saved = os.dup(2)
    try:
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), 2)
            yield
    finally:
        os.dup2(saved, 2)
        os.close(saved)


def stop(_sig, _frame):
    raise KeyboardInterrupt()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--side", choices=LOCKS, default="public")
    for name in ("output", "node", "yarn", "sdk", "runtime", "chrome", "archives", "pair-inputs"):
        parser.add_argument("--" + name, type=lambda value: Path(value).expanduser().absolute(),
                            required=name != "pair-inputs")
    args = parser.parse_args()
    if (args.side == "pair") != (args.pair_inputs is not None):
        parser.error("--pair-inputs 须与 --side pair 一起使用")
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid4().hex[:8]
    output = args.output / run_id
    output.mkdir(mode=0o700, parents=True)
    runner = Run(args, output, run_id)
    signal.signal(signal.SIGTERM, stop)
    location = None
    try:
        with TemporaryDirectory(prefix="du-sts-capture-") as temp, quiet_stderr():
            location = Path(temp)
            runner.capture(location)
    except VerificationError as error:
        runner.report["failure"] = {"phase": runner.phase, "reason": str(error)}
    except (Exception, KeyboardInterrupt) as error:
        # 异常文本可能包含 HTTP 详情或凭据。记录固定阶段、异常类别及采集器行号。
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        line = next((frame.lineno for frame in reversed(frames)
                     if Path(frame.filename).name in {Path(__file__).name, "r5_sample_auth_refresh_browser.py"}), None)
        runner.report["failure"] = {"phase": runner.phase, "reason": type(error).__name__, "line": line}
    finally:
        runner.report["cleanup"]["tempRemoved"] = location is not None and not location.exists()
        if "ports" in runner.report:
            runner.report["cleanup"]["portsReleased"] = all(not port_open(port) for port in runner.report["ports"].values())
        digest = runner.record("original.json", runner.report)
        log = {"runId": run_id, "side": args.side, "original": "original.json", "originalSha256": digest,
               "execution": runner.report["execution"], "steps": runner.report["steps"],
               "cleanup": runner.report["cleanup"]}
        if "failure" in runner.report:
            log["failure"] = runner.report["failure"]
        if "installDifference" in runner.report:
            log["installDifference"] = runner.report["installDifference"]
        runner.record("run.log.json", log)
        print(json.dumps(log, ensure_ascii=False))
    return int(runner.report["execution"] != "observed")


if __name__ == "__main__":
    raise SystemExit(main())
