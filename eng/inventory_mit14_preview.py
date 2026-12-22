#!/usr/bin/env python3
"""仅在本机冻结或复核 Mit14 预览。引擎取自独立目录，不进入新件 ZIP。"""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile, ZipInfo

from inventory_next_major_preview import SUBMODULES, nuspec_dependencies, verified_main
import next_major_public as public
import verify_preview_handoff as handoff
from verify import ROOT, VerificationError, sha256
from verify_preview_handoff import exact_keys, hex_digest, require

BASELINE = "b00e82dfc1fd7372bf41df88771f141e5aebeb4a"
ENGINE = public.OLD_NAME
COLLECTION = "Du.AutoMapper.Collection"
EXTENSIONS = {"Du.Abp." + name for name in ("Extension", "Infrastructure", "SqlSugar", "Web.Extension")}
INTEGRATIONS = {"Du.Abp." + name for name in (
    "ZeroCore.OpenIddict", "ZeroCore.OpenIddict.EntityFrameworkCore", "AspNetCore.OpenIddict",
    "MailKit", "HangFire.AspNetCore", "RedisCache", "Zero.Ldap", "HtmlSanitizer", "OpenTelemetry", "Serilog",
)}
VERSIONS = {
    ENGINE: public.OLD_VERSION, COLLECTION: "11.0.2-preview.1",
    **dict.fromkeys(handoff.PACKAGES, "10.6.0-preview.2"),
    **dict.fromkeys(INTEGRATIONS, "0.2.0-preview.1"),
    **dict.fromkeys(EXTENSIONS, "0.2.0-preview.2"),
}
BUNDLE = "mit14-preview.zip"


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def gitlinks():
    # 当前协调基线与生产来源分列。正式放行另核获准的 tag 和工作流提交。
    links = {}
    for line in handoff.git(ROOT, "ls-tree", BASELINE).decode().splitlines():
        if line.startswith("160000 commit "):
            info, path = line.split("\t")
            links[path] = info.split()[2]
    exact_keys(links, SUBMODULES | {"abp-web-resources"}, "协调基线 gitlink")
    return links


def producer(name, links, extension_commit):
    if name == ENGINE:
        return "engine", "AutoMapper", public.OLD_COMMIT
    if name == COLLECTION:
        return "collection", "AutoMapper.Collection", links["AutoMapper.Collection"]
    if name in EXTENSIONS:
        return "ext", "aspnetboilerplate", extension_commit
    group = "integrations" if name in INTEGRATIONS else "adapter" if name == "Du.Abp.AutoMapper" else "base"
    return group, "aspnetboilerplate", links["aspnetboilerplate"]


def check_identity(name, record, links, extension_commit):
    group, repo, commit = producer(name, links, extension_commit)
    require((record["group"], record["version"], record["repository"], record["commit"]) ==
            (group, VERSIONS[name], f"https://github.com/dusdong/{repo}.git", commit),
            f"{name} 来源组、版本、生产仓库或提交不符")
    if name == ENGINE:
        require((record["nupkg"]["sha256"], record["snupkg"]["sha256"], record["pdb"]["sha256"]) ==
                (public.OLD_SIGNED, public.OLD_SYMBOL, public.OLD_PDB), "引擎签后主包、符号或公开 PDB 不符")


def check_license(metadata, kind, expected, relative):
    # SDK 生成的符号包可省略主包许可。若明示，类型和内容须与本批主包一致。
    licenses = metadata.findall("{*}license")
    if kind == "snupkg" and not licenses:
        return
    license_type = "expression" if expected == "MIT" else "file"
    require(expected and [(node.get("type"), node.text) for node in licenses] == [(license_type, expected)],
            f"{relative} nuspec license 不符")


