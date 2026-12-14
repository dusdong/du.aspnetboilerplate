"""独立还原并发布两个 Samples 候选入口，核对包源、资产与发布字节。"""

import hashlib
import json
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from replay import ENTRY_PATH, MAPPING_PATH, ROOT, VERSION, require, r5, read, sha, write
from next_major_archive import FRAMEWORK_10_6_ARCHIVE_MAPPING, MAPPING_SHA256, checked_archive_bytes
from next_major_public import FRAMEWORK_10_6, release_inputs
from next_major_public_consumer import RESTORE_FLAGS, assert_public_config, restore_log, restore_origin, verify_set
from next_major_runtime import SDK, SDK_CONFIG
from r2_packages import NUGET_SOURCE
from verify_next_major_consumer import PRODUCTION_MAPPING_SHA256, read_production_candidate


BCL_PACKAGE = "Microsoft.Bcl.Cryptography"
BCL_FLOOR = "10.0.16"


def candidate_feed(source, checksum, work, mapping, candidate_commit):
    version_pin = mapping["plannedVersion"]
    rows = {}
    for line in checksum.read_text(encoding="ascii").splitlines():
        digest, name = line.split(maxsplit=1)
        name = Path(name.lstrip("*")).name
        require(re.fullmatch(r"[0-9a-f]{64}", digest) and name not in rows, "候选摘要重复或无效")
        rows[name] = digest
    expected = {f"{package}.{version_pin}.nupkg".lower() for package in mapping["candidatePackages"]}
    require(len(rows) == 11 and {name.lower() for name in rows} == expected, "候选源的 11 个包与映射不符")
    require({path.name for path in source.glob("*.nupkg")} == rows.keys(), "候选源与摘要清单的文件集合不符")
    feed = work / "candidate-feed"
    feed.mkdir()
    packages = {}
    for name, digest in rows.items():
        snapshot = feed / name
        r5.checked_copy(source / name, snapshot, digest)
        with ZipFile(snapshot) as package:
            member, = [name for name in package.namelist() if name.endswith(".nuspec")]
            metadata = ET.fromstring(package.read(member)).find("{*}metadata")
        package_id = metadata.findtext("{*}id")
        version = metadata.findtext("{*}version")
        repository = metadata.find("{*}repository")
        require(package_id in mapping["candidatePackages"] and version == version_pin
                and name.lower() == f"{package_id}.{version}.nupkg".lower()
                and repository is not None and repository.attrib.get("commit") == candidate_commit,
                f"{name} 的包身份或 .nuspec repository.commit 与候选提交不符")
        packages[name.lower()] = {"sha256": digest, "nuspec": member, "package": package_id,
                                  "version": version, "repository": repository.attrib}
    return feed, packages


