#!/usr/bin/env python3
"""匿名核对下一主版本的签后包与公开 Portable PDB。"""

import argparse
from http.client import HTTPException
import json
from pathlib import Path
import subprocess
import sys
from urllib.error import URLError
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from inventory_next_major_preview import FRAMEWORK, MANIFEST_PATH, MANIFEST_SHA256, ZIP_SHA256
from next_major_archive import ARCHIVE, FRAMEWORK_10_6_ARCHIVE_MAPPING, MAPPING_SHA256
from next_major_runtime import SDK_CONFIG
from r4_public_release import (Dotnet, HEX_SHA256, NuGet, SIGNATURE, SYMBOLS, member_digests, timestamp,
                               write_json)
from r2_packages import NUGET_SOURCE
from verify import ROOT, VerificationError, read_json, require, sha256
from verify_preview_handoff import FRAMEWORK_10_6, PACKAGES, VERSION

DOCS = ROOT / "docs/maintenance"
FROZEN_MEMBERS = DOCS / "next-major-preview-frozen-members.json"
FROZEN_MEMBERS_SHA = "d98503f873ba9049878a45bca688ca338ef4847a94fc75acc73bb2fbc3f5c248"
INVENTORY = DOCS / "next-major-preview-inventory.json"
SOURCE_REPORT = (ROOT / MANIFEST_PATH).with_name("source-link-summary.json")
SOURCE_REPORT_SHA = "1314f2c8b86037cf8075367519fcc34f89d790e7f190835051366205e50fc1fb"
FRAMEWORK_10_6_ROOT = DOCS / "framework-10.6-preview"
INVENTORY_10_6_SHA = "b04290aaa3cb11f4cedc76d7f7ce7f1bc54aa41d5a7906c936168f808cc038cd"
MIT14 = "10.6.0-preview.2"
MIT14_ROOT = Path(__file__).with_name("mit14-preview")
MIT14_SHA = "3e40e84ff1dc0079ddaa3c8bb13e06fdfbf6eca41116f08a840ad466079d7840"
RELEASES = (VERSION, FRAMEWORK_10_6, MIT14)
FLAT = "https://api.nuget.org/v3-flatcontainer"
GLOBAL_NUGET_CDN = "https://apiprod-mscdn.azureedge.net"
OWNER = "dusdong"
OLD_NAME = "Du.AutoMapper"
OLD_VERSION = "14.0.2"
OLD_COMMIT = "c83883c944a898cbaca4a86f1da5a9312dbadddf"
OLD_MAIN = "d75e3c806f988eb82928bd73bf0cfccadf837b752147d7e9dd23643a2becabb9"
OLD_SIGNED = "1eed2eb884ebbb4885874ff48511b86b5e729c1be17257c2dfcb87e90d63a180"
OLD_SYMBOL = "619be59de3c8f5ebade7ed6baee4e1358f9a5b438ae51b8c85b109676f6e8de9"
OLD_PDB = "fff1f3b8265ee1553034ff40aab19d5269d29cc004d66069c5fb25f0716ce603"


class Pending(VerificationError):
    """包、符号或网络暂不可读取。"""


class OfficialNuGet(NuGet):
    def get(self, url, headers=None, metadata=False):
        # V3 签名索引也须从官方服务取件。
        if url.startswith("https://api.nuget.org/"):
            url = GLOBAL_NUGET_CDN + url.removeprefix("https://api.nuget.org")
        return super().get(url, headers=headers, metadata=False)


def pinned_json(path, digest):
    require(sha256(path) == digest, f"{path.name} SHA-256 不符")
    return read_json(path)


