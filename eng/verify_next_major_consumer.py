#!/usr/bin/env python3
"""用固定签后旧包和受验候选复跑独立最小后端。"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import sys
from xml.dom import minidom
from zipfile import ZipFile

from next_major_archive import ARCHIVE, API_BASELINE_SHA256, checked_archive_bytes
from next_major_runtime import RUNTIME, SDK, SDK_CONFIG, check_shared_paths
from r2_assets import check_assets, check_internal_edges, check_reachable, verify_runtime
from r2_packages import NUGET_SOURCE, TARGETS, framework_package, metadata_groups, nuspec_metadata, package_archive, write_json
from r2_verify import CONSUMER, ERRORS, FILES, R2Run, environment
from verify import ROOT, VerificationError, make_run_directory, read_json, require, sha256


VERSION = "11.0.0-preview.1"
PRODUCTION_VERSION = "10.6.0-preview.1"
PRODUCTION_MAPPING_SHA256 = "8af071f5c2c85f339e80750d29238a0333ddcd569660aa0221fd9f4b3e6c87bf"
PRODUCTION_MANIFEST_SHA256 = "bd20ca868d69609fde23256828e05609da9a07cc824168b74b01f2b8c8108cf2"
NEW_TARGET = "net10.0"
OLD_TARGET = "net9.0"
CORE = "Du.Abp"
ASPNET = "Du.Abp.AspNetCore"
WEB_COMMON = "Du.Abp.Web.Common"
EF = "Du.Abp.EntityFrameworkCore"
EF_COMMON = "Du.Abp.EntityFramework.Common"
ENTRIES = (ASPNET, EF)
EDGES = {CORE: (), WEB_COMMON: (CORE,), ASPNET: (CORE, WEB_COMMON), EF_COMMON: (CORE,), EF: (EF_COMMON,)}
PUBLIC_MATRIX = ROOT / "docs/maintenance/r5-webhook-public-evidence/package-evidence.json"
PUBLIC_MATRIX_SHA = "c681ada0785365c4efd445bfccb71e06316771241f0ceb508c2e6d6648683e68"
API_BASELINE = ARCHIVE / "core-baseline.json"
FRAMEWORK_REPO = "https://github.com/dusdong/aspnetboilerplate.git"
MISSING_EDGE = f"{ASPNET} → {CORE}"
NEWTONSOFT_JSON = "Microsoft.AspNetCore.Mvc.NewtonsoftJson"
NEWTONSOFT_FLOOR = "10.0.16"


def check_backend_runtime(queried, output, tfm, candidate, packages, graph, dotnet, pid):
    verify_runtime(queried, output, tfm, candidate, packages, graph, RUNTIME, dotnet, pid)
    check_shared_paths((("System.Text.Json", "Microsoft.NETCore.App", queried["runtime"]["systemTextJson"]),), dotnet)


def check_newtonsoft_floor(data, version=VERSION):
    graph = data["targets"][NEW_TARGET]
    direct = data["project"]["frameworks"][NEW_TARGET]["dependencies"]
    declared = graph[f"{ASPNET}/{version}"]["dependencies"].get(NEWTONSOFT_JSON)
    selected = [key for key in graph if key.startswith(NEWTONSOFT_JSON + "/")]
    require(NEWTONSOFT_JSON not in direct and declared == NEWTONSOFT_FLOOR
            and selected == [f"{NEWTONSOFT_JSON}/{NEWTONSOFT_FLOOR}"],
            f"框架默认消费应由 {ASPNET} 直接声明并解析 {NEWTONSOFT_JSON} {NEWTONSOFT_FLOOR}，"
            f"实际声明 {declared}，解析 {selected}")


def filename(name, version):
    return f"{name}.{version}.nupkg"


def read_candidate_hashes(path, version=VERSION):
    required = {filename(name, version).casefold(): name for name in EDGES}
    found = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?(.+)", line.strip())
        require(match is not None, f"候选摘要行格式不符：{line!r}")
        name = required.get(Path(match[2]).name.casefold())
        if name is not None:
            require(name not in found, f"{name} 有重复候选摘要")
            found[name] = match[1].lower()
    require(found.keys() == EDGES.keys(), f"缺少候选摘要：{sorted(EDGES.keys() - found.keys())}")
    return found


def read_production_candidate(root):
    work = root / "modules"
    manifest = work / "manifest.json"
    data = read_json(manifest)
    source = data["source"]
    mapping = work / "candidate-mapping.json"
    require(source["mode"] == "production" and source["toolCommit"] == source["commit"],
            "正式候选要求生产制包及一致的库源码与制包工具提交")
    require(source["version"] == PRODUCTION_VERSION and source["tfm"] == NEW_TARGET
            and source["repository"] == FRAMEWORK_REPO and source["sdk"] == SDK
            and source["coreBaselineSha256"] == API_BASELINE_SHA256
            and sha256(mapping) == source["mappingSha256"] == PRODUCTION_MAPPING_SHA256,
            "正式候选的版本、目标、仓库、SDK、候选映射或 API 基线不符")
    names = read_json(mapping)["candidatePackages"]
    require(data["packages"].keys() == names.keys(), "正式清单须恰含已登记的十一款框架包")
    result = {"source": source, "manifest": str(manifest), "manifestSha256": sha256(manifest)}
    for folder, kind in (("feed", "nupkg"), ("symbols", "snupkg")):
        directory = root / folder
        listed = root / f"{kind}.sha256"
        hashes = {}
        for name, row in data["packages"].items():
            file = f"{name}.{PRODUCTION_VERSION}.{kind}"
            artifact = row[kind]
            require(artifact["name"] == file, f"{name} 正式清单中的 {kind} 文件名不符")
            require(sha256(directory / file) == artifact["sha256"], f"{file} 摘要与正式清单不符")
            hashes[file] = artifact["sha256"]
        require({entry.name for entry in directory.iterdir()} == hashes.keys(),
                f"{kind} 目录须恰含正式清单中的文件")
        lines = [line.strip().split(maxsplit=1) for line in listed.read_text().splitlines() if line.strip()]
        expected_lines = sorted([digest, file] for file, digest in hashes.items())
        require(sorted(lines) == expected_lines, f"{listed.name} 与正式清单不一致")
        result[kind] = {"checksumsSha256": sha256(listed), "files": hashes}
    require(result["manifestSha256"] == PRODUCTION_MANIFEST_SHA256,
            "制包清单 SHA-256 与已核准的 10.6 正式批次不符")
    return result


def internal_edges(metadata, name, label, expected_tfm=NEW_TARGET, *, version=VERSION):
    groups = metadata_groups(metadata, "dependencies", "id")
    require(set(groups) == {expected_tfm} and metadata.find("dependencies/dependency") is None,
            f"{label} 预期唯一 {expected_tfm} 依赖组，实际 {list(groups)}")
    deps = {key: row["version"] for key, row in groups[expected_tfm].items() if framework_package(key)}
    check_internal_edges(set(deps), set(EDGES[name]), label)
    require(all(exact_range(value, version) for value in deps.values()),
            f"{label} 内部依赖必须精确锁定 [{version}]，实际 {deps}")
    return deps


def exact_range(value, version):
    return value in (f"[{version}]", f"[{version}, {version}]", f"[{version},{version}]")


def check_candidate_graph(data, version=VERSION):
    graph = data["targets"][NEW_TARGET]
    keys = {f"{name}/{version}" for name in EDGES}
    selected = {key for key in graph if framework_package(key.split("/")[0])}
    require(selected == keys, f"{NEW_TARGET} 候选五包未完整解析：{sorted(selected)}")
    direct = data["project"]["frameworks"][NEW_TARGET]["dependencies"]
    check_reachable(graph, direct, NEW_TARGET)
    for name, expected in EDGES.items():
        deps = {key: value for key, value in graph[f"{name}/{version}"].get("dependencies", {}).items()
                if framework_package(key)}
        label = f"{NEW_TARGET} {name}/{version}"
        check_internal_edges(set(deps), set(expected), label)
        require(all(exact_range(value, version) for value in deps.values()),
                f"{label} 已选内部依赖范围不精确：{deps}")


def check_incompatibility(data, log, version=VERSION):
    restore = data["project"]["restore"]
    require(restore["originalTargetFrameworks"] == [OLD_TARGET] and set(data["targets"]) == {OLD_TARGET},
            f"负例实际目标与 {OLD_TARGET} 不符")
    errors = [row for row in data.get("logs", []) if row.get("level") == "Error"]
    expected = {f"{name}/{version}" for name in ENTRIES}
    project_deps = data["project"]["frameworks"][OLD_TARGET]["dependencies"]
    require(all(exact_range(project_deps.get(name, {}).get("version"), version) for name in ENTRIES),
            "负例的直接包版本与已通过的候选不同")
    require({f"{row.get('libraryId')}/{version}" for row in errors} == expected and errors
            and all(row.get("code") == "NU1202" and NEW_TARGET in row.get("message", "")
                    and OLD_TARGET in row.get("message", "") and version in row.get("message", "") for row in errors),
            f"预期两个精确候选包均因 NU1202 目标不兼容失败，实际 {errors}")
    codes = set(re.findall(r"(?im)\berror\s+(NU\d+)\b", log))
    require(codes == {"NU1202"}, f"原始还原日志的错误代码不符：{sorted(codes)}")
    return errors


def remove_core_dependency(source, destination):
    with ZipFile(source) as original, ZipFile(destination, "x") as edited:
        for entry in original.infolist():
            data = original.read(entry)
            if entry.filename.endswith(".nuspec"):
                document = minidom.parseString(data)
                namespace = document.documentElement.namespaceURI
                groups = document.getElementsByTagNameNS(namespace, "group")
                group, = [group for group in groups if group.parentNode.localName == "dependencies" and
                          group.getAttribute("targetFramework") == NEW_TARGET]
                dependency, = [node for node in group.getElementsByTagNameNS(namespace, "dependency")
                               if node.getAttribute("id") == CORE]
                group.removeChild(dependency)
                data = document.toxml(encoding="utf-8")
            edited.writestr(entry, data)


class NextMajorRun(R2Run):
    profile = "next-major-minimal"
    version = VERSION
    public_source = NUGET_SOURCE
    old_feed = None
    sqlite_version = TARGETS[NEW_TARGET][1]
    stages = ("preflight", "old-restore", "candidate-input", "tools", "candidate-archives", "candidate-sdk", "candidate-restore",
              "candidate-assets", "candidate-build", "candidate-output", "candidate-http", "candidate-runtime",
              "old-target-negative", "missing-edge-negative")

    def preflight(self):
        head = self.git(self.repo, "main-head.log", "rev-parse", "HEAD")
        self.report["inputs"] = {"mainCommit": head, "sdk": SDK, "candidateVersion": self.version,
                                 "consumerFiles": {name: sha256(self.repo / CONSUMER / name) for name in FILES},
                                 "verifierFiles": {name: sha256(self.repo / "eng" / name) for name in (
                                     "verify_next_major_consumer.py", "next_major_archive.py",
                                     "r2_assets.py", "r2_packages.py", "r2_verify.py",
                                     "r2-metadata/R2Metadata.csproj", "r2-metadata/Program.cs")},
                                 "publicMatrix": str(PUBLIC_MATRIX), "publicMatrixSha256": PUBLIC_MATRIX_SHA}
        self.report["environment"]["dotnetSha256"] = sha256(self.dotnet)

    def isolated_consumer(self, tfm, feed, versions, label):
        root, env, restore, build = self.consumer(tfm, feed, self.version, label, package_versions=versions,
                                                  source_patterns=tuple(EDGES))
        write_json(root / "global.json", SDK_CONFIG)
        for key, folder in (("NUGET_PLUGINS_CACHE_PATH", "plugins-cache"), ("NUGET_SCRATCH", "nuget-scratch"),
                            ("TMPDIR", "tmp")):
            path = root / folder
            path.mkdir()
            env[key] = str(path)
        env.update(DOTNET_CLI_UI_LANGUAGE="en", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true",
                   MSBUILDDISABLENODEREUSE="1")
        return root, env, restore, build

    def restore_assets(self, tfm, root, env, restore, *, expected=(0,)):
        require(all(not any(Path(env[key]).iterdir()) for key in ("NUGET_SCRATCH", "NUGET_PLUGINS_CACHE_PATH")),
                "NuGet 插件与 scratch 缓存须为空")
        path = root / "obj/project.assets.json"
        code, log = self.restore(tfm, root, env, restore, expected=expected, prefix=f"{root.name}-")
        self.stage["evidence"].append(str(path.relative_to(self.evidence)))
        return read_json(path), log, code

    def build_metadata_tool(self):
        root = self.metadata_tool.parents[3]
        shutil.copytree(self.repo / "eng/r2-metadata", root, ignore=shutil.ignore_patterns("bin", "obj"))
        write_json(root / "global.json", SDK_CONFIG)
        tmp = root / "tmp"
        tmp.mkdir()
        env = environment(root, self.dotnet) | {"TMPDIR": str(tmp), "NUGET_SCRATCH": str(root / "scratch")}
        self.command([self.dotnet, "build", "-c", "Release", "--disable-build-servers"], root,
                     "build-metadata.log", extra_env=env)

    @staticmethod
    def sdk_env(root, env):
        return env | {"NUGET_SCRATCH": str(root / "sdk-scratch"),
                      "NUGET_PLUGINS_CACHE_PATH": str(root / "sdk-plugins")}

    def old_restore(self):
        require(sha256(PUBLIC_MATRIX) == PUBLIC_MATRIX_SHA, "公开签后清单摘要不符")
        rows = read_json(PUBLIC_MATRIX)["packages"]
        packages = {}
        ranges = {}
        for name in EDGES:
            row = rows[name]
            dll = f"lib/{OLD_TARGET}/{name.removeprefix('Du.')}.dll"
            edges = {key: value for key, value in row["dependencyGroups"][OLD_TARGET].items() if framework_package(key)}
            ranges.update({f"{OLD_TARGET} {name}/{row['version']} → {key}": value for key, value in edges.items()})
            packages[name] = {"version": row["version"], "assemblyName": name.removeprefix("Du."),
                              "internalDependencies": list(edges), "package": {"sha256": row["downloadSha256"]},
                              "targets": {OLD_TARGET: {"path": dll, "sha256": row["signedMembers"][dll]}}}
        versions = {name: row["version"] for name, row in packages.items()}
        root, env, restore, _ = self.isolated_consumer(OLD_TARGET, self.old_feed, versions, "old-public-net9")
        sdk_env = self.sdk_env(root, env)
        _, sdk = self.command([self.dotnet, "--version"], root, "old-sdk.log", extra_env=sdk_env)
        require(sdk.read_text().strip() == SDK, f"旧线还原未使用固定 SDK {SDK}")
        self.command([self.dotnet, "--info"], root, "old-info.log", extra_env=sdk_env)
        data, _, _ = self.restore_assets(OLD_TARGET, root, env, restore)

        def old_ranges(_, actual, __):
            require(actual == ranges, f"旧线公开包内部范围不符：{actual}")

        details = check_assets(data, OLD_TARGET, root / "MinimalBackend.csproj", Path(env["NUGET_PACKAGES"]),
                               self.old_feed, {"version": rows[ASPNET]["version"], "entries": ENTRIES, "packages": packages},
                               TARGETS[OLD_TARGET][1], old_ranges, public_source=self.public_source)
        write_json(self.evidence_file("old-net9-assets-inventory.json"), details)
        self.report["targets"]["old-net9"] = {"source": str(self.old_feed or self.public_source), "target": OLD_TARGET, "versions": versions,
                                                "resolvedPackages": len(details), "internalRanges": ranges}

    def candidate_input(self, feed, checksums, commit, *, version=VERSION):
        require(re.fullmatch(r"[0-9a-f]{40}", commit) and commit != "0" * 40, "须提供实际候选源码提交")
        baseline = json.loads(checked_archive_bytes(API_BASELINE, API_BASELINE_SHA256))
        for row in baseline.values():
            checked_archive_bytes(API_BASELINE.parent / row["apiFile"], row["apiSha256"])
        self.report["inputs"].update(candidateFeed=str(feed), candidateCommit=commit, checksums=str(checksums),
                                     checksumsSha256=sha256(checksums), apiBaselineSha256=API_BASELINE_SHA256)
        hashes = read_candidate_hashes(checksums, version)
        self.report["inputs"]["approvedCandidateSha256"] = hashes
        found = {}
        for name in EDGES:
            expected_file = filename(name, version)
            matches = [entry for entry in feed.iterdir() if entry.name.casefold() == expected_file.casefold()]
            require(len(matches) == 1 and matches[0].is_file(), f"候选源未提供唯一的 {expected_file}")
            path = matches[0]
            require(sha256(path) == hashes[name], f"{name} 候选主包摘要与批准清单不符")
            found[name] = path
        return found, baseline

    def candidate_archives(self, archives, commit, baseline):
        paths = self.evidence / "candidate-dll"
        paths.mkdir()
        version = self.version
        packages = {}
        for name, path in archives.items():
            digest = sha256(path)
            require(digest == self.report["inputs"]["approvedCandidateSha256"][name],
                    f"{name} 核准的候选主包在取件后发生变化")
            assembly = name.removeprefix("Du.")
            asset = f"lib/{NEW_TARGET}/{assembly}.dll"
            label = f"{name}/{version} {NEW_TARGET}"
            with ZipFile(path) as archive:
                package_archive(archive, {asset})
                metadata = nuspec_metadata(archive)
                require((metadata.findtext("id"), metadata.findtext("version")) == (name, version),
                        f"{label} nuspec 身份不符")
                repository = metadata.find("repository")
                require(repository is not None and repository.get("type") == "git" and
                        repository.get("url") == FRAMEWORK_REPO and repository.get("commit") == commit,
                        f"{label} nuspec 生产仓库或提交不符")
                internal = internal_edges(metadata, name, label, version=version)
                local = paths / f"{assembly}.dll"
                local.write_bytes(archive.read(asset))
            _, log = self.command([self.dotnet, self.metadata_tool, local], paths, f"{assembly}-tfm.log")
            require(read_json(log)["targets"] == [".NETCoreApp,Version=v10.0"],
                    f"{label} 包内 DLL 实际目标不符")
            packages[name] = {"version": version, "assemblyName": assembly, "internalDependencies": list(internal),
                              "internalRanges": internal, "package": {"file": path.name, "sha256": digest},
                              "repository": dict(repository.attrib), "targets": {
                                  NEW_TARGET: {"path": asset, "sha256": sha256(local),
                                               "identity": baseline[name]["assembly"]}
                              }}
        manifest = {"version": version, "entries": ENTRIES, "packages": packages}
        write_json(self.evidence_file("candidate-consumer-input.json"), manifest)
        return manifest

    def candidate_assets(self, data, root, env, feed, candidate):
        check_candidate_graph(data, self.version)
        check_newtonsoft_floor(data, self.version)
        details = check_assets(data, NEW_TARGET, root / "MinimalBackend.csproj", Path(env["NUGET_PACKAGES"]), feed,
                               candidate, self.sqlite_version,
                               lambda version, ranges, label: require(
                                   len(ranges) == 5 and all(exact_range(value, version) for value in ranges.values()),
                                   f"{label} 预期五条同批精确边，实际 {ranges}"),
                               newtonsoft_version=NEWTONSOFT_FLOOR, public_source=self.public_source)
        write_json(self.evidence_file("candidate-assets-inventory.json"), details)
        return details

    def old_target_negative(self, feed, candidate):
        version = self.version
        versions = dict.fromkeys(EDGES, version)
        root, env, restore, _ = self.isolated_consumer(OLD_TARGET, feed, versions, "candidate-net9-negative")
        data, log, code = self.restore_assets(OLD_TARGET, root, env, restore, expected=(1,))
        errors = check_incompatibility(data, log.read_text(), version)
        cache = Path(env["NUGET_PACKAGES"])
        for name in ENTRIES:
            local = cache / name.lower() / version
            archive = local / filename(name, version).lower()
            require(sha256(archive) == candidate["packages"][name]["package"]["sha256"] and
                    read_json(local / ".nupkg.metadata")["source"] == str(feed),
                    f"{name} 负例未从候选源取得正例同字节包")
        self.report["negativeCases"]["net9"] = {"restoreExitCode": code, "reasons": errors}

    def missing_edge_negative(self, archives, candidate):
        version = self.version
        feed = self.evidence / "missing-edge-feed"
        feed.mkdir()
        for name, path in archives.items():
            destination = feed / path.name
            if name == ASPNET:
                remove_core_dependency(path, destination)
            else:
                shutil.copyfile(path, destination)
            require((sha256(destination) == candidate["packages"][name]["package"]["sha256"]) == (name != ASPNET),
                    f"{name} 反例副本摘要不符")
        root, env, restore, _ = self.isolated_consumer(NEW_TARGET, feed, dict.fromkeys(EDGES, version), "missing-edge-net10")
        data, _, code = self.restore_assets(NEW_TARGET, root, env, restore)
        graph = data["targets"][NEW_TARGET]
        require({key for key in graph if framework_package(key.split("/")[0])} == {f"{n}/{version}" for n in EDGES},
                "删去直连后五包仍应全部可达")
        check_reachable(graph, data["project"]["frameworks"][NEW_TARGET]["dependencies"], NEW_TARGET)
        with ZipFile(feed / archives[ASPNET].name) as archive:
            self.expect_missing_edge("nuspec", internal_edges, nuspec_metadata(archive), ASPNET, MISSING_EDGE,
                                     version=version)
        command = [sys.executable, "-B", Path(__file__).resolve(), "--check-candidate-graph", root / "obj/project.assets.json",
                   "--candidate-version", version]
        checked, log = self.command(command, root, "missing-edge-graph-check.log", accepted=(1,), extra_env=env)
        reason = log.read_text().strip()
        require(ASPNET in reason and f"缺少 ['{CORE}']" in reason, f"错配需定位包与缺失直连：{reason}")
        self.report["negativeCases"]["missingEdge"].update(restoreExitCode=code, fivePackagesReachable=True,
                                                            mutatedArchiveSha256=sha256(feed / archives[ASPNET].name),
                                                            restoreGraph={"exitCode": checked, "reason": reason})
        write_json(self.evidence_file("missing-edge-diagnostics.json"), self.report["negativeCases"]["missingEdge"])

    def expect_missing_edge(self, field, check, *args, **kwargs):
        try:
            check(*args, **kwargs)
        except VerificationError as error:
            reason = str(error)
            require(ASPNET in reason and f"缺少 ['{CORE}']" in reason, f"错配需定位包与缺失直连：{reason}")
            self.report["negativeCases"].setdefault("missingEdge", {})[field] = {"exitCode": 1, "reason": reason}
        else:
            raise VerificationError(f"{field} 未检测到 {MISSING_EDGE}")

    def execute(self, args):
        try:
            self.step("preflight", self.preflight)
            self.step("old-restore", self.old_restore)
            if not args.old_only:
                feed, archives, baseline, commit = self.step("candidate-input", self.load_input, args)
                self.step("tools", self.build_metadata_tool)
                candidate = self.step("candidate-archives", self.candidate_archives, archives, commit, baseline)
                root, env, restore, build = self.isolated_consumer(NEW_TARGET, feed, dict.fromkeys(EDGES, self.version),
                                                                    "candidate-net10")
                self.step("candidate-sdk", self.target_preflight, NEW_TARGET, root, self.sdk_env(root, env),
                          sdk_version=SDK, runtime_version=RUNTIME)
                data, _, _ = self.step("candidate-restore", self.restore_assets, NEW_TARGET, root, env, restore)
                packages = self.step("candidate-assets", self.candidate_assets, data, root, env, feed, candidate)
                self.step("candidate-build", self.command, build, root, "candidate-build.log", extra_env=env)
                output = root / "bin/Release" / NEW_TARGET
                graph = self.step("candidate-output", self.output, NEW_TARGET, output, candidate, packages)
                queried, pid = self.step("candidate-http", self.host_http, NEW_TARGET, root, output, env,
                                         runtime_version=RUNTIME)
                self.step("candidate-runtime", check_backend_runtime, queried, output, NEW_TARGET, candidate, packages,
                          graph, self.dotnet, pid)
                self.report["targets"]["candidate-net10"] = {"pid": pid, "resolvedPackages": len(packages),
                                                               "target": NEW_TARGET, "version": self.version,
                                                               "runtime": queried["runtime"]["framework"]}
                self.step("old-target-negative", self.old_target_negative, feed, candidate)
                self.step("missing-edge-negative", self.missing_edge_negative, archives, candidate)
        except ERRORS as error:
            self.report.update(status="failed", exitCode=1, reason=str(error))
            print(f"最小后端验收失败：{error}", file=sys.stderr)
        else:
            self.report.update(status="old-control-passed" if args.old_only else "passed", exitCode=0)
        self.report["finishedAt"] = datetime.now(timezone.utc).isoformat()
        self.save()
        return self.report["exitCode"]

    def load_input(self, args):
        if args.production_candidate:
            root = args.production_candidate.resolve()
            production = read_production_candidate(root)
            self.report["inputs"]["productionCandidate"] = production
            feed, checksums, commit = root / "feed", root / "nupkg.sha256", production["source"]["commit"]
        else:
            feed, checksums, commit = args.candidate_feed.resolve(), args.candidate_sha256.resolve(), args.candidate_commit
        archives, baseline = self.candidate_input(feed, checksums, commit, version=self.version)
        return feed, archives, baseline, commit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--dotnet", type=Path, default=shutil.which("dotnet"))
    parser.add_argument("--old-only", action="store_true", help="只执行固定公开组合的 .NET 9 还原对照")
    parser.add_argument("--candidate-feed", type=Path)
    parser.add_argument("--candidate-sha256", type=Path)
    parser.add_argument("--candidate-commit")
    parser.add_argument("--production-candidate", type=Path, metavar="DIR", help="核对 10.6 正式制包目录并使用实包验收")
    parser.add_argument("--check-candidate-graph", type=Path, metavar="ASSETS", help="单独核对已还原的候选五条内部边")
    parser.add_argument("--candidate-version", choices=(VERSION, PRODUCTION_VERSION,
                        "10.6.0-preview.1.servicing.20261214.1", "10.6.0-preview.1.servicing.20261214.2"),
                        help="独立检查包图时的候选版本")
    args = parser.parse_args()
    inputs = (args.candidate_feed, args.candidate_sha256, args.candidate_commit)
    if args.check_candidate_graph:
        if args.evidence_root or args.old_only or args.production_candidate or any(inputs):
            parser.error("独立检查包图需单独使用 --check-candidate-graph")
        try:
            check_candidate_graph(read_json(args.check_candidate_graph), args.candidate_version or VERSION)
        except ERRORS as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    if args.candidate_version:
        parser.error("--candidate-version 仅用于 --check-candidate-graph")
    modes = (args.old_only, bool(args.production_candidate), all(inputs))
    if (not args.evidence_root or not args.dotnet or sum(modes) != 1 or (any(inputs) and not all(inputs))):
        parser.error("指定 dotnet 和证据目录，并选择旧线对照、10.6 正式制包目录或三个历史候选取件参数")
    run = NextMajorRun(make_run_directory(args.evidence_root.resolve(), "next-major-"), args.dotnet)
    if args.production_candidate:
        run.version = PRODUCTION_VERSION
    print(f"最小后端报告 {run.report_path}", flush=True)
    return run.execute(args)


if __name__ == "__main__":
    sys.exit(main())
