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


BASELINE = "0feb0adee7c4b60f27c77f5e103306af1de903e3"
FRAMEWORK = "377d7accb604d5b740a4bd9389e438a7d3a207dd"
BUNDLE = "preview-377d7acc"
ZIP_NAME = "Du.Abp-11.0.0-preview.1-377d7acc.zip"
ZIP_SHA256 = "9ad1d1c1ea2c5b6df22a9d4bbaa3c965dd0ab3a3414246913f82d465144cd13f"
MANIFEST_SHA256 = "e380b491f75a3c9c445ba16d2a02c495588bd7263da197b1fd368a577da548fd"
MANIFEST_PATH = ("openspec/changes/archive/2026-12-11-prepare-next-major-preview-packages/"
                 "manifest.json")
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
    reports = json.loads((root / "evidence/source-link.json").read_bytes())["packages"]
    names = {name.casefold(): name for name in handoff.PACKAGES | handoff.REUSE.keys()}
    items = []
    for name in sorted(handoff.PACKAGES):
        dependency_sets = []
        for kind, (_, asset) in handoff.KINDS.items():
            relative = handoff.archive_path(name, kind)
            nuspec_digest, dependencies = nuspec_dependencies(root / relative, name)
            dependency_sets.append(dependencies)
            prerequisites = []
            if kind == "nupkg":
                for dependency in dependencies:
                    referenced = names.get(dependency["id"].casefold())
                    if referenced is None:
                        continue
                    version = handoff.REUSE.get(referenced, handoff.VERSION)
                    handoff.require(dependency["version"] == f"[{version}]",
                                    f"{relative} 对 {referenced} 缺少核准的精确版本")
                    source = "reuse" if referenced in handoff.REUSE else "batch"
                    prerequisites.append(verified_main(referenced, version, source))
            else:
                prerequisites.append(verified_main(name, handoff.VERSION, "batch"))
            items.append({
                "fileName": Path(relative).name,
                "packageId": name,
                "version": handoff.VERSION,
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


def inventory(repo, archive_path):
    archive_bytes = archive_path.read_bytes()
    zip_file = {"sha256": hashlib.sha256(archive_bytes).hexdigest(), "bytes": len(archive_bytes)}
    handoff.require(zip_file["sha256"] == ZIP_SHA256, "冻结 ZIP SHA-256 不符")
    approved = handoff.git(repo, "show", f"{BASELINE}:{MANIFEST_PATH}")
    handoff.require(hashlib.sha256(approved).hexdigest() == MANIFEST_SHA256, "独立归档清单 SHA-256 不符")
    manifest = handoff.read_json(approved, MANIFEST_PATH)
    archives = manifest["archives"]
    bundle_paths = set(archives) | {"manifest.json", "mapping.json"} | {
        f"evidence/{role}.json" for role in handoff.RECEIPTS
    }
    expected = {f"{BUNDLE}/{path}" for path in bundle_paths} | {
        "checksums/core-nupkg.sha256", "checksums/nupkg.sha256", "checksums/snupkg.sha256"
    }
    with ZipFile(BytesIO(archive_bytes)) as archive, TemporaryDirectory(prefix="next-major-preview-") as extracted:
        names = archive.namelist()
        handoff.require(len(names) == len(expected) and set(names) == expected, "冻结 ZIP 文件集合不符")
        handoff.require(archive.read(f"{BUNDLE}/manifest.json") == approved, "ZIP 内清单与独立归档清单不符")
        archive.extractall(extracted)
        root = Path(extracted) / BUNDLE
        handoff.require(handoff.verify(repo, root, MANIFEST_SHA256) == FRAMEWORK, "框架生产提交不符")
        for kind, (directory, _) in handoff.KINDS.items():
            members = {path: record for path, record in archives.items() if path.startswith(f"{directory}/")}
            check_checksums(archive, members, f"checksums/{kind}.sha256")
        core = {path: archives[path] for path in (handoff.archive_path(name, "nupkg") for name in handoff.CORE)}
        check_checksums(archive, core, "checksums/core-nupkg.sha256")
        items, waves = release_items(root, manifest)
        mapping = json.loads((root / "mapping.json").read_bytes())

    links = links_at(repo, BASELINE)
    handoff.require(links == links_at(repo, manifest["mainCommit"]), "协调仓冻结接入与基线的 gitlink 不同")
    return {
        "schema": 1,
        "version": handoff.VERSION,
        "targetFramework": handoff.TARGET,
        "nugetSource": "https://api.nuget.org/v3/index.json",
        "releaseRepository": "dusdong/du.aspnetboilerplate",
        "releaseTag": f"v{handoff.VERSION}",
        "coordinationBaseline": BASELINE,
        "frozenMainCommit": manifest["mainCommit"],
        "frameworkRepository": handoff.REPOSITORY,
        "frameworkCommit": manifest["frameworkCommit"],
        "frameworkTree": manifest["frameworkTree"],
        "gitlinks": links,
        "zip": {"fileName": ZIP_NAME, "bundle": BUNDLE, **zip_file},
        "manifest": {"path": MANIFEST_PATH, "bytes": len(approved), "sha256": MANIFEST_SHA256},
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
    args = parser.parse_args()
    try:
        result = inventory(args.repo, args.zip)
    except (handoff.HandoffError, OSError, BadZipFile, KeyError, TypeError, ValueError,
            AttributeError, ElementTree.ParseError) as error:
        print(f"冻结批次清单生成失败：{error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
