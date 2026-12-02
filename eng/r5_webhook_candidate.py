"""制备并核对 R5 Webhook 冻结候选及公开依赖原件。"""

import argparse
from hashlib import file_digest, sha256
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from verify import ROOT, require, VerificationError

MATRIX_PATH = ROOT / "docs/maintenance/r5-webhook-candidate-matrix.json"
FRAMEWORK = ROOT / "aspnetboilerplate"
FRAMEWORK_COMMIT = "4ee958b9747dbff17030aa470a15750d5b513d2c"
NUGET = "https://api.nuget.org/v3/index.json"


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n")


def git(repo, *args, exits=(0,)):
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    require(result.returncode in exits, result.stderr.decode(errors="replace"))
    return result.stdout


def patch_sections(data):
    return sorted(re.split(rb"(?m)(?=^diff --git )", data))


def source_snapshot(base_commit, accepted_patch=None):
    commit = git(FRAMEWORK, "rev-parse", "HEAD").decode().strip()
    require(commit in (base_commit, FRAMEWORK_COMMIT), "框架 HEAD 与基点或交付提交均不符")
    if commit == FRAMEWORK_COMMIT:
        parents = git(FRAMEWORK, "show", "-s", "--format=%P", commit).decode().split()
        require(parents == [base_commit], "框架交付提交的父提交与受验基点不符")
        require(not git(FRAMEWORK, "status", "--porcelain=v1", "--untracked-files=all"),
                "框架交付提交的工作树或索引包含改动")
        # 历史差异先写入已跟踪文件，再追加新文件。按文件对账时忽略段落顺序。
        patch = b"".join(patch_sections(git(
            FRAMEWORK, "diff", "--binary", "--abbrev=9", "--no-renames", "--no-ext-diff", "--no-textconv",
            "--no-color", "--src-prefix=a/", "--dst-prefix=b/", "--diff-algorithm=myers",
            "--indent-heuristic", "-U3", base_commit, commit, "--",
        )))
    else:
        require(accepted_patch is not None, "框架历史基点需要受验差异原件及其 SHA-256")
        require(not git(FRAMEWORK, "diff", "--cached", "--binary"), "框架历史基点的索引包含改动")
        untracked = git(FRAMEWORK, "ls-files", "--others", "--exclude-standard", "-z").decode().split("\0")[:-1]
        patch = git(FRAMEWORK, "diff", "--binary")
        patch += b"".join(git(FRAMEWORK, "diff", "--no-index", "--binary", "/dev/null", name, exits=(1,))
                          for name in sorted(untracked))
    if accepted_patch is not None:
        require(patch_sections(patch) == patch_sections(accepted_patch), "框架源码与受验差异的逐文件内容不符")
        patch = accepted_patch
    require(patch, "显式候选需要受验的框架源码差异")

    files = git(FRAMEWORK, "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
                "src/Abp", "src/Abp.AspNetCore", "common.props", "configureawait.props",
                "Directory.Build.props", "Directory.Build.targets", "global.json", "LICENSE.md",
                "nupkg/r4-candidate.props", "nupkg/README.r4-package.md").decode().split("\0")[:-1]
    tree = git(FRAMEWORK, "rev-parse", f"{base_commit}^{{tree}}").decode().strip()
    inputs = {"baseCommit": base_commit, "baseTree": tree, "workingDiffSha256": digest(patch),
              "files": {name: file_hash(FRAMEWORK / name) for name in files}}
    return inputs, patch, commit


def metadata(archive, name):
    nuspec = next(member for member in archive.namelist() if member.lower().endswith(".nuspec"))
    root = ET.fromstring(archive.read(nuspec))
    meta = root.find("{*}metadata")
    require(meta.findtext("{*}id") == name, f"{name} 包 ID 不符")
    dependencies = {group.attrib["targetFramework"]:
                    {node.attrib["id"]: node.attrib["version"] for node in group.findall("{*}dependency")}
                    for group in meta.findall("{*}dependencies/{*}group")}
    return nuspec, root, meta, dependencies


