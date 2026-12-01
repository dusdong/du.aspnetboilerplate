#!/usr/bin/env python3
"""冻结并重放 R5 应用视图保护的单包归档与沿用公开包。"""

import argparse
from pathlib import Path
import re
import sys
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from r2_packages import NUGET_SOURCE, metadata_groups, nuspec_metadata, package_archive, write_json
from r3_leaf_packages import checked_file
from r3_web_host import inside
from r4_public_release import SIGNATURE, member_digests
from r4_release_candidate import verify_equal
from verify import VerificationError, read_json, require, sha256


PACKAGE = "Du.Abp.AspNetCore"
TARGETS = ("net9.0", "net10.0")
REPOSITORY = "https://github.com/dusdong/aspnetboilerplate.git"
CHECKSUMS = {
    "R4": "c3a905b6a6373a59236214f94fce953abb530fc61c80a7fe94ff99f028f534b0",
    "R5": "be08d2d354d71dcb09802f8161496f213ebdd257826ed5adbf6af77fe9000dd5",
}
ASSETS = {
    "main": {f"lib/{tfm}/Abp.AspNetCore.dll" for tfm in TARGETS},
    "symbols": {f"lib/{tfm}/Abp.AspNetCore.pdb" for tfm in TARGETS},
}


def file_record(root, file):
    return {"file": file.relative_to(root).as_posix(), "length": file.stat().st_size, "sha256": sha256(file)}


def archive_record(root, file, name, version):
    with ZipFile(file) as archive:
        metadata = nuspec_metadata(archive)
        verify_equal((name, version), (metadata.findtext("id"), metadata.findtext("version")), str(file))
        for group in ("dependencies", "frameworkReferences"):
            require(all(node.tag == "group" for node in metadata.findall(f"{group}/*")),
                    f"{file} 含未分组的 {group}")
        record = file_record(root, file) | {
            "id": name,
            "version": version,
            "repository": metadata.find("repository").attrib,
            "nuspec": next(entry for entry in archive.namelist() if entry.endswith(".nuspec")),
            "dependencies": metadata_groups(metadata, "dependencies", "id"),
            "frameworkReferences": metadata_groups(metadata, "frameworkReferences", "name"),
            "members": member_digests(file),
        }
    return record


def public_packages(root):
    checksums = {}
    for key, digest in CHECKSUMS.items():
        file = checked_file(root, f"{key}-PACKAGE-CHECKSUMS.json", digest)
        checksums[key] = read_json(file)
        verify_equal(NUGET_SOURCE, checksums[key]["nugetSource"], f"{key}/NuGet 源")
    r4, r5 = checksums["R4"], checksums["R5"]
    verify_equal(CHECKSUMS["R4"], r5["r4Evidence"]["checksumsSha256"], "R5 引用的 R4 校验附件")
    verify_equal(10, len(r5["carriedPackages"]), "R5 沿用的 R4 包数")
    verify_equal(3, len(r5["packages"]), "R5 更新包数")
    expected = r5["carriedPackages"] | r5["packages"]
    verify_equal(13, len(expected), "公开 R5 包数")
    verify_equal({f"{name.lower()}.{row['version']}.nupkg" for name, row in expected.items()},
                 {file.name for file in inside(root, "public").iterdir()}, "公开归档目录")
    actual = {}
    for name, row in expected.items():
        release = r5 if name in r5["packages"] else r4
        official = release["packages"][name]
        download = official["mainPackage"]
        version = row["version"]
        verify_equal(official["version"], version, f"{name} 公开版本")
        if release is r4:
            for field in ("anonymousDownloadSha256", "anonymousDownloadUrl"):
                verify_equal(download[field], row[field], f"{name} R4 与 R5 的 {field}")
            verify_equal(download["uploadSha256"], row["r4UploadSha256"], f"{name} R4 上传摘要")
        file = checked_file(root, f"public/{name.lower()}.{version}.nupkg", download["anonymousDownloadSha256"])
        package = archive_record(root, file, name, version)
        signature = official["repositorySignature"]
        expected_member = row["repositorySignatureMemberSha256"] if release is r4 else signature["memberSha256"]
        verify_equal(expected_member, package["members"].get(SIGNATURE), f"{name} 仓库签名成员")
        producer = release["sourceCommits"][official["producer"]]
        verify_equal(producer["repository"], package["repository"]["url"], f"{name} 生产仓库")
        commit = row["producer"]["commit"] if release is r4 else official["packageRepositoryCommit"]
        verify_equal(commit, package["repository"]["commit"], f"{name} 生产提交")
        actual[name] = package | {
            "evidenceTag": release["tag"], "signature": signature, "signatureMemberSha256": expected_member,
            "downloadUrl": download["anonymousDownloadUrl"], "uploadSha256": download["uploadSha256"],
        }
    return actual


