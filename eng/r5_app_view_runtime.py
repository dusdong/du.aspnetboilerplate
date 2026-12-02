"""把本批签后构建接到已封存的正常视图、SQL Server 和 Angular 验收夹具。"""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import re
from runpy import run_path
import shutil
import sys

from r3_leaf_packages import checked_file
from r3_template_net9_packages import source_config
from r3_template_runtime import RuntimeSupport, available, inventory
from r3_web_host import R3Run, artifact, project_path, write_json
from r4_template_assets import verify_process
from r5_app_view_consumer import PROFILE, verified_matrix, web_assemblies
from verify import ROOT, read_json, require, sha256


RUNNER_FILES = {
    "run-acceptance.py": "1f0ef9cdee1982b46f20f5efca485b55328145356a50da739d2545c9b1be11c1",
    "build.py": "494c094ac171d2ddc00050c8a6bdd4d9f7cfdd7809792030ff078aac5916efb9",
    "build-entry.py": "d9d2e35565268ca3f1e9abec3f7f7a0c5ec7f4a4d8b4e5d3c656ca5f1e6e5a5b",
    "cold_identity.py": "ff3420252736cb6d61f09ea707db7bf708b69b31af9afcd0ea9a03d694ece146",
    "release_inputs.py": "4be8a537a37aa2f21a4cfa227be055c89b3a20bd4a9361351240f17a0a5deb6b",
}


def historical_runner(root):
    for name, digest in RUNNER_FILES.items():
        checked_file(root, name, digest)
    sys.path.insert(0, str(root))
    try:
        return run_path(str(root / "run-acceptance.py"))
    finally:
        sys.path.pop(0)


def check_migrator_process(observed):
    forbidden = {name.casefold() for name in web_assemblies()}
    leaked = [row["name"] for row in observed["assemblies"] if (row["name"] or "").casefold() in forbidden]
    require(not leaked, f"Migrator 进程加载了 Web 组件：{leaked}")