def inspect_archive(name, kind, record, data):
    version = VERSIONS[name]
    relative = handoff.archive_path(name, kind, version)
    require(record[kind] == {"path": relative, "bytes": len(data), "sha256": digest(data)},
            f"{relative} 路径、长度或 SHA-256 不符")
    stream = BytesIO(data)
    stream.name = Path(relative).name
    members = public.member_digests(stream)
    require((public.SIGNATURE in members) == (name == ENGINE and kind == "nupkg"),
            f"{relative} 签名成员不符")
    nuspec = f"{name}.nuspec"
    require([path for path in members if path.lower().endswith(".nuspec")] == [nuspec],
            f"{relative} nuspec 名称或数量不符")
    with ZipFile(stream) as archive:
        metadata, = ElementTree.fromstring(archive.read(nuspec)).findall("{*}metadata")
    for key, value in (("id", name), ("version", version)):
        require([entry.text for entry in metadata.findall(f"{{*}}{key}")] == [value],
                f"{relative} nuspec {key} 不符")
    check_license(metadata, kind, record["license"], relative)
    repo, = metadata.findall("{*}repository")
    require((repo.get("type"), repo.get("url"), repo.get("commit")) ==
            ("git", record["repository"], record["commit"]), f"{relative} 生产仓库或提交不符")

    target = "net8.0" if name in (ENGINE, COLLECTION) else "net10.0"
    group, = metadata.findall("{*}dependencies/{*}group")
    require(group.get("targetFramework") == target and len(metadata.findall(".//{*}dependency")) == len(group),
            f"{relative} 依赖目标不符")
    spec_sha, deps = nuspec_dependencies(stream, name)
    selected = {edge["id"]: edge["version"] for edge in deps}
    require(len({key.casefold() for key in selected}) == len(deps) and selected == record["dependencies"],
            f"{relative} 依赖重复或与核准索引不符")
    # 复用独立成对验收的 DLL / PDB 双摘要，调试标识由同一核准索引提供。
    extension = handoff.KINDS[kind][1]
    asset = f"lib/{target}/{name.removeprefix('Du.')}.{extension}"
    require([path for path in members if path.lower().endswith((".dll", ".pdb"))] == [asset]
            and record[extension] == {"path": asset, "sha256": members[asset]}, f"{relative} 成对资产不符")
    return {
        "packageId": name, "version": version, "kind": kind, "fileName": stream.name,
        **record[kind], "asset": record[extension], "nuspecSha256": spec_sha,
        "dependencies": deps, "members": members, "commit": record["commit"],
    }


def prerequisites(item):
    name = item["packageId"]
    if item["kind"] == "snupkg":
        return [verified_main(name, VERSIONS[name], "reuse" if name == ENGINE else "batch")]
    result = []
    for edge in item["dependencies"]:
        key = edge["id"]
        if key.casefold().startswith(("du.", "abp", "automapper")):
            require(key in VERSIONS and edge["version"] == f"[{VERSIONS[key]}]", f"{name} 对 {key} 非本批精确边")
            result.append(verified_main(key, VERSIONS[key], "reuse" if key == ENGINE else "batch"))
    return result


def order_items(pairs):
    pending = dict(pairs)
    completed = {ENGINE}
    ordered = []
    while pending:
        ready = sorted(name for name, (main, _) in pending.items()
                       if {p["packageId"] for p in main["prerequisites"]} <= completed)
        require(ready, "主包前置含环或缺失")
        for name in ready:
            ordered.extend(pending.pop(name))
        completed.update(ready)
    require(len(ordered) == 52 and sum(len(row["prerequisites"]) for row in ordered
                                      if row["kind"] == "nupkg") == 40, "新归档数量或受控边数不符")
    return ordered