def inspect_bundle(root, version, commit, tree):
    require(re.fullmatch(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}", version), "需要稳定包版本")
    require(all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (commit, tree)), "需要完整生产提交和树")
    names = {"main": f"{PACKAGE}.{version}.nupkg", "symbols": f"{PACKAGE}.{version}.snupkg"}
    verify_equal(set(names.values()), {file.name for file in inside(root, "archives").iterdir()}, "待发归档目录")
    packages = {}
    for kind, file in names.items():
        path = root / "archives" / file
        inside(root, path)
        with ZipFile(path) as archive:
            package_archive(archive, ASSETS[kind])
            metadata = nuspec_metadata(archive)
            verify_equal(REPOSITORY.removesuffix(".git"), metadata.findtext("projectUrl"), f"{kind} 主页")
            require(SIGNATURE not in archive.namelist(), f"{kind} 候选归档已有仓库签名")
            if kind == "main":
                verify_equal("README.md", metadata.findtext("readme"), "主包说明入口")
                verify_equal({"type": "file"}, metadata.find("license").attrib, "主包许可属性")
                verify_equal("LICENSE.md", metadata.findtext("license"), "主包许可入口")
                readme = archive.read("README.md").decode("utf-8-sig")
                require(f"dotnet add package {PACKAGE} --version {version} --source {NUGET_SOURCE}" in readme,
                        "主包说明缺少正式版本及公开源安装命令")
                require("MIT License" in archive.read("LICENSE.md").decode("utf-8-sig"), "主包缺少 MIT 许可正文")
            else:
                verify_equal([{"name": "SymbolsPackage"}],
                             [node.attrib for node in metadata.findall("packageTypes/packageType")], "符号包类型")
        packages[kind] = archive_record(root, path, PACKAGE, version)
        verify_equal({"type": "git", "url": REPOSITORY, "branch": "refs/heads/dev", "commit": commit},
                     packages[kind]["repository"], f"{kind} 生产身份")

    public = public_packages(root)
    baseline = public.pop(PACKAGE)
    main = packages["main"]
    for field in ("dependencies", "frameworkReferences"):
        verify_equal(set(TARGETS), set(main[field]), f"主包 {field} 的目标组")
        for archive in (packages["symbols"], baseline):
            verify_equal(main[field], archive[field], f"{archive['file']} {field}")
    ranges = {}
    for tfm in TARGETS:
        ranges[tfm] = {}
        for package, dependency in ((main, "Du.Abp.Web.Common"), (public["Du.Abp.Web.Common"], "Du.Abp")):
            declared = package["dependencies"][tfm][dependency]["version"]
            verify_equal("10.5.1", declared, f"{package['id']}/{tfm}/{dependency} 最低版本")
            verify_equal(declared, public[dependency]["version"], f"{tfm}/{dependency} 沿用版本")
            ranges[tfm][dependency] = {"from": package["id"], "nuspec": declared,
                                       "range": "[10.5.1, )", "carriedVersion": public[dependency]["version"]}

    production = {"repository": REPOSITORY, "commit": commit, "tree": tree}
    evidence = root / "evidence/inspection.json"
    inside(root, evidence)
    inspection = read_json(evidence)
    verify_equal(production, inspection["production"], "制包核验的生产身份")
    verify_equal(set(TARGETS), set(inspection["targets"]), "制包核验的目标集合")
    targets = {}
    for tfm in TARGETS:
        observed = inspection["targets"][tfm]["production"]
        target = {"debug": observed["peDebug"], "assembly": observed["api"]["assembly"],
                  "packRestore": inspection["packRestore"][tfm]}
        for kind, extension in (("main", "dll"), ("symbols", "pdb")):
            asset = f"lib/{tfm}/Abp.AspNetCore.{extension}"
            digest = packages[kind]["members"][asset]
            verify_equal(digest, observed[f"{extension}Sha256"], f"{tfm} 实物与检查证据 {asset}")
            target[extension] = {"asset": asset, "sha256": digest}
        for name, selection in target["packRestore"].items():
            verify_equal(public[name]["version"], selection["selected"], f"{tfm}/{name} 制包还原版本")
            verify_equal(public[name]["sha256"], selection["archiveSha256"], f"{tfm}/{name} 制包还原归档")
        targets[tfm] = target

    return {"schemaVersion": 1, "production": production, "candidate": packages, "baseline": baseline,
            "targets": targets, "carriedPackages": public, "ranges": ranges, "publicChecksums": CHECKSUMS,
            "inspection": file_record(root, evidence)}


def freeze(root, version, commit, tree):
    root = root.resolve()
    path = inside(root, "manifest.json")
    require(not path.exists(), f"{path} 已冻结，请使用新的批次目录")
    write_json(path, inspect_bundle(root, version, commit, tree))
    return sha256(path)


def verify(root, expected):
    root = root.resolve()
    require(re.fullmatch(r"[0-9a-f]{64}", expected), "需要独立登记的清单 SHA-256")
    manifest = read_json(checked_file(root, "manifest.json", expected))
    for record in (list(manifest["candidate"].values()) + [manifest["baseline"], manifest["inspection"]] +
                   list(manifest["carriedPackages"].values())):
        file = checked_file(root, record["file"], record["sha256"])
        verify_equal(record["length"], file.stat().st_size, f"{file} 长度")
    production = manifest["production"]
    actual = inspect_bundle(root, manifest["candidate"]["main"]["version"], production["commit"], production["tree"])
    verify_equal(manifest, actual, "实际归档与冻结清单")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("freeze")
    replay = commands.add_parser("verify")
    for command in (create, replay):
        command.add_argument("root", type=Path)
    create.add_argument("--version", required=True)
    create.add_argument("--commit", required=True)
    create.add_argument("--tree", required=True)
    replay.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            print(freeze(args.root, args.version, args.commit, args.tree))
        else:
            result = verify(args.root, args.expected_sha256)
            print(f"已核验主包与符号包各一份及 {len(result['carriedPackages'])} 个沿用公开包")
    except (VerificationError, BadZipFile, AttributeError, KeyError, OSError, ParseError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
