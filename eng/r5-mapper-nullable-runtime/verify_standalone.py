#!/usr/bin/env python3
"""核验直接引用的公开旧版，或实包升级及完整旧包闭包回退。"""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from verify import (ASSET, EVIDENCE_ERRORS, FROZEN_ASSEMBLY, FROZEN_DEVIATION, FROZEN_IDENTITY,
                    INPUTS, PACKAGE, PACKAGE_GRAPH, SOURCE, VERSION, check_fields, digest, read_object, require)


NUGET = FROZEN_IDENTITY["source"]
TFM = "net10.0"
SOURCE_OVERRIDES = ("NUGET_FALLBACK_PACKAGES", "RestoreSources", "RestoreAdditionalProjectSources",
                    "RestoreFallbackFolders", "RestoreAdditionalProjectFallbackFolders")


def write(path, document):
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def nuspec(path, version):
    with ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.endswith(".nuspec")]
        require(len(names) == 1, f"{path} 须有唯一 nuspec")
        metadata = ET.fromstring(archive.read(names[0])).find("{*}metadata")
        require(metadata is not None, f"{path} 缺少 nuspec metadata")
        check_fields({"id": metadata.findtext("{*}id"), "version": metadata.findtext("{*}version")},
                     {"id": PACKAGE, "version": version}, str(path))
        groups = metadata.findall("./{*}dependencies/{*}group")
        require(len(groups) == 1 and groups[0].get("targetFramework") == "net8.0"
                and [(dep.get("id"), dep.get("version")) for dep in groups[0]]
                == [("Microsoft.Extensions.Options", "8.0.0")], f"{path} nuspec 目标或依赖不符")
        return sha256(archive.read(ASSET)).hexdigest()


def candidate_input(args):
    require(args.package and args.source and args.package_sha256,
            "本地模式须指定 --package、--source 和 --package-sha256")
    version = args.version
    require(re.fullmatch(r"14\.0\.(0|[1-9][0-9]*)(-local\.[1-9][0-9]*)?", version) and version != VERSION,
            f"候选版号无效 {version!r}")
    require(re.fullmatch(r"[0-9a-f]{64}", args.package_sha256), "可信主包 SHA-256 无效")
    package = args.package.resolve()
    feed = args.source.resolve()
    require(feed.is_dir(), f"{feed} 须为本地 NuGet 源目录")
    actual = digest(package)
    require(actual == args.package_sha256,
            f"{package} 主包 SHA-256 不符，预期 {args.package_sha256}，实测 {actual}")
    return {"path": str(package), "source": str(feed), "version": version,
            "archiveSha256": actual, "assetSha256": nuspec(package, version)}


def public_input(args):
    require(args.package is None and args.source is None and args.package_sha256 is None,
            "公开模式只允许 nuget.org，不接受本地归档、包源或上传摘要")
    require(args.version in (VERSION, "14.0.2"), f"公开验收版号无效 {args.version!r}")
    require(re.fullmatch(r"[0-9a-f]{64}", args.signed_package_sha256 or ""),
            "公开模式须提供独立可信的 --signed-package-sha256")
    source_overrides = {name.casefold() for name in SOURCE_OVERRIDES}
    configured = [key for key, value in os.environ.items() if value and key.casefold() in source_overrides]
    require(not configured, f"公开模式不允许覆盖包源或启用回退目录：{', '.join(configured)}")
    return {"version": args.version, "source": NUGET, "archiveSha256": args.signed_package_sha256}


def create_project(project, version, feed):
    project.mkdir()
    for name in ("global.json", "Program.cs"):
        shutil.copy2(SOURCE / name, project)
    shutil.copy2(SOURCE / "OrderProbe.cs.in", project / "OrderProbe.cs")
    template = ET.parse(SOURCE / "Consumer.csproj")
    reference = template.find(f".//PackageReference[@Include='{PACKAGE}']")
    reference.set("Version", f"[{version}]")
    properties = template.find("./PropertyGroup/OutputType/..")
    ET.SubElement(properties, "EnableDefaultCompileItems").text = "false"
    ET.SubElement(properties, "ProbeSource", Condition="'$(ProbeSource)' == ''").text = "Program.cs"
    ET.SubElement(template.find("./ItemGroup"), "Compile", Include="$(ProbeSource)")
    template.write(project / "Consumer.csproj", encoding="utf-8", xml_declaration=True)
    config = ET.parse(SOURCE / "NuGet.Config")
    if feed:
        ET.SubElement(config.find("./packageSources"), "add", key="candidate", value=feed)
        mapping = ET.SubElement(config.getroot(), "packageSourceMapping")
        public = ET.SubElement(mapping, "packageSource", key="nuget.org")
        for identity in PACKAGE_GRAPH:
            name, _ = identity.split("/")
            if name != PACKAGE:
                ET.SubElement(public, "package", pattern=name)
        private = ET.SubElement(mapping, "packageSource", key="candidate")
        ET.SubElement(private, "package", pattern=PACKAGE)
    config.write(project / "NuGet.Config", encoding="utf-8", xml_declaration=True)