def config_file(path, feed, packages):
    root = ET.Element("configuration")
    sources = ET.SubElement(root, "packageSources")
    ET.SubElement(sources, "clear")
    if feed is not None:
        ET.SubElement(sources, "add", key="next-major-local", value=str(feed))
    ET.SubElement(sources, "add", key="nuget.org", value=NUGET_SOURCE)
    ET.SubElement(ET.SubElement(root, "fallbackPackageFolders"), "clear")
    mapping = ET.SubElement(root, "packageSourceMapping")
    if feed is not None:
        local = ET.SubElement(mapping, "packageSource", key="next-major-local")
        for name in packages:
            ET.SubElement(local, "package", pattern=name)
    ET.SubElement(ET.SubElement(mapping, "packageSource", key="nuget.org"), "package", pattern="*")
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def export_samples(replay, folder, mapping, role):
    source = ROOT / "aspnetboilerplate-samples"
    commit = mapping["baseSamplesCommit"]
    archive = folder / "source.tar"
    replay.run(role + "-source-export",
               ["git", "-C", str(source), "archive", "--format=tar", "-o", str(archive), commit, "SimpleTaskSystem"])
    source = folder / "source"
    source.mkdir()
    replay.run(role + "-source-expand", ["tar", "-xf", str(archive), "-C", str(source)])
    project_dir = source / "SimpleTaskSystem/aspnet-core"
    pins = {}
    for project, packages in mapping["samples"][role]["projectPinChanges"].items():
        path = project_dir / "src" / project / (project + ".csproj")
        content = path.read_text(encoding="utf-8")
        before = sha(path)
        exact_pins = {}
        for name in packages:
            package = mapping["candidatePackages"][name]
            old = package["currentVersion"]
            version = f"[{package['version']}]"
            old_fragment = f'Include="{name}" Version="[{old}]"'
            require(content.count(old_fragment) == 1, f"{project} 的 {name} 引用位置不唯一")
            content = content.replace(old_fragment, f'Include="{name}" Version="{version}"')
            exact_pins[name] = version
        path.write_text(content, encoding="utf-8")
        pins[project] = {"beforeSha256": before, "afterSha256": sha(path), "exactPins": exact_pins}
    if role == "Web.Host":
        project = ENTRY_PATH + role
        path = project_dir / "src" / project / (project + ".csproj")
        content = path.read_text(encoding="utf-8")
        require(content.count("</Project>") == 1 and BCL_PACKAGE not in content, f"{project} 的密码学引用位置不唯一")
        fragment = f'  <ItemGroup>\n    <PackageReference Include="{BCL_PACKAGE}" Version="{BCL_FLOOR}" />\n  </ItemGroup>\n'
        path.write_text(content.replace("</Project>", fragment + "</Project>"), encoding="utf-8")
        pins[project].update(afterSha256=sha(path), minimumVersions={BCL_PACKAGE: BCL_FLOOR})
    return project_dir, pins, sha(archive)


