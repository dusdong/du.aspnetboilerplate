#!/usr/bin/env python3
"""按已批准的冻结 ZIP 生成下一主版本逐件发行清单。"""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

import verify_preview_handoff as handoff


BASELINE = "0d2c39ca28f4000bce499c43e49d9421f1f9e3e9"
FRAMEWORK_10_6_BASELINE = "a2d5d547c0893a36a3905e3b081a037aeece9816"
FRAMEWORK = "42f4ecca481971d0d76009064ab235b77ed48ee2"
BUNDLE = f"preview-{FRAMEWORK[:8]}"
ZIP_NAME = f"Du.Abp-{handoff.VERSION}-{FRAMEWORK[:8]}.zip"
ZIP_SHA256 = "504c19eb8e4ce72c24f8b80a968611a5ddb232c50efc34ed164b499e5133d8a2"
MANIFEST_SHA256 = "efc01ca69947d59fa022ed9a2a008ca7f08f7c84c99ddf79ac6704a71e43b5dd"
MANIFEST_PATH = "docs/maintenance/next-major-preview-revision/manifest.json"
SUBMODULES = {"AutoMapper", "AutoMapper.Collection", "abp-ng2-module", "aspnetboilerplate",
              "aspnetboilerplate-samples", "module-zero-core-template"}


def check_checksums(archive, members, filename):
    expected = {f"{record['sha256']}  {Path(path).name}" for path, record in members.items()}
    lines = archive.read(filename).decode("ascii").splitlines()
    handoff.require(len(lines) == len(expected) and set(lines) == expected, f"{filename} 与冻结主清单不符")


def links_at(repo, commit):
    links = {}
    for row in handoff.git(repo, "ls-tree", commit).decode().splitlines():
        spec, path = row.split("\t", 1)
        mode, kind, object_id = spec.split()
        if (mode, kind) == ("160000", "commit"):
            links[path] = object_id
    handoff.exact_keys(links, SUBMODULES, f"{commit} gitlink")
    return links


def nuspec_dependencies(path, name):
    with ZipFile(path) as archive:
        raw = archive.read(f"{name}.nuspec")
    metadata = ElementTree.fromstring(raw).find("{*}metadata")
    group = metadata.find("{*}dependencies/{*}group")
    dependencies = [dict(node.attrib) for node in group.findall("{*}dependency")]
    handoff.require(len(dependencies) == len(group) and all(
        dependency.get("id") and dependency.get("version") for dependency in dependencies
    ), f"{path.name} 存在无法登记的依赖")
    return hashlib.sha256(raw).hexdigest(), sorted(dependencies, key=lambda entry: entry["id"].casefold())


def verified_main(name, version, source):
    return {"packageId": name, "version": version, "kind": "nupkg", "source": source}


def release_items(root, manifest):
    archives = manifest["archives"]
    candidate_version = manifest.get("version", handoff.VERSION)
    reports = json.loads((root / "evidence/source-link.json").read_bytes())["packages"]
    names = {name.casefold(): name for name in handoff.PACKAGES | handoff.REUSE.keys()}
    items = []
    for name in sorted(handoff.PACKAGES):
        dependency_sets = []
        for kind, (_, asset) in handoff.KINDS.items():
            relative = handoff.archive_path(name, kind, candidate_version)
            nuspec_digest, dependencies = nuspec_dependencies(root / relative, name)
            dependency_sets.append(dependencies)
            prerequisites = []
            if kind == "nupkg":
                for dependency in dependencies:
                    referenced = names.get(dependency["id"].casefold())
                    if referenced is None:
                        continue
                    version = handoff.REUSE.get(referenced, candidate_version)
                    handoff.require(dependency["version"] == f"[{version}]",
                                    f"{relative} 对 {referenced} 缺少核准的精确版本")
                    source = "reuse" if referenced in handoff.REUSE else "batch"
                    prerequisites.append(verified_main(referenced, version, source))
            else:
                prerequisites.append(verified_main(name, candidate_version, "batch"))
            items.append({
                "fileName": Path(relative).name,
                "packageId": name,
                "version": candidate_version,
                "kind": kind,
                "path": relative,
                **archives[relative],
                "asset": reports[name][asset],
                "nuspecSha256": nuspec_digest,
                "dependencies": dependencies,
                "prerequisites": prerequisites,
            })
        handoff.require(dependency_sets[0] == dependency_sets[1], f"{name} 主包和符号包依赖不一致")

    pending = {item["packageId"]: item for item in items if item["kind"] == "nupkg"}
    waves = []
    completed = set()
    while pending:
        ready = sorted(name for name, item in pending.items() if {
            edge["packageId"] for edge in item["prerequisites"] if edge["source"] == "batch"
        } <= completed)
        handoff.require(ready, f"主包批内依赖含环或缺少前序 {sorted(pending)}")
        waves.append(ready)
        completed.update(ready)
        for name in ready:
            pending.pop(name)["releaseWave"] = len(waves)
    return items, waves


def hosted_digests(root, manifest, items):
    """从已核验的 ZIP 重建托管回读所用的两份独立文件摘要。"""
    members = {}
    for item in items:
        if item["kind"] == "nupkg":
            with ZipFile(root / item["path"]) as package:
                files = {entry.filename: hashlib.sha256(package.read(entry)).hexdigest()
                         for entry in package.infolist() if not entry.is_dir()}
            members[item["path"]] = {"sha256": item["sha256"], "members": files}
    proof = json.loads((root / "evidence/source-link.json").read_bytes())
    summary = {key: proof[key] for key in ("schema", "version", "commit", "counts")}
    summary["proofSha256"] = manifest["receipts"]["source-link"]["sha256"]
    summary["packages"] = {name: row["counts"] for name, row in proof["packages"].items()}

    def digest(document):
        content = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        return hashlib.sha256(content.encode()).hexdigest()

    return {"membersSha256": digest(members), "sourceLinkSummarySha256": digest(summary)}