def preview_inputs():
    manifest = pinned_json(ROOT / MANIFEST_PATH, MANIFEST_SHA256)
    members = pinned_json(FROZEN_MEMBERS, FROZEN_MEMBERS_SHA)
    inventory = read_json(INVENTORY)
    require((inventory["version"], inventory["frameworkCommit"], inventory["manifest"]["sha256"],
             inventory["nugetSource"], inventory["zip"]["sha256"]) ==
            (VERSION, FRAMEWORK, MANIFEST_SHA256, NUGET_SOURCE, ZIP_SHA256), "逐件清单批次不符")
    mapping = pinned_json(ARCHIVE / "candidate-mapping.json", MAPPING_SHA256)
    require(inventory["independentReuse"] == mapping["independentReuse"], "沿用独立包清单不符")
    artifacts = pinned_json((ROOT / MANIFEST_PATH).with_name("artifacts.json"),
                            "22453ff0832ff1f5b6d1460722ba9ccb39f42338d0e02c47d040f56a875d424d")["archives"]
    items = {(row["packageId"], row["kind"]): row for row in inventory["items"]}
    require(len(inventory["items"]) == len(items) == 22 and
            set(items) == {(name, kind) for name in PACKAGES for kind in ("nupkg", "snupkg")}, "冻结清单成员不符")
    for row in items.values():
        expected = manifest["archives"][row["path"]]
        field = "dll" if row["kind"] == "nupkg" else "pdb"
        require(all(row[key] == expected[key] for key in ("bytes", "sha256")) and
                artifacts[row["path"]]["path"] == row["path"] and
                all(row["asset"][k] == artifacts[row["path"]][field][k] for k in ("path", "sha256")) and
                row["fileName"] == Path(row["path"]).name,
                f"{row['path']} 冻结归档身份不符")
        if field == "dll":
            main = members[row["path"]]
            require(main["sha256"] == row["sha256"] and main["members"][row["asset"]["path"]] ==
                    row["asset"]["sha256"] and main["members"][f"{row['packageId']}.nuspec"] == row["nuspecSha256"],
                    f"{row['path']} 冻结成员不符")
    return inventory, items, members


def framework_10_6_inputs():
    inventory = pinned_json(FRAMEWORK_10_6_ROOT / "inventory.json", INVENTORY_10_6_SHA)
    manifest = pinned_json(FRAMEWORK_10_6_ROOT / "manifest.json", inventory["manifest"]["sha256"])
    members = pinned_json(FRAMEWORK_10_6_ROOT / "members.json", inventory["membersSha256"])
    summary = pinned_json(FRAMEWORK_10_6_ROOT / "source-link-summary.json", inventory["sourceLinkSummarySha256"])
    mapping = pinned_json(ROOT / FRAMEWORK_10_6_ARCHIVE_MAPPING, inventory["mapping"]["file"]["sha256"])
    require(summary["commit"] == inventory["frameworkCommit"]
            and summary["proofSha256"] == inventory["receipts"]["source-link"]["sha256"]
            and mapping["independentReuse"] == inventory["independentReuse"]
            and mapping["plannedVersion"] == FRAMEWORK_10_6, "10.6 生产映射或源码凭据不符")
    require((inventory["version"], manifest["version"], inventory["nugetSource"]) ==
            (FRAMEWORK_10_6, FRAMEWORK_10_6, NUGET_SOURCE)
            and inventory["frameworkCommit"] == manifest["frameworkCommit"]
            and inventory["frozenMainCommit"] == manifest["mainCommit"]
            and inventory["gitlinks"]["aspnetboilerplate"] == manifest["frameworkCommit"],
            "10.6 发行清单身份不符")
    items = {(row["packageId"], row["kind"]): row for row in inventory["items"]}
    require(len(inventory["items"]) == len(items) == 22 and
            set(items) == {(name, kind) for name in PACKAGES for kind in ("nupkg", "snupkg")}, "冻结清单成员不符")
    for (name, kind), row in items.items():
        folder = "feed" if kind == "nupkg" else "symbols"
        filename = f"{name}.{FRAMEWORK_10_6}.{kind}"
        require(row["fileName"] == filename and row["path"] == f"{folder}/{filename}"
                and row["version"] == FRAMEWORK_10_6, "10.6 逐件清单文件身份不符")
        expected = manifest["archives"][row["path"]]
        require(all(row[key] == expected[key] for key in ("bytes", "sha256")), f"{filename} 冻结归档身份不符")
        if kind == "nupkg":
            main = members[row["path"]]
            require(main["sha256"] == row["sha256"] and main["members"][row["asset"]["path"]] ==
                    row["asset"]["sha256"] and main["members"][f"{name}.nuspec"] == row["nuspecSha256"],
                    f"{filename} 冻结成员不符")
    return inventory, items, members