def asset_evidence(role, publish, packages, assets_path, feed, hashes, mapping):
    assets = read(assets_path)
    entry = ENTRY_PATH + role
    deps = read(publish / (entry + ".deps.json"))
    require(assets["project"]["restore"]["projectName"] == entry and set(assets["targets"]) == {"net10.0"},
            f"{role} 独立还原根项目或目标不符")
    require(len(assets["packageFolders"]) == 1
            and Path(next(iter(assets["packageFolders"]))).resolve() == packages.resolve(), f"{role} 缓存路径不唯一")
    require(deps["runtimeTarget"]["name"] == ".NETCoreApp,Version=v10.0", f"{role} 运行目标不符")
    graph, runtime = assets["targets"]["net10.0"], deps["targets"][deps["runtimeTarget"]["name"]]
    selected = {key.split("/")[0]: key for key in graph if key.startswith("Du.")}
    expected = mapping["samples"][role]
    require(set(selected) == set(expected["candidatePackages"]) | set(expected["independentReuse"])
            and not any(key.startswith("Abp.") or key.startswith("AutoMapper/") or key.startswith("AutoMapper.Collection/")
                        for key in graph), f"{role} 维护包闭包或命名空间混用不符")
    loaded = {entry: {"path": entry + ".dll", "sha256": sha(publish / (entry + ".dll"))}}
    evidence = {}
    for package_id, key in selected.items():
        is_candidate = package_id in mapping["candidatePackages"]
        entry_mapping = mapping["candidatePackages" if is_candidate else "independentReuse"][package_id]
        version = entry_mapping["version"]
        require(key == f"{package_id}/{version}", f"{role} {package_id} 解析版本不符")
        expected_source = str(feed) if is_candidate and feed is not None else NUGET_SOURCE
        directory = packages / package_id.lower() / version
        archive = directory / f"{package_id.lower()}.{version}.nupkg"
        digest = hashes[archive.name] if is_candidate else entry_mapping["archiveSha256"]
        require(sha(archive) == digest, f"{role} {package_id} 缓存原包摘要不符")
        manifest = read(directory / ".nupkg.metadata")
        require(manifest["source"].rstrip("/") == expected_source.rstrip("/"), f"{role} {package_id} 来源不符：{manifest['source']}")
        content_hash = assets["libraries"][key]["sha512"]
        require(content_hash == manifest["contentHash"] and deps["libraries"][key]["sha512"] == "sha512-" + content_hash,
                f"{role} {package_id} 图内容摘要不符")
        framework = entry_mapping.get("target", entry_mapping.get("assetFramework"))
        matching = [member for member in graph[key]["runtime"] if member.startswith(f"lib/{framework}/") and member.endswith(".dll")]
        require(len(matching) == 1 and matching[0] in runtime[key]["runtime"]
                and matching[0] in graph[key]["compile"], f"{role} {package_id} 精确运行资产缺失")
        member = matching[0]
        with ZipFile(archive) as nupkg:
            member_digest = hashlib.sha256(nupkg.read(member)).hexdigest()
            nuspec_name, = [name for name in nupkg.namelist() if name.endswith(".nuspec")]
            nuspec = ET.fromstring(nupkg.read(nuspec_name))
            groups = nuspec.findall("./{*}metadata/{*}dependencies/{*}group")
            selected_groups = [group for group in groups if group.attrib.get("targetFramework") == framework]
            if is_candidate:
                require(len(selected_groups) == 1, f"{role} {package_id} 的 .nuspec 框架依赖组不符")
                maintained = {edge.attrib["id"]: edge.attrib["version"] for edge in selected_groups[0]
                              if edge.attrib["id"].startswith("Du.")}
                require(maintained == entry_mapping["dependencies"], f"{role} {package_id} 的 .nuspec 内部边不符")
        path = Path(member).name
        assembly = Path(member).stem
        require(assembly not in loaded and sha(directory / member) == sha(publish / path) == member_digest,
                f"{role} {package_id} 编译缓存或发布字节不符")
        for dependency, exact in entry_mapping["dependencies"].items():
            observed = graph[key]["dependencies"][dependency]
            require(observed == exact or observed == exact[1:-1],
                    f"{role} {key} 的 {dependency} 还原边不符")
        evidence[package_id] = {"version": version, "source": manifest["source"], "nupkgSha256": digest,
              "member": member, "publishPath": path, "sha256": member_digest, "dependencies": graph[key].get("dependencies", {})}
        loaded[assembly] = {"path": path, "sha256": member_digest}
    providers = ("Microsoft.Data.SqlClient",)
    if role == "Web.Host":
        providers += ("Microsoft.AspNetCore.Authentication.JwtBearer", BCL_PACKAGE)
        require(f"{BCL_PACKAGE}/{BCL_FLOOR}" in graph and
                assets["project"]["frameworks"]["net10.0"]["dependencies"][BCL_PACKAGE]["version"] == f"[{BCL_FLOOR}, )",
                f"{role} 未由入口声明并解析 {BCL_PACKAGE} {BCL_FLOOR}")
    else:
        require(not any(key.startswith(BCL_PACKAGE + "/") for key in graph), f"{role} 出现意外的 {BCL_PACKAGE}")
    for package_id in providers:
        key, = [key for key in graph if key.startswith(package_id + "/")]
        if package_id.endswith("SqlClient"):
            member, = [name for name, details in graph[key]["runtimeTargets"].items()
                       if details.get("rid") == "unix" and name.endswith("/Microsoft.Data.SqlClient.dll")]
            require(member in runtime[key]["runtimeTargets"], f"{role} SqlClient Unix 运行资产缺失")
            output = member
        else:
            member, = [name for name in graph[key]["runtime"] if name.endswith("/" + package_id + ".dll")]
            require(member in runtime[key]["runtime"], f"{role} {package_id} 运行资产缺失")
            output = Path(member).name
        version = key.split("/")[1]
        nupkg = packages / package_id.lower() / version / f"{package_id.lower()}.{version}.nupkg"
        with ZipFile(nupkg) as archive:
            member_digest = hashlib.sha256(archive.read(member)).hexdigest()
        require(sha(publish / output) == member_digest, f"{role} {package_id} 发布资产不符")
        provenance = read(nupkg.parent / ".nupkg.metadata")["source"]
        require(provenance.rstrip("/") == NUGET_SOURCE.rstrip("/"), f"{role} {package_id} 还原源不符")
        evidence[package_id] = {"version": version, "source": provenance, "nupkgSha256": sha(nupkg), "member": member,
                               "publishPath": output, "sha256": member_digest}
        loaded[package_id] = {"path": output, "sha256": member_digest}
    return evidence, loaded