def audit_public_config(path):
    config = ET.parse(path).getroot()
    require(config.tag == "configuration"
            and sorted(element.tag for element in config) == ["fallbackPackageFolders", "packageSources"],
            "公开 NuGet.Config 只允许声明包源与清空回退目录")
    sources = list(config.find("packageSources"))
    require(len(sources) == 2 and sources[0].tag == "clear" and sources[1].tag == "add"
            and sources[1].attrib == {"key": "nuget.org", "value": NUGET, "protocolVersion": "3"},
            "公开 NuGet.Config 须只声明 nuget.org")
    require([element.tag for element in config.find("fallbackPackageFolders")] == ["clear"],
            "公开 NuGet.Config 须清空回退目录")


def isolate(stage):
    env = os.environ.copy()
    for key in (*SOURCE_OVERRIDES, "MSBuildSDKsPath", "DOTNET_ROLL_FORWARD", "DOTNET_STARTUP_HOOKS",
                "DOTNET_ADDITIONAL_DEPS", "DOTNET_SHARED_STORE"):
        env.pop(key, None)
    caches = {key: stage / "cache" / name for key, name in {
        "NUGET_PACKAGES": "packages", "NUGET_HTTP_CACHE_PATH": "http", "NUGET_SCRATCH": "scratch",
        "NUGET_PLUGINS_CACHE_PATH": "plugins", "DOTNET_CLI_HOME": "dotnet", "TMPDIR": "tmp",
    }.items()}
    for path in caches.values():
        path.mkdir(parents=True)
    write(stage / "empty-caches.json", {key: {"path": str(path), "entries": os.listdir(path)}
                                       for key, path in caches.items()})
    env.update({key: str(path) for key, path in caches.items()})
    env.update(DOTNET_CLI_UI_LANGUAGE="en-US", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true", DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="0",
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_NUGET_SIGNATURE_VERIFICATION="true",
               MSBUILDDISABLENODEREUSE="1")
    return env


def run(stage, project, env, label, *args, allowed=(0,)):
    command = ["dotnet", *args]
    (stage / f"{label}.command").write_text(f"{project}\n{shlex.join(command)}\n")
    started = datetime.now(timezone.utc)
    with (stage / f"{label}.out").open("w") as out, (stage / f"{label}.err").open("w") as err:
        try:
            code = subprocess.run(command, cwd=project, env=env, stdout=out, stderr=err,
                                  timeout=240, check=False).returncode
        except subprocess.TimeoutExpired:
            code = 124
    (stage / f"{label}.exit").write_text(f"{code}\n")
    (stage / f"{label}.time").write_text(f"{started.isoformat()}\n{datetime.now(timezone.utc).isoformat()}\n")
    require(code in allowed, f"{stage.name}/{label} 退出 {code}，预期 {allowed}")
    return code


def audit_graph(graph, packages, version, feed, *, public_config=None):
    expected_sources = {NUGET, feed} if feed else {NUGET}
    require(list(graph["packageFolders"]) == [str(packages)], "还原使用了额外的包缓存")
    restore = graph["project"]["restore"]
    require(set(restore["sources"]) == expected_sources, "还原实际包源不符")
    if public_config is not None:
        require(restore["configFilePaths"] == [str(public_config)], "公开还原使用了额外的配置")
        require(not restore.get("fallbackFolders"), "公开还原使用了回退目录")
    direct = graph["project"]["frameworks"][TFM]["dependencies"]
    require(list(direct) == [PACKAGE] and direct[PACKAGE]["version"] in (f"[{version}]", f"[{version}, {version}]"),
            f"直接包引用或精确版本不符：{direct}")
    target = graph["targets"][TFM]
    engine = f"{PACKAGE}/{version}"
    graph_expected = {engine: PACKAGE_GRAPH[f"{PACKAGE}/{VERSION}"],
                      **{key: value for key, value in PACKAGE_GRAPH.items() if key != f"{PACKAGE}/{VERSION}"}}
    require(target.keys() == graph["libraries"].keys() == graph_expected.keys(), f"实际包闭包不符：{list(target)}")
    engine_asset = target[engine]
    for field in ("compile", "runtime"):
        require(list(engine_asset[field]) == [ASSET], f"{engine} 的 {field} 资产不符")

    audited = {}
    for identity, deps in graph_expected.items():
        library = graph["libraries"][identity]
        check_fields(target[identity], {"type": "package"}, identity)
        require(target[identity].get("dependencies", {}) == deps, f"{identity} 的实际依赖边不符")
        check_fields(library, {"type": "package", "path": identity.lower()}, identity)
        cache = packages / library["path"]
        metadata = read_object(cache / ".nupkg.metadata")
        source = feed if identity == engine and feed else NUGET
        check_fields(metadata, {"source": source, "contentHash": library["sha512"]}, identity)
        path = cache / (library["path"].replace("/", ".") + ".nupkg")
        audited[identity] = {"source": source, "archiveSha256": digest(path), "contentSha512": library["sha512"],
                             "dependencies": deps}
    return audited