def package_record(path, name, version, groups):
    with ZipFile(path) as archive:
        nuspec, _, meta, dependencies = metadata(archive, name)
        require(meta.findtext("{*}version") == version and dependencies == groups,
                f"{name} 版本或 nuspec 依赖不符：{dependencies}")
        require(len(archive.namelist()) == len(set(archive.namelist())), f"{path} 有重复归档成员")
        members = {member: digest(archive.read(member)) for member in archive.namelist()}
        repository = meta.find("{*}repository")
        return {"file": str(path), "sha256": file_hash(path), "version": version, "nuspec": nuspec,
                "dependencies": dependencies, "members": members,
                "repository": dict(repository.attrib) if repository is not None else {},
                "frameworkReferences": [dict(item.attrib) | {"frameworks": [dict(ref.attrib) for ref in item]}
                                        for item in meta.findall("{*}frameworkReferences/{*}group")]}


def public_inputs(matrix, directory, originals):
    directory.mkdir()
    rows = {}
    for name, row in matrix["packages"].items():
        public = row["publicBaseline"]
        version = public["version"]
        filename = f"{name.lower()}.{version}.nupkg"
        archive = directory / filename
        origin = originals / filename if originals else None
        url = f"https://api.nuget.org/v3-flatcontainer/{name.lower()}/{version}/{filename}"
        if origin:
            shutil.copyfile(origin, archive)
        else:
            urlretrieve(url, archive)
        record = package_record(archive, name, version, row["publicNuspecDependencyGroups"])
        require(record["sha256"] == public["sha256"]
                and record["members"][".signature.p7s"] == public["signatureMemberSha256"]
                and record["members"][record["nuspec"]] == public["nuspecSha256"]
                and all(record["members"][asset] == value for asset, value in public["assetSha256"].items())
                and record["repository"]["commit"] == public["sourceCommit"]
                and record["repository"]["url"] == public["sourceRepository"], f"{name} 签后原件不符")
        rows[name] = record | {"origin": str(origin) if origin else url, "publicUrl": public["publicUrl"]}
    return rows


def dependency_candidate(public, output, name, row):
    with ZipFile(public) as original, ZipFile(output, "x", compression=ZIP_DEFLATED) as candidate:
        nuspec, _, _, previous = metadata(original, name)
        wanted = row["expectedNuspecDependencyGroups"]
        payload = original.read(nuspec)
        old_version = row["publicBaseline"]["version"].encode()
        tag = b"<version>" + old_version + b"</version>"
        require(payload.count(tag) == 1, f"{name} 包号出现次数不符")
        payload = payload.replace(tag, b"<version>" + row["expectedVersion"].encode() + b"</version>")
        for tfm, deps in previous.items():
            require(deps.keys() == wanted[tfm].keys(), f"{name} 依赖集合变化")
            for dependency, version in deps.items():
                new_version = wanted[tfm][dependency]
                if new_version == version:
                    continue
                old = f'<dependency id="{dependency}" version="{version}"'.encode()
                new = f'<dependency id="{dependency}" version="{new_version}"'.encode()
                require(payload.count(old) == 1 and version.startswith("[") and new_version.startswith("["),
                        f"{name}/{dependency} 精确依赖预像不符")
                payload = payload.replace(old, new)
        # NuGet 签名覆盖原包字节。保留原始签后输入，候选移除其已失效签名。
        for member in original.namelist():
            if member != ".signature.p7s":
                candidate.writestr(member, payload if member == nuspec else original.read(member))


def nuget_config(path, named_sources, third_party=NUGET):
    config = ET.Element("configuration")
    sources = ET.SubElement(config, "packageSources")
    ET.SubElement(sources, "clear")
    mapping = ET.SubElement(config, "packageSourceMapping")
    for key, folder, ids in [*named_sources, ("nuget.org", third_party, ("*",))]:
        ET.SubElement(sources, "add", key=key, value=str(folder))
        source = ET.SubElement(mapping, "packageSource", key=key)
        for package in sorted(ids):
            ET.SubElement(source, "package", pattern=package)
    ET.SubElement(ET.SubElement(config, "fallbackPackageFolders"), "clear")
    ET.indent(config)
    ET.ElementTree(config).write(path, encoding="utf-8", xml_declaration=True)


