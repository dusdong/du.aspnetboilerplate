#!/usr/bin/env python3
"""在空缓存从 nuget.org 验收最小后端和固定模板映射。"""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import next_major_public as public
from next_major_runtime import RUNTIME, SDK, SDK_CONFIG, check_shared_paths
from r3_automapper_business import OriginalBusinessRun, verify_loaded_assemblies
from r5_public_mapping_consumer import accepted_business, assess_business, package_graph
from verify import read_json, require, sha256
from verify_next_major_consumer import (API_BASELINE, API_BASELINE_SHA256, EDGES, ERRORS, NEW_TARGET,
                                        NUGET_SOURCE, OLD_TARGET, VERSION, NextMajorRun,
                                        check_backend_runtime, check_incompatibility, checked_archive_bytes)

MAPPING_NAMES = ("Du.Abp", "Du.Abp.AutoMapper", "Du.Abp.Zero.Common", "Du.Abp.ZeroCore",
                 "Du.AutoMapper", "Du.AutoMapper.Collection")
RESTORE_FLAGS = ("-p:RestoreFallbackFolders=", "-p:RestoreAdditionalProjectFallbackFolders=",
                 "-p:DisableImplicitNuGetFallbackFolder=true", f"-p:RestoreSources={NUGET_SOURCE}",
                 "-p:RestoreAdditionalProjectSources=")


def verify_set(work, names, *, version=VERSION, timeout=20):
    inputs = public.release_inputs(version)
    inventory, _, _ = inputs
    production = version == public.FRAMEWORK_10_6
    reuse = inventory["independentReuse"]
    receipts = {}
    for name in names:
        archive = work / name
        code = public.run(SimpleNamespace(action="verify-reuse" if name in reuse else "verify", work=archive,
                                          timeout=timeout, package=name, symbols=False,
                                          release_version=version))
        require(code == 0, f"{name} 公开签后件尚未核实，详见 {archive / 'receipt.json'}")
        result = read_json(archive / "receipt.json")
        if name in reuse:
            identity = (public.framework_10_6_identity(name, inventory) if production
                        else public.preview_identity(name))
            identity.update(version=reuse[name]["version"], status="verified")
            require(all(result.get(k) == v for k, v in identity.items()) and
                    result["main"]["downloadSha256"] == reuse[name]["archiveSha256"], f"{name} 沿用签后回执不符")
        else:
            public.receipt_identity(result, name, release_inputs=inputs if production else None)
        require(sha256(archive / f"{name}.{result['version']}.nupkg") == result["main"]["downloadSha256"],
                f"{name} 实取文件与签后摘要不符")
        receipts[name] = result
    return receipts


def assert_public_config(path):
    config = ET.parse(path).getroot()
    sources = config.find("packageSources")
    require(sources is not None and [child.tag for child in sources] == ["clear", "add"] and
            sources[1].get("value") == NUGET_SOURCE and not config.findall(".//packageSourceCredentials") and
            not config.findall("./fallbackPackageFolders/add"),
            f"{path} 须仅含 nuget.org 单一来源，清空额外缓存")


def restore_origin(assets, cache, config, *, projects=False):
    restore = assets["project"]["restore"]
    require(set(restore["sources"]) == {NUGET_SOURCE} and
            {Path(folder).resolve() for folder in assets["packageFolders"]} == {cache} and
            Path(restore["packagesPath"]).resolve() == cache and not restore.get("fallbackFolders") and
            restore["configFilePaths"] == [str(config)], "实际还原图的软件包源、配置或缓存不符")
    if not projects:
        require(not any(row["projectReferences"] for row in restore["frameworks"].values()),
                "引入了维护组件项目引用")
    for library in assets["libraries"].values():
        if library["type"] == "project":
            require(projects, "图中包含项目资产")
            continue
        directory = (cache / library["path"]).resolve()
        require(library["type"] == "package" and directory.is_relative_to(cache), "缓存资产类型或位置不符")
        require(read_json(directory / ".nupkg.metadata")["source"] == NUGET_SOURCE,
                f"{library['path']} 并非从 nuget.org 下载")


def restore_log(path):
    # NuGet 还原记录包含所有网络包请求，拒绝源名相同但请求实际指向镜像的情况。
    gets = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        words = line.strip().split()
        if len(words) >= 2 and words[0] in ("GET", "OK", "CACHE", "NotFound") and words[1].startswith(("https:", "http:")):
            address = urlsplit(words[1])
            require(address.scheme == "https" and (address.hostname or "").endswith(".nuget.org"),
                    f"{path.name} 还原请求使用了非官方来源 {words[1]}")
            require(words[0] != "CACHE", f"{path.name} 出现网络缓存命中：{words[1]}")
            if words[0] == "GET" and address.path.endswith(".nupkg"):
                gets += 1
    require(gets > 0, f"{path.name} 缺少从官方端点实际请求主包的日志")