def inventory(repo, archive_path, *, version=handoff.VERSION, manifest_path=MANIFEST_PATH,
              manifest_sha256=MANIFEST_SHA256, zip_sha256=ZIP_SHA256):
    archive_bytes = archive_path.read_bytes()
    zip_file = {"sha256": hashlib.sha256(archive_bytes).hexdigest(), "bytes": len(archive_bytes)}
    handoff.require(zip_file["sha256"] == zip_sha256, "冻结 ZIP SHA-256 不符")
    approved = (repo / manifest_path).read_bytes()
    handoff.require(hashlib.sha256(approved).hexdigest() == manifest_sha256, "独立修订清单 SHA-256 不符")
    manifest = handoff.read_json(approved, manifest_path)
    archives = manifest["archives"]
    framework = manifest["frameworkCommit"] if version == handoff.FRAMEWORK_10_6 else FRAMEWORK
    handoff.require(handoff.hex_digest(framework, 40), "框架生产提交无效")
    bundle = f"preview-{framework[:8]}"
    bundle_paths = set(archives) | {"manifest.json", "mapping.json"} | {
        f"evidence/{role}.json" for role in manifest["receipts"]
    }
    expected = {f"{bundle}/{path}" for path in bundle_paths} | {
        "checksums/core-nupkg.sha256", "checksums/nupkg.sha256", "checksums/snupkg.sha256"
    }
    for path in bundle_paths:
        parts = Path(path).parts
        handoff.require(parts and not Path(path).is_absolute() and ".." not in parts and "\\" not in path,
                        "冻结 ZIP 含无法使用的相对路径")
    with ZipFile(BytesIO(archive_bytes)) as archive, TemporaryDirectory(prefix="next-major-preview-") as extracted:
        names = archive.namelist()
        handoff.require(len(names) == len(expected) and set(names) == expected, "冻结 ZIP 文件集合不符")
        handoff.require(archive.read(f"{bundle}/manifest.json") == approved, "ZIP 内清单与独立归档清单不符")
        archive.extractall(extracted)
        root = Path(extracted) / bundle
        handoff.require(handoff.verify(repo, root, manifest_sha256, version=version) == framework, "框架生产提交不符")
        for kind, (directory, _) in handoff.KINDS.items():
            members = {path: record for path, record in archives.items() if path.startswith(f"{directory}/")}
            check_checksums(archive, members, f"checksums/{kind}.sha256")
        core = {path: archives[path] for path in (handoff.archive_path(name, "nupkg", version) for name in handoff.CORE)}
        check_checksums(archive, core, "checksums/core-nupkg.sha256")
        items, waves = release_items(root, manifest)
        mapping = json.loads((root / "mapping.json").read_bytes())
        production = version == handoff.FRAMEWORK_10_6
        digests = hosted_digests(root, manifest, items) if production else {}

    baseline = FRAMEWORK_10_6_BASELINE if production else BASELINE
    before = links_at(repo, baseline)
    links = links_at(repo, manifest["mainCommit"])
    expected_links = before | {"aspnetboilerplate": framework} if production else before
    handoff.require(links == expected_links, "协调仓冻结接入与批准的 gitlink 不同")
    return {
        "schema": 1,
        "version": version,
        "targetFramework": handoff.TARGET,
        "nugetSource": "https://api.nuget.org/v3/index.json",
        "releaseRepository": "dusdong/du.aspnetboilerplate",
        "releaseTag": f"v{version}",
        "coordinationBaseline": baseline,
        **digests,
        "frozenMainCommit": manifest["mainCommit"],
        "frameworkRepository": handoff.REPOSITORY,
        "frameworkCommit": manifest["frameworkCommit"],
        "frameworkTree": manifest["frameworkTree"],
        "gitlinks": links,
        "zip": {"fileName": f"Du.Abp-{version}-{framework[:8]}.zip", "bundle": bundle, **zip_file},
        "manifest": {"path": str(manifest_path), "bytes": len(approved), "sha256": manifest_sha256},
        "receipts": manifest["receipts"],
        "mapping": manifest["mapping"],
        "independentReuse": mapping["independentReuse"],
        "mainReleaseWaves": waves,
        "items": items,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="包含冻结归档提交的协调仓克隆")
    parser.add_argument("--zip", type=Path, required=True, help="另行取得的原始冻结 ZIP")
    parser.add_argument("--version", choices=(handoff.VERSION, handoff.FRAMEWORK_10_6), default=handoff.VERSION)
    parser.add_argument("--manifest", type=Path, help="10.6 的独立清单副本")
    parser.add_argument("--manifest-sha256", help="独立取得的 10.6 清单摘要")
    parser.add_argument("--zip-sha256", help="独立取得的 10.6 归档摘要")
    args = parser.parse_args()
    try:
        supplied = (args.manifest, args.manifest_sha256, args.zip_sha256)
        if args.version == handoff.FRAMEWORK_10_6:
            handoff.require(all(supplied), "10.6 复算须提供独立清单及两个摘要")
            result = inventory(args.repo, args.zip, version=args.version, manifest_path=args.manifest,
                               manifest_sha256=args.manifest_sha256, zip_sha256=args.zip_sha256)
        else:
            handoff.require(not any(supplied), "历史批次使用其固定清单和摘要")
            result = inventory(args.repo, args.zip)
    except (handoff.HandoffError, OSError, BadZipFile, KeyError, TypeError, ValueError,
            AttributeError, ElementTree.ParseError) as error:
        print(f"冻结批次清单生成失败：{error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