def mit14_inputs():
    # 冻结器也复用本模块的成员核验。仅在读取本批时加载它，不依赖 runner 有历史检出。
    import inventory_mit14_preview as frozen

    inventory = pinned_json(MIT14_ROOT / "inventory.json", MIT14_SHA)
    reuse = pinned_json(MIT14_ROOT / "reuse.json", inventory["reuseSha256"])
    require(inventory["stage"] == "local-only" and inventory["baselineCommit"] == frozen.BASELINE
            and inventory["toolSha256"] == sha256(Path(frozen.__file__)), "Mit14 冻结基线或工具不符")
    items = {}
    for row in inventory["items"] + reuse:
        name, kind = row["packageId"], row["kind"]
        group, repo, commit = frozen.producer(name, inventory["gitlinks"], inventory["extensionCommit"])
        require(row["commit"] == commit and row["version"] == frozen.VERSIONS[name]
                and (group == "engine") == (row in reuse), f"{name} 生产提交、版本或复用身份不符")
        items[name, kind] = row | {"repository": {"url": f"https://github.com/dusdong/{repo}.git",
                                                   "type": "git", "commit": commit}}
    require(len(inventory["items"]) == 52 and len(reuse) == 2 and
            set(items) == {(name, kind) for name in frozen.VERSIONS for kind in ("nupkg", "snupkg")},
            "Mit14 主符清单不符")
    return inventory, items, {row["path"]: row for row in inventory["items"]}


def release_inputs(version):
    if version == MIT14:
        return mit14_inputs()
    if version == FRAMEWORK_10_6:
        return framework_10_6_inputs()
    require(version == VERSION, f"未登记的公开批次 {version}")
    return preview_inputs()


def package_url(name, version):
    return f"{FLAT}/{name.lower()}/{version}/{name.lower()}.{version}.nupkg"


def download(client, url, observation, headers=None):
    readback, data = client.get(url, headers=headers)
    observation.append(readback)
    code = readback["httpStatus"]
    if code in (404, 408, 429) or 500 <= code < 600:
        raise Pending(f"HTTP {code}，继续核对同一官方地址 {url}")
    require(code == 200 and data, f"公开取件失败：HTTP {code} {url}")
    return data


def check_members(path, expected):
    actual = member_digests(path)
    signature = actual.pop(SIGNATURE, None)
    require(signature, f"{path.name} 缺少仓库签名成员")
    require(actual == expected, f"{path.name} 冻结成员集合或摘要不符：" + ", ".join(
        sorted(name for name in actual.keys() | expected.keys() if actual.get(name) != expected.get(name))))
    return signature


def verify_main(client, dotnet, work, name, version, record, *, members=None, signed_sha=None, repository=None):
    record["observations"] = []
    archive = work / f"{name}.{version}.nupkg"
    archive.write_bytes(download(client, package_url(name, version), record["observations"]))
    record["downloadSha256"] = sha256(archive)
    record["signature"] = dotnet.signature(archive, client.certificates(work), work)
    require(record["signature"]["owners"] == [OWNER], f"{name} 仓库签名所有者不符")
    if signed_sha is not None:
        require(record["downloadSha256"] == signed_sha, f"{name} 独立签后摘要不符")
    if members is not None:
        record["signatureMemberSha256"] = check_members(archive, members)
        write_json(work / "members.json", members)
        record["memberListSha256"] = sha256(work / "members.json")
    with ZipFile(archive) as package:
        specs = [path for path in package.namelist() if path.endswith(".nuspec")]
        spec, = specs
        metadata = ET.fromstring(package.read(spec)).find("{*}metadata")
        require((metadata.findtext("{*}id"), metadata.findtext("{*}version")) == (name, version),
                f"{name}/{version} nuspec 身份不符")
        record["repository"] = metadata.find("{*}repository").attrib
        require(repository is None or all(record["repository"].get(k) == v for k, v in repository.items()),
                f"{name}/{version} nuspec 生产仓库或提交不符")
    return archive


def verify_pdb(dotnet, work, dll, pdb, expected_sha, expected_debug):
    require(sha256(pdb) == expected_sha, f"{pdb.name} 公开 PDB SHA-256 与冻结 PDB 不符")
    require(dotnet.symbol(work, dll, pdb) == expected_debug, "公开 PDB 的 CodeView 调试标识不符")