class Backend(NextMajorRun):
    profile = "next-major-public-backend"
    stages = ("preflight", "old-restore", "public-archives", "tools", "candidate-archives", "candidate-sdk",
              "candidate-restore", "candidate-assets", "candidate-build", "candidate-output", "candidate-http",
              "candidate-runtime", "old-target-negative")

    def isolated_consumer(self, tfm, feed, versions, label):
        root, env, restore, build = super().isolated_consumer(tfm, feed, versions, label)
        require(feed is None, "公开消费者拒绝本地包源")
        assert_public_config(root / "NuGet.Config")
        env["DOTNET_CLI_UI_LANGUAGE"] = "en-US"
        return root, env, [*restore, *RESTORE_FLAGS, "--verbosity", "normal"], build

    def restore_assets(self, tfm, root, env, restore, *, expected=(0,)):
        require(all(not any(Path(env[key]).iterdir()) for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH")),
                "包缓存及 HTTP 缓存必须为空")
        assets, log, code = super().restore_assets(tfm, root, env, restore, expected=expected)
        restore_log(log)
        restore_origin(assets, Path(env["NUGET_PACKAGES"]), root / "NuGet.Config")
        return assets, log, code

    def old_target_negative(self, feed, candidate):
        root, env, restore, _ = self.isolated_consumer(OLD_TARGET, None, dict.fromkeys(EDGES, self.version),
                                                       "public-net9-negative")
        data, log, code = self.restore_assets(OLD_TARGET, root, env, restore, expected=(1,))
        errors = check_incompatibility(data, log.read_text(), self.version)
        cache = Path(env["NUGET_PACKAGES"])
        for name in candidate["entries"]:
            folder = cache / name.lower() / self.version
            require(sha256(folder / f"{name.lower()}.{self.version}.nupkg") ==
                    candidate["packages"][name]["package"]["sha256"] and
                    read_json(folder / ".nupkg.metadata")["source"] == NUGET_SOURCE,
                    f"{name} 负例未取得已核对的同字节签后包")
        self.report["negativeCases"]["net9"] = {"restoreExitCode": code, "reasons": errors}

    def execute(self, old_only):
        try:
            self.step("preflight", self.preflight)
            self.step("old-restore", self.old_restore)
            if not old_only:
                proof = self.evidence / "verified-public"
                receipts = self.step("public-archives", verify_set, proof, EDGES, version=self.version)
                archives = {name: proof / name / f"{name}.{self.version}.nupkg" for name in EDGES}
                self.report["inputs"]["approvedCandidateSha256"] = {
                    name: receipts[name]["main"]["downloadSha256"] for name in EDGES}
                checked_archive_bytes(API_BASELINE, API_BASELINE_SHA256)
                baseline = read_json(API_BASELINE)
                self.step("tools", self.build_metadata_tool)
                candidate = self.step("candidate-archives", self.candidate_archives, archives,
                                      receipts["Du.Abp"]["frameworkCommit"], baseline)
                root, env, restore, build = self.isolated_consumer(NEW_TARGET, None, dict.fromkeys(EDGES, self.version),
                                                                    "public-net10")
                self.step("candidate-sdk", self.target_preflight, NEW_TARGET, root, self.sdk_env(root, env),
                          sdk_version=SDK, runtime_version=RUNTIME)
                data, _, _ = self.step("candidate-restore", self.restore_assets, NEW_TARGET, root, env, restore)
                packages = self.step("candidate-assets", self.candidate_assets, data, root, env, None, candidate)
                self.step("candidate-build", self.command, build, root, "preview-build.log", extra_env=env)
                output = root / "bin/Release" / NEW_TARGET
                graph = self.step("candidate-output", self.output, NEW_TARGET, output, candidate, packages)
                queried, pid = self.step("candidate-http", self.host_http, NEW_TARGET, root, output, env,
                                         runtime_version=RUNTIME)
                self.step("candidate-runtime", check_backend_runtime, queried, output, NEW_TARGET, candidate, packages,
                          graph, self.dotnet, pid)
                self.report["targets"]["public-net10"] = {"version": self.version, "source": NUGET_SOURCE,
                                                          "resolvedPackages": len(packages), "pid": pid}
                self.step("old-target-negative", self.old_target_negative, None, candidate)
        except ERRORS as error:
            self.report.update(status="failed", exitCode=1, reason=str(error))
            print(f"最小后端公开验收失败：{error}", file=sys.stderr)
        else:
            self.report.update(status="old-control-passed" if old_only else "passed", exitCode=0)
        self.report["finishedAt"] = datetime.now(timezone.utc).isoformat()
        self.save()
        return self.report["exitCode"]


def check_mapping_runtime(runtime, dotnet):
    require(runtime["RuntimeIdentifier"] == "osx-arm64" and
            runtime["FrameworkDescription"] == f".NET {RUNTIME}" and runtime["processId"] > 0,
            f"映射进程宿主不符：{runtime}")
    check_shared_paths((
        ("System.Private.CoreLib", "Microsoft.NETCore.App", runtime["coreRuntimePath"]),
        ("System.Text.Json", "Microsoft.NETCore.App", runtime["systemTextJsonPath"]),
        ("Microsoft.AspNetCore.Hosting.Abstractions", "Microsoft.AspNetCore.App", runtime["aspNetCoreRuntimePath"]),
    ), dotnet)


def mapping_direct(version, sqlite):
    return {"Du.Abp.AutoMapper": version, "Du.Abp.ZeroCore": version,
            "Microsoft.EntityFrameworkCore.Sqlite": sqlite}


def mapping_acceptance(probe, columns, graph, output, dotnet, sqlite):
    configuration = probe["configuration"]
    require(configuration["bootstrapped"] and configuration["mapper"] == "Abp.AutoMapper.AutoMapperObjectMapper",
            "固定模板映射配置未通过启动")
    assessments = assess_business(probe, columns, sqlite_version=sqlite)
    require(accepted_business(assessments), f"映射业务未满足实际通过判据：{assessments}")
    check_mapping_runtime(probe["environment"], dotnet)
    return verify_loaded_assemblies(probe, graph, output), assessments


class Mapping(OriginalBusinessRun):
    profile = "next-major-public-mapping"
    target_framework = NEW_TARGET
    sdk = SDK

    def __init__(self, evidence, dotnet, version=VERSION):
        super().__init__(evidence, dotnet)
        self.version = version
        self.sqlite_version = "10.0.15"
        self.direct = mapping_direct(version, self.sqlite_version)
        self.properties = ("-p:TargetFramework=net10.0", f"-p:SqliteVersion={self.sqlite_version}",
                           "-p:AdapterPackage=Du.Abp.AutoMapper", f"-p:AdapterVersion={version}",
                           "-p:ZeroPackage=Du.Abp.ZeroCore", f"-p:ZeroVersion={version}", *RESTORE_FLAGS)

    def inputs(self):
        self.receipts = verify_set(self.evidence / "verified-public", MAPPING_NAMES, version=self.version)
        super().inputs()
        self.report["inputs"].update(candidateVersion=self.version,
                                     frameworkCommit=self.receipts["Du.Abp"]["frameworkCommit"])
        assert_public_config(self.work / "NuGet.Config")
        self.env.update(DOTNET_CLI_UI_LANGUAGE="en-US")

    def prepare_project(self):
        evidence = super().prepare_project()
        config = self.work / "global.json"
        public.write_json(config, SDK_CONFIG)
        evidence["consumerFiles"][config.name] = sha256(config)
        return evidence

    def packages(self):
        cache = Path(self.env["NUGET_PACKAGES"])
        assets = read_json(self.assets)
        restore_log(self.evidence / "restore.log")
        restore_origin(assets, cache, self.work / "NuGet.Config")
        self.graph = package_graph(assets, self.project, cache, self.direct)
        managed = {name for name in self.graph if name.startswith(("Du.", "Abp", "AutoMapper"))}
        require(managed == set(MAPPING_NAMES), f"映射闭包不符：{managed}")
        for name in MAPPING_NAMES:
            row, receipt = self.graph[name], self.receipts[name]
            require((row["version"], row["sha256"]) == (receipt["version"], receipt["main"]["downloadSha256"]),
                    f"{name} 映射消费缓存签后摘要不符")
        public.write_json(self.evidence_file("package-graph.json"), self.graph)

    def process(self):
        code, path, log = self.run_probe(arguments=(self.work / "projection-columns.json",), runtime_version=RUNTIME)
        require(code == 0 and path.is_file(), f"映射探针退出 {code} 或缺少业务报告，详见 {log}")
        self.probe = read_json(path)

    def acceptance(self):
        columns = read_json(self.work / "projection-columns.json")
        loaded, assessments = mapping_acceptance(self.probe, columns, self.graph, self.output,
                                                 self.dotnet, self.sqlite_version)
        public.write_json(self.evidence_file("assemblies-verified.json"), loaded)
        public.write_json(self.evidence_file("business-result.json"), assessments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("consumer", choices=("backend", "old-backend", "mapping"))
    parser.add_argument("--release-version", choices=(VERSION, public.FRAMEWORK_10_6), default=VERSION)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--dotnet", type=Path, default=shutil.which("dotnet"))
    args = parser.parse_args()
    try:
        work = args.work.resolve()
        work.mkdir(parents=True)
        dotnet = args.dotnet.resolve()
        require(dotnet.samefile(shutil.which("dotnet")), "匿名验签与消费者需使用 PATH 中同一个 dotnet")
        if args.consumer == "mapping":
            return Mapping(work, dotnet, args.release_version).execute()
        backend = Backend(work, dotnet)
        backend.version = args.release_version
        return backend.execute(args.consumer == "old-backend")
    except ERRORS as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