def inspect_batch(raw, extension_commit, evidence_sha, load):
    index = handoff.read_json(raw, "核准索引")
    exact_keys(index, {"packages"}, "核准索引")
    packages = index["packages"]
    exact_keys(packages, set(VERSIONS), "Mit14 预览")
    links = gitlinks()
    require(hex_digest(extension_commit, 40) and extension_commit != links["aspnetboilerplate"],
            "须指定四扩展单独核准的生产提交")
    require(hex_digest(evidence_sha, 64), "生产与复核证据清单摘要无效")
    pairs = {}
    for name, record in packages.items():
        exact_keys(record, {"group", "version", "repository", "commit", "license", "documents", "guid",
                            "dependencies", "nupkg", "snupkg", "dll", "pdb"}, name)
        check_identity(name, record, links, extension_commit)
        pairs[name] = []
        for kind in handoff.KINDS:
            relative = handoff.archive_path(name, kind, VERSIONS[name])
            item = inspect_archive(name, kind, record, load(name, relative))
            item["prerequisites"] = prerequisites(item)
            pairs[name].append(item)
    reuse = pairs.pop(ENGINE)
    inventory = {
        "stage": "local-only", "baselineCommit": BASELINE, "gitlinks": links,
        "extensionCommit": extension_commit, "evidenceSha256": evidence_sha,
        "toolSha256": sha256(Path(__file__)), "manifestSha256": digest(raw),
        "reuseSha256": digest(encode(reuse)), "items": order_items(pairs),
    }
    return inventory, reuse


def freeze(source, index_sha, extension_commit, evidence_sha, output):
    raw = handoff.bundle_file(source, "index.json").read_bytes()
    require(digest(raw) == index_sha, "核准索引 SHA-256 不符")
    files = {}

    def load(name, relative):
        data = handoff.bundle_file(source, relative).read_bytes()
        if name != ENGINE:
            files[relative] = data
        return data

    inventory, reuse = inspect_batch(raw, extension_commit, evidence_sha, load)
    output.mkdir()
    bundle = output / BUNDLE
    with ZipFile(bundle, "x") as archive:
        archive.writestr(ZipInfo("manifest.json"), raw)
        for relative in sorted(files):
            archive.writestr(ZipInfo(relative), files[relative])
    inventory["zip"] = handoff.descriptor(bundle)
    (output / "reuse.json").write_bytes(encode(reuse))
    (output / "inventory.json").write_bytes(encode(inventory))
    return digest(encode(inventory))


def verify(folder, inventory_sha, reuse_source):
    raw = handoff.bundle_file(folder, "inventory.json").read_bytes()
    require(digest(raw) == inventory_sha, "独立清单 SHA-256 不符")
    expected = handoff.read_json(raw, "逐件清单")
    bundle = handoff.check_file(folder, BUNDLE, expected["zip"])
    with ZipFile(bundle) as archive:
        paths = [handoff.archive_path(name, kind, version) for name, version in VERSIONS.items()
                 if name != ENGINE for kind in handoff.KINDS]
        require(sorted(archive.namelist()) == sorted(["manifest.json", *paths]), "冻结 ZIP 成员不符")

        def load(name, relative):
            if name == ENGINE:
                return handoff.bundle_file(reuse_source, relative).read_bytes()
            return archive.read(relative)

        actual, reuse = inspect_batch(archive.read("manifest.json"), expected["extensionCommit"],
                                      expected["evidenceSha256"], load)
    require(actual | {"zip": expected["zip"]} == expected, "冻结逐件清单与归档、工具或提交不符")
    require(handoff.bundle_file(folder, "reuse.json").read_bytes() == encode(reuse), "引擎独立复用记录不符")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("freeze", help="从已审索引及配套 feed、symbols 写入新目录")
    create.add_argument("source", type=Path)
    create.add_argument("output", type=Path)
    create.add_argument("--index-sha256", required=True)
    create.add_argument("--extension-commit", required=True)
    create.add_argument("--evidence-sha256", required=True)
    check = commands.add_parser("verify", help="按独立清单摘要复核 ZIP 和独立复用件")
    check.add_argument("folder", type=Path)
    check.add_argument("reuse_source", type=Path)
    check.add_argument("--inventory-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.action == "freeze":
            print(freeze(args.source.resolve(), args.index_sha256, args.extension_commit,
                         args.evidence_sha256, args.output))
        else:
            verify(args.folder.resolve(), args.inventory_sha256, args.reuse_source.resolve())
            print("已离线核对 52 件新归档、40 条受控边、独立引擎及基线七指针。未放行公开发行。")
    except (handoff.HandoffError, VerificationError, BadZipFile, ElementTree.ParseError,
            OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"离线核验停止，{error}\n")


if __name__ == "__main__":
    main()