def check_process(stage, label, release, expected_assembly):
    observed = read_object(stage / f"{label}.out")
    check_fields(observed, {"TargetFrameworkName": ".NETCoreApp,Version=v10.0", "RuntimeVersion": "10.0.15"},
                 f"{stage.name}/{label}")
    loaded = observed.get("Loaded")
    require(isinstance(loaded, list) and len(loaded) == 1, f"{stage.name}/{label} 须实载唯一引擎")
    check_fields(loaded[0], {**expected_assembly, "Location": str(release / "AutoMapper.dll")},
                 f"{stage.name}/{label} 实载引擎")
    require(digest(release / "AutoMapper.dll") == expected_assembly["Sha256"],
            f"{stage.name}/{label} 进程运行后 Release DLL 摘要不符")
    require(type(observed.get("ProcessId")) is int and observed["ProcessId"] > 0, f"{stage.name}/{label} 缺少进程 ID")
    return observed


def check_mapping(observed, repaired):
    cases = observed["Cases"]
    require(len(cases) == len(INPUTS), "#4604 回执须记录两例")
    for case, (value, expected) in zip(cases, INPUTS):
        label = f"#4604 输入 {value!r}"
        check_fields(case, {"Input": value, "Expected": expected, "Matches": repaired}, label)
        if repaired:
            check_fields(case, {"Stage": "ReadDestination", "HasResult": True, "Value": expected,
                                "ExceptionType": None, "Exception": None}, label)
        else:
            check_fields(case, FROZEN_DEVIATION, label)
            require(case["Exception"].startswith("System.ArgumentException:"), f"{label} 缺少预期异常原文")


def order(quantity):
    return {"Id": 4604, "Quantity": quantity, "Status": "dispatch-confirmed"}


def run_stage(output, mode, candidate, data, *, signed=None):
    stage = output / mode
    stage.mkdir()
    project = stage / "consumer"
    package_input = candidate or signed
    version = package_input["version"] if package_input else VERSION
    feed = candidate["source"] if candidate else None
    create_project(project, version, feed)
    config = project / "NuGet.Config"
    if signed:
        audit_public_config(config)
    env = isolate(stage)

    def dotnet(label, *command, allowed=(0,)):
        return run(stage, project, env, label, *command, allowed=allowed)

    dotnet("sdk", "--info")
    dotnet("restore", "restore", "Consumer.csproj", "--configfile", "NuGet.Config", "--force",
           "--no-http-cache", "--disable-build-servers", "--verbosity", "normal")
    graph_path = project / "obj/project.assets.json"
    graph_sha = digest(graph_path)
    shutil.copy2(graph_path, stage / graph_path.name)
    packages = Path(env["NUGET_PACKAGES"])
    packages_used = audit_graph(read_object(graph_path), packages, version, feed,
                                public_config=config if signed else None)
    engine_id = f"{PACKAGE}/{version}"
    folder = packages / engine_id.lower()
    archive = folder / f"{PACKAGE.lower()}.{version}.nupkg"
    expected_archive = package_input["archiveSha256"] if package_input else FROZEN_IDENTITY["archiveSha256"]
    check_fields(packages_used[engine_id], {"archiveSha256": expected_archive}, engine_id)
    repaired = mode == "candidate"
    certificate = FROZEN_IDENTITY["repositoryCertificateSha256"]
    if not candidate:
        dotnet("verify", "nuget", "verify", str(archive), "--all", "--certificate-fingerprint",
               certificate, "--configfile", str(config), "--verbosity", "detailed")
        lines = (stage / "verify.out").read_text(encoding="utf-8").splitlines()
        require("Signature type: Repository" in lines and f"Service index: {NUGET}" in lines,
                f"{engine_id} 缺少已验证的 nuget.org 仓库签名")
    if signed and not repaired:
        check_fields(packages_used[engine_id], {"archiveSha256": FROZEN_IDENTITY["archiveSha256"]}, engine_id)
    archive_dll = nuspec(archive, version)
    expected_dll = archive_dll if repaired else FROZEN_ASSEMBLY["Sha256"]
    if candidate:
        expected_dll = candidate["assetSha256"]
    require(archive_dll == digest(folder / ASSET) == expected_dll, f"{engine_id} 包内或缓存 DLL 不符")
    write(stage / "packages.json", packages_used)
    shutil.copy2(archive, stage / archive.name)

    expected_assembly = {
        "Context": FROZEN_ASSEMBLY["Context"], "FullName": FROZEN_ASSEMBLY["FullName"], "Sha256": expected_dll,
    } if repaired else FROZEN_ASSEMBLY
    release = stage / "map-release"
    business = stage / "order-release"
    dotnet("build-map", "build", "Consumer.csproj", "-c", "Release", "--no-restore",
           "--disable-build-servers", "-o", str(release))
    dotnet("build-order", "build", "Consumer.csproj", "-c", "Release", "--no-restore",
           "--disable-build-servers", "-p:ProbeSource=OrderProbe.cs", "-o", str(business))
    require(digest(graph_path) == graph_sha, f"{mode} 两个构建须使用同一还原图")
    for built in (release, business):
        require(digest(built / "AutoMapper.dll") == expected_dll, f"{built} Release 引擎摘要不符")

    map_exit = dotnet("map", "exec", str(release / "Consumer.dll"), allowed=(0, 1))
    mapped = check_process(stage, "map", release, expected_assembly)
    check_mapping(mapped, repaired)
    require(map_exit == (0 if repaired else 1), f"{mode} 的 #4604 进程退出码不符")
    before = digest(data) if mode != "baseline" else None
    dotnet("order", "exec", str(business / "Consumer.dll"), mode, str(data))
    observed = check_process(stage, "order", business, expected_assembly)
    from_quantity, to_quantity = {"baseline": (0, 1), "candidate": (1, 2), "rollback": (2, 2)}[mode]
    data_sha = digest(data)
    require((data_sha == before) == (mode == "rollback"), f"{mode} 的订单文件读写结果不符")
    check_fields(observed, {"Mode": mode, "DataPath": str(data), "SameDestination": True, "DataSha256": data_sha,
                            "Before": order(from_quantity), "Result": order(to_quantity)}, mode)
    check_fields(read_object(data), order(to_quantity), f"{mode} 订单落盘")
    shutil.copy2(data, stage / data.name)
    receipt = {"version": version, "assetsFileSha256": graph_sha, "packageGraph": packages_used,
               "mapExit": map_exit, "map": mapped, "order": observed}
    if signed:
        receipt.update(phase=mode, declaredSource=NUGET, selectedAsset=ASSET, assetSha256=archive_dll,
                       configSha256=digest(config),
                       repositorySignature={"serviceIndex": NUGET, "certificateSha256": certificate.lower()})
    write(stage / "receipt.json", receipt)
    return receipt