def build_candidates(replay, source, checksum, candidate_commit, output, *, public=False,
                     production_candidate=None, release_version=None):
    topology_bytes = checked_archive_bytes(MAPPING_PATH, MAPPING_SHA256)
    require(public or release_version is None, "公开批次只能用于公开模式")
    production = None
    version = VERSION
    mapping_digest = MAPPING_SHA256
    mapping_bytes = topology_bytes
    if public:
        require(source is None and checksum is None and candidate_commit is None and production_candidate is None,
                "公开模式只从 nuget.org 取件，框架提交由冻结清单确定")
        version = release_version or VERSION
        inventory, _, _ = release_inputs(version)
        candidate_commit = inventory["frameworkCommit"]
        if version == FRAMEWORK_10_6:
            mapping_digest = PRODUCTION_MAPPING_SHA256
            mapping_bytes = checked_archive_bytes(ROOT / FRAMEWORK_10_6_ARCHIVE_MAPPING, mapping_digest)
    elif production_candidate is not None:
        require(source is None and checksum is None and candidate_commit is None,
                "正式候选目录不能与其他候选取件参数并用")
        production = read_production_candidate(production_candidate)
        source = production_candidate / "feed"
        checksum = production_candidate / "nupkg.sha256"
        candidate_commit = production["source"]["commit"]
        version = production["source"]["version"]
        mapping_digest = PRODUCTION_MAPPING_SHA256
        mapping_bytes = checked_archive_bytes(production_candidate / "modules/candidate-mapping.json", mapping_digest)
    require(re.fullmatch(r"[0-9a-f]{40}", candidate_commit), "候选框架提交应为完整 Git 对象名")
    mapping = json.loads(mapping_bytes)
    if version == FRAMEWORK_10_6:
        # 正式制包映射固定包身份。样例源码及引用位置沿用已冻结的 Samples 拓扑。
        topology = json.loads(topology_bytes)
        mapping.update(baseSamplesCommit=topology["baseSamplesCommit"], samples=topology["samples"])
    require(mapping["plannedVersion"] == version and mapping["baseSamplesCommit"] == r5.INPUT["samplesCommit"],
            "计划中的候选版本或 Samples 提交不符")
    candidate_work = replay.work / output.parent.name
    candidate_work.mkdir()
    replay.reset_evidence(output)
    if production is not None:
        write(output / "production-input.json", production)
    if version == FRAMEWORK_10_6:
        (output / "samples-topology.json").write_bytes(topology_bytes)
    if public:
        names = sorted(set(mapping["candidatePackages"]) | set(mapping["independentReuse"]))
        receipts = verify_set(output / "verified-public", names, version=version)
        feed = None
        hashes = {f"{name.lower()}.{version}.nupkg": receipts[name]["main"]["downloadSha256"]
                  for name in mapping["candidatePackages"]}
    else:
        feed, packages = candidate_feed(source, checksum, candidate_work, mapping, candidate_commit)
        hashes = {filename: row["sha256"] for filename, row in packages.items()}
        write(output / "candidate-nuspec.json", packages)
        shutil.copyfile(checksum, output / "candidate-original.sha256")
    write(output / "candidate.json", {"frameworkCommit": candidate_commit, "samplesCommit": mapping["baseSamplesCommit"],
          "version": version, "source": NUGET_SOURCE if public else str(source),
          "sourceChecksumsSha256": None if public else sha(checksum),
          ("signedDownloadSha256" if public else "snapshotSha256"): hashes, "candidateMappingSha256": mapping_digest,
          "samplesTopologySha256": MAPPING_SHA256})
    (output / "candidate-mapping.json").write_bytes(mapping_bytes)
    result = {}
    for role in ("Migrator", "Web.Host"):
        folder = candidate_work / role
        folder.mkdir()
        val = output / role
        val.mkdir()
        config = folder / "NuGet.Config"
        config_file(config, feed, mapping["candidatePackages"])
        if public:
            assert_public_config(config)
        shutil.copyfile(config, val / config.name)
        source_tree, pins, source_sha = export_samples(replay, folder, mapping, role)
        write(source_tree / "global.json", SDK_CONFIG)
        write(val / "source.json", {"sourceArchiveSha256": source_sha, "pins": pins})
        packages = folder / "packages"
        require(not packages.exists(), f"{role} 包缓存不是全新")
        env = replay.env
        replay.env = env | {"NUGET_PACKAGES": str(packages), "NUGET_HTTP_CACHE_PATH": str(folder / "http"),
                "NUGET_PLUGINS_CACHE_PATH": str(folder / "plugins"), "NUGET_SCRATCH": str(folder / "scratch"),
                "DOTNET_CLI_HOME": str(folder / "cli"), "TMPDIR": str(folder / "tmp"),
                "DOTNET_CLI_UI_LANGUAGE": "en-US"}
        (folder / "tmp").mkdir()
        write(val / "restore-environment.json", {key: replay.env[key] for key in
              ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH", "NUGET_PLUGINS_CACHE_PATH", "NUGET_SCRATCH", "DOTNET_CLI_HOME")})
        entry = ENTRY_PATH + role
        project = "src/" + entry + "/" + entry + ".csproj"
        flags = ["-p:R5Sample=true", "-p:R5SampleNet9=false", "--disable-build-servers"]
        publish = folder / "publish"
        assets = source_tree / "src" / entry / "obj/project.assets.json"
        try:
            require(replay.run(role + "-sdk", [replay.dotnet, "--version"], cwd=source_tree).stdout.strip() == SDK, "SDK 不符")
            replay.run(role + "-restore", [replay.dotnet, "restore", project, *flags, "--no-http-cache",
                       "--packages", str(packages), "--configfile", str(config), "-p:Configuration=Release",
                       *([*RESTORE_FLAGS, "--verbosity", "normal"] if public else
                         ["-p:RestoreFallbackFolders=", "-p:RestoreAdditionalProjectFallbackFolders=",
                          "-p:DisableImplicitNuGetFallbackFolder=true", "-p:NuGetAudit=false"])], cwd=source_tree)
            if public:
                restore_log(replay.evidence / (role + "-restore.stdout"))
                for project_assets in sorted((source_tree / "src").glob("*/obj/project.assets.json")):
                    restore_origin(read(project_assets), packages, config, projects=True)
            replay.run(role + "-publish", [replay.dotnet, "publish", project, *flags, "-c", "Release", "-f", "net10.0",
                       "--no-restore", "--self-contained", "false", "-o", str(publish)], cwd=source_tree)
        finally:
            replay.env = env
        packages_record, loaded = asset_evidence(role, publish, packages, assets, feed, hashes, mapping)
        shutil.copyfile(assets, val / "project.assets.json")
        for filename in (entry + ".deps.json", entry + ".runtimeconfig.json"):
            shutil.copyfile(publish / filename, val / filename)
        write(val / "package-identity.json", packages_record)
        write(val / "publish-sha256.json", r5.published_files(publish))
        write(val / "selected-publish.json", loaded)
        for selected in loaded.values():
            path = selected["path"]
            r5.checked_copy(publish / path, val / "published" / path, selected["sha256"])
        result[role] = publish, loaded
    return result


def servicing_builds(directory, manifest, expected, dotnet, build_entry):
    """只接收显式本地清单。旧发布对照与候选分别导出和还原。"""
    from verify_preview_handoff import check_servicing_samples

    result = {}
    for batch in ("old", "candidate"):
        result[batch] = {}
        for role, name in (("Migrator", "simple-migrator"), ("Web.Host", "simple-host")):
            folder = directory / batch / name
            publish, rows = build_entry(folder, manifest, expected, name, dotnet, old=batch == "old")
            providers = {}
            for package, row in rows.items():
                if package == "Microsoft.Data.SqlClient":
                    selected, = [v for v in row["selectedAssets"].values()
                                 if v["archiveMember"].startswith("runtimes/unix/")]
                else:
                    selected, = [v for v in row["selectedAssets"].values() if v["kind"] == "runtime"]
                path = Path(selected["outputPath"])
                providers[path.stem] = {"path": str(path.relative_to(publish)), "sha256": selected["sha256"]}
            name = ENTRY_PATH + role
            providers[name] = {"path": name + ".dll", "sha256": sha(publish / (name + ".dll"))}
            write(folder / "providers.json", providers)
            write(folder / "published.json", r5.published_files(publish))
            result[batch][role] = publish, providers
    check_servicing_samples(directory, manifest, expected)
    return result
