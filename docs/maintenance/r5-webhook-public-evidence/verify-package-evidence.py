"""用匿名 NuGet 端点复验 v10.5.4 签后主包及 Portable PDB。"""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from r4_public_release import (
    Dotnet, GALLERY, HEX_SHA256, NUGET_SOURCE, NuGet, SIGNATURE, SYMBOLS, member_digests, timestamp, write_json,
)
from r5_public_release import READBACK_ERRORS
from r5_webhook_release_batch import CARRY, DERIVED, SOURCE, derived_members, digest, inspect_archive
from verify import require, sha256


def verify_signature(dotnet, client, output, archive, expected):
    signature = dotnet.signature(archive, client.certificates(output), archive.parent)
    require(all(signature[key] == value for key, value in expected.items()), f"{archive.name} 仓库签名身份不符")
    return {key: signature[key] for key in expected}


def verify_archive(dotnet, client, output, name, row):
    version = row["version"]
    shown = row.get("downloadUrl", row.get("baselineUrl"))
    url = f"{GALLERY}/{name}/{version}"
    require(shown == url, f"{name}/{version} 主包下载来源不符")
    result, body = client.get(url)
    require(result["httpStatus"] == 200, f"{name}/{version} 下载失败：{result}")
    directory = output / "packages" / name / version
    directory.mkdir(parents=True)
    path = directory / f"{name}.{version}.nupkg"
    path.write_bytes(body)
    expected_sha = row.get("downloadSha256", row.get("sha256"))
    require(sha256(path) == expected_sha and len(body) == row.get("downloadLength", row.get("length")),
            f"{name}/{version} 签后归档摘要或长度不符")
    signature = verify_signature(dotnet, client, output, path, row["repositorySignature"])
    groups = row.get("dependencyGroups", row.get("dependencies"))
    archive = inspect_archive(output, path, name, version, groups)
    require(archive["repository"] == row["repository"], f"{name}/{version} nuspec 仓库身份不符")
    return path, archive, result | {"sha256": expected_sha, "repositorySignature": signature}


def verify_symbol(dotnet, client, directory, archive, target, tfm):
    member = target["dll"]
    require(member.startswith(f"lib/{tfm}/") and member.endswith(".dll"), f"{tfm} DLL 成员路径不同")
    directory.mkdir()
    dll = directory / Path(member).name
    dll.write_bytes(archive.read(member))
    require(sha256(dll) == target["dllSha256"], f"{member} DLL 摘要不符")
    debug = dotnet.symbol(directory, dll)
    require(debug == target["debug"], f"{member} 调试身份不符")
    name = debug["name"].lower()
    guid = debug["guid"]
    urls = [f"{SYMBOLS}/{name}/{value}FFFFFFFF/{name}" for value in (guid.lower(), guid.upper())]
    url = target["url"]
    require(url in urls, f"{member} 公开符号 URL 不符")
    headers = {"SymbolChecksum": debug["checksum"], "SymbolChecksumValidationSupported": "1"}
    result, body = client.get(url, headers=headers)
    attempts = [result]
    if result["httpStatus"] == 404 and urls[0] != urls[1]:
        alternate = urls[1] if url == urls[0] else urls[0]
        result, body = client.get(alternate, headers=headers)
        attempts.append(result)
    require(result["httpStatus"] == 200, f"{member} 公开 PDB 下载失败：{attempts}")
    pdb = directory / debug["name"]
    pdb.write_bytes(body)
    require(sha256(pdb) == target["sha256"] and dotnet.symbol(directory, dll, pdb) == debug,
            f"{member} 公开 PDB 摘要或调试校验不符")
    return {"url": result["url"], "httpStatus": 200, "sha256": sha256(pdb), "debug": debug,
            "dllSha256": target["dllSha256"], "requestHeaders": headers, "attempts": attempts,
            "observedUtc": timestamp()}


def verify_package(dotnet, client, output, name, row):
    path, archive, receipt = verify_archive(dotnet, client, output, name, row)
    members = member_digests(path)
    require(members == row["signedMembers"] and SIGNATURE in members, f"{name} 签后成员清单不符")
    for key in ("dependencyAttributes", "frameworkReferences"):
        require(archive[key] == row[key], f"{name} 的 nuspec {key} 不符")
    owners = client.owners(name)
    require(set(owners["owners"]) == set(row["repositorySignature"]["owners"]), f"{name} 当前公开所有者不符")
    receipt["publicOwners"] = {"httpStatus": owners["httpStatus"], "owners": owners["owners"], "url": owners["url"]}
    if "derivedFrom" in row:
        original = row["derivedFrom"]
        baseline, _, receipt["derivedFrom"] = verify_archive(dotnet, client, output, name, original)
        expected, changes = derived_members(baseline, name, original["version"], row["version"], row["dependencyGroups"])
        require({key: digest(value) for key, value in expected.items()} ==
                {key: value for key, value in members.items() if key != SIGNATURE}, f"{name} 派生原件与载荷不符")
        before = member_digests(baseline)
        expected_changes = [
            {"path": key, "change": reason, "beforeSha256": before[key], "afterSha256": members[key]}
            for key, reason in changes.items()
        ]
        expected_changes.append({"path": SIGNATURE, "change": "removed-invalidated-repository-signature",
                                 "beforeSha256": before[SIGNATURE]})
        require(expected_changes == row["packagingChanges"], f"{name} 派生包装变动不同")
    receipt["symbols"] = {}
    with ZipFile(path) as signed:
        for tfm, target in row.get("symbols", {}).get("targets", {}).items():
            receipt["symbols"][tfm] = verify_symbol(dotnet, client, path.parent / tfm, signed, target, tfm)
            print(f"{name}/{tfm} 公开 PDB HTTP 200 {target['sha256']}", flush=True)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    require(HEX_SHA256.fullmatch(args.sha256) and sha256(args.manifest) == args.sha256, "独立公开清单 SHA-256 不符")
    manifest = json.loads(args.manifest.read_bytes())
    require(manifest["schemaVersion"] == 1 and manifest["tag"] == "v10.5.4"
            and manifest["nugetSource"] == NUGET_SOURCE, "公开清单版本或源不同")
    packages = manifest["packages"]
    roles = [row["role"] for row in packages.values()]
    require(len(packages) == 13 and roles.count(SOURCE) == 2
            and roles.count(DERIVED) == 6 and roles.count(CARRY) == 5, "公开清单角色计数不同")
    args.output = args.output.resolve()
    args.output.mkdir()
    dotnet = Dotnet(args.output)
    client = NuGet(args.timeout)
    errors = {}
    for name, row in packages.items():
        try:
            receipt = verify_package(dotnet, client, args.output, name, row)
            write_json(args.output / f"{name}.json", receipt)
            print(f"{name}/{row['version']} 匿名主包、仓库签名和所有者通过", flush=True)
        except READBACK_ERRORS as error:
            errors[name] = f"{type(error).__name__}: {error}"
            print(f"{name} 核验失败：{errors[name]}", flush=True)
    require(not errors, f"{len(errors)} 个主包或符号组未通过，见逐项诊断")
    receipts = {name: json.loads((args.output / f"{name}.json").read_bytes()) for name in packages}
    require(sum(len(row["symbols"]) for row in receipts.values()) == 10, "实际公开 PDB 数量不同")
    write_json(args.output / "result.json", {"manifestSha256": args.sha256, "packages": receipts, "verifiedUtc": timestamp()})
    print("通过 13 个签后主包、6 个派生原件、10 个公开 PDB")


if __name__ == "__main__":
    main()