def main(args):
    require(args.public or args.signed_package_sha256 is None, "签后摘要仅适用于 --public")
    target = public_input(args) if args.public else candidate_input(args)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    write(output / "inputs.json", target)
    try:
        data = output / "order.json"
        old_public = None
        if args.public:
            old_public = {"version": VERSION, "source": NUGET, "archiveSha256": FROZEN_IDENTITY["archiveSha256"]}
            if target["version"] == VERSION:
                baseline = run_stage(output, "baseline", None, data, signed=target)
                write(output / "report.json", {"stage": "公开旧版基线", "baseline": baseline})
                return
        baseline = run_stage(output, "baseline", None, data, signed=old_public)
        upgraded = run_stage(output, "candidate", None if args.public else target, data,
                             signed=target if args.public else None)
        rollback = run_stage(output, "rollback", None, data, signed=old_public)
        require(baseline["packageGraph"] == rollback["packageGraph"], "回退的完整旧包闭包与基线不符")
        for identity in PACKAGE_GRAPH.keys() - {f"{PACKAGE}/{VERSION}"}:
            require(baseline["packageGraph"][identity] == upgraded["packageGraph"][identity],
                    f"{identity} 在引擎升级期间发生变化")
        write(output / "report.json", {"stage": "签后稳定版三段验收" if args.public else "本地演练", "candidate": target,
                                       "baseline": baseline, "upgrade": upgraded, "rollback": rollback})
    except EVIDENCE_ERRORS + (ET.ParseError,) as error:
        (output / "failure.txt").write_text(f"{error}\n", encoding="utf-8")
        raise


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="仅用 nuget.org 验收已公开的版本")
    parser.add_argument("--version", required=True, help="精确包版号")
    parser.add_argument("--package", type=Path, help="本地候选主包文件")
    parser.add_argument("--source", type=Path, help="候选 NuGet 本地源")
    parser.add_argument("--package-sha256", help="本地候选主包的独立可信 SHA-256")
    parser.add_argument("--signed-package-sha256", help="独立可信记录中的公开签后主包 SHA-256")
    parser.add_argument("--output", type=Path, required=True, help="尚未创建的证据目录")
    try:
        main(parser.parse_args(argv))
    except EVIDENCE_ERRORS + (ET.ParseError,) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(cli())