def runtime(args, work, batch, downloads):
    directories, bindings = verified_matrix(args, batch, downloads)
    fixture = historical_runner(args.fixture_root)

    class PublicAcceptance(fixture["Acceptance"]):
        def __init__(self):
            R3Run.__init__(self, ROOT, work)
            require(self.dotnet is not None, "找不到 dotnet")
            self.dotnet = Path(self.dotnet).resolve()
            self.builds = {}
            self.release_dirs, self.release_manifests = {}, {}
            for (tfm, entry), directory in directories.items():
                self.builds.setdefault(f"candidate-{tfm}", {})[entry] = directory
            config = work / "runtime-config.json"
            host_port, frontend_port = fixture["port"](), fixture["port"]()
            require(host_port != frontend_port and all(available(port) for port in (host_port, frontend_port)),
                    "环回端口不可用")
            write_json(config, {"hostPort": host_port, "frontendPort": frontend_port, "chrome": fixture["CHROME"]})
            self.setup_runtime(config)
            self.steps = {"runtime_inputs": self.inputs, "sql_container": self.sql}
            if args.action == "install":
                self.steps["install-net10"] = self.install
            else:
                self.steps.update({"upgrade-net9": self.start_upgrade,
                                   "before-upgrade": lambda: self.save_checkpoint("before-upgrade", ("sourcecheck",)),
                                   "upgrade-net10": self.finish_upgrade,
                                   "after-upgrade": lambda: self.save_checkpoint("after-upgrade", ("targetcheck",))})
            self.report.update(profile=f"{PROFILE}-{args.action}", runId=self.run_id,
                               stages={name: {"status": "not_run", "exitCode": None, "commands": [], "evidence": []}
                                       for name in (*self.steps, "cleanup")},
                               runtime={}, sql={}, rounds={}, viewRequests={}, recoveries={})
            self.report["inputs"] = {"repository": str(ROOT), "buildRoot": str(args.build_root),
                                     "matrixSha256": sha256(args.build_root / "matrix.json"),
                                     "manifestSha256": args.manifest_sha256, "downloadsSha256": args.downloads_sha256,
                                     "fixtureSha256": RUNNER_FILES, "builds": {}}
            self.prefix = f"appview_{self.run_id}"
            self.owned_databases = set()
            self.container_id = None
            self.db = None
            self.browser_output = work / "angular-browser"
            self.save()

        def save_checkpoint(self, name, destinations):
            self.checkpoint(name, self.upgrade_database, self.upgrade_rows, destinations)

        def inputs(self):
            RuntimeSupport.inputs(self)
            self.runtime["chrome"] = fixture["CHROME"]
            for (tfm, entry), directory in directories.items():
                if args.action == "install" and tfm == "net9.0":
                    continue
                label = f"candidate-{tfm}"
                binding = bindings[tfm, entry]
                source = Path(binding["output"])
                expected_path = directory / "source/aspnet-core" / project_path(entry).parent / "bin/Release" / tfm
                require(source == expected_path and source.resolve() == source, f"{tfm} {entry} 输出路径与构建目录分离")
                manifest_record = binding["releaseOutput"]
                manifest = read_json(checked_file(directory, manifest_record["path"], manifest_record["sha256"]))
                copy = self.evidence / "release" / tfm / entry
                require(inventory(source) == manifest["files"], f"{tfm} {entry} 复制前 Release 已改变")
                shutil.copytree(source, copy)
                require(inventory(copy) == manifest["files"], f"{tfm} {entry} 复制后 Release 不符")
                self.release_dirs[label, entry] = copy
                self.release_manifests[label, entry] = manifest
                self.report["inputs"]["builds"].setdefault(label, {})[entry] = {
                    "report": artifact(directory / "report.json", args.build_root),
                    "rawAssets": artifact(directory / "raw-assets" / f"{entry}.project.assets.json", args.build_root),
                    "output": artifact(directory / manifest_record["path"], args.build_root),
                    "assets": artifact(directory / "build-assets.json", args.build_root),
                    "runDirectory": str(copy),
                }

            migrations = (directories["net10.0", "Migrator"] / "source/aspnet-core" /
                          project_path("EntityFrameworkCore").parent / "Migrations")
            self.expected_migrations = sorted(path.stem for path in migrations.glob("*.cs")
                                              if re.match(r"^\d{14}_", path.name)
                                              and not path.name.endswith(".Designer.cs"))
            require(len(self.expected_migrations) == 30, "固定模板预期 30 条迁移")
            seed = migrations.parent / "EntityFrameworkCore/Seed/Tenants/TenantRoleAndUserBuilder.cs"
            self.admin_password, = re.findall(r'\.HashPassword\(adminUser, "([^"]+)"\)', seed.read_text())
            self.passwords.append(self.admin_password)
            angular = fixture["ANGULAR"]
            manifest = checked_file(angular, "angular-production-files.json", fixture["ANGULAR_SHA"])
            self.original_frontend = angular / "source/angular/dist/browser"
            self.original_angular = read_json(manifest)
            self.frozen_angular(fixture["ANGULAR_SHA"])
            observer_source = ROOT / "eng/r3-template-observer"
            observer = self.evidence / "observer"
            shutil.copytree(observer_source, observer, ignore=shutil.ignore_patterns("obj", "bin"))
            write_json(observer / "global.json", {"sdk": {"version": "10.0.404", "rollForward": "disable"}})
            config = observer / "NuGet.Config"
            source_config(config, None, ())
            self.command([self.dotnet, "restore", "Observer.csproj", "--configfile", config, "--no-http-cache",
                          "--disable-build-servers"], observer, "observer-restore.log", extra_env=self.env)
            self.command([self.dotnet, "build", "Observer.csproj", "-c", "Release", "--no-restore",
                          "--disable-build-servers", "-p:UseSharedCompilation=false"],
                         observer, "observer-build.log", extra_env=self.env)
            self.observer = observer / "bin/Release/net9.0/Observer.dll"
            self.report["inputs"]["startupObserver"] = artifact(self.observer, self.evidence)

        def output_for(self, label, entry):
            path = self.release_dirs[label, entry]
            manifest = self.release_manifests[label, entry]
            require(inventory(path, exclude=("Logs/Logs.txt",)) == manifest["files"], f"{label} {entry} 运行副本已改变")
            return path, manifest

        def verify_loaded(self, label, build, entry):
            record = self.report["runtime"][label]
            tfm = build.removeprefix("candidate-")
            binding = bindings[tfm, entry] | {"output": str(self.release_dirs[build, entry])}
            observed = read_json(self.evidence / f"{label}-loaded.json")
            if entry == "Migrator":
                check_migrator_process(observed)
            record["maintainedAssets"] = verify_process(binding, record["process"], observed)
            self.save()

        def migrate(self, label, build, database):
            super().migrate(label, build, database)
            self.verify_loaded(label, build, "Migrator")

        @contextmanager
        def host(self, label, build, database, **kwargs):
            with super().host(label, build, database, **kwargs) as launch:
                yield launch
            self.verify_loaded(label, build, "Web.Host")

        def execute(self):
            error = None
            try:
                for name, action in self.steps.items():
                    self.step(name, action)
                require(inventory(self.original_frontend, include_app_data=True) == self.original_angular,
                        "冻结 Angular 在本次运行后变化")
            except Exception as failure:
                error = self.redact(str(failure))
                self.stage.update(status="failed", exitCode=1, reason=error)
            finally:
                try:
                    self.step("cleanup", self.cleanup)
                except Exception as failure:
                    self.report["cleanupError"] = self.redact(str(failure))
                    error = error or self.report["cleanupError"]
            self.report.update(status="failed" if error else "verified", exitCode=int(bool(error)),
                               finishedAt=datetime.now(timezone.utc).isoformat())
            if error:
                self.report["reason"] = error
                print(error, file=sys.stderr)
            self.save()
            return self.report["exitCode"]

    return PublicAcceptance().execute()