def verify_symbols(client, dotnet, work, archive, asset, expected_sha, record):
    with ZipFile(archive) as package:
        dll = work / Path(asset).name
        dll.write_bytes(package.read(asset))
    record["dllSha256"] = sha256(dll)
    debug = dotnet.symbol(work, dll)
    require(debug["name"] == dll.with_suffix(".pdb").name, "CodeView PDB 文件名不符")
    record["debug"] = debug
    lower_name = quote(debug["name"].lower())
    guid = debug["guid"]
    paths = list(dict.fromkeys(((lower_name, guid.lower()), (lower_name, guid.upper()),
                                (quote(debug["name"]), guid.upper()))))
    observations = record["observations"] = []
    headers = {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
    for name, key in paths:
        try:
            data = download(client, f"{SYMBOLS}/{name}/{key}FFFFFFFF/{name}", observations, headers)
        except Pending:
            if observations[-1]["httpStatus"] == 404 and (name, key) != paths[-1]:
                continue
            raise
        break
    pdb = work / debug["name"]
    pdb.write_bytes(data)
    verify_pdb(dotnet, work, dll, pdb, expected_sha, debug)
    record["pdbSha256"] = sha256(pdb)
    return dll, pdb


def verify_source_link(dotnet, work, dll, pdb, name, *, version=VERSION, inventory=None):
    # 生产提交的检查器验证从公开 PDB 读出的完整路径映射和文档元数据。
    framework = ROOT / "aspnetboilerplate"
    path = "nupkg/inspect-next-major.cs"
    commit = inventory["frameworkCommit"] if version == FRAMEWORK_10_6 else FRAMEWORK
    code = subprocess.check_output(["git", "-C", framework, "show", f"{commit}:{path}"])
    symbols = work / "source-inspector"
    symbols.mkdir()
    (symbols / "Program.cs").write_bytes(code)
    (symbols / "NuGet.Config").write_text("<configuration><packageSources><clear /></packageSources></configuration>",
                                        encoding="utf-8")
    project = symbols / "SourceInspector.csproj"
    project.write_text(
        '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework>'
        '<OutputType>Exe</OutputType><ImplicitUsings>enable</ImplicitUsings><Nullable>enable</Nullable>'
        '</PropertyGroup></Project>\n', encoding="utf-8")
    dotnet.run(["build", project, "-c", "Release", "--disable-build-servers",
                "-p:RestoreConfigFile=" + str(symbols / "NuGet.Config")], work / "source-inspector-build.log")
    inspection = json.loads(dotnet.run([symbols / "bin/Release/net10.0/SourceInspector.dll", dll, pdb],
                                       work / "source-inspection.log"))
    if version == FRAMEWORK_10_6:
        digest = inventory["sourceLinkSummarySha256"]
        proof = pinned_json(FRAMEWORK_10_6_ROOT / "source-link-summary.json", digest)
        require(proof["proofSha256"] == inventory["receipts"]["source-link"]["sha256"],
                "Source Link 汇总与冻结原件不符")
    else:
        digest = SOURCE_REPORT_SHA
        proof = pinned_json(SOURCE_REPORT, digest)
    count = proof["packages"][name]
    maps = inspection["sourceLink"]["documents"]
    prefix = f"https://raw.githubusercontent.com/dusdong/aspnetboilerplate/{commit}/"
    require(inspection["assembly"]["name"] == name.removeprefix("Du.") and
            inspection["target"] == ".NETCoreApp,Version=v10.0" and not inspection["issues"] and
            inspection["pdb"]["Path"] == pdb.name and proof["commit"] == commit and
            len(inspection["documents"]) == count["documents"] == count["verified"] == count["sourceLink"] and
            count["documents"] > 0 and not (count["failed"] or count["pending"]),
            f"{name} 公开 PDB 元数据和生产源码回执不符")
    require(maps and all(value == prefix + quote(key.removeprefix("/_/"), safe="/*")
                         for key, value in maps.items()), "公开 Source Link 映射不指向固定生产提交")
    for document in inspection["documents"]:
        key = document["name"]
        require(not document["embedded"] and not document["generated"] and
                (key in maps or any(pattern.endswith("*") and key.startswith(pattern[:-1]) for pattern in maps)),
                f"公开 PDB 文档缺少生产源码链接：{key}")
    # 相同 PDB 字节将实际 871 项 HTTPS 取件回执绑定到本次公开件。
    return {"productionCommit": commit, "frozenSourceReportSha256": digest,
            "documentsVerifiedAtFreeze": count["verified"]}


def preview_identity(name, version=VERSION):
    return {"schema": 1, "releaseVersion": VERSION, "manifestSha256": MANIFEST_SHA256,
            "frameworkCommit": FRAMEWORK, "nugetSource": NUGET_SOURCE, "packageId": name, "version": version}


def framework_10_6_identity(name, inventory):
    return {"schema": 1, "releaseVersion": FRAMEWORK_10_6, "manifestSha256": inventory["manifest"]["sha256"],
            "frameworkCommit": inventory["frameworkCommit"], "nugetSource": NUGET_SOURCE,
            "packageId": name, "version": FRAMEWORK_10_6}


def release_identity(name, inputs):
    inventory, items, _ = inputs
    if "baselineCommit" not in inventory:
        return framework_10_6_identity(name, inventory)
    row = items[name, "nupkg"]
    return {"schema": 1, "releaseVersion": MIT14, "manifestSha256": inventory["manifestSha256"],
            "inventorySha256": MIT14_SHA, "sourceCommit": row["commit"], "nugetSource": NUGET_SOURCE,
            "packageId": name, "version": row["version"]}


def receipt_identity(receipt, name, *, symbols=False, release_inputs=None):
    if release_inputs is None:
        _, items, _ = preview_inputs()
        identity = preview_identity(name)
    else:
        _, items, _ = release_inputs
        identity = release_identity(name, release_inputs)
    require(all(receipt.get(k) == v for k, v in identity.items()) and
            receipt.get("status") == "verified", f"{name} 回执的批次、包、版本或验收状态不符")
    main = receipt["main"]
    require(main["uploadSha256"] == items[name, "nupkg"]["sha256"] and
            HEX_SHA256.fullmatch(main["downloadSha256"]) and main["downloadSha256"] != main["uploadSha256"],
            f"{name} 已验主包摘要不符")
    if symbols:
        pdb = receipt["symbols"]
        require(pdb["archiveSha256"] == items[name, "snupkg"]["sha256"] and
                pdb["pdbSha256"] == items[name, "snupkg"]["asset"]["sha256"], f"{name} 公开 PDB 回执不符")


def recheck(previous, result, name, symbols, *, release_inputs=None):
    receipt_identity(previous, name, symbols=symbols, release_inputs=release_inputs)
    for key in ("uploadSha256", "downloadSha256", "signatureMemberSha256", "memberListSha256", "repository"):
        require(previous["main"][key] == result["main"][key], f"{name} 回执与实取主包不符：{key}")
    if symbols:
        for key in ("archiveSha256", "pdbSha256", "debug", "dllSha256", "sourceLink"):
            require(previous["symbols"][key] == result["symbols"][key], f"{name} 回执与实取 PDB 不符：{key}")


def run(options):
    work = options.work.resolve()
    work.mkdir(parents=True)
    client = OfficialNuGet(options.timeout)
    name = getattr(options, "package", OLD_NAME)
    old = options.action == "old-control"
    reuse = options.action == "verify-reuse"
    release = getattr(options, "release_version", VERSION)
    require(release in RELEASES and not (old and release == MIT14), "公开批次或对照模式不符")
    inputs = release_inputs(release) if not old and release != VERSION else None
    version = OLD_VERSION if old else release
    result = ({"schema": 1, "control": "old-public", "packageId": name, "version": version,
               "nugetSource": NUGET_SOURCE, "sourceCommit": OLD_COMMIT} if old else preview_identity(name))
    if inputs:
        result = release_identity(name, inputs)
        version = result["version"]
    if release == MIT14:
        require(reuse == (name == OLD_NAME), "本批仅 Du.AutoMapper 14.0.2 走复用核验")
    elif reuse:
        require(not getattr(options, "symbols", False), "原批复用按原核验方式执行")
    result["recordedAt"] = timestamp()
    try:
        previous = read_json(options.receipt) if options.action == "check-receipt" else None
        if previous is not None:
            receipt_identity(previous, name, symbols=options.symbols, release_inputs=inputs)
        dotnet = Dotnet(work, sdk_config=SDK_CONFIG)
        if old:
            path = options.frozen_main
            symbols_path = options.frozen_symbols
            require(sha256(path) == OLD_MAIN and sha256(symbols_path) == OLD_SYMBOL, "旧版正例冻结双包摘要不符")
            asset = "lib/net8.0/AutoMapper.dll"
            require(member_digests(symbols_path)[asset.removesuffix(".dll") + ".pdb"] == OLD_PDB,
                    "旧版正例冻结 PDB 摘要不符")
            main = result["main"] = {"uploadSha256": OLD_MAIN}
            archive = verify_main(client, dotnet, work, name, version, main, members=member_digests(path),
                                  signed_sha=OLD_SIGNED, repository={"commit": OLD_COMMIT})
            symbol = result["symbols"] = {"archiveSha256": OLD_SYMBOL}
            verify_symbols(client, dotnet, work, archive, asset, OLD_PDB, symbol)
        else:
            inventory, items, members = inputs or preview_inputs()
            if reuse and release != MIT14:
                item = inventory["independentReuse"][name]
                result["version"] = item["version"]
                verify_main(client, dotnet, work, name, item["version"], result.setdefault("main", {}),
                            signed_sha=item["archiveSha256"], repository=item["repository"])
            else:
                item = items[name, "nupkg"]
                main = result["main"] = {} if reuse else {"uploadSha256": item["sha256"]}
                expected_repo = item["repository"] if release == MIT14 else {
                    "commit": inventory["frameworkCommit"], "url": inventory["frameworkRepository"], "type": "git"}
                archive = verify_main(client, dotnet, work, name, version, main, repository=expected_repo,
                                      signed_sha=item["sha256"] if reuse else None,
                                      members=None if reuse else members[item["path"]]["members"])
                if options.symbols:
                    symbol_item = items[name, "snupkg"]
                    symbol = result["symbols"] = {"archiveSha256": symbol_item["sha256"]}
                    dll, pdb = verify_symbols(client, dotnet, work, archive, item["asset"]["path"],
                                              symbol_item["asset"]["sha256"], symbol)
                    if release == MIT14:
                        # verify_symbols 已复核公开 PDB 字节与 DLL 调试标识。
                        symbol["sourceLink"] = {"productionCommit": item["commit"],
                                                "frozenEvidenceSha256": inventory["evidenceSha256"],
                                                "manifestSha256": inventory["manifestSha256"]}
                    elif inputs:
                        symbol["sourceLink"] = verify_source_link(dotnet, work, dll, pdb, name,
                                                                  version=version, inventory=inventory)
                    else:
                        symbol["sourceLink"] = verify_source_link(dotnet, work, dll, pdb, name)
                if previous is not None:
                    recheck(previous, result, name, options.symbols, release_inputs=inputs)
    except (Pending, TimeoutError, HTTPException, URLError, subprocess.TimeoutExpired) as err:
        result.update(status="pending", reason=str(err))
    except (VerificationError, OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError,
            BadZipFile, subprocess.SubprocessError) as err:
        result.update(status="failed", reason=str(err))
    else:
        result["status"] = "verified"
    write_json(work / "receipt.json", result)
    print(f"{name}/{result['version']} {result['status']} {result.get('reason', '')}".rstrip())
    return {"verified": 0, "failed": 1, "pending": 2}[result["status"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-version", choices=RELEASES, default=VERSION)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("verify", "check-receipt", "verify-reuse", "old-control"):
        cmd = commands.add_parser(action)
        cmd.add_argument("--work", type=Path, required=True, help="本次核验全新输出目录")
        cmd.add_argument("--timeout", type=int, default=20, choices=range(1, 121), metavar="SECONDS")
        if action == "old-control":
            cmd.add_argument("--frozen-main", type=Path, required=True)
            cmd.add_argument("--frozen-symbols", type=Path, required=True)
        elif action == "verify-reuse":
            cmd.add_argument("--package", required=True, choices=("Du.AutoMapper", "Du.AutoMapper.Collection"))
            cmd.add_argument("--symbols", action="store_true")
        else:
            cmd.add_argument("--package", required=True)
            cmd.add_argument("--symbols", action="store_true")
            if action == "check-receipt":
                cmd.add_argument("--receipt", type=Path, required=True)
    try:
        args = parser.parse_args()
        if args.release_version != MIT14 and args.action in ("verify", "check-receipt"):
            require(args.package in PACKAGES, "原批只接受清单内框架包")
        return run(args)
    except (OSError, VerificationError, ValueError, KeyError) as err:
        print(str(err), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
