"""从冻结 R5 Webhook 归档核对模板的四个独立 Release 构建入口。"""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from r3_template_net10_upgrade import runtime_patch
from r3_template_net9_packages import TOPOLOGY, git_blob, normalized_range, project_changes
from r3_template_runtime import inventory
from r3_web_host import expected_projects, package_hashes, project_path
from r4_template_assets import WEB_ONLY
from r5_webhook_candidate import (FRAMEWORK, MATRIX_PATH, file_hash, git, isolated_env, nuget_config,
                                  package_record, run, write_json)
from verify import ROOT, require, VerificationError

TEMPLATE = ROOT / "module-zero-core-template"


def verify_batch(batch, digest, matrix):
    path = batch / "manifest.json"
    require(file_hash(path) == digest, "候选清单 SHA-256 不符")
    manifest = json.loads(path.read_text())
    require(manifest["matrixSha256"] == file_hash(MATRIX_PATH)
            and manifest["version"] == matrix["localCandidateVersion"], "候选批次或预期清单不符")
    require(manifest["packages"].keys() == matrix["packages"].keys(), "候选清单的包集合不符")
    for name, record in manifest["packages"].items():
        expectation = matrix["packages"][name]
        folder = "carry" if expectation["kind"] == "public-carry" else "candidates"
        original = Path(record["file"]).name
        source = batch / folder / original
        actual = package_record(source, name, expectation["expectedVersion"], expectation["expectedNuspecDependencyGroups"])
        require(record["kind"] == expectation["kind"]
                and all(record[key] == value for key, value in actual.items() if key != "file"), f"{name} 批次归档漂移")
        record["file"] = str(source)
    return manifest


def consumption_inputs(batch, digest, *, formal=False):
    matrix = json.loads(MATRIX_PATH.read_text())
    if not formal:
        return matrix, verify_batch(batch, digest, matrix)

    from r5_webhook_release_batch import verify_batch as verify_formal_batch

    frozen = verify_formal_batch(batch, digest)
    baseline = frozen["publicBaseline"]
    require(baseline["templateCommit"] == matrix["baseline"]["templateCommit"]
            and baseline["templateTree"] == matrix["baseline"]["templateTree"]
            and frozen["packages"].keys() == matrix["packages"].keys(), "正式批次的固定模板或包集合不符")
    version = frozen["version"]
    packages = {name: row["main"] | {"kind": row["kind"], "publicBaseline": row["publicBaseline"]}
                for name, row in frozen["packages"].items()}
    for entry in matrix["entries"].values():
        for name, expected in entry["packages"].items():
            package = packages[name]
            expected["expectedVersion"] = package["version"]
            expected["expectedDependencies"] = {
                key: value for key, value in package["dependencies"][expected["selectedGroup"]].items()
                if key not in expected["historicalPrunedDependencies"]
            }
        for refs in entry["templateReferences"].values():
            refs["expectedIsolatedPackageReferences"] = {
                name: f"[{packages[name]['version']}]" for name in refs["expectedIsolatedPackageReferences"]
            }
    return matrix, {"version": version, "packages": packages, "thirdPartySource": baseline["packageSource"]}


def public_arguments(parser):
    parser.add_argument("--public-release-manifest", type=lambda value: Path(value).resolve())
    parser.add_argument("--public-release-sha256")
    parser.add_argument("--verified-downloads", type=lambda value: Path(value).resolve())
    parser.add_argument("--verified-downloads-sha256")


def selected_downloads(args, batch, digest):
    from r5_public_release import load_release, verified_downloads

    values = (args.public_release_manifest, args.public_release_sha256,
              args.verified_downloads, args.verified_downloads_sha256)
    if not any(values):
        return None
    require(all(values) and args.formal, "公开源模式需要正式冻结件、发行清单、签后下载登记及独立摘要")
    release, _, _ = load_release(batch, digest, values[0], values[1], webhook=True)
    return verified_downloads(values[2], values[3], release, values[1], digest)


def public_binding(args):
    return {"mode": "nuget.org", "releaseManifestSha256": args.public_release_sha256,
            "verifiedDownloadsSha256": args.verified_downloads_sha256}