def isolated_env(directory):
    env = os.environ.copy()
    for key, folder in (("NUGET_PACKAGES", "packages"), ("NUGET_HTTP_CACHE_PATH", "http-cache"),
                        ("NUGET_PLUGINS_CACHE_PATH", "plugins-cache"), ("DOTNET_CLI_HOME", "dotnet-home")):
        path = directory / folder
        path.mkdir()
        require(not any(path.iterdir()), f"{path} 起始缓存非空")
        env[key] = str(path)
    env.update(DOTNET_CLI_UI_LANGUAGE="en", DOTNET_NOLOGO="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               MSBUILDDISABLENODEREUSE="1")
    return env


def run(log, argv, *, cwd, env=None):
    argv = [str(arg) for arg in argv]
    write_json(log.with_suffix(".cmd.json"), {"cwd": str(cwd), "argv": argv})
    with log.open("wb") as stream:
        result = subprocess.run(argv, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT)
    log.with_suffix(".exit").write_text(f"{result.returncode}\n")
    require(result.returncode == 0, f"{argv[:2]} 退出 {result.returncode}，见 {log}")


def pack_source(directory, scratch, public, snapshot, expected_version, third_party, candidates, symbols):
    pack = directory / "pack"
    pack.mkdir()
    public_feed = pack / "public"
    public_feed.mkdir()
    # 只供 ASP.NET Core 编译用的签后依赖。通过 PrivateAssets 保留公开 nuspec 的直接依赖形状。
    web = "Du.Abp.Web.Common"
    shutil.copyfile(public[web]["file"], public_feed / Path(public[web]["file"]).name)
    nuget_config(pack / "NuGet.Config", [("candidate", candidates, ("Du.Abp",)), ("public", public_feed, (web,))],
                 third_party)
    shutil.copyfile(FRAMEWORK / "global.json", pack / "global.json")
    env = isolated_env(scratch)
    version = expected_version
    revision = f"worktree.{snapshot['workingDiffSha256']}"
    targets = pack / "AspNetCoreCandidate.targets"
    targets.write_text(f'<Project><ItemGroup Condition="\'$(MSBuildProjectName)\' == \'Abp.AspNetCore\'">'
                       f'<PackageReference Include="Du.Abp" Version="[{version}]" PrivateAssets="all" />'
                       '</ItemGroup></Project>\n')
    dotnet = os.environ.get("DOTNET", "dotnet")
    run(pack / "sdk.log", [dotnet, "--info"], cwd=pack, env=env)
    for assembly in ("Abp", "Abp.AspNetCore"):
        project = FRAMEWORK / "src" / assembly / f"{assembly}.csproj"
        aspnet = assembly == "Abp.AspNetCore"
        readme = pack / f"{assembly}.md"
        readme.write_text(f"# Du.{assembly} {version}\n\nR5 Webhook 本地候选。\n\n"
                          "许可及上游署名见 LICENSE.md。构建输入、工作树指纹及原件参见候选清单。\n")
        # App View 入口保留 Web.Common 10.5.1 的下限。核心沿用 R4 的包身份与符号格式。
        properties = ["-p:Configuration=Release", "-p:UseSharedCompilation=false",
                      f"-p:ArtifactsPath={scratch / 'artifacts'}", "-p:EnableSourceControlManagerQueries=false",
                      "-p:EnableSourceLink=false", "-p:PublishRepositoryUrl=false", "-p:RepositoryCommit=",
                      "-p:SourceRevisionId=", "-p:IncludeSourceRevisionInInformationalVersion=false",
                      f"-p:InformationalVersion=10.5.1+{revision}", "-p:EmbedAllSources=true",
                      f"-p:PathMap={FRAMEWORK}=/_/framework", f"-p:DuR4Readme={readme}",
                      "-p:DuR5AppViewPack=true" if aspnet else "-p:DuR4Pack=true",
                      f"-p:DuR5AppViewPackageVersion={version}" if aspnet else f"-p:PackageVersion={version}"]
        if aspnet:
            properties.append(f"-p:CustomAfterMicrosoftCommonTargets={targets}")
        base = [project, *properties, "--disable-build-servers"]
        run(pack / f"{assembly}-restore.log", [dotnet, "restore", *base, "--configfile", pack / "NuGet.Config"],
            cwd=pack, env=env)
        run(pack / f"{assembly}-build.log", [dotnet, "build", *base, "--no-restore", "-v:n"], cwd=pack, env=env)
        run(pack / f"{assembly}-pack.log", [dotnet, "pack", *base, "--no-build", "--no-restore", "--output", pack],
            cwd=pack, env=env)
        filename = f"Du.{assembly}.{version}"
        (pack / f"{filename}.nupkg").rename(candidates / f"{filename}.nupkg")
        (pack / f"{filename}.snupkg").rename(symbols / f"{filename}.snupkg")


def make_batch(args):
    if args.originals:
        args.originals = args.originals.resolve()
    matrix = json.loads(MATRIX_PATH.read_text())
    version = matrix["localCandidateVersion"]
    rows = matrix["packages"]
    accepted_patch = args.source_diff.read_bytes() if args.source_diff else None
    if accepted_patch is not None:
        require(digest(accepted_patch) == args.source_diff_sha256, "框架差异 SHA-256 与受验指纹不符")
    base_commit = matrix["baseline"]["frameworkCommit"]
    snapshot, patch, commit = source_snapshot(base_commit, accepted_patch)
    directory = args.output.resolve()
    directory.mkdir()
    (directory / "framework-candidate.diff").write_bytes(patch)
    write_json(directory / "framework-source.json", snapshot)
    public = public_inputs(matrix, directory / "originals", args.originals)
    candidates, symbols, carry = [directory / folder for folder in ("candidates", "symbols", "carry")]
    for folder in (candidates, symbols, carry):
        folder.mkdir()
    with TemporaryDirectory(prefix="r5-webhook-pack-", dir=args.scratch) as scratch:
        pack_source(directory, Path(scratch).resolve(), public, snapshot, version, args.third_party, candidates, symbols)
    frozen = {}
    for name, row in rows.items():
        original = public[name]
        kind = row["kind"]
        current = row["expectedVersion"]
        groups = row["expectedNuspecDependencyGroups"]
        if kind == "public-carry":
            path = carry / Path(original["file"]).name
            shutil.copyfile(original["file"], path)
        else:
            path = candidates / f"Du.{name.removeprefix('Du.')}.{current}.nupkg"
        if kind == "dependency-only":
            dependency_candidate(Path(original["file"]), path, name, row)
        candidate = package_record(path, name, current, groups)
        require(candidate["frameworkReferences"] == original["frameworkReferences"], f"{name} frameworkReferences 变化")
        if kind == "public-carry":
            require(candidate["sha256"] == original["sha256"], f"{name} 签后沿用件与原件不同")
        else:
            require(".signature.p7s" not in candidate["members"], f"{name} 带有旧签名")
        removed = original["members"].keys() - candidate["members"].keys()
        added = candidate["members"].keys() - original["members"].keys()
        changed = {member for member in original["members"].keys() & candidate["members"].keys()
                   if candidate["members"][member] != original["members"][member]}
        if kind == "dependency-only":
            require(removed == {".signature.p7s"} and not added and changed == {original["nuspec"]},
                    f"{name} 包负载出现额外变化：{removed}, {added}, {changed}")
        frozen[name] = candidate | {"kind": kind, "publicBaseline": original,
                                   "removedMembers": sorted(removed), "addedMembers": sorted(added),
                                   "changedMembers": sorted(changed)}
        if kind == "source-backport":
            require(not candidate["repository"].get("commit"), f"{name} 误用干净提交身份")
            record = package_record(symbols / f"{name}.{current}.snupkg", name, current, groups)
            require(not record["repository"].get("commit"), f"{name} 符号误用干净提交身份")
            frozen[name]["symbols"] = record
    require(source_snapshot(base_commit, accepted_patch) == (snapshot, patch, commit), "构建期间框架输入改变")
    manifest = {"matrixSha256": file_hash(MATRIX_PATH), "source": snapshot, "version": version,
                "thirdPartySource": args.third_party, "packages": frozen}
    if commit == FRAMEWORK_COMMIT:
        manifest["frameworkCommit"] = commit
    write_json(directory / "manifest.json", manifest)
    print(file_hash(directory / "manifest.json"))


def verify_symbols(batch, expected_manifest, output, scratch):
    manifest_path = batch / "manifest.json"
    require(file_hash(manifest_path) == expected_manifest, "候选清单 SHA-256 不符")
    manifest = json.loads(manifest_path.read_text())
    snapshot = manifest["source"]
    base_commit = json.loads(MATRIX_PATH.read_text())["baseline"]["frameworkCommit"]
    diff = batch / "framework-candidate.diff"
    require(snapshot["baseCommit"] == base_commit
            and manifest.get("frameworkCommit", FRAMEWORK_COMMIT) == FRAMEWORK_COMMIT
            and file_hash(diff) == snapshot["workingDiffSha256"]
            and source_snapshot(base_commit, diff.read_bytes())[0] == snapshot,
            "Portable PDB 核验的源码与冻结批次不符")
    output.mkdir()
    tool = scratch / "inspector"
    shutil.copytree(ROOT / "eng/r4-inspection", tool, ignore=shutil.ignore_patterns("bin", "obj"))
    env = isolated_env(tool)
    dotnet = os.environ.get("DOTNET", "dotnet")
    run(output / "inspector-build.log", [dotnet, "build", "InspectDll.csproj", "-c", "Release", "--disable-build-servers"],
        cwd=tool, env=env)
    inspect = tool / "bin/Release/net10.0/InspectDll.dll"
    rows, dependency_debug = {}, {}
    for name, main in manifest["packages"].items():
        if main["kind"] == "dependency-only":
            original = main["publicBaseline"]
            candidate = batch / "candidates" / Path(main["file"]).name
            require(file_hash(candidate) == main["sha256"], f"{name} 归档摘要不符")
            with ZipFile(candidate) as archive:
                require(not any(member.endswith(".pdb") for member in archive.namelist()), f"{name} 包中存在需单独核验的 PDB")
                records = {}
                for member in original["members"]:
                    if not member.startswith("lib/") or not member.endswith(".dll"):
                        continue
                    dll = scratch / Path(member).name
                    dll.write_bytes(archive.read(member))
                    require(file_hash(dll) == original["members"][member] == main["members"][member],
                            f"{name} 符号引用 DLL 与签后原件不一致")
                    result = output / f"{name}-debug-pointer.log"
                    run(result, [dotnet, inspect, "--symbol", dll], cwd=tool, env=env)
                    records[member] = {"dllSha256": file_hash(dll), "pdbPointer": json.loads(result.read_text())}
                require(records, f"{name} 缺少 DLL 调试指纹")
                dependency_debug[name] = {"standalonePdbObserved": False, "members": records}
            continue
        if main["kind"] != "source-backport":
            continue
        symbols = main["symbols"]
        main_path, symbols_path = batch / "candidates" / Path(main["file"]).name, batch / "symbols" / Path(symbols["file"]).name
        require(file_hash(main_path) == main["sha256"] and file_hash(symbols_path) == symbols["sha256"]
                and not main["repository"].get("commit") and not symbols["repository"].get("commit"),
                f"{name} 的归档或工作树身份不符")
        assembly = name.removeprefix("Du.")
        with ZipFile(main_path) as dll_zip, ZipFile(symbols_path) as pdb_zip:
            for tfm in ("net9.0", "net10.0"):
                label = f"{assembly}-{tfm}"
                target = scratch / label
                target.mkdir()
                dll, pdb = target / f"{assembly}.dll", target / f"{assembly}.pdb"
                dll_member, pdb_member = f"lib/{tfm}/{dll.name}", f"lib/{tfm}/{pdb.name}"
                dll.write_bytes(dll_zip.read(dll_member))
                pdb.write_bytes(pdb_zip.read(pdb_member))
                require(file_hash(dll) == main["members"][dll_member] and file_hash(pdb) == symbols["members"][pdb_member],
                        f"{label} 成员摘要不符")
                pe = output / f"{label}-check-pair.log"
                report = output / f"{label}-source.log"
                run(pe, [dotnet, inspect, "--symbol", dll, pdb], cwd=tool, env=env)
                run(report, [dotnet, inspect, dll, pdb, "--worktree"], cwd=tool, env=env)
                observed = json.loads(report.read_text())
                require(observed["targetFramework"] == f".NETCoreApp,Version=v{tfm.removeprefix('net')}"
                        and observed["fileVersion"]["ProductVersion"] == f"10.5.1+worktree.{snapshot['workingDiffSha256']}"
                        and not observed["sourceLink"], f"{label} 库或调试源码身份不符")
                confirmed = {}
                for document in observed["documents"]:
                    require(document["embedded"], f"{label} 缺少嵌入源码：{document['path']}")
                    relative = document["path"].removeprefix("/_/framework/")
                    if relative in snapshot["files"]:
                        require(document["hashAlgorithm"] == "8829d00f-11b8-4213-878b-770e8597ac16"
                                and document["hash"] == snapshot["files"][relative],
                                f"{label} 源码摘要不符：{relative}")
                        confirmed[relative] = document["hash"]
                candidates = {
                    "Du.Abp": {"src/Abp/Webhooks/DefaultWebhookSender.cs", "src/Abp/Webhooks/WebhookOutboundHttpHandler.cs"},
                    "Du.Abp.AspNetCore": {"src/Abp.AspNetCore/AspNetCore/AbpServiceCollectionExtensions.cs"},
                }
                require(candidates[name] <= confirmed.keys(), f"{label} 回补文件缺少调试源码证明")
                rows[label] = {"packageSha256": main["sha256"], "symbolPackageSha256": symbols["sha256"],
                               "dllSha256": file_hash(dll), "pdbSha256": file_hash(pdb), "pdbBinding": json.loads(pe.read_text()),
                               "checkedSourceCount": len(confirmed), "backportSources": {p: confirmed[p] for p in sorted(candidates[name])}}
    write_json(output / "symbols.json", {"manifestSha256": expected_manifest, "targets": rows,
                                          "dependencyOnly": dependency_debug})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="全新候选目录")
    parser.add_argument("--source-diff", type=Path, help="受验框架差异原件")
    parser.add_argument("--source-diff-sha256", help="独立核对的框架工作树差异指纹")
    parser.add_argument("--originals", type=Path, help="可选的 13 枚小写 NuGet 文件名签后原件所在目录")
    parser.add_argument("--scratch", type=Path, help="独立临时工作父目录，默认使用系统临时目录")
    parser.add_argument("--third-party", default=NUGET, help="第三方包的单一源")
    parser.add_argument("--verify-symbols-from", type=Path, help="已制备的候选目录")
    parser.add_argument("--manifest-sha256", help="核验模式所用冻结清单摘要")
    args = parser.parse_args()
    try:
        if args.verify_symbols_from:
            require(args.manifest_sha256, "核验符号需要 --manifest-sha256")
            with TemporaryDirectory(prefix="r5-webhook-symbols-", dir=args.scratch) as scratch:
                verify_symbols(args.verify_symbols_from.resolve(), args.manifest_sha256, args.output.resolve(), Path(scratch).resolve())
        else:
            require(bool(args.source_diff) == bool(args.source_diff_sha256),
                    "历史差异输入需要同时提供 --source-diff 和 --source-diff-sha256")
            make_batch(args)
    except (VerificationError, OSError, ValueError, KeyError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
