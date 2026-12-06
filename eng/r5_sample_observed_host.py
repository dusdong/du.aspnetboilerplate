"""采集或核对 SimpleTaskSystem 审计观察版 Host 的同轮证据。"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
VALIDATION = ROOT / "aspnetboilerplate-samples/SimpleTaskSystem/validation"
sys.path.insert(0, str(VALIDATION))

import audit
from lab import IMAGE, Lab, command, read, require, write

DOCKER_LABEL = "local.sts.observed"
HOST = "SimpleTaskSystem.Web.Host"
MODES = ("original-Migrator", "original-Web.Host", "r5-Migrator", "observed-Web.Host")

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checked_entry_build(build, runtime):
    for mode in MODES:
        kind, role = mode.split("-", 1)
        project = "SimpleTaskSystem." + role
        leaf = Path(mode) / "aspnet-core/src" / project
        tfm = "net8.0" if kind == "original" else "net10.0"
        release = leaf / "bin/Release" / tfm
        dll = project + ".dll"
        require((build / release / dll).is_file(), mode + " 缺少 Release 入口")
        shutil.copytree(build / release, runtime / release)
        assets = leaf / "obj/project.assets.json"
        (runtime / assets.parent).mkdir(mode=0o700)
        shutil.copy2(build / assets, runtime / assets)
        require(digest(build / release / dll) == digest(runtime / release / dll), mode + " 入口副本摘要不符")
    return runtime


class ObservedLab(Lab):
    def __init__(self, build, out, hook):
        super().__init__("r5audit", build, out)
        self.hook = hook
        self.hook_output = None

    def env(self, db):
        env = super().env(db)
        for key in list(env):
            if (key.startswith(("R3_TEMPLATE_OBSERVER_", "R5_ROLE_", "STS_AUDIT_",
                                "DOTNET_ROLL_FORWARD", "CORECLR_"))
                    or key in {"DOTNET_STARTUP_HOOKS", "DOTNET_ADDITIONAL_DEPS", "DOTNET_SHARED_STORE"}):
                env.pop(key)
        env.update(ASPNETCORE_ENVIRONMENT="Production", DOTNET_ENVIRONMENT="Production",
                   Authentication__IdentitySession__IsEnabled="false")
        if self.hook_output is not None:
            env.update(DOTNET_STARTUP_HOOKS=str(self.hook), R3_TEMPLATE_OBSERVER_MODE="host",
                       R3_TEMPLATE_OBSERVER_EVIDENCE=str(self.hook_output))
        return env

    def resources(self):
        flag = f"label={DOCKER_LABEL}={self.run}"
        return {
            "containers": command(["docker", "ps", "-a", "--filter", flag, "--format", "{{.ID}}"]).splitlines(),
            "volumes": command(["docker", "volume", "ls", "--filter", flag, "--format", "{{.Name}}"]).splitlines(),
        }

    @contextmanager
    def start(self):
        require("DOCKER_HOST" not in os.environ and command(["docker", "context", "show"]) == "desktop-linux",
                "预期本机 Docker Desktop 的 desktop-linux 上下文")
        self.volume = self.name + "-data"
        self.identity.update(volume=self.volume, label=f"{DOCKER_LABEL}={self.run}", dockerContext="desktop-linux",
                             initialResources=self.resources(), startedAtUtc=utc())
        cid = None
        volume_owned = False
        cleanup_codes = {}
        try:
            require(self.identity["initialResources"] == {"containers": [], "volumes": []},
                    "本轮资源标记已存在")
            require(self.volume not in command(["docker", "volume", "ls", "--format", "{{.Name}}"]).splitlines(),
                    "本轮卷名已存在")
            command(["docker", "volume", "create", "--label", self.identity["label"], self.volume])
            volume_owned = True
            cid = command(["docker", "run", "-d", "--pull", "never", "--platform", "linux/amd64",
                           "--name", self.name, "--label", self.identity["label"], "-p", "127.0.0.1::1433",
                           "--mount", f"type=volume,source={self.volume},target=/var/opt/mssql",
                           "-e", "ACCEPT_EULA=Y", "-e", "MSSQL_SA_PASSWORD", IMAGE],
                          env=os.environ | {"MSSQL_SA_PASSWORD": self.password})
            self.identity["containerId"] = cid
            binding = command(["docker", "port", cid, "1433/tcp"])
            match = re.fullmatch(r"127\.0\.0\.1:(\d+)", binding)
            require(match, "SQL 端口绑定偏离本机环回")
            self.port = int(match[1])
            self.identity["sqlBinding"] = binding
            for _ in range(75):
                try:
                    version = self.sql("master", "SELECT SERVERPROPERTY('ProductVersion')")
                    require(version.startswith("16."), "预期 SQL Server 2022")
                    self.identity["sqlVersion"] = version
                    break
                except subprocess.CalledProcessError:
                    time.sleep(1)
            require("sqlVersion" in self.identity, "SQL Server 2022 就绪失败")
            with socket.create_connection(("127.0.0.1", self.port), timeout=2):
                pass
            yield self
        finally:
            if cid:
                cleanup_codes["container"] = subprocess.run(["docker", "rm", "-fv", cid], stdout=subprocess.DEVNULL).returncode
            if volume_owned:
                cleanup_codes["volume"] = subprocess.run(["docker", "volume", "rm", self.volume],
                                                          stdout=subprocess.DEVNULL).returncode
            final = self.resources()
            self.identity.update(cleanupExit=cleanup_codes, remainingResources=final, finishedAtUtc=utc(),
                                 containerRemoved=not final["containers"], volumeRemoved=not final["volumes"])
            write(self.out / "environment.json", self.identity)
            write(self.out / "http.json", self.http)
            require(all(code == 0 for code in cleanup_codes.values()) and not any(final.values()),
                    "本轮 SQL 资源回收失败")

    @contextmanager
    def host(self, mode, db, stage=None):
        self.hook_output = self.out / "assemblies.json" if mode == "observed" else None
        started = utc()
        try:
            with super().host(mode, db, stage):
                ready = utc()
                yield
        finally:
            self.hook_output = None
        stopped = utc()
        proc = self.identity["processes"][-1]
        proc.update(startedAtUtc=started, readyAtUtc=ready, exitedAtUtc=stopped, binding=self.url)
        require(proc["exit"] == 0, mode + " Host 未正常退出")
        if mode != "observed":
            require(not (self.out / "assemblies.json").exists(), "非观察版进程生成了程序集回执")


def check_identity(folder, evidence):
    env = read(folder / "environment.json")
    raw = read(evidence)
    proc, = [p for p in env["processes"] if p.get("mode") == "observed" and p["entry"] == "Web.Host"]
    require(raw["pid"] == proc["hostPid"], f"Host 进程 PID 不符，期望 {proc['hostPid']}，实际 {raw['pid']}")
    own = read(folder / "host-identity.json")
    require(digest(evidence) == own["assembliesSha256"], "实载回执摘要不符")
    final_database, = read(folder / "final.json")["database"]
    require(own["lifecycle"] == proc and proc["exit"] == 0, "Host 生命周期或退出状态不符")
    require(own["run"] == env["run"] and own["database"] == final_database
            and final_database["name"] == env["database"] == proc["database"], "本轮标记或数据库不符")
    require(digest(folder / "server.jsonl") == own["serverSha256"], "观察版审计原件摘要不符")
    observed = [row for row in read(folder / "http.json") if row["mode"] == "observed"]
    require(observed and all(row["hostPid"] == proc["hostPid"] and row["database"] == proc["database"]
                             for row in observed), "HTTP 进程或数据库不符")
    operator, = read(folder / "final.json")["operator"]
    login, = [row for row in observed if row["path"] == "/api/services/app/Session/GetCurrentLoginInformations"]
    require(login["status"] == 200 and
            (login["userId"], login["tenantId"], login["userName"]) ==
            (operator["Id"], operator["TenantId"], operator["UserName"]), "HTTP 会话与 SQL 账号不符")
    entry, = [row for row in raw["assemblies"] if row["name"] == HOST]
    require(entry == own["releaseEntry"] and entry["path"] == own["expectedEntryPath"]
            and entry["sha256"] == env["entries"]["observed-Web.Host"]["sha256"] == own["releaseInputSha256"]
            and entry["isDefaultContext"] and entry["moduleVersionId"], "进程实载 Release 入口不符")
    require(proc["startedAtUtc"] <= proc["readyAtUtc"] <= proc["exitedAtUtc"],
            "Host 生命周期顺序不符")
    require(framework_selection(raw["assemblies"]) == own["sharedFrameworks"], "两套共享框架实载记录不符")
    collector, = [row for row in raw["assemblies"] if row["path"] == own["collector"]["path"]]
    require(collector == own["collector"] and collector["sha256"], "实载采集器不符")
    return own


def framework_selection(assemblies):
    frameworks = {}
    for runtime, name in (("Microsoft.NETCore.App", "System.Private.CoreLib"),
                          ("Microsoft.AspNetCore.App", "Microsoft.AspNetCore.Hosting")):
        actual, = [row for row in assemblies if row["name"] == name and row["isDefaultContext"]]
        location = Path(actual["path"])
        require(location.parent.parent.name == runtime and location.parent.name.startswith("10."), runtime + " 实载路径不符")
        frameworks[runtime] = {"version": location.parent.name, "assembly": actual}
    return frameworks


def contains_credentials(path, password):
    pattern = re.compile(rb'(?i)(?:\b(?:bearer\s+eyJ|password\s*=|user id\s*=)|'
                         rb'"(?:password|accessToken|encryptedAccessToken|authorization|cookie|'
                         rb'refreshToken|connectionString|set-cookie)"\s*:)')
    content = path.read_bytes()
    return password.encode() in content or bool(pattern.search(content))


def collect(build, session, hook):
    require(hook.is_file(), "缺少已编译的程序集采集器")
    original_dotnet = Path(os.environ.get("STS_DOTNET8", ""))
    require(original_dotnet.is_absolute() and os.access(original_dotnet, os.X_OK),
            "请将 STS_DOTNET8 设为 .NET 8 dotnet 的绝对可执行路径")
    private_runtime = checked_entry_build(build, session / "runtime")
    out = session / "evidence"
    out.mkdir(mode=0o700)
    with ObservedLab(private_runtime, out, hook).start() as lab:
        audit.collect(lab)
    audit.check_copies(out)
    sanitized = [path for path in out.iterdir() if path.suffix in {".json", ".jsonl"}]
    require(not any(contains_credentials(path, lab.password) for path in sanitized), "待脱敏证据留在私有目录")
    raw = read(out / "assemblies.json")
    observed, = [proc for proc in lab.identity["processes"] if proc["mode"] == "observed"]
    entry, = [row for row in raw["assemblies"] if row["name"] == HOST]
    collector, = [row for row in raw["assemblies"] if row["path"] == str(hook)]
    require(collector["sha256"] == digest(hook), "采集器实载路径或摘要不符")
    dll = Path("observed-Web.Host/aspnet-core/src") / HOST / "bin/Release/net10.0" / (HOST + ".dll")
    write(out / "host-identity.json", {
        "run": lab.run, "database": read(out / "final.json")["database"][0], "lifecycle": observed,
        "expectedEntryPath": str(private_runtime / dll), "releaseEntry": entry,
        "releaseInputSha256": digest(build / dll), "assembliesSha256": digest(out / "assemblies.json"),
        "serverSha256": digest(out / "server.jsonl"), "collector": collector,
        "sharedFrameworks": framework_selection(raw["assemblies"]),
    })
    check_identity(out, out / "assemblies.json")
    shutil.rmtree(private_runtime)
    log = out / "resource-readback.json"
    write(log, {"remainingResources": lab.identity["remainingResources"], "runtimeReplicaRemoved": True})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    live = subs.add_parser("collect")
    live.add_argument("build", type=Path)
    live.add_argument("folder", type=Path)
    live.add_argument("--hook", type=Path, required=True)
    verify = subs.add_parser("verify")
    verify.add_argument("folder", type=Path)
    verify.add_argument("--assemblies", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.action == "verify":
        own = check_identity(folder, args.assemblies or folder / "assemblies.json")
        print(f"本轮 Host PID {own['lifecycle']['hostPid']}，标记 {own['run']}")
    else:
        folder.mkdir(mode=0o700)
        os.umask(0o077)
        collect(args.build.resolve(), folder, args.hook.resolve())


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