def export_template(root, baseline):
    commit = baseline["templateCommit"]
    require(git(TEMPLATE, "rev-parse", f"{commit}^{{tree}}").decode().strip() == baseline["templateTree"],
            "模板固定 Git 对象不符")
    root.mkdir()
    with subprocess.Popen(["git", "-C", TEMPLATE, "archive", commit, "aspnet-core"], stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar", "-xf", "-", "-C", root], stdin=archive.stdout, check=True)
        archive.stdout.close()
        require(archive.wait() == 0, "模板固定对象导出失败")
    return root / "aspnet-core"


def graph_packages(graph, tfm):
    return {key.split("/")[0]: (key, node) for key, node in graph["targets"][tfm].items() if node["type"] == "package"}


def check_template_graph(graph_paths, expected, version):
    tfm = expected["tfm"]
    for name, row in expected["templateReferences"].items():
        graph = json.loads(graph_paths[name].read_text())
        references = graph["project"]["frameworks"][tfm]["dependencies"]
        resolved = {package: node["version"] for package, node in references.items() if package.startswith(("Abp.", "Du."))}
        wanted = {package: normalized_range(value) for package, value in row["expectedIsolatedPackageReferences"].items()}
        require(all(value == normalized_range(f"[{version}]") for value in wanted.values())
                and {package: normalized_range(value) for package, value in resolved.items()} == wanted,
                f"{name} {tfm} 精确直接约束不符：{resolved}")
        project_refs = graph["project"]["restore"]["frameworks"][tfm]["projectReferences"]
        require({Path(path).stem for path in project_refs} == {project_path(item).stem for item in row["projectReferences"]},
                f"{name} {tfm} 直接项目引用不符")


def verify_graph(graph, expected, manifest, environment, batch):
    tfm = expected["tfm"]
    require(set(graph["targets"]) == {tfm}, f"{tfm} 还原目标不符")
    require({Path(path) for path in graph["packageFolders"]} == {Path(environment["NUGET_PACKAGES"])}, "出现预期外还原缓存")
    require({graph["project"]["restore"]["projectPath"]} == {graph["project"]["restore"]["projectUniqueName"]},
            "实际还原入口路径不符")
    if "publicDownloads" in manifest:
        restore = graph["project"]["restore"]
        require(set(restore["sources"]) == {manifest["thirdPartySource"]} and not restore.get("fallbackFolders"),
                "公开模式的实际还原源或回退缓存不同")
    cache = Path(environment["NUGET_PACKAGES"])
    packages = graph_packages(graph, tfm)
    maintained = {name for name in packages if name == "Abp" or name.startswith(("Abp.", "Du.Abp", "Du.AutoMapper"))}
    require(maintained == expected["packages"].keys(), f"{tfm} 实际维护闭包不符：{sorted(maintained)}")
    stages, third = {}, {}
    for name, (key, node) in packages.items():
        lib = graph["libraries"][key]
        folder = cache / lib["path"]
        if name in maintained and "publicDownloads" not in manifest:
            source_folder = "carry" if expected["packages"][name]["kind"] == "public-carry" else "candidates"
            source = str(batch / source_folder)
        else:
            source = manifest["thirdPartySource"]
        hashes = package_hashes(cache, key, lib["path"], source)
        cache_archive = cache / hashes["archive"]["path"]
        require(hashes["contentSha512"] == lib["sha512"], f"{key} 内容摘要与还原图不符")
        record = {"archive": str(cache_archive), "archiveSha256": hashes["archive"]["sha256"],
                  "archiveSha512": hashes["archiveSha512"], "contentSha512": hashes["contentSha512"],
                  "source": hashes["source"], "key": key, "dependencies": node.get("dependencies", {})}
        if name not in maintained:
            third[name] = record
            continue
        expectation = expected["packages"][name]
        frozen = manifest["packages"][name]
        public = manifest.get("publicDownloads", {}).get(name)
        expected_archive = public["downloadSha256"] if public else frozen["sha256"]
        require(key == f"{name}/{expectation['expectedVersion']}"
                and expectation["expectedVersion"] == frozen["version"]
                and record["archiveSha256"] == expected_archive, f"{key} 实际归档或来源不符")
        actual = record["dependencies"]
        wanted = expectation["expectedDependencies"]
        require({p: normalized_range(v) for p, v in actual.items()}
                == {p: normalized_range(v) for p, v in wanted.items()}, f"{key} 依赖图不符：{actual} != {wanted}")
        pruned = graph["project"]["frameworks"][tfm].get("packagesToPrune", {})
        for dependency, edge in expectation["historicalPrunedDependencies"].items():
            require(pruned.get(dependency) == edge["prunedRange"] and
                    frozen["dependencies"][expectation["selectedGroup"]][dependency] == edge["declaredVersion"],
                    f"{key} SDK 裁剪缺证：{dependency}")
        record["selectedGroup"] = expectation["selectedGroup"]
        record["assets"] = {}
        with ZipFile(cache_archive) as archive:
            for mode, selected in expectation["selectedAssets"].items():
                require(sorted(node.get(mode, {})) == sorted(selected), f"{key}/{mode} 实际资产不符")
                selected_path, = selected
                asset = folder / selected_path
                expected_hash = frozen["members"][selected_path]
                require(expected_hash == file_hash(asset) == sha256(archive.read(selected_path)).hexdigest(),
                        f"{key}/{mode} 实际资产摘要不符")
                record["assets"][mode] = {"member": selected_path, "path": str(asset), "sha256": expected_hash}
        stages[name] = record
    return stages, third


def public_differences(path, expected, packages, third):
    require(file_hash(path) == expected["publicGraphSha256"], "公开原始图 SHA-256 不符")
    original = graph_packages(json.loads(path.read_text()), expected["tfm"])
    result = {}
    for name in sorted(original.keys() | packages.keys() | third.keys()):
        before, node = original.get(name, (None, {}))
        after = (packages | third).get(name, {})
        before_deps = node.get("dependencies", {})
        if before != after.get("key") or before_deps != after.get("dependencies"):
            result[name] = {"before": before, "after": after.get("key"),
                            "beforeDependencies": before_deps, "afterDependencies": after.get("dependencies")}
    return result


def build_entry(expected, directory, scratch, batch, matrix, manifest, public_graph):
    directory.mkdir()
    tfm, entry = expected["tfm"], expected["entry"]
    label = f"{tfm}-{entry}"
    root = export_template(scratch / "source", matrix["baseline"])
    package_patch = project_changes(root, manifest["packages"])
    (directory / "template-package-references.patch").write_text(package_patch)
    if tfm == "net10.0":
        patch, _ = runtime_patch(root, {name: git_blob((root / project_path(name)).read_bytes()) for name in TOPOLOGY})
        (directory / "template-runtime-upgrade.patch").write_text(patch)
        run(directory / "template-runtime-patch.log", ["git", "apply", "--no-index", directory / "template-runtime-upgrade.patch"],
            cwd=root.parent)
    shutil.copyfile(FRAMEWORK / "global.json", root / "global.json")
    config = directory / "NuGet.Config"
    feeds = [] if "publicDownloads" in manifest else [(folder, batch / folder,
                           [name for name, row in manifest["packages"].items() if (row["kind"] == "public-carry") == is_carry])
                          for folder, is_carry in (("candidates", False), ("carry", True))]
    nuget_config(config, feeds, manifest["thirdPartySource"])
    env = isolated_env(scratch)
    caches = {}
    for key in ("NUGET_PACKAGES", "NUGET_HTTP_CACHE_PATH", "NUGET_PLUGINS_CACHE_PATH", "DOTNET_CLI_HOME"):
        path = Path(env[key])
        stat = path.stat()
        caches[key] = {"path": str(path), "empty": not any(path.iterdir()), "device": stat.st_dev, "inode": stat.st_ino}
    write_json(directory / "cold-caches.json", caches)
    dotnet = os.environ.get("DOTNET", "dotnet")
    project = project_path(entry)
    run(directory / "sdk.log", [dotnet, "--info"], cwd=root, env=env)
    audit = ["-p:NuGetAudit=false"] if manifest.get("offlineThirdParty") else []
    run(directory / "restore.log", [dotnet, "restore", project, "--configfile", config, "--no-http-cache",
                                   "--disable-build-servers", "-p:Configuration=Release", "-v:n", *audit], cwd=root, env=env)
    raw = directory / "raw-assets"
    raw.mkdir()
    expected_project_paths = expected_projects(entry, TOPOLOGY) | {project.as_posix()}
    saved = {}
    for name in sorted(TOPOLOGY):
        relative = project_path(name)
        if relative.as_posix() in expected_project_paths:
            path = raw / f"{name}.project.assets.json"
            shutil.copyfile(root / relative.parent / "obj/project.assets.json", path)
            saved[name] = path
    graph = json.loads(saved[entry].read_text())
    projects = {(root / project.parent / graph["libraries"][key]["path"]).resolve()
                for key, node in graph["targets"][tfm].items() if node["type"] == "project"}
    require(projects == {(root / path).resolve() for path in expected_project_paths if path != project.as_posix()},
            f"{label} 实际还原项目集合不符：{projects}")
    check_template_graph(saved, expected, manifest["version"])
    packages, third = verify_graph(graph, expected, manifest, env, batch)
    write_json(directory / "resolved-packages.json", {"maintained": packages, "thirdParty": third})
    if public_graph:
        differences = public_differences(public_graph, expected, packages, third)
        write_json(directory / "public-graph-delta.json", {"publicGraph": str(public_graph), "differences": differences})
    run(directory / "build.log", [dotnet, "build", project, "-c", "Release", "--no-restore", "--disable-build-servers",
                                 "-p:UseSharedCompilation=false", "-v:m"], cwd=root, env=env)
    output = root / project.parent / "bin/Release" / tfm
    entry_dll = output / f"{project.stem}.dll"
    config = json.loads((output / f"{project.stem}.runtimeconfig.json").read_text())
    require(config["runtimeOptions"]["tfm"] == tfm and entry_dll.is_file(), f"{label} Release 入口身份不符")
    deps = json.loads((output / f"{project.stem}.deps.json").read_text())
    runtime_graph = deps["targets"][deps["runtimeTarget"]["name"]]
    owned = {}
    for name, record in packages.items():
        runtime = record["assets"]["runtime"]
        member = runtime["member"]
        require(member in runtime_graph[record["key"]]["runtime"], f"{label} {name} Release deps 缺少 {member}")
        dll = Path(member).name
        require(file_hash(output / dll) == runtime["sha256"], f"{label} {name} Release 资产不符")
        owned[name] = {"assembly": Path(dll).stem, "sha256": runtime["sha256"], "member": member,
                       "archiveSha256": record["archiveSha256"]}
        if "publicDownloads" in manifest:
            saved_archive = directory / "restored-packages" / Path(record["archive"]).name
            saved_archive.parent.mkdir(exist_ok=True)
            shutil.copyfile(record["archive"], saved_archive)
            require(file_hash(saved_archive) == record["archiveSha256"], f"{label} {name} 签后副本摘要不符")
            owned[name]["archive"] = saved_archive.relative_to(directory).as_posix()
    if entry == "Migrator":
        names = {Path(asset).name.casefold() for name in WEB_ONLY for asset in matrix["packages"][name]["publicBaseline"]["assetSha256"]}
        require(not (names & {path.name.casefold() for path in output.rglob("*.dll")}), f"{label} 输出含 Web 组件")
    release = directory / "bin/Release" / tfm
    shutil.copytree(output, release)
    files = inventory(output)
    require(inventory(release) == files, f"{label} Release 保存副本改变")
    report = {"inputManifestSha256": file_hash(batch / "manifest.json"), "rawAssets": {name: file_hash(path) for name, path in saved.items()},
              "entry": str(release / entry_dll.name), "entrySha256": file_hash(entry_dll), "outputInventory": files,
              "packageOutputs": owned, "entryName": entry, "tfm": tfm, "restoreExitCode": 0, "buildExitCode": 0,
              "candidates": sum(expected["packages"][name]["kind"] != "public-carry" for name in owned),
              "publicCarry": sum(expected["packages"][name]["kind"] == "public-carry" for name in owned)}
    require(report["candidates"] == expected["expectedCandidateCount"]
            and report["publicCarry"] == expected["expectedPublicCarryCount"], f"{label} 维护包数量不符")
    if "publicBinding" in manifest:
        report["publicBinding"] = manifest["publicBinding"]
    write_json(directory / "build.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("output", type=Path, help="全新四入口构建目录")
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--formal", action="store_true", help="核验正式冻结清单")
    parser.add_argument("--third-party", type=Path, help="正式批次的本机第三方归档源，按目标目录供包")
    parser.add_argument("--scratch", type=Path, help="独立临时工作父目录，默认使用系统临时目录")
    parser.add_argument("--public-graph-index", type=Path, help="可选的包一来源登记，用于与历史四份原图对照")
    public_arguments(parser)
    args = parser.parse_args()
    try:
        batch, output = args.batch.resolve(), args.output.resolve()
        third_party = args.third_party.resolve() if args.third_party else None
        require(not third_party or args.formal, "第三方本机源仅用于正式批次")
        matrix, manifest = consumption_inputs(batch, args.manifest_sha256, formal=args.formal)
        downloads = selected_downloads(args, batch, args.manifest_sha256)
        if downloads:
            require(not third_party, "公开源模式只允许 nuget.org")
            manifest.update(publicDownloads=downloads, publicBinding=public_binding(args))
        history = json.loads(args.public_graph_index.read_text())["entries"] if args.public_graph_index else {}
        output.mkdir()
        errors = {}
        for label, expected in matrix["entries"].items():
            artifact = history[label]["publicArtifacts"]["graph"] if history else None
            public_graph = ROOT / artifact["path"] if artifact else None
            try:
                with TemporaryDirectory(prefix=f"r5-webhook-{label}-", dir=args.scratch) as scratch:
                    inputs = manifest
                    if third_party:
                        source = third_party / expected["tfm"]
                        require(source.is_dir(), f"第三方包目标源不存在：{source}")
                        inputs = manifest | {"thirdPartySource": str(source), "offlineThirdParty": True}
                    build_entry(expected, output / label, Path(scratch).resolve(), batch, matrix, inputs, public_graph)
                print(f"{label} 构建与归档核对通过", flush=True)
            except (VerificationError, OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
                errors[label] = str(error)
                print(f"{label}：{error}", file=sys.stderr, flush=True)
        write_json(output / "matrix.json", {"manifestSha256": args.manifest_sha256, "entries": sorted(matrix["entries"]),
                                            "failures": errors, **({"publicBinding": public_binding(args)} if downloads else {})})
        return int(bool(errors))
    except (VerificationError, OSError, KeyError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
